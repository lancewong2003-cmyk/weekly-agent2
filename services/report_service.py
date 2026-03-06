from __future__ import annotations

import logging
import sqlite3
from datetime import datetime
from typing import Dict, Iterable, List, Mapping, Tuple

from agents.rewrite_agent import RewriteAgent
from agents.summary_agent import SummaryAgent
from database.models import utc_now_iso
from services.feishu_service import FeishuService


logger = logging.getLogger(__name__)


def get_week_key(dt: datetime | None = None) -> str:
    current = dt or datetime.now()
    year, week_num, _ = current.isocalendar()
    return f"{year}-W{week_num:02d}"


class ReportService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        feishu_service: FeishuService,
        rewrite_agent: RewriteAgent,
        summary_agent: SummaryAgent,
    ) -> None:
        self.conn = conn
        self.feishu_service = feishu_service
        self.rewrite_agent = rewrite_agent
        self.summary_agent = summary_agent

    def process_incoming_report(self, feishu_id: str, raw_text: str) -> Dict[str, str]:
        week = get_week_key()
        employee_id = self._upsert_employee(feishu_id=feishu_id, name=feishu_id)

        existing = self._get_weekly_report(employee_id=employee_id, week=week)
        if existing and existing["status"] == "missing_info":
            merged_raw = f"{existing['raw_text']}\n\nFollow-up reply:\n{raw_text}".strip()
            structured_text, status, missing = self._rewrite_and_validate(merged_raw)
            self._update_report(employee_id, week, merged_raw, structured_text, status)
            action = "updated"
        else:
            structured_text, status, missing = self._rewrite_and_validate(raw_text)
            self._upsert_report(employee_id, week, raw_text, structured_text, status)
            action = "created"

        if missing:
            self._send_missing_info_message(feishu_id, missing)
        elif self.all_reports_complete_for_week(week):
            self.generate_and_send_summary(week=week)

        logger.info("Report %s for feishu_id=%s, week=%s, status=%s", action, feishu_id, week, status)
        return {
            "week": week,
            "status": status,
            "missing_fields": ", ".join(missing) if missing else "",
        }

    def remind_not_submitted(self, week: str) -> List[sqlite3.Row]:
        missing_submitters = self.conn.execute(
            """
            SELECT e.* FROM employees e
            LEFT JOIN weekly_reports wr
                ON e.id = wr.employee_id AND wr.week = ?
            WHERE wr.id IS NULL
            """,
            (week,),
        ).fetchall()
        return missing_submitters

    def generate_and_send_summary(self, week: str) -> str:
        dispatched = self.conn.execute("SELECT status FROM summary_dispatches WHERE week = ?", (week,)).fetchone()
        if dispatched and dispatched["status"] == "sent":
            logger.info("Summary already sent for week=%s", week)
            return "already_sent"

        reports = self.conn.execute(
            """
            SELECT e.name, wr.structured_text
            FROM weekly_reports wr
            JOIN employees e ON wr.employee_id = e.id
            WHERE wr.week = ? AND wr.status = 'complete'
            ORDER BY e.name
            """,
            (week,),
        ).fetchall()
        summary = self.summary_agent.build_summary(week=week, structured_reports=[r["structured_text"] for r in reports])

        try:
            self.feishu_service.send_boss_summary(summary)
            self._upsert_summary_dispatch(week=week, status="sent", summary_text=summary)
            logger.info("Summary sent for week=%s", week)
        except Exception as exc:
            self._upsert_summary_dispatch(week=week, status="failed", summary_text=summary)
            logger.exception("Failed to send summary for week=%s: %s", week, exc)
            raise
        return summary

    def all_reports_complete_for_week(self, week: str) -> bool:
        employee_count = self.conn.execute("SELECT COUNT(*) AS cnt FROM employees").fetchone()["cnt"]
        if employee_count == 0:
            return False
        completed = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM weekly_reports WHERE week = ? AND status = 'complete'",
            (week,),
        ).fetchone()["cnt"]
        return completed == employee_count

    def _rewrite_and_validate(self, raw_text: str) -> Tuple[str, str, List[str]]:
        structured_text = self.rewrite_agent.rewrite(raw_text=raw_text)
        missing = self.rewrite_agent.missing_fields(structured_text=structured_text)
        status = "missing_info" if missing else "complete"
        return structured_text, status, missing

    def _upsert_employee(self, feishu_id: str, name: str, team: str | None = None) -> int:
        existing = self.conn.execute("SELECT id FROM employees WHERE feishu_id = ?", (feishu_id,)).fetchone()
        if existing:
            return int(existing["id"])
        cur = self.conn.execute(
            "INSERT INTO employees(name, feishu_id, team) VALUES(?, ?, ?)",
            (name, feishu_id, team),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def _get_weekly_report(self, employee_id: int, week: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM weekly_reports WHERE employee_id = ? AND week = ?",
            (employee_id, week),
        ).fetchone()

    def _upsert_report(
        self, employee_id: int, week: str, raw_text: str, structured_text: str, status: str
    ) -> None:
        existing = self._get_weekly_report(employee_id, week)
        if existing:
            self._update_report(employee_id, week, raw_text, structured_text, status)
            return
        self.conn.execute(
            """
            INSERT INTO weekly_reports(employee_id, week, raw_text, structured_text, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (employee_id, week, raw_text, structured_text, status, utc_now_iso()),
        )
        self.conn.commit()

    def _update_report(
        self, employee_id: int, week: str, raw_text: str, structured_text: str, status: str
    ) -> None:
        self.conn.execute(
            """
            UPDATE weekly_reports
            SET raw_text = ?, structured_text = ?, status = ?, created_at = ?
            WHERE employee_id = ? AND week = ?
            """,
            (raw_text, structured_text, status, utc_now_iso(), employee_id, week),
        )
        self.conn.commit()

    def _upsert_summary_dispatch(self, week: str, status: str, summary_text: str) -> None:
        existing = self.conn.execute("SELECT id FROM summary_dispatches WHERE week = ?", (week,)).fetchone()
        if existing:
            self.conn.execute(
                "UPDATE summary_dispatches SET status = ?, summary_text = ?, sent_at = ? WHERE week = ?",
                (status, summary_text, utc_now_iso(), week),
            )
        else:
            self.conn.execute(
                "INSERT INTO summary_dispatches(week, status, summary_text, sent_at) VALUES (?, ?, ?, ?)",
                (week, status, summary_text, utc_now_iso()),
            )
        self.conn.commit()

    def _send_missing_info_message(self, feishu_id: str, missing_fields: Iterable[str]) -> None:
        lines = "\n".join(f"- {item}" for item in missing_fields)
        message = (
            "Your weekly report is missing the following information:\n"
            f"{lines}\n"
            "Please reply with the missing details."
        )
        self.feishu_service.send_user_text_message(feishu_id=feishu_id, text=message)

    def get_report_status(self, week: str | None = None) -> List[Mapping[str, object]]:
        wk = week or get_week_key()
        rows = self.conn.execute(
            """
            SELECT e.name, e.feishu_id, wr.week, wr.status
            FROM employees e
            LEFT JOIN weekly_reports wr
                ON wr.employee_id = e.id AND wr.week = ?
            ORDER BY e.name
            """,
            (wk,),
        ).fetchall()
        return [dict(r) for r in rows]
