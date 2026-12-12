from datetime import date
from urllib.parse import quote

import feedparser

API_URL = "http://export.arxiv.org/api/query"


def search(keywords: list[str], since: date, max_results: int = 25) -> list[dict]:
    if not keywords:
        return []
    terms = " OR ".join(f'all:"{k}"' for k in keywords)
    query = f"?search_query={quote(terms)}&sortBy=submittedDate&sortOrder=descending&max_results={max_results}"
    feed = feedparser.parse(API_URL + query)
    results = []
    for entry in feed.entries:
        published = entry.get("published", "")[:10]  # YYYY-MM-DD
        if published and published < since.isoformat():
            continue
        arxiv_id = entry.get("id", "").rsplit("/", 1)[-1]
        results.append({
            "external_id": arxiv_id,
            "source": "arxiv",
            "title": " ".join(entry.get("title", "(untitled)").split()),
            "venue": "arXiv",
            "published_date": published or None,
            "url": entry.get("link"),
            "abstract": " ".join(entry.get("summary", "").split()),
        })
    return results
