from datetime import date, timedelta

import requests

API_URL = "https://api.openalex.org/works"


def search(keywords: list[str], since: date, per_page: int = 25) -> list[dict]:
    """Query OpenAlex for works matching keywords, published on/after `since`."""
    if not keywords:
        return []
    query = " OR ".join(keywords)
    params = {
        "search": query,
        "filter": f"from_publication_date:{since.isoformat()}",
        "per-page": per_page,
        "sort": "publication_date:desc",
        "mailto": "inotify-agent@example.com",
    }
    resp = requests.get(API_URL, params=params, timeout=20)
    resp.raise_for_status()
    results = []
    for w in resp.json().get("results", []):
        abstract = _reconstruct_abstract(w.get("abstract_inverted_index"))
        doi = w.get("doi")
        results.append({
            "external_id": doi or w.get("id"),
            "source": "openalex",
            "title": w.get("title") or "(untitled)",
            "venue": (w.get("primary_location") or {}).get("source", {}).get("display_name")
                     if w.get("primary_location") else None,
            "published_date": w.get("publication_date"),
            "url": doi or w.get("id"),
            "abstract": abstract,
        })
    return results


def fetch_by_doi(doi: str) -> dict | None:
    """Resolve a DOI (seed paper) to its OpenAlex record for title/abstract."""
    doi = doi.strip()
    if not doi:
        return None
    url = f"{API_URL}/https://doi.org/{doi}" if not doi.startswith("http") else f"{API_URL}/{doi}"
    try:
        resp = requests.get(url, params={"mailto": "inotify-agent@example.com"}, timeout=20)
        if resp.status_code != 200:
            return None
        w = resp.json()
        return {
            "title": w.get("title"),
            "abstract": _reconstruct_abstract(w.get("abstract_inverted_index")),
        }
    except requests.RequestException:
        return None


def _reconstruct_abstract(inverted_index: dict | None) -> str | None:
    if not inverted_index:
        return None
    positions: dict[int, str] = {}
    for word, idxs in inverted_index.items():
        for i in idxs:
            positions[i] = word
    if not positions:
        return None
    return " ".join(positions[i] for i in sorted(positions))


def default_since(days: int = 14) -> date:
    return date.today() - timedelta(days=days)
