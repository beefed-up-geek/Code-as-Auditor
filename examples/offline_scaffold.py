"""Handwritten toy fixture for the offline demo; not a statement of law."""

from pathlib import Path

# --- Checklist variables start ---
NOTICE_PROVIDED = None  # Did the organization provide a notice?
# --- Checklist variables end ---


def main():
    result = "TOY_NOTICE_RULE" if NOTICE_PROVIDED is False else "None"
    Path(__file__).with_suffix(".txt").write_text(
        f"violations: {result}\n", encoding="utf-8"
    )
