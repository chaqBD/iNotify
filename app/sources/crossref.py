from datetime import date

import requests

API_URL = "https://api.crossref.org/works"


def search(keywords: list[str], since: date, rows: int = 25) -> list[dict]:
    if not keywords:
        return []
    params = {
        "query.bibliographic": " ".join(keywords),
        "filter": f"from-pub-date:{since.isoformat()}",
        "sort": "published",
        "order": "desc",
        "rows": rows,
        "mailto": "inotify-agent@example.com",
    }
    resp = requests.get(API_URL, params=params, timeout=20)
    resp.raise_for_status()
    results = []
    for item in resp.json().get("message", {}).get("items", []):
        title_list = item.get("title") or []
        title = title_list[0] if title_list else "(untitled)"
        doi = item.get("DOI")
        date_parts = (item.get("published") or item.get("published-online") or {}).get("date-parts", [[]])
        pub_date = "-".join(str(p) for p in date_parts[0]) if date_parts and date_parts[0] else None
        results.append({
            "external_id": doi,
            "source": "crossref",
            "title": title,
            "venue": (item.get("container-title") or [None])[0],
            "published_date": pub_date,
            "url": f"https://doi.org/{doi}" if doi else None,
            "abstract": _clean_abstract(item.get("abstract")),
        })
    return results


def _clean_abstract(raw: str | None) -> str | None:
    if not raw:
        return None
    # Crossref abstracts are JATS XML fragments; strip tags crudely for an MVP.
    import re
    return re.sub(r"<[^>]+>", " ", raw).strip()
