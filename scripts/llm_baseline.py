"""Optional Gemini guessing baseline on sanitized test features.

If GEMINI_API_KEY is not present in the environment, records NOT RUN.
Never reads, prints or logs the key value.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SUBSET_PATH = REPO / "backend/data/processed/test_llm_subset.json"
OUT_PATH = REPO / "docs/research/llm_baseline.json"


def write_status(payload: dict) -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2))
    print(json.dumps(payload, indent=2))


def main() -> int:
    if not os.environ.get("GEMINI_API_KEY"):
        write_status(
            {
                "status": "NOT RUN",
                "reason": "GEMINI_API_KEY is not present in the environment.",
                "note": "LLM guessing baseline was not simulated.",
            }
        )
        return 0
    if not SUBSET_PATH.exists():
        write_status(
            {
                "status": "NOT RUN",
                "reason": "Sanitized test subset not found; run scripts/train_model.py first.",
            }
        )
        return 0
    try:
        from google import genai

        rows = json.loads(SUBSET_PATH.read_text(encoding="utf-8"))
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        prompt = (
            "You are estimating YouTube video views at approximately day 7 before upload. "
            "Each row gives features only. Return a JSON array of numbers: your log1p(views) "
            "guess for each row, in the same order. Do not explain.\n"
            + json.dumps(rows, separators=(",", ":"))
        )
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt,
        )
        text = getattr(response, "text", "") or ""
        start = text.find("[")
        end = text.rfind("]")
        guesses = json.loads(text[start : end + 1]) if start >= 0 and end >= 0 else []
        if len(guesses) != len(rows):
            write_status(
                {
                    "status": "FAILED",
                    "reason": "LLM response length mismatch; no simulated fallback used.",
                }
            )
            return 1
        y_true = [float(r["target_log1p"]) for r in rows]
        pred = [float(g) for g in guesses]
        mae = sum(abs(a - b) for a, b in zip(y_true, pred, strict=True)) / len(rows)
        rmse = math.sqrt(sum((a - b) ** 2 for a, b in zip(y_true, pred, strict=True)) / len(rows))
        write_status(
            {
                "status": "RUN",
                "model": "gemini-2.0-flash",
                "n": len(rows),
                "mae_log1p": round(mae, 5),
                "rmse_log1p": round(rmse, 5),
                "note": "Evaluated on sanitized test subset with equivalent feature information.",
            }
        )
        return 0
    except Exception as exc:
        write_status(
            {
                "status": "FAILED",
                "reason": f"LLM baseline call failed: {type(exc).__name__}",
                "note": "No simulated fallback used.",
            }
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
