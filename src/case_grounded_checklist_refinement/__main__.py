"""CLI entrypoint for the case-grounded checklist refinement stage."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

from .code_io import read_case_text
from .config_loader import load_config
from .runner import Runner


_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_CONFIG = Path(__file__).resolve().parent / "config.yaml"
_DEFAULT_CODE = _PROJECT_ROOT / "code.py"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the case-grounded checklist refinement stage."
    )
    parser.add_argument("--code", default=str(_DEFAULT_CODE))
    case_group = parser.add_mutually_exclusive_group(required=True)
    case_group.add_argument("--case-file")
    case_group.add_argument("--case-text")
    parser.add_argument("--answers", default=None)
    parser.add_argument("--report", default=None)
    parser.add_argument("-c", "--config", default=str(_DEFAULT_CONFIG))
    return parser.parse_args()


def _load_answers(path: str) -> Dict[str, Dict[str, Any]]:
    p = Path(path).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"--answers file not found: {p}")
    with p.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"--answers must be a JSON object: {p}")
    return data


def main() -> None:
    args = _parse_args()
    config = load_config(args.config)
    code_path = Path(args.code).expanduser().resolve()
    case_text = read_case_text(case_file=args.case_file, case_text=args.case_text)
    prefilled = _load_answers(args.answers) if args.answers else None

    runner = Runner(config=config)
    result = runner.run(code_path=code_path, case_text=case_text, prefilled=prefilled)

    if args.report:
        report_path = Path(args.report).expanduser().resolve()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(result.judgments, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"\nReport written: {report_path}")

    if result.violations:
        print(f"\nviolations: {', '.join(result.violations)}")
    else:
        print("\nviolations: None")


if __name__ == "__main__":
    main()
