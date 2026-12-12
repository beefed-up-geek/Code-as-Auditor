"""Refiner agent: judge one checklist statement against a case description."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml
from langchain_core.messages import SystemMessage
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI

_PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

_TEMPLATE = """\
{initial_system_prompt}

[Output JSON Schema Format]
{json_description}

[Examples]
{fewshot}
"""


def _load_yaml(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


_PROMPT = _load_yaml(_PROMPTS_DIR / "refiner.yaml")


def build_chain(llm: ChatOpenAI, subject: str) -> Runnable:
    system = _TEMPLATE.format(
        initial_system_prompt=str(_PROMPT.get("initial_system_prompt", "")).rstrip(),
        json_description=str(_PROMPT.get("json_description", "")).rstrip(),
        fewshot=str(_PROMPT.get("fewshot", "")).rstrip(),
    ).replace("{subject}", subject)
    prompt = ChatPromptTemplate.from_messages(
        [
            SystemMessage(content=system),
            ("human", str(_PROMPT.get("user_message", ""))),
        ]
    )
    return prompt | llm | JsonOutputParser()
