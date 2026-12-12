import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class OfflineCLI(unittest.TestCase):
    def test_prefilled_answers_do_not_need_an_api_key(self):
        env = dict(os.environ)
        env.pop("OPENAI_API_KEY", None)
        with tempfile.TemporaryDirectory() as tmp:
            scaffold = Path(tmp) / "scaffold.py"
            report = Path(tmp) / "report.json"
            shutil.copyfile(ROOT / "examples/offline_scaffold.py", scaffold)
            run = subprocess.run(
                [
                    sys.executable, "-m", "src.case_grounded_checklist_refinement",
                    "--code", str(scaffold),
                    "--case-file", "examples/offline_case.txt",
                    "--answers", "examples/offline_answers.json",
                    "--report", str(report),
                ],
                cwd=ROOT, env=env, capture_output=True, text=True, check=True,
            )
            self.assertIn("violations: TOY_NOTICE_RULE", run.stdout)
            self.assertEqual(
                json.loads(report.read_text())["NOTICE_PROVIDED"]["final_determination"],
                "false",
            )

    def test_generation_cli_help(self):
        run = subprocess.run(
            [sys.executable, "-m", "src.regulation_to_code", "--help"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        self.assertIn("--output", run.stdout)


if __name__ == "__main__":
    unittest.main()
