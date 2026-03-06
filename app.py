from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, Dict

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from agents.reminder_agent import ReminderAgent
from agents.rewrite_agent import RewriteAgent
from agents.summary_agent import SummaryAgent
from config import settings
from database.db import get_connection
from database.models import init_db
from scheduler.jobs import run_reminder_job, run_summary_job
from services.feishu_service import FeishuService
from services.report_service import ReportService


logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


class WebhookPayload(BaseModel):
    schema: str | None = None
    header: Dict[str, Any] | None = None
    event: Dict[str, Any] | None = None
    challenge: str | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    conn = get_connection()
    init_db(conn)

    feishu_service = FeishuService()
    rewrite_agent = RewriteAgent()
    summary_agent = SummaryAgent()
    reminder_agent = ReminderAgent(feishu_service=feishu_service)
    report_service = ReportService(
        conn=conn,
        feishu_service=feishu_service,
        rewrite_agent=rewrite_agent,
        summary_agent=summary_agent,
    )

    scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(
        run_reminder_job,
        trigger="cron",
        day_of_week="fri",
        hour=settings.reminder_cron_hour,
        minute=settings.reminder_cron_minute,
        args=[report_service, reminder_agent],
        id="weekly_report_reminder",
        replace_existing=True,
    )
    scheduler.add_job(
        run_summary_job,
        trigger="cron",
        day_of_week="fri",
        hour=settings.summary_cron_hour,
        minute=settings.summary_cron_minute,
        args=[report_service],
        id="weekly_report_summary",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started")

    app.state.db_conn = conn
    app.state.feishu_service = feishu_service
    app.state.report_service = report_service
    app.state.scheduler = scheduler

    try:
        yield
    finally:
        scheduler.shutdown(wait=False)
        conn.close()
        logger.info("Application shutdown complete")


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/reports/status")
def report_status(week: str | None = None) -> Dict[str, Any]:
    report_service: ReportService = app.state.report_service
    return {"data": report_service.get_report_status(week)}


@app.post("/feishu/webhook")
def feishu_webhook(payload: WebhookPayload) -> Dict[str, Any]:
    feishu_service: FeishuService = app.state.feishu_service
    report_service: ReportService = app.state.report_service

    parsed = feishu_service.parse_event(payload.model_dump(exclude_none=True))
    if parsed["type"] == "challenge":
        return {"challenge": parsed["challenge"]}

    sender_id = parsed.get("sender_id")
    text = parsed.get("text")
    if not sender_id or not text:
        raise HTTPException(status_code=400, detail="Missing sender_id or message text")

    result = report_service.process_incoming_report(feishu_id=sender_id, raw_text=text)
    return {"ok": True, "result": result}
