from __future__ import annotations

import json
import logging
from typing import Any, Dict

import requests

from config import settings


logger = logging.getLogger(__name__)


class FeishuService:
    def __init__(self) -> None:
        self.base_url = settings.feishu_base_url.rstrip("/")
        self.app_id = settings.feishu_app_id
        self.app_secret = settings.feishu_app_secret
        self.boss_chat_id = settings.feishu_boss_chat_id
        self._tenant_access_token: str | None = None

    def parse_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if "challenge" in payload:
            return {"type": "challenge", "challenge": payload["challenge"]}

        event = payload.get("event", {})
        sender = event.get("sender", {})
        sender_id = sender.get("sender_id", {}).get("open_id", "")
        message = event.get("message", {})
        content = message.get("content", "")
        msg_type = message.get("message_type", "text")

        text = content
        if content and msg_type == "text":
            try:
                text = json.loads(content).get("text", "")
            except json.JSONDecodeError:
                logger.warning("Message content is not a JSON string: %s", content)
        return {
            "type": "message",
            "sender_id": sender_id,
            "text": text,
            "event_id": payload.get("header", {}).get("event_id", ""),
        }

    def send_user_text_message(self, feishu_id: str, text: str) -> Dict[str, Any]:
        body = {
            "receive_id": feishu_id,
            "msg_type": "text",
            "content": json.dumps({"text": text}, ensure_ascii=False),
        }
        return self._request(
            method="POST",
            path="/open-apis/im/v1/messages",
            params={"receive_id_type": "open_id"},
            json_body=body,
        )

    def send_boss_summary(self, summary_text: str) -> Dict[str, Any]:
        if not self.boss_chat_id:
            raise ValueError("FEISHU_BOSS_CHAT_ID is not configured")
        body = {
            "receive_id": self.boss_chat_id,
            "msg_type": "text",
            "content": json.dumps({"text": summary_text}, ensure_ascii=False),
        }
        return self._request(
            method="POST",
            path="/open-apis/im/v1/messages",
            params={"receive_id_type": "chat_id"},
            json_body=body,
        )

    def _get_tenant_access_token(self) -> str:
        if self._tenant_access_token:
            return self._tenant_access_token
        if not self.app_id or not self.app_secret:
            raise ValueError("FEISHU_APP_ID or FEISHU_APP_SECRET is not configured")

        url = f"{self.base_url}/open-apis/auth/v3/tenant_access_token/internal"
        response = requests.post(url, json={"app_id": self.app_id, "app_secret": self.app_secret}, timeout=15)
        response.raise_for_status()
        payload = response.json()
        token = payload.get("tenant_access_token")
        if not token:
            raise RuntimeError(f"Failed to get tenant_access_token: {payload}")
        self._tenant_access_token = token
        return token

    def _request(
        self,
        method: str,
        path: str,
        params: Dict[str, str] | None = None,
        json_body: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        token = self._get_tenant_access_token()
        url = f"{self.base_url}{path}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
        }
        response = requests.request(method, url, params=params, json=json_body, headers=headers, timeout=15)
        response.raise_for_status()
        payload = response.json()
        if payload.get("code", 0) != 0:
            raise RuntimeError(f"Feishu API error: {payload}")
        return payload
