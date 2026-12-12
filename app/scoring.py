import json
import os

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5-5")


def build_profile_text(domain: str, keywords: list[str], seed_texts: list[str]) -> str:
    return " ".join([domain, " ".join(keywords), " ".join(seed_texts)])


def rank_by_similarity(profile_text: str, candidates: list[dict]) -> list[dict]:
    """Score each candidate by TF-IDF cosine similarity to the profile text.
    Mutates and returns candidates with a 'keyword_score' field, sorted descending.
    """
    if not candidates:
        return []
    docs = [profile_text] + [
        f"{c['title']} {c.get('abstract') or ''}" for c in candidates
    ]
    vectorizer = TfidfVectorizer(stop_words="english", max_features=5000)
    try:
        matrix = vectorizer.fit_transform(docs)
    except ValueError:
        # empty vocabulary (e.g. all stop words) - fall back to zero scores
        for c in candidates:
            c["keyword_score"] = 0.0
        return candidates
    sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
    for c, score in zip(candidates, sims):
        c["keyword_score"] = float(score)
    candidates.sort(key=lambda c: c["keyword_score"], reverse=True)
    return candidates


def filter_excluded(candidates: list[dict], exclude_terms: list[str]) -> list[dict]:
    if not exclude_terms:
        return candidates
    lowered = [t.lower() for t in exclude_terms]
    kept = []
    for c in candidates:
        text = f"{c['title']} {c.get('abstract') or ''}".lower()
        if any(term in text for term in lowered):
            continue
        kept.append(c)
    return kept


def llm_rerank(domain: str, keywords: list[str], candidates: list[dict], top_n: int = 15) -> list[dict]:
    """Ask Claude to score and explain the top-N TF-IDF candidates.
    Requires ANTHROPIC_API_KEY (or another resolvable credential). No-ops (returns
    candidates unchanged) if the anthropic package or credentials aren't available.
    """
    if not candidates:
        return candidates
    subset = candidates[:top_n]
    try:
        import anthropic
    except ImportError:
        return candidates

    try:
        client = anthropic.Anthropic()
    except Exception:
        return candidates

    items_payload = [
        {
            "external_id": c["external_id"],
            "title": c["title"],
            "abstract": (c.get("abstract") or "")[:1500],
        }
        for c in subset
    ]

    system_prompt = (
        "You are a research-alert relevance judge. The user's research domain is:\n"
        f"{domain}\n\nKeywords of interest: {', '.join(keywords)}\n\n"
        "For each item given, score how relevant it is to this specific domain from 0-100, "
        "and give a one-line reason citing what in the abstract/title matches. "
        "Be strict: a topical keyword match without a real connection to the domain scores low."
    )

    try:
        response = client.messages.create(
            model=ANTHROPIC_MODEL,
            max_tokens=4096,
            system=[{"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}],
            messages=[{
                "role": "user",
                "content": "Score these items:\n" + json.dumps(items_payload, ensure_ascii=False),
            }],
            output_config={
                "format": {
                    "type": "json_schema",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "scores": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "external_id": {"type": "string"},
                                        "score": {"type": "integer"},
                                        "reason": {"type": "string"},
                                    },
                                    "required": ["external_id", "score", "reason"],
                                    "additionalProperties": False,
                                },
                            }
                        },
                        "required": ["scores"],
                        "additionalProperties": False,
                    },
                }
            },
        )
    except Exception:
        return candidates

    text = next((b.text for b in response.content if b.type == "text"), None)
    if not text:
        return candidates
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return candidates

    by_id = {s["external_id"]: s for s in data.get("scores", [])}
    for c in subset:
        s = by_id.get(c["external_id"])
        if s:
            c["llm_score"] = float(s["score"])
            c["reason"] = s["reason"]

    subset.sort(key=lambda c: c.get("llm_score", 0), reverse=True)
    rest = candidates[top_n:]
    return subset + rest
