"""Load config.yaml for the case-grounded refinement stage."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import yaml
from langchain_openai import ChatOpenAI

from src.llm import build_llm


@dataclass
class LLMConfig:
    raw: Dict[str, Any]

    def build(self) -> ChatOpenAI:
        return build_llm(self.raw)


@dataclass
class Config:
    llm_refiner: LLMConfig
    subject: str = "target organization"


def load_config(path: Path | str) -> Config:
    config_path = Path(path).expanduser().resolve()
    if not config_path.exists():
        raise FileNotFoundError(f"Config not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}

    llm = raw.get("llm") or {}
    refiner_block = llm.get("refiner")
    if not refiner_block:
        raise ValueError("llm.refiner missing in config")
    if "model" not in refiner_block:
        raise ValueError("llm.refiner.model missing in config")
    refiner_cfg = LLMConfig(raw=dict(refiner_block))

    subject = raw.get("subject")
    return Config(
        llm_refiner=refiner_cfg,
        subject=str(subject) if subject else "target organization",
    )
