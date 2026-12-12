"""CLI entrypoint for the regulation_to_code pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from .config_loader import load_config
from .legal_loader import Regulation
from .pipeline import Pipeline
from .schema_to_code import write_code


_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_CONFIG = Path(__file__).resolve().parent / "config.yaml"
_DEFAULT_OUTPUT = _PROJECT_ROOT / "code.py"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the regulation_to_code pipeline.")
    parser.add_argument("-c", "--config", default=str(_DEFAULT_CONFIG))
    parser.add_argument("-o", "--output", default=str(_DEFAULT_OUTPUT))
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    config = load_config(args.config, project_root=_PROJECT_ROOT)
    regulation = Regulation.load(
        config.regulation.path,
        config.regulation.description_path,
    )
    result = Pipeline(config=config, regulation=regulation).run()
    output_path = write_code(result, Path(args.output))
    print(f"\nCode emitted: {output_path}")


if __name__ == "__main__":
    main()
