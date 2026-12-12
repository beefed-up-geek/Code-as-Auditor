"""Verifier agent: score a generated schema on 5 metrics with recommendations."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml
from langchain_core.messages import SystemMessage
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI

ROLE = "verifier"
_PROMPTS = Path(__file__).resolve().parents[1] / "prompts"

_TEMPLATE = """\
{initial_system_prompt}

[Output JSON Schema Format]
{json_description}

Rules:
{domain_specific_rules}

{domain_information}

[fewshot examples]
{fewshot}
"""


def _load_yaml(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


_RULES = str(_load_yaml(_PROMPTS / "rules.yaml").get("body", "")).rstrip()
_PROMPT = _load_yaml(_PROMPTS / f"{ROLE}.yaml")


def build_chain(
    llm: ChatOpenAI,
    domain_information: str,
    display_name: str,
    subject: str,
) -> Runnable:
    system = (
        _TEMPLATE.format(
            initial_system_prompt=str(_PROMPT.get("initial_system_prompt", "")).rstrip(),
            json_description=str(_PROMPT.get("json_description", "")).rstrip(),
            domain_specific_rules=_RULES,
            domain_information=domain_information.rstrip(),
            fewshot=str(_PROMPT.get("fewshot", "")).rstrip(),
        )
        .replace("{law}", display_name)
        .replace("{subject}", subject)
    )

    prompt = ChatPromptTemplate.from_messages(
        [
            SystemMessage(content=system),
            ("human", str(_PROMPT.get("user_message", ""))),
        ]
    )
    return prompt | llm | JsonOutputParser()
