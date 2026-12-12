from datetime import date, datetime, timedelta

from . import db
from .digest import send_digest
from .scoring import build_profile_text, filter_excluded, llm_rerank, rank_by_similarity
from .sources import arxiv, crossref, openalex

FETCH_LOOKBACK_DAYS_FIRST_RUN = 14
KEYWORD_SCORE_THRESHOLD = 0.08
MAX_ITEMS_PER_RUN = 20


def _since_date(user: dict) -> date:
    if user.get("last_run_at"):
        try:
            return datetime.fromisoformat(user["last_run_at"]).date() - timedelta(days=1)
        except ValueError:
            pass
    return date.today() - timedelta(days=FETCH_LOOKBACK_DAYS_FIRST_RUN)


def _resolve_seed_texts(seed_papers: list[str]) -> list[str]:
    texts = []
    for entry in seed_papers:
        entry = entry.strip()
        if not entry:
            continue
        if entry.startswith("10.") or "doi.org" in entry:
            doi = entry.split("doi.org/")[-1]
            resolved = openalex.fetch_by_doi(doi)
            if resolved:
                texts.append(f"{resolved.get('title') or ''} {resolved.get('abstract') or ''}")
                continue
        texts.append(entry)  # treat as a plain title/description
    return texts


def run_for_user(user: dict) -> dict:
    since = _since_date(user)
    terms = (user["keywords"] or [user["domain"]])

    candidates: list[dict] = []
    if "openalex" in user["sources"]:
        candidates += openalex.search(terms, since)
    if "crossref" in user["sources"]:
        candidates += crossref.search(terms, since)
    if "arxiv" in user["sources"]:
        candidates += arxiv.search(terms, since)

    # dedupe by external_id, then by lowercased title
    seen_ids = db.existing_external_ids(user["id"])
    deduped, seen_titles = [], set()
    for c in candidates:
        ext_id = c.get("external_id") or c["title"]
        title_key = c["title"].strip().lower()
        if ext_id in seen_ids or title_key in seen_titles:
            continue
        seen_ids.add(ext_id)
        seen_titles.add(title_key)
        c["external_id"] = ext_id
        deduped.append(c)

    deduped = filter_excluded(deduped, user["exclude_terms"])

    seed_texts = _resolve_seed_texts(user["seed_papers"])
    profile_text = build_profile_text(user["domain"], user["keywords"], seed_texts)
    ranked = rank_by_similarity(profile_text, deduped)
    ranked = [c for c in ranked if c["keyword_score"] >= KEYWORD_SCORE_THRESHOLD][:MAX_ITEMS_PER_RUN]

    ranked = llm_rerank(user["domain"], user["keywords"], ranked)

    inserted_ids = db.insert_items(user["id"], ranked)
    inserted_items = [it for it, iid in zip(ranked, inserted_ids) if iid]

    emailed = False
    if inserted_items:
        emailed = send_digest(user["email"], user["domain"], inserted_items)

    db.update_last_run(user["id"], datetime.utcnow().isoformat())

    return {
        "candidates_found": len(candidates),
        "new_items": len(inserted_items),
        "emailed": emailed,
    }
