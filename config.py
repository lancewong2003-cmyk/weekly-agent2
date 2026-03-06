from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "weekly-agent")
    app_env: str = os.getenv("APP_ENV", "dev")
    app_host: str = os.getenv("APP_HOST", "0.0.0.0")
    app_port: int = int(os.getenv("APP_PORT", "8000"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    sqlite_path: str = os.getenv("SQLITE_PATH", "./weekly_reports.db")

    llm_provider: str = os.getenv("LLM_PROVIDER", "qwen")

    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    qwen_api_key: str = os.getenv("QWEN_API_KEY", "")
    qwen_base_url: str = os.getenv(
        "QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
    )
    qwen_model: str = os.getenv("QWEN_MODEL", "qwen-plus")
    llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))

    feishu_app_id: str = os.getenv("FEISHU_APP_ID", "")
    feishu_app_secret: str = os.getenv("FEISHU_APP_SECRET", "")
    feishu_base_url: str = os.getenv("FEISHU_BASE_URL", "https://open.feishu.cn")
    feishu_boss_chat_id: str = os.getenv("FEISHU_BOSS_CHAT_ID", "")

    reminder_cron_hour: int = int(os.getenv("REMINDER_CRON_HOUR", "10"))
    reminder_cron_minute: int = int(os.getenv("REMINDER_CRON_MINUTE", "0"))
    summary_cron_hour: int = int(os.getenv("SUMMARY_CRON_HOUR", "18"))
    summary_cron_minute: int = int(os.getenv("SUMMARY_CRON_MINUTE", "0"))


settings = Settings()


def get_llm_api_key() -> str:
    if settings.llm_provider.lower() == "qwen":
        return settings.qwen_api_key or settings.openai_api_key
    return settings.openai_api_key or settings.qwen_api_key


def get_llm_base_url() -> str:
    if settings.llm_provider.lower() == "qwen":
        return settings.qwen_base_url or settings.openai_base_url
    return settings.openai_base_url or settings.qwen_base_url


def get_llm_model() -> str:
    if settings.llm_provider.lower() == "qwen":
        return settings.qwen_model or settings.openai_model
    return settings.openai_model or settings.qwen_model
