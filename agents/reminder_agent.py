from __future__ import annotations

import logging
from typing import Iterable, Mapping

from services.feishu_service import FeishuService


logger = logging.getLogger(__name__)


class ReminderAgent:
    def __init__(self, feishu_service: FeishuService) -> None:
        self.feishu_service = feishu_service

    def remind_missing_submitters(self, employees: Iterable[Mapping[str, object]]) -> None:
        text = (
            "Reminder: please submit your weekly report.\n"
            "Free format is acceptable. The system will structure it automatically."
        )
        for employee in employees:
            feishu_id = str(employee["feishu_id"])
            try:
                self.feishu_service.send_user_text_message(feishu_id=feishu_id, text=text)
                logger.info("Reminder sent to feishu_id=%s", feishu_id)
            except Exception as exc:
                logger.exception("Failed to send reminder to %s: %s", feishu_id, exc)
