"""Render an executable Python compliance scaffold from a ``PipelineResult``."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .pipeline import PipelineResult


@dataclass
class SchemaNode:
    identifier: str
    var_name: str
    code: Dict[str, Any]
    entry: Dict[str, Any]
    parent: Optional[str]
    children: List["SchemaNode"] = field(default_factory=list)


def _build_schema_tree(entries: List[Dict[str, Any]]) -> Tuple[SchemaNode, List[SchemaNode]]:
    """Rebuild the article tree from the flat list using id-prefix matching."""
    lookup: Dict[str, SchemaNode] = {}
    ordered: List[SchemaNode] = []
    for entry in entries:
        identifier = (entry.get("id") or entry.get("var_name") or "").strip()
        if not identifier:
            raise ValueError("schema entries must have an id or var_name.")
        var_name = (entry.get("var_name") or "").strip()
        code_block = entry.get("code") or {}
        node = SchemaNode(
            identifier=identifier,
            var_name=var_name,
            code=dict(code_block),
            entry=entry,
            parent=None,
        )
        ordered.append(node)
        if identifier in lookup:
            raise ValueError(f"Duplicate identifier detected: {identifier}")
        lookup[identifier] = node
        if var_name:
            lookup[var_name] = node

    root = SchemaNode(identifier="ROOT", var_name="LAW_ROOT", code={}, entry={"id": "ROOT"}, parent=None)
    for node in ordered:
        best: Optional[SchemaNode] = None
        for candidate in ordered:
            if candidate is node:
                continue
            if node.identifier.startswith(candidate.identifier + " ") and (
                best is None or len(candidate.identifier) > len(best.identifier)
            ):
                best = candidate
        parent = best or root
        node.parent = parent.identifier
        parent.children.append(node)

    return root, ordered


def _build_user_variable_lines(entries: List[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for entry in entries:
        name = (entry.get("variable") or "").strip()
        if not name:
            continue
        desc = (entry.get("description") or "").strip()
        comment = f"  # {desc}" if desc else ""
        out.append(f"{name} = False{comment}")
    return out


def _collect_required_law_variables(entries: List[Dict[str, Any]]) -> List[str]:
    required: set[str] = set()
    for entry in entries:
        var = (entry.get("var_name") or "").strip()
        if var:
            required.add(var)
        code = entry.get("code")
        if isinstance(code, dict):
            for raw in code.get("used_legal_variable") or []:
                name = (raw or "").strip()
                if name:
                    required.add(name)
    return sorted(required)


def _build_law_variable_lines(law_variables: List[str]) -> List[str]:
    return [f"{n} = {{'applicable': False, 'compliance': True}}" for n in law_variables]


def _function_name(node: SchemaNode) -> str:
    if not node.var_name:
        raise ValueError(f"Node {node.identifier} missing var_name.")
    return f"visit_{node.var_name}"


def _emit_effect(effect_text: str, add_line, indent: str) -> None:
    for raw in effect_text.splitlines():
        stripped = raw.rstrip()
        if not stripped:
            continue
        add_line(f"{indent}{stripped}")


def _generate_source(
    root: SchemaNode,
    user_var_lines: List[str],
    law_display_name: str,
    law_var_lines: List[str],
) -> str:
    lines: List[str] = []

    def add_line(text: str) -> None:
        lines.append(text)

    add_line("from pathlib import Path")
    add_line("")
    add_line("def write_output(predicted_violations):")
    add_line('    text = ", ".join(predicted_violations) if predicted_violations else "None"')
    add_line('    print(f"violations: {text}")')
    add_line('    Path(__file__).resolve().with_suffix(".txt").write_text(')
    add_line('        f"violations: {text}\\n", encoding="utf-8"')
    add_line("    )")
    add_line("")

    if user_var_lines:
        add_line("# --- Checklist variables start ---")
        for decl in user_var_lines:
            add_line(decl)
        add_line("# --- Checklist variables end ---")

    add_line(f'LAW_NAME = {law_display_name!r}')
    if law_var_lines:
        add_line("# --- Law variables start ---")
        for decl in law_var_lines:
            add_line(decl)
        add_line("# --- Law variables end ---")
    add_line("")

    def emit_node(node: SchemaNode, leading_blank: bool = True) -> None:
        if not node.var_name:
            return
        if leading_blank:
            add_line("")
        add_line(f"def {_function_name(node)}():")
        indent = "    "
        inner = indent * 2
        deepest = indent * 3
        applicable = (node.code.get("applicable_condition") or "").strip()
        effect = (node.code.get("effect_code") or "").strip()
        compliance = (node.code.get("compliance_condition") or "").strip()

        body = False
        if applicable:
            add_line(f"{indent}if {applicable}:")
            add_line(f"{inner}{node.var_name}['applicable'] = True")
            for child in node.children:
                if child.var_name:
                    add_line(f"{inner}{_function_name(child)}()")
            if effect:
                _emit_effect(effect, add_line, inner)
            if compliance:
                used_org = node.code.get("used_organization_variable") or []
                if used_org:
                    vars_list = ", ".join(used_org)
                    add_line(f"{inner}if all(v is None for v in [{vars_list}]):")
                    add_line(f"{deepest}return")
                add_line(f"{inner}if not ({compliance}):")
                add_line(f"{deepest}{node.var_name}['compliance'] = False")
            body = True
        else:
            for child in node.children:
                if child.var_name:
                    add_line(f"{indent}{_function_name(child)}()")
                    body = True

        if not body:
            add_line(f"{indent}pass")

        for child in node.children:
            emit_node(child)

    for idx, child in enumerate(root.children):
        emit_node(child, leading_blank=idx != 0)

    add_line("")
    add_line("def main():")
    body_indent = "    "
    if root.children:
        for child in root.children:
            if child.var_name:
                add_line(f"{body_indent}{_function_name(child)}()")
    else:
        add_line(f"{body_indent}pass")
    add_line(f"{body_indent}violations = []")
    add_line(f"{body_indent}non_compliant = []")
    add_line(f"{body_indent}law_variables = []")
    add_line(f"{body_indent}for name, value in globals().items():")
    add_line(f"{body_indent}    if not (name.startswith('LAW_') and isinstance(value, dict)):")
    add_line(f"{body_indent}        continue")
    add_line(f"{body_indent}    law_variables.append((name, value))")
    add_line(f"{body_indent}for base_name, base_value in law_variables:")
    add_line(f"{body_indent}    if base_value.get('applicable'):")
    add_line(f"{body_indent}        continue")
    add_line(f"{body_indent}    for other_name, other_value in law_variables:")
    add_line(f"{body_indent}        if base_name == other_name:")
    add_line(f"{body_indent}            continue")
    add_line(f"{body_indent}        if base_name in other_name:")
    add_line(f"{body_indent}            other_value['applicable'] = False")
    add_line(f"{body_indent}for name, value in law_variables:")
    add_line(f"{body_indent}    if value.get('compliance') is False:")
    add_line(f"{body_indent}        non_compliant.append(name)")
    add_line(f"{body_indent}        if value.get('applicable'):")
    add_line(f"{body_indent}            suppressed = False")
    add_line(f"{body_indent}            for anc_name, anc_value in law_variables:")
    add_line(
        f"{body_indent}                if anc_name != name and name.startswith(anc_name) and anc_value.get('compliance') is not False:"
    )
    add_line(f"{body_indent}                    suppressed = True")
    add_line(f"{body_indent}                    break")
    add_line(f"{body_indent}            if not suppressed:")
    add_line(f"{body_indent}                violations.append(str(value.get('id') or name))")
    add_line(f"{body_indent}non_compliant.sort()")
    add_line(f"{body_indent}unique_violations = sorted(set(violations))")
    add_line(f"{body_indent}write_output(unique_violations)")
    add_line(f"{body_indent}return non_compliant")
    add_line("")
    add_line('if __name__ == "__main__":')
    add_line("    main()")
    add_line("")

    return "\n".join(lines)


def render_code(
    schema_entries: List[Dict[str, Any]],
    variables: List[Dict[str, Any]],
    display_name: str,
) -> str:
    root, _ = _build_schema_tree(schema_entries)
    user_var_lines = _build_user_variable_lines(variables)
    required_law_vars = _collect_required_law_variables(schema_entries)
    law_var_lines = _build_law_variable_lines(required_law_vars)
    return _generate_source(root, user_var_lines, display_name, law_var_lines)


def write_code(result: PipelineResult, output_path: Path) -> Path:
    output_path = Path(output_path).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        render_code(result.schema_entries, result.variables, result.display_name),
        encoding="utf-8",
    )
    return output_path
