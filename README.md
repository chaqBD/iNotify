# iNotify

A research alert agent. Enter your research domain, keywords, and (optionally)
a few seed papers, and iNotify watches credible sources — OpenAlex, Crossref,
and arXiv — for new matching papers, scores them for relevance, and emails you
a ranked digest on a daily or weekly schedule.

## Features

- Web form to set your research domain, keywords, exclusion terms, seed
  papers, sources, and email frequency
- Collectors for OpenAlex, Crossref, and arXiv (no API keys required for
  these)
- Relevance scoring via TF-IDF similarity against your domain profile, with
  an optional Claude-powered reranking pass that adds a 0–100 score and a
  one-line reason per item
- Deduplication across sources and across runs
- HTML email digests (via SMTP) and a browser dashboard with per-item
  relevant / not-relevant feedback
- Daily or weekly scheduling per subscriber (APScheduler)

## Quickstart

```bash
pip install -r requirements.txt
python run.py
```

Then open http://127.0.0.1:8000 and fill in the subscription form.

## Configuration

Copy `.env.example` to `.env` to enable optional features:

- `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` — enables LLM-based relevance
  reranking and reasons. Without it, TF-IDF scoring alone is used.
- `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` / `SMTP_FROM` —
  enables sending the digest by email. Without it, matched items are still
  collected and shown on the dashboard.

## Project structure

```
app/
  main.py        FastAPI app and routes
  db.py          SQLite schema and queries
  models.py      Request/response schemas
  runner.py      Per-user collect -> score -> digest pipeline
  scoring.py     TF-IDF similarity + optional LLM reranking
  digest.py      HTML email rendering and sending
  scheduler.py   Daily/weekly job scheduling
  sources/       OpenAlex, Crossref, arXiv collectors
frontend/        Subscription form + dashboard (static HTML/CSS/JS)
```

## Author

Shakir Adeyemi Tewogbade ([@chaqBD](https://github.com/chaqBD)).
