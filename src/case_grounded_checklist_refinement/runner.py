"""Stage-2 orchestrator: judge each checklist variable, then execute code.py."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from langchain_core.runnables import Runnable

from .code_io import (
    ChecklistVar,
    execute_and_extract_violations,
    parse_checklist,
)
from .config_loader import Config
from .refiner import build_chain as build_refiner

_ASPECTS = ("personal", "material", "spatial", "temporal")
_VALUE_LABEL = {True: "true", False: "false", None: "unknown"}


def _ternary_final(judgments: Dict[str, Any]) -> Optional[bool]:
    """Combine the four aspect judgments via Kleene ternary logic:
    any ``false`` → False; all ``true`` → True; otherwise → None."""
    seen_unknown = False
    for aspect in _ASPECTS:
        entry = judgments.get(aspect)
        verdict = entry.get("judgment") if isinstance(entry, dict) else None
        v = str(verdict).strip().lower() if verdict else "unknown"
        if v == "false":
            return False
        if v != "true":
            seen_unknown = True
    return None if seen_unknown else True


@dataclass
class StageTwoResult:
    violations: List[str]
    judgments: Dict[str, Dict[str, Any]]
    values: Dict[str, Optional[bool]]


@dataclass
class Runner:
    config: Config
    refiner: Optional[Runnable[Dict[str, Any], Any]] = field(init=False, default=None)

    def run(
        self,
        code_path: Path,
        case_text: str,
        prefilled: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> StageTwoResult:
        prefilled = prefilled or {}
        checklist: List[ChecklistVar] = parse_checklist(code_path)
        if not checklist:
            raise ValueError(f"No checklist variables found in {code_path}.")

        judgments: Dict[str, Dict[str, Any]] = {}
        values: Dict[str, Optional[bool]] = {}
        total = len(checklist)

        for idx, var in enumerate(checklist, start=1):
            if var.name in prefilled:
                payload = prefilled[var.name]
                source = "prefilled"
            else:
                if self.refiner is None:
                    self.refiner = build_refiner(
                        self.config.llm_refiner.build(), self.config.subject
                    )
                payload = self.refiner.invoke(
                    {"case_text": case_text, "checklist_question": var.description}
                )
                source = "llm"
            judgments[var.name] = payload

            # Recompute the final determination deterministically from the
            # aspect judgments; the LLM's `final_determination` field is kept
            # in the report but never used to drive execution.
            value = _ternary_final(payload.get("judgments") or {})
            values[var.name] = value
            label = _VALUE_LABEL[value]
            llm_final = str(payload.get("final_determination", "")).strip().lower()
            mismatch = f" [llm said: {llm_final}]" if llm_final and llm_final != label else ""
            print(f"[{idx}/{total}] {var.name} → {label} ({source}){mismatch}")

        violations = execute_and_extract_violations(code_path, values)
        return StageTwoResult(violations=violations, judgments=judgments, values=values)
