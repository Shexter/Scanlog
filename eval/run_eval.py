"""Burned-in PHI redaction benchmark runner.

Milestone M0 establishes the runnable CLI entrypoint (`make eval`).
Milestone M5 implements synthetic Faker overlay generation, Tesseract OCR
detection, and precision/recall/latency reporting into `eval/results.md`.
"""

from __future__ import annotations

from pathlib import Path

RESULTS_PATH = Path(__file__).resolve().parent / "results.md"


def main() -> int:
    print("ScanLog Redaction Evaluation Harness (skeleton ready; full benchmark lands in M5).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
