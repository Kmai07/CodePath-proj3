"""
collect_data.py — Pull posts and comments from r/nba via Reddit's public JSON API.

No API key required. Uses Reddit's public read-only JSON endpoints.

Output: data/raw_posts.csv with columns:
  id, source, text, subreddit, score, num_comments, url

Usage:
  pip install requests
  python collect_data.py

The script collects from multiple sorted feeds and specific thread types
to help balance across the three label targets:
  - analysis   → discussion/breakdown post bodies
  - hot_take   → top-level comments in opinion threads
  - reaction   → game thread / postgame thread comments
"""

import csv
import json
import os
import time
import requests

# ── Config ────────────────────────────────────────────────────────────────────

SUBREDDIT = "nba"
OUTPUT_DIR = "data"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "raw_posts.csv")

HEADERS = {
    # Reddit requires a descriptive User-Agent; generic bots get 403.
    "User-Agent": "python:takemeter-collector:v1.0 (by /u/takemeter_research)",
    "Accept": "application/json",
}

# How many posts per feed to attempt (Reddit returns max 100 per request)
POSTS_PER_FEED = 100

# Minimum text length to keep (very short posts add noise)
MIN_TEXT_LEN = 30

# Delay between requests to be polite to Reddit's servers
REQUEST_DELAY = 1.5  # seconds

PULLPUSH_COMMENT_URL = "https://api.pullpush.io/reddit/search/comment/"
PULLPUSH_SUBMISSION_URL = "https://api.pullpush.io/reddit/search/submission/"

# ── Helpers ───────────────────────────────────────────────────────────────────


def reddit_get(url: str, params: dict = None) -> dict | None:
    """GET a Reddit JSON endpoint. Returns parsed JSON or None on error."""
    try:
        resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  [warn] Request failed for {url}: {e}")
        return None


def clean_text(text: str) -> str:
    """Strip newlines and collapse whitespace."""
    return " ".join(text.split())


def pullpush_get(url: str, params: dict) -> list[dict]:
    """Query PullPush archive API (works when Reddit JSON returns 403)."""
    try:
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        return resp.json().get("data", [])
    except Exception as e:
        print(f"  [warn] PullPush request failed: {e}")
        return []


def collect_pullpush_comments(
    query: str,
    source_label: str,
    size: int = 100,
    min_score: int = 0,
) -> list[dict]:
    """Collect r/nba comments via PullPush search."""
    params = {
        "subreddit": SUBREDDIT,
        "q": query,
        "size": min(size, 100),
        "sort": "desc",
        "sort_type": "score",
    }
    items = pullpush_get(PULLPUSH_COMMENT_URL, params)
    results = []
    for item in items:
        text = clean_text(item.get("body", ""))
        if text in ("[deleted]", "[removed]", "") or len(text) < MIN_TEXT_LEN:
            continue
        score = item.get("score", 0)
        if score < min_score:
            continue
        comment_id = item.get("id", "")
        permalink = item.get("permalink", "")
        results.append({
            "id": comment_id,
            "source": source_label,
            "text": text[:1200],
            "subreddit": SUBREDDIT,
            "score": score,
            "num_comments": 0,
            "url": f"https://reddit.com{permalink}" if permalink else "",
        })
    print(f"  PullPush comments '{query}': {len(results)} kept")
    return results


def collect_pullpush_submissions(
    query: str,
    source_label: str,
    size: int = 100,
) -> list[dict]:
    """Collect r/nba post bodies via PullPush search."""
    params = {
        "subreddit": SUBREDDIT,
        "q": query,
        "size": min(size, 100),
        "sort": "desc",
        "sort_type": "score",
    }
    items = pullpush_get(PULLPUSH_SUBMISSION_URL, params)
    results = []
    for item in items:
        text = clean_text(item.get("selftext", ""))
        title = clean_text(item.get("title", ""))
        if text in ("[deleted]", "[removed]", ""):
            combined = title
        else:
            combined = f"{title}. {text}".strip() if title else text
        if len(combined) < MIN_TEXT_LEN:
            continue
        post_id = item.get("id", "")
        permalink = item.get("permalink", "")
        results.append({
            "id": post_id,
            "source": source_label,
            "text": combined[:1200],
            "subreddit": SUBREDDIT,
            "score": item.get("score", 0),
            "num_comments": item.get("num_comments", 0),
            "url": f"https://reddit.com{permalink}" if permalink else "",
        })
    print(f"  PullPush submissions '{query}': {len(results)} kept")
    return results


