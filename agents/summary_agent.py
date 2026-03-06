from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI

from config import get_llm_api_key, get_llm_base_url, get_llm_model


logger = logging.getLogger(__name__)


class SummaryAgent:
    def __init__(self) -> None:
        prompt_path = Path(__file__).resolve().parent.parent / "prompts" / "summary_prompt.txt"
        self.prompt_template = PromptTemplate.from_template(prompt_path.read_text(encoding="utf-8"))
        self.llm = ChatOpenAI(
            api_key=get_llm_api_key() or None,
            base_url=get_llm_base_url() or None,
            model=get_llm_model(),
            temperature=0.1,
        )
        self.chain = self.prompt_template | self.llm | StrOutputParser()

    def build_summary(self, week: str, structured_reports: Iterable[str]) -> str:
        joined_reports = "\n\n---\n\n".join(structured_reports).strip()
        if not joined_reports:
            return f"Weekly Summary ({week})\n\nNo complete reports were submitted."
        try:
            return self.chain.invoke({"week": week, "reports": joined_reports}).strip()
        except Exception as exc:
            logger.exception("Summary generation failed: %s", exc)
            return f"Weekly Summary ({week})\n\nSummary generation failed. Please check logs."
