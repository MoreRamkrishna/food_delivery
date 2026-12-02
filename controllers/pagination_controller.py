# import os
# from xdk import Client

# client = Client(bearer_token=os.environ["X_BEARER_TOKEN"])

# all_posts = []
# for page in client.posts.search_recent(
#     query="python",
#     max_results=100,
#     tweet_fields=["created_at", "author_id"],
# ):
#     if page.data:
#         all_posts.extend(page.data)
#         print(f"Fetched {len(page.data)} posts (total: {len(all_posts)})")
#     if len(all_posts) >= 500:
#         break  # Stop early without fetching additional pages



