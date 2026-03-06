from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Dict, List

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI

from config import get_llm_api_key, get_llm_base_url, get_llm_model, settings


logger = logging.getLogger(__name__)

REQUIRED_FIELDS: List[str] = [
    "Name",
    "Project",
    "Completed This Week",
    "Estimated Work Hours",
    "Problems / Risks",
    "Next Week Plan",
]


class RewriteAgent:
    def __init__(self) -> None:
        prompt_path = Path(__file__).resolve().parent.parent / "prompts" / "rewrite_prompt.txt"
        self.prompt_template = PromptTemplate.from_template(prompt_path.read_text(encoding="utf-8"))
        self.llm = ChatOpenAI(
            api_key=get_llm_api_key() or None,
            base_url=get_llm_base_url() or None,
            model=get_llm_model(),
            temperature=settings.llm_temperature,
        )
        self.chain = self.prompt_template | self.llm | StrOutputParser()

    def rewrite(self, raw_text: str) -> str:
        try:
            structured = self.chain.invoke({"raw_text": raw_text}).strip()
        except Exception as exc:
            logger.exception("Rewrite failed, falling back to template: %s", exc)
            structured = self._fallback_template()
        return self._normalize_output(structured)

    def missing_fields(self, structured_text: str) -> List[str]:
        fields = self.extract_fields(structured_text)
        missing: List[str] = []
        for key in REQUIRED_FIELDS:
            value = fields.get(key, "").strip()
            if not value or value.upper() == "MISSING":
                missing.append(key)
        return missing

    def extract_fields(self, structured_text: str) -> Dict[str, str]:
        data: Dict[str, str] = {}
        for field in REQUIRED_FIELDS:
            if field == "Completed This Week":
                pattern = r"Completed This Week:\s*(.*?)(?:\nEstimated Work Hours:|\Z)"
            else:
                pattern = rf"{re.escape(field)}:\s*(.*?)(?:\n(?:{'|'.join(map(re.escape, REQUIRED_FIELDS))}):|\Z)"
            match = re.search(pattern, structured_text, flags=re.IGNORECASE | re.DOTALL)
            if match:
                data[field] = match.group(1).strip()
        return data

    def _normalize_output(self, structured_text: str) -> str:
        fields = self.extract_fields(structured_text)
        lines = [
            f"Name: {fields.get('Name', 'MISSING')}",
            f"Project: {fields.get('Project', 'MISSING')}",
            "",
            "Completed This Week:",
            fields.get("Completed This Week", "MISSING"),
            "",
            f"Estimated Work Hours: {fields.get('Estimated Work Hours', 'MISSING')}",
            "",
            f"Problems / Risks: {fields.get('Problems / Risks', 'MISSING')}",
            "",
            f"Next Week Plan: {fields.get('Next Week Plan', 'MISSING')}",
        ]
        return "\n".join(lines).strip()

    @staticmethod
    def _fallback_template() -> str:
        return (
            "Name: MISSING\n"
            "Project: MISSING\n\n"
            "Completed This Week:\n"
            "MISSING\n\n"
            "Estimated Work Hours: MISSING\n\n"
            "Problems / Risks: MISSING\n\n"
            "Next Week Plan: MISSING"
        )