def collect_via_pullpush() -> list[dict]:
    """Collect a diverse r/nba sample when live Reddit JSON is blocked."""
    all_posts: list[dict] = []
    seen_ids: set[str] = set()

    def add_posts(posts: list[dict]):
        for p in posts:
            if p["id"] and p["id"] not in seen_ids:
                seen_ids.add(p["id"])
                all_posts.append(p)

    print("\n[PullPush] Collecting analysis-leaning posts and comments...")
    analysis_queries = [
        "true shooting",
        "per 100 possessions",
        "defensive rating",
        "pick and roll",
        "breakdown",
        "efficiency",
        "historically",
        "scheme",
    ]
    for q in analysis_queries:
        add_posts(collect_pullpush_submissions(q, f"pullpush:analysis:{q}", size=40))
        add_posts(collect_pullpush_comments(q, f"pullpush:analysis:{q}", size=40))
        time.sleep(0.5)

    print("\n[PullPush] Collecting hot_take-leaning posts and comments...")
    hot_take_queries = [
        "overrated",
        "underrated",
        "GOAT",
        "fraud",
        "unpopular opinion",
        "worst player",
        "will never win",
        "media hype",
    ]
    for q in hot_take_queries:
        add_posts(collect_pullpush_comments(q, f"pullpush:hot_take:{q}", size=40))
        add_posts(collect_pullpush_submissions(q, f"pullpush:hot_take:{q}", size=30))
        time.sleep(0.5)

    print("\n[PullPush] Collecting reaction-leaning comments...")
    reaction_queries = [
        "game thread",
        "postgame",
        "holy",
        "can't believe",
        "brutal",
        "insane dunk",
        "blew a lead",
        "that was embarrassing",
    ]
    for q in reaction_queries:
        add_posts(collect_pullpush_comments(q, f"pullpush:reaction:{q}", size=50, min_score=1))
        time.sleep(0.5)

    print("\n[PullPush] Broad comment sample...")
    add_posts(collect_pullpush_comments("the", "pullpush:general", size=100, min_score=5))

    return all_posts


def collect_post_bodies(sort: str, time_filter: str = None) -> list[dict]:
    """
    Collect post *bodies* (selftext) from r/nba sorted by `sort`.
    These tend to be longer, more reasoned posts — good for analysis/hot_take.
    """
    url = f"https://www.reddit.com/r/{SUBREDDIT}/{sort}.json"
    params = {"limit": POSTS_PER_FEED}
    if time_filter:
        params["t"] = time_filter

    data = reddit_get(url, params)
    if not data:
        return []

    results = []
    for child in data["data"]["children"]:
        post = child["data"]
        text = clean_text(post.get("selftext", ""))
        title = clean_text(post.get("title", ""))

        # Skip deleted/removed posts and link-only posts
        if text in ("[deleted]", "[removed]", "") or len(text) < MIN_TEXT_LEN:
            # Fall back to just the title if it's long enough
            if len(title) >= MIN_TEXT_LEN:
                text = title
            else:
                continue

        results.append({
            "id": post["id"],
            "source": f"r/nba/{sort}",
            "text": text[:1200],  # cap at 1200 chars — DistilBERT max tokens ~512
            "subreddit": SUBREDDIT,
            "score": post.get("score", 0),
            "num_comments": post.get("num_comments", 0),
            "url": f"https://reddit.com{post.get('permalink', '')}",
        })

    print(f"  Collected {len(results)} post bodies from {sort}")
    return results


def collect_thread_comments(thread_url: str, source_label: str, max_comments: int = 40) -> list[dict]:
    """
    Collect top-level comments from a specific thread.
    Game/postgame threads → good for reaction labels.
    Opinion/unpopular opinion threads → good for hot_take labels.
    """
    json_url = thread_url.rstrip("/") + ".json"
    data = reddit_get(json_url, params={"limit": max_comments, "sort": "top"})
    if not data or len(data) < 2:
        return []

    results = []
    comments_listing = data[1]["data"]["children"]

    for child in comments_listing:
        if child["kind"] != "t1":  # skip non-comment objects
            continue
        comment = child["data"]
        text = clean_text(comment.get("body", ""))
        if text in ("[deleted]", "[removed]") or len(text) < MIN_TEXT_LEN:
            continue

        results.append({
            "id": comment["id"],
            "source": source_label,
            "text": text[:1200],
            "subreddit": SUBREDDIT,
            "score": comment.get("score", 0),
            "num_comments": 0,
            "url": f"https://reddit.com{comment.get('permalink', '')}",
        })

        if len(results) >= max_comments:
            break

    print(f"  Collected {len(results)} comments from {source_label}")
    return results


def search_reddit(query: str, sort: str = "relevance", time_filter: str = "year") -> list[dict]:
    """Search r/nba for posts matching `query`. Good for targeted collection."""
    url = f"https://www.reddit.com/r/{SUBREDDIT}/search.json"
    params = {
        "q": query,
        "sort": sort,
        "t": time_filter,
        "restrict_sr": "true",
        "limit": 50,
    }
    data = reddit_get(url, params)
    if not data:
        return []

    results = []
    for child in data["data"]["children"]:
        post = child["data"]
        text = clean_text(post.get("selftext", ""))
        title = clean_text(post.get("title", ""))
        combined = f"{title}. {text}".strip() if text and text not in ("[deleted]", "[removed]") else title
        if len(combined) < MIN_TEXT_LEN:
            continue

        results.append({
            "id": post["id"],
            "source": f"search:{query}",
            "text": combined[:1200],
            "subreddit": SUBREDDIT,
            "score": post.get("score", 0),
            "num_comments": post.get("num_comments", 0),
            "url": f"https://reddit.com{post.get('permalink', '')}",
        })

    print(f"  Search '{query}': {len(results)} posts")
    return results


