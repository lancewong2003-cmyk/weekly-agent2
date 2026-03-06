from __future__ import annotations

import logging

from agents.reminder_agent import ReminderAgent
from services.report_service import ReportService, get_week_key


logger = logging.getLogger(__name__)


def run_reminder_job(report_service: ReportService, reminder_agent: ReminderAgent) -> None:
    week = get_week_key()
    try:
        missing_submitters = report_service.remind_not_submitted(week=week)
        reminder_agent.remind_missing_submitters(missing_submitters)
        logger.info("Reminder job finished for week=%s, reminders=%d", week, len(missing_submitters))
    except Exception as exc:
        logger.exception("Reminder job failed for week=%s: %s", week, exc)


def run_summary_job(report_service: ReportService) -> None:
    week = get_week_key()
    try:
        report_service.generate_and_send_summary(week=week)
        logger.info("Summary job finished for week=%s", week)
    except Exception as exc:
        logger.exception("Summary job failed for week=%s: %s", week, exc)
