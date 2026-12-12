from __future__ import annotations

import importlib.util
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Union

CHECKLIST_START = "# --- Checklist variables start ---"
CHECKLIST_END = "# --- Checklist variables end ---"

_VAR_LINE = re.compile(r"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(?:True|False|None)\s*(?:#\s*(.*))?$")


@dataclass
class ChecklistVar:
    name: str
    description: str


def parse_checklist(code_path: Path) -> List[ChecklistVar]:
    code_path = Path(code_path).expanduser().resolve()
    if not code_path.exists():
        raise FileNotFoundError(f"code.py not found: {code_path}")

    inside = False
    out: List[ChecklistVar] = []
    for line in code_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped == CHECKLIST_START:
            inside = True
            continue
        if stripped == CHECKLIST_END:
            break
        if not inside:
            continue
        match = _VAR_LINE.match(line)
        if not match:
            continue
        name, description = match.group(1), (match.group(2) or "").strip()
        out.append(ChecklistVar(name=name, description=description))
    return out


def execute_and_extract_violations(
    code_path: Path,
    values: Dict[str, Optional[bool]],
) -> List[str]:
    code_path = Path(code_path).expanduser().resolve()
    if not code_path.exists():
        raise FileNotFoundError(f"code.py not found: {code_path}")

    spec = importlib.util.spec_from_file_location(
        f"compliance_code_{code_path.stem}", code_path
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load module from {code_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    for name, value in values.items():
        setattr(module, name, value)

    module.main()

    result_path = code_path.with_suffix(".txt")
    if not result_path.exists():
        raise RuntimeError(f"main() did not produce {result_path}")
    return _parse_violation_file(result_path)


def _parse_violation_file(path: Path) -> List[str]:
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("violations:"):
            payload = stripped[len("violations:"):].strip()
            if payload in ("", "None"):
                return []
            return [v.strip() for v in payload.split(",") if v.strip()]
    raise ValueError(f"No violations line found in {path}: {text!r}")


def read_case_text(
    case_file: Optional[Union[str, Path]] = None,
    case_text: Optional[str] = None,
) -> str:
    if (case_file is None) == (case_text is None):
        raise ValueError("Provide exactly one of case_file / case_text.")
    if case_text is not None:
        return case_text
    path = Path(case_file).expanduser().resolve()  # type: ignore[arg-type]
    if not path.exists():
        raise FileNotFoundError(f"Case file not found: {path}")
    return path.read_text(encoding="utf-8")