def find_game_threads(n: int = 5) -> list[str]:
    """Find recent game thread / postgame thread URLs from r/nba."""
    url = f"https://www.reddit.com/r/{SUBREDDIT}/search.json"
    params = {
        "q": "postgame thread OR game thread",
        "sort": "new",
        "t": "month",
        "restrict_sr": "true",
        "limit": n * 3,
    }
    data = reddit_get(url, params)
    if not data:
        return []

    urls = []
    for child in data["data"]["children"]:
        post = child["data"]
        title = post.get("title", "").lower()
        if ("game thread" in title or "postgame thread" in title) and post.get("num_comments", 0) > 50:
            urls.append(f"https://www.reddit.com{post['permalink']}")
        if len(urls) >= n:
            break

    print(f"  Found {len(urls)} game/postgame threads")
    return urls


def find_opinion_threads(n: int = 4) -> list[str]:
    """Find 'unpopular opinion' or hot-take megathreads."""
    url = f"https://www.reddit.com/r/{SUBREDDIT}/search.json"
    params = {
        "q": "unpopular opinion OR hot take OR controversial",
        "sort": "top",
        "t": "year",
        "restrict_sr": "true",
        "limit": n * 3,
    }
    data = reddit_get(url, params)
    if not data:
        return []

    urls = []
    for child in data["data"]["children"]:
        post = child["data"]
        if post.get("num_comments", 0) > 30:
            urls.append(f"https://www.reddit.com{post['permalink']}")
        if len(urls) >= n:
            break

    print(f"  Found {len(urls)} opinion threads")
    return urls


# ── Main collection ────────────────────────────────────────────────────────────


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    all_posts: list[dict] = []
    seen_ids: set[str] = set()

    def add_posts(posts: list[dict]):
        for p in posts:
            if p["id"] not in seen_ids:
                seen_ids.add(p["id"])
                all_posts.append(p)

    # Quick probe — Reddit JSON often returns 403 from cloud/datacenter IPs
    probe = reddit_get(f"https://www.reddit.com/r/{SUBREDDIT}/hot.json", {"limit": 1})
    use_pullpush_only = probe is None

    if use_pullpush_only:
        print("Reddit JSON blocked — collecting via PullPush archive API...")
        add_posts(collect_via_pullpush())
    else:
        # ── 1. Post bodies — good source for analysis and hot_take ────────────────
        print("\n[1/4] Collecting post bodies...")

        feeds = [
            ("top", "year"),
            ("top", "month"),
            ("hot", None),
            ("controversial", "month"),
        ]
        for sort, time_filter in feeds:
            add_posts(collect_post_bodies(sort, time_filter))
            time.sleep(REQUEST_DELAY)

        # ── 2. Search for analysis-heavy posts ───────────────────────────────────
        print("\n[2/4] Searching for analysis/breakdown posts...")

        analysis_queries = [
            "breakdown",
            "deep dive",
            "statistical analysis",
            "why the",
            "efficiency rating",
        ]
        for q in analysis_queries:
            add_posts(search_reddit(q, sort="top", time_filter="year"))
            time.sleep(REQUEST_DELAY)

        # ── 3. Game/postgame thread comments — reaction labels ───────────────────
        print("\n[3/4] Collecting game thread comments (reaction)...")

        game_thread_urls = find_game_threads(n=8)
        time.sleep(REQUEST_DELAY)

        for url in game_thread_urls:
            add_posts(collect_thread_comments(url, source_label="game_thread", max_comments=30))
            time.sleep(REQUEST_DELAY)

        # ── 4. Opinion thread comments — hot_take labels ─────────────────────────
        print("\n[4/4] Collecting opinion thread comments (hot_take)...")

        opinion_thread_urls = find_opinion_threads(n=5)
        time.sleep(REQUEST_DELAY)

        for url in opinion_thread_urls:
            add_posts(collect_thread_comments(url, source_label="opinion_thread", max_comments=30))
            time.sleep(REQUEST_DELAY)

        if len(all_posts) < 200:
            print(f"\nOnly {len(all_posts)} posts from Reddit JSON — supplementing with PullPush...")
            add_posts(collect_via_pullpush())

    # Cap at ~300 so annotation stays manageable; prefer higher-scored diverse sources
    if len(all_posts) > 300:
        all_posts.sort(key=lambda p: p.get("score", 0), reverse=True)
        all_posts = all_posts[:300]

    # ── Write output ──────────────────────────────────────────────────────────
    fieldnames = ["id", "source", "text", "subreddit", "score", "num_comments", "url"]
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_posts)

    print(f"\nSaved {len(all_posts)} unique posts to {OUTPUT_FILE}")
    print("Next step: run prelabel.py to get Groq pre-labels, then review manually.")


if __name__ == "__main__":
    main()
