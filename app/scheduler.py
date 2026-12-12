import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from . import db
from .runner import run_for_user

logger = logging.getLogger("inotify.scheduler")
scheduler = BackgroundScheduler(timezone="UTC")


def _job_id(user_id: int) -> str:
    return f"user-{user_id}"


def _run_and_log(user_id: int):
    fresh = next((u for u in db.get_all_users() if u["id"] == user_id), None)
    if not fresh:
        return
    try:
        result = run_for_user(fresh)
        logger.info("Ran digest for user %s: %s", fresh["email"], result)
    except Exception:
        logger.exception("Digest run failed for user %s", fresh["email"])


def schedule_user(user: dict):
    if user["frequency"] == "weekly":
        trigger = CronTrigger(day_of_week="mon", hour=7, minute=0)
    else:
        trigger = CronTrigger(hour=7, minute=0)
    scheduler.add_job(
        _run_and_log,
        trigger=trigger,
        args=[user["id"]],
        id=_job_id(user["id"]),
        replace_existing=True,
    )


def start():
    if not scheduler.running:
        scheduler.start()
    for user in db.get_all_users():
        schedule_user(user)
