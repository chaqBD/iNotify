from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .models import FeedbackRequest, SubscribeRequest
from .runner import run_for_user
from .scheduler import schedule_user, start as start_scheduler

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="iNotify")


@app.on_event("startup")
def on_startup():
    db.init_db()
    start_scheduler()


@app.post("/api/subscribe")
def subscribe(req: SubscribeRequest):
    user = db.upsert_user(
        email=req.email,
        domain=req.domain,
        keywords=req.keywords,
        exclude_terms=req.exclude_terms,
        seed_papers=req.seed_papers,
        sources=req.sources or ["openalex", "crossref", "arxiv"],
        frequency=req.frequency,
    )
    schedule_user(user)
    return {"status": "subscribed", "user": user}


@app.get("/api/subscription")
def get_subscription(email: str):
    user = db.get_user_by_email(email)
    if not user:
        raise HTTPException(status_code=404, detail="No subscription for this email")
    return user


@app.get("/api/items")
def list_items(email: str, limit: int = 50):
    user = db.get_user_by_email(email)
    if not user:
        raise HTTPException(status_code=404, detail="No subscription for this email")
    return db.get_items_for_user(user["id"], limit=limit)


@app.post("/api/run")
def run_now(email: str, background_tasks: BackgroundTasks):
    user = db.get_user_by_email(email)
    if not user:
        raise HTTPException(status_code=404, detail="No subscription for this email")
    result = run_for_user(user)
    return {"status": "ran", "result": result}


@app.post("/api/feedback")
def feedback(req: FeedbackRequest):
    db.add_feedback(req.item_id, req.relevant)
    return {"status": "ok"}


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")
