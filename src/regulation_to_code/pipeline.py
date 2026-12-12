"""Regulation → schema pipeline.

For each target var_name (or every top-level article when targets is empty)
the pipeline walks the subtree and, for every node, runs
generator → verifier ⇄ regenerator up to ``loop.max_feedback_loop`` times,
stopping early on a perfect verifier score, a "No major issues found"
summary, or ``patience`` consecutive stale rounds.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from langchain_core.runnables import Runnable

from .config_loader import Config
from .legal_loader import Regulation
from .modules.generator.agent import build_chain as build_generator
from .modules.regenerator.agent import build_chain as build_regenerator
from .modules.verifier.agent import build_chain as build_verifier

LEGAL_VAR_PATTERN = re.compile(r"\bLAW_A\d+\w*")


def _gather_variable_names(entries: Iterable[Dict[str, Any]]) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for entry in entries or []:
        if not isinstance(entry, dict):
            continue
        name = entry.get("variable")
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(name)
    return out


def _detect_used_variables(
    code_payload: Optional[Dict[str, Any]],
    variable_entries: Iterable[Dict[str, Any]],
) -> Tuple[List[str], List[str]]:
    if not isinstance(code_payload, dict):
        return [], []
    combined = " ".join(
        str(code_payload.get(k, "") or "")
        for k in ("applicable_condition", "effect_code", "compliance_condition")
    ).strip()
    if not combined:
        return [], []
    names = _gather_variable_names(variable_entries)
    used_org = [n for n in names if n in combined]
    used_legal: List[str] = []
    for match in LEGAL_VAR_PATTERN.findall(combined):
        if match not in used_legal:
            used_legal.append(match)
    return used_org, used_legal


def _select_variable_entries_for_prompt(
    variables: Sequence[Dict[str, Any]],
    usage_counts: Dict[str, int],
    *,
    inhibit: bool,
    cap: int,
) -> List[Dict[str, Any]]:
    """Cap the variable bank by keeping the most-recent half + most-used half."""
    total = len(variables)
    if not inhibit or cap <= 0 or total <= cap:
        return list(variables)
    limit = min(cap, total)
    half_recent = limit // 2
    freq_quota = limit - half_recent
    selected: List[Dict[str, Any]] = []
    chosen: set[int] = set()

    if half_recent > 0:
        for idx in range(max(0, total - half_recent), total):
            selected.append(variables[idx])
            chosen.add(idx)

    if freq_quota > 0:
        scored: List[Tuple[int, int, Dict[str, Any]]] = []
        for idx, entry in enumerate(variables):
            if idx in chosen:
                continue
            usage = usage_counts.get(entry.get("variable", ""), 0)
            scored.append((-usage, idx, entry))
        scored.sort()
        for _, idx, entry in scored[:freq_quota]:
            selected.append(entry)
    return selected


def _render_variable_bank(
    variables: Sequence[Dict[str, Any]],
    usage_counts: Dict[str, int],
    *,
    inhibit: bool,
    cap: int,
) -> str:
    selected = _select_variable_entries_for_prompt(
        variables, usage_counts, inhibit=inhibit, cap=cap
    )
    return json.dumps(selected, ensure_ascii=False, indent=2)


def _safe_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _should_early_stop(scores: Any, metrics: Sequence[str], threshold: int) -> bool:
    if not isinstance(scores, dict):
        return False
    for metric in metrics:
        v = _safe_float(scores.get(metric))
        if v is None or v < threshold:
            return False
    return True


def _score_tuple(entry: Dict[str, Any], metrics: Sequence[str]) -> tuple:
    fb = entry.get("feedback") if isinstance(entry, dict) else None
    scores = fb.get("scores") if isinstance(fb, dict) else {}
    return tuple(scores.get(m, -1) if isinstance(scores, dict) else -1 for m in metrics)


@dataclass
class PipelineResult:
    schema_entries: List[Dict[str, Any]]
    variables: List[Dict[str, Any]]
    display_name: str


@dataclass
class Pipeline:
    config: Config
    regulation: Regulation

    generator: Runnable[Dict[str, Any], Any] = field(init=False)
    verifier: Runnable[Dict[str, Any], Any] = field(init=False)
    regenerator: Runnable[Dict[str, Any], Any] = field(init=False)

    def __post_init__(self) -> None:
        info = self.regulation.description
        display = self.regulation.display_name
        subject = self.config.subject
        self.generator = build_generator(
            self.config.llm_generator.build(), info, display, subject
        )
        self.verifier = build_verifier(
            self.config.llm_verifier.build(), info, display, subject
        )
        self.regenerator = build_regenerator(
            self.config.llm_regenerator.build(), info, display, subject
        )

    def _resolved_targets(self) -> List[str]:
        configured = [t.strip() for t in self.config.regulation.targets if t and t.strip()]
        if configured:
            return configured
        return self.regulation.top_level_var_names()

    def _expand_to_nodes(self, target_var_names: Sequence[str]) -> List[Dict[str, Any]]:
        seen: set[str] = set()
        nodes: List[Dict[str, Any]] = []
        for var in target_var_names:
            for node in self.regulation.iter_subtree(var):
                key = node.get("var_name") or node.get("id")
                if not key or key in seen:
                    continue
                seen.add(key)
                nodes.append(node)
        return nodes

    def _generate_single(
        self,
        node: Dict[str, Any],
        variables: List[Dict[str, Any]],
        usage_counts: Dict[str, int],
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        var = node["var_name"]
        ctx = self.regulation.context_strings(var)

        def _shared_inputs() -> Dict[str, Any]:
            return {
                "law": self.regulation.display_name,
                "base_var_str": _render_variable_bank(
                    variables,
                    usage_counts,
                    inhibit=self.config.context.context_explosion_inhibitor,
                    cap=self.config.context.max_variables_in_context,
                ),
                "full_article": ctx["full_string"],
                "target_article": ctx["target_string"],
                "ref_texts": ctx["reference_string"] or "N/A",
                "article_id": node.get("id") or var,
            }

        current = self.generator.invoke(_shared_inputs())
        print("\t↳ initial generation")

        max_loops = self.config.loop.max_feedback_loop
        if max_loops <= 0:
            return current, {"feedback_loops": 0, "loop_scores": []}

        metrics = self.config.loop.feedback_metrics
        threshold = self.config.loop.early_stop_threshold
        patience = self.config.loop.patience
        history: List[Dict[str, Any]] = []
        evaluated: List[Dict[str, Any]] = []
        best_tuple: tuple = tuple(-1 for _ in metrics)
        best_result: Dict[str, Any] = current
        stale_streak = 0

        for loop_idx in range(max_loops):
            verifier_input = {
                **_shared_inputs(),
                "pseudocodes_str": json.dumps(current, ensure_ascii=False, indent=2),
            }
            feedback = self.verifier.invoke(verifier_input)
            evaluated.append({"result": current, "feedback": feedback})

            scores = feedback.get("scores") if isinstance(feedback, dict) else None
            history.append({"loop_index": loop_idx, "scores": dict(scores or {})})
            print(
                f"\t↳ {loop_idx}th feedback ("
                + ", ".join(f"{m[:4]}: {(scores or {}).get(m, '-')}" for m in metrics)
                + ")"
            )

            cur_tuple = _score_tuple({"feedback": feedback}, metrics)
            if cur_tuple > best_tuple:
                best_tuple = cur_tuple
                best_result = current
                stale_streak = 0
            else:
                stale_streak += 1

            summary = (feedback or {}).get("summary", "") if isinstance(feedback, dict) else ""
            if "No major issues found" in summary or _should_early_stop(
                scores, metrics, threshold
            ):
                print("\t↳ early stop")
                return current, {"feedback_loops": len(history), "loop_scores": history}

            if patience > 0 and stale_streak >= patience:
                print(f"\t↳ no improvement for {patience} turns → using best")
                return best_result, {"feedback_loops": len(history), "loop_scores": history}

            regen_input = {
                **_shared_inputs(),
                "pseudocodes_str": json.dumps(current, ensure_ascii=False, indent=2),
                "feedback_str": json.dumps(feedback, ensure_ascii=False, indent=2),
            }
            current = self.regenerator.invoke(regen_input)
            print(f"\t↳ {loop_idx}th regeneration")

        print(f"\t↳ max iteration ({max_loops}) reached → using best")
        best = max(
            evaluated or [{"result": current, "feedback": {}}],
            key=lambda e: _score_tuple(e, metrics),
        )
        return best["result"], {"feedback_loops": len(history), "loop_scores": history}

    def run(self) -> PipelineResult:
        targets = self._resolved_targets()
        nodes = self._expand_to_nodes(targets)
        if not nodes:
            raise ValueError("No nodes resolved from regulation.targets")

        # Substitute `{subject}` in base-variable descriptions once so every
        # downstream consumer (prompt, emitted code, logs) sees concrete text.
        subject = self.config.subject
        variables = [
            {
                **deepcopy(entry),
                "description": str(entry.get("description", "")).replace("{subject}", subject),
            }
            for entry in self.config.regulation.base_variables
        ]
        existing_names = {
            entry.get("variable")
            for entry in variables
            if isinstance(entry, dict) and entry.get("variable")
        }
        usage_counts: Dict[str, int] = defaultdict(int)
        processed: List[Dict[str, Any]] = []
        total = len(nodes)

        for idx, node in enumerate(nodes, start=1):
            ident = node.get("id") or node.get("var_name") or f"entry_{idx}"
            print(f"[{idx}/{total}] Processing {ident}")
            result, _ = self._generate_single(node, variables, usage_counts)

            entry_payload = {k: v for k, v in node.items() if k != "children"}
            code = result.get("code") if isinstance(result, dict) else None
            added = result.get("added_variables") if isinstance(result, dict) else []
            entry_payload["added_variables"] = added

            if isinstance(code, dict):
                bank = [e for e in variables if isinstance(e, dict)]
                if isinstance(added, list):
                    bank.extend(e for e in added if isinstance(e, dict))
                used_org, used_legal = _detect_used_variables(code, bank)
                code["used_organization_variable"] = used_org
                code["used_legal_variable"] = used_legal
                for name in used_org:
                    usage_counts[name] += 1
                entry_payload["code"] = code

            processed.append(entry_payload)

            if isinstance(added, list):
                for v_entry in added:
                    if (
                        isinstance(v_entry, dict)
                        and v_entry.get("variable")
                        and v_entry["variable"] not in existing_names
                    ):
                        variables.append(v_entry)
                        existing_names.add(v_entry["variable"])

        return PipelineResult(
            schema_entries=processed,
            variables=variables,
            display_name=self.regulation.display_name,
        )
