"""Load config.yaml for the regulation_to_code stage."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

import yaml
from langchain_openai import ChatOpenAI

from src.llm import build_llm


@dataclass
class LLMConfig:
    raw: Dict[str, Any]

    def build(self) -> ChatOpenAI:
        return build_llm(self.raw)


@dataclass
class LoopConfig:
    max_feedback_loop: int = 5
    feedback_metrics: List[str] = field(
        default_factory=lambda: ["code", "logic", "necessity", "specificity", "hierarchy"]
    )
    early_stop_threshold: int = 5
    patience: int = 0  # 0 disables the patience-based early stop


@dataclass
class ContextConfig:
    context_explosion_inhibitor: bool = True
    max_variables_in_context: int = 50


@dataclass
class RegulationConfig:
    path: Path
    description_path: Path
    targets: List[str] = field(default_factory=list)
    base_variables: List[Dict[str, str]] = field(default_factory=list)


@dataclass
class Config:
    llm_generator: LLMConfig
    llm_verifier: LLMConfig
    llm_regenerator: LLMConfig
    loop: LoopConfig
    context: ContextConfig
    regulation: RegulationConfig
    subject: str = "target organization"


def load_config(path: Path | str, project_root: Path | None = None) -> Config:
    config_path = Path(path).expanduser().resolve()
    if not config_path.exists():
        raise FileNotFoundError(f"Config not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}

    base_dir = Path(project_root).resolve() if project_root else Path.cwd().resolve()

    def _resolve(p: str) -> Path:
        candidate = Path(p)
        return candidate if candidate.is_absolute() else (base_dir / candidate).resolve()

    def _llm(block: Dict[str, Any], role: str) -> LLMConfig:
        if not block:
            raise ValueError(f"llm.{role} missing in config")
        if "model" not in block:
            raise ValueError(f"llm.{role}.model missing in config")
        return LLMConfig(raw=dict(block))

    llm = raw.get("llm") or {}
    loop = raw.get("loop") or {}
    context = raw.get("context") or {}
    regulation = raw.get("regulation") or {}
    subject = raw.get("subject")

    if "path" not in regulation:
        raise ValueError("regulation.path is required in config.yaml")
    regulation_path = _resolve(regulation["path"])
    description_path = _resolve(
        regulation.get("description_path") or str(regulation_path.parent / "description.txt")
    )

    return Config(
        llm_generator=_llm(llm.get("generator"), "generator"),
        llm_verifier=_llm(llm.get("verifier"), "verifier"),
        llm_regenerator=_llm(llm.get("regenerator"), "regenerator"),
        loop=LoopConfig(
            max_feedback_loop=int(loop.get("max_feedback_loop", 5)),
            feedback_metrics=list(
                loop.get("feedback_metrics")
                or ["code", "logic", "necessity", "specificity", "hierarchy"]
            ),
            early_stop_threshold=int(loop.get("early_stop_threshold", 5)),
            patience=int(loop.get("patience", 0)),
        ),
        context=ContextConfig(
            context_explosion_inhibitor=bool(context.get("context_explosion_inhibitor", True)),
            max_variables_in_context=int(context.get("max_variables_in_context", 50)),
        ),
        regulation=RegulationConfig(
            path=regulation_path,
            description_path=description_path,
            targets=list(regulation.get("targets") or []),
            base_variables=list(regulation.get("base_variables") or []),
        ),
        subject=str(subject) if subject else "target organization",
    )
