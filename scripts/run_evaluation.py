"""One-command reproduction of Prompt 5 evaluation numbers.

Runs the isolated training/calibration/test evaluation, then the optional LLM
baseline status/merge outside the sandbox. Never prints or inspects secrets.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PYTHON = str(REPO / "backend/.venv/bin/python")


def main() -> int:
    training = [
        sys.executable,
        str(REPO / "scripts/run_sandboxed.py"),
        PYTHON,
        str(REPO / "scripts/train_model.py"),
    ]
    print("Running sandboxed evaluation:", " ".join(training))
    training_code = subprocess.call(training, cwd=REPO)
    if training_code != 0:
        return training_code
    llm = [PYTHON, str(REPO / "scripts/llm_baseline.py")]
    print("Running LLM baseline status/merge:", " ".join(llm))
    return subprocess.call(llm, cwd=REPO)


if __name__ == "__main__":
    raise SystemExit(main())
