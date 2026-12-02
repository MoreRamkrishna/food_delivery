from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from fastapi import APIRouter, HTTPException
from flask import Blueprint, abort, jsonify, render_template_string
from pydantic import BaseModel, Field

PAISE = Decimal("0.01")
GST_RATE = Decimal("0.05")


class BillingLine(BaseModel):
    meal_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class BillingRequest(BaseModel):
    items: list[BillingLine] = Field(min_length=1)


def build_invoice(lines: list[tuple[str, float, int]]) -> dict[str, Any]:
    invoice_lines = []
    subtotal = Decimal("0.00")

    for name, price, quantity in lines:
        unit_price = Decimal(str(price)).quantize(PAISE, rounding=ROUND_HALF_UP)
        line_total = (unit_price * quantity).quantize(PAISE, rounding=ROUND_HALF_UP)
        subtotal += line_total
        invoice_lines.append(
            {
                "name": name,
                "quantity": quantity,
                "unit_price": float(unit_price),
                "line_total": float(line_total),
            }
        )

    gst_total = (subtotal * GST_RATE).quantize(PAISE, rounding=ROUND_HALF_UP)
    cgst = (subtotal * GST_RATE / 2).quantize(PAISE, rounding=ROUND_HALF_UP)
    sgst = gst_total - cgst

    return {
        "items": invoice_lines,
        "subtotal": float(subtotal),
        "cgst": float(cgst),
        "sgst": float(sgst),
        "gst_total": float(gst_total),
        "total": float(subtotal + gst_total),
        "currency": "INR",
    }


def create_food_router(meals: list[dict[str, Any]]) -> APIRouter:
    router = APIRouter(tags=["Foods"])

    @router.get("/foods/count")
    def get_food_count() -> dict[str, int]:
        return {"food_count": len(meals)}

    @router.post("/billing")
    def generate_api_bill(request: BillingRequest) -> dict[str, Any]:
        meals_by_id = {meal["id"]: meal for meal in meals}
        lines = []

        for requested_item in request.items:
            meal = meals_by_id.get(requested_item.meal_id)
            if meal is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Meal {requested_item.meal_id} not found",
                )
            lines.append((meal["name"], meal["price"], requested_item.quantity))

        return build_invoice(lines)

    return router


_BILL_PAGE = """
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Food order bill</title>
    <style>
        body { max-width: 760px; margin: 32px auto; padding: 0 20px; font-family: Arial, sans-serif; color: #222; }
        h1 { color: #ff5722; }
        table { width: 100%; border-collapse: collapse; margin: 24px 0; }
        th, td { padding: 10px; border-bottom: 1px solid #ddd; text-align: left; }
        .amount { text-align: right; }
        .total { font-size: 1.2rem; font-weight: bold; }
        button { padding: 10px 16px; }
        @media print { button { display: none; } body { margin: 0 auto; } }
    </style>
</head>
<body>
    <h1>Food order bill</h1>
    <table>
        <thead><tr><th>Food</th><th>Qty</th><th class="amount">Unit price</th><th class="amount">Amount</th></tr></thead>
        <tbody>
        {% for item in invoice["items"] %}
            <tr>
                <td>{{ item["name"] }}</td>
                <td>{{ item["quantity"] }}</td>
                <td class="amount">₹{{ "%.2f"|format(item["unit_price"]) }}</td>
                <td class="amount">₹{{ "%.2f"|format(item["line_total"]) }}</td>
            </tr>
        {% endfor %}
        </tbody>
    </table>
    <p>Subtotal: <strong>₹{{ "%.2f"|format(invoice["subtotal"]) }}</strong></p>
    <p>CGST (2.5%): ₹{{ "%.2f"|format(invoice["cgst"]) }}</p>
    <p>SGST (2.5%): ₹{{ "%.2f"|format(invoice["sgst"]) }}</p>
    <p class="total">Total: ₹{{ "%.2f"|format(invoice["total"]) }}</p>
    <button onclick="window.print()">Print bill</button>
</body>
</html>
"""


def create_food_blueprint(
    menu: list[dict[str, Any]], cart: list[dict[str, Any]]
) -> Blueprint:
    blueprint = Blueprint("foods", __name__)

    @blueprint.get("/foods/count")
    def get_food_count():
        return jsonify(food_count=len(menu))

    @blueprint.get("/bill")
    def generate_bill():
        if not cart:
            abort(400, description="Cannot generate a bill for an empty cart.")

        quantities = Counter(item["id"] for item in cart)
        lines = [
            (item["name"], item["price"], quantities[item["id"]])
            for item in menu
            if quantities[item["id"]]
        ]
        invoice = build_invoice(lines)
        return render_template_string(_BILL_PAGE, invoice=invoice)

    return blueprint
