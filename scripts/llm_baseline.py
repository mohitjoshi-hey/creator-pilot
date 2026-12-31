"""Optional Gemini guessing baseline on a fixed sanitized test sample.

The sample is written by scripts/train_model.py with a fixed seed (n=60) so
model, recent-average and LLM baselines can be compared on exactly the same
rows. If GEMINI_API_KEY is not present in the environment, records NOT RUN.
Never reads, prints or logs the key value.
"""

from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SUBSET_PATH = REPO / "backend/data/processed/test_llm_subset.json"
OUT_PATH = REPO / "docs/research/llm_baseline.json"
MODEL_EVAL_PATH = REPO / "docs/research/model_eval.json"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
BATCH_SIZE = 20
BATCH_INTERVAL_SECONDS = 12.0


def write_status(payload: dict) -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2))
    model_eval = None
    if MODEL_EVAL_PATH.exists():
        try:
            model_eval = json.loads(MODEL_EVAL_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            model_eval = None
    if isinstance(model_eval, dict):
        model_eval["llm_guessing_baseline"] = payload
        MODEL_EVAL_PATH.write_text(json.dumps(model_eval, indent=2))
    print(json.dumps(payload, indent=2))


def _load_env_file() -> None:
    """Load optional local environment exactly like the app, without printing it."""
    try:
        from dotenv import load_dotenv

        load_dotenv(REPO / "backend/.env")
    except Exception:  # noqa: BLE001 - environment variables remain usable
        return


def main() -> int:
    _load_env_file()
    if not SUBSET_PATH.exists():
        write_status(
            {
                "status": "NOT RUN",
                "reason": "Fixed LLM sample not found; run scripts/train_model.py first.",
            }
        )
        return 0
    rows = json.loads(SUBSET_PATH.read_text(encoding="utf-8"))
    sample_meta = {"n": len(rows)}
    if not os.environ.get("GEMINI_API_KEY"):
        write_status(
            {
                "status": "NOT RUN",
                "reason": "GEMINI_API_KEY is not present in the environment.",
                "note": "LLM guessing baseline was not simulated; no LLM numbers were invented.",
                **sample_meta,
            }
        )
        return 0
    try:
        from google import genai

        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        model_name = os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
        guesses: list[float] = []
        for batch_start in range(0, len(rows), BATCH_SIZE):
            if batch_start:
                time.sleep(BATCH_INTERVAL_SECONDS)
            batch = rows[batch_start : batch_start + BATCH_SIZE]
            # Never send target_log1p to the model; only the same pre-target inputs.
            input_rows = [
                {
                    "features": row["features"],
                    "history_count": row["history_count"],
                    "history_recent_avg_log1p": row["history_recent_avg_log1p"],
                }
                for row in batch
            ]
            prompt = (
                "You are estimating YouTube video views at approximately day 7 before upload. "
                "Each row gives features only, including history_count and the optional "
                "history_recent_avg_log1p from earlier completed posts. Return a JSON array of "
                f"exactly {len(batch)} numbers: your log1p(views) guess for each row, in the "
                "same order. Do not explain.\n" + json.dumps(input_rows, separators=(",", ":"))
            )
            parsed_batch: list[float] = []
            for attempt in range(3):
                if attempt:
                    time.sleep(BATCH_INTERVAL_SECONDS)
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config={"temperature": 0.0, "seed": 20261231},
                )
                text = getattr(response, "text", "") or ""
                start = text.find("[")
                end = text.rfind("]")
                try:
                    parsed = json.loads(text[start : end + 1]) if start >= 0 and end >= 0 else []
                except json.JSONDecodeError:
                    parsed = []
                if (
                    isinstance(parsed, list)
                    and len(parsed) == len(batch)
                    and all(
                        isinstance(value, (int, float)) and not isinstance(value, bool)
                        for value in parsed
                    )
                ):
                    parsed_batch = [float(value) for value in parsed]
                    break
            if len(parsed_batch) != len(batch):
                write_status(
                    {
                        "status": "FAILED",
                        "reason": (
                            "LLM response length mismatch after 3 attempts; "
                            "no simulated fallback used."
                        ),
                        **sample_meta,
                    }
                )
                return 1
            guesses.extend(parsed_batch)
        y_true = [float(r["target_log1p"]) for r in rows]
        pred = [float(g) for g in guesses]
        mae = sum(abs(a - b) for a, b in zip(y_true, pred, strict=True)) / len(rows)
        rmse = math.sqrt(sum((a - b) ** 2 for a, b in zip(y_true, pred, strict=True)) / len(rows))
        mean_bias = sum(a - b for a, b in zip(y_true, pred, strict=True)) / len(rows)
        write_status(
            {
                "status": "RUN",
                "model": model_name,
                "n": len(rows),
                "mae_log1p": round(mae, 5),
                "rmse_log1p": round(rmse, 5),
                "mean_bias_log1p": round(mean_bias, 5),
                "note": (
                    "Evaluated on the same fixed random sample as the model and recent-average "
                    "baselines, with equivalent feature and history information."
                ),
            }
        )
        return 0
    except Exception as exc:  # noqa: BLE001 - record only exception type; never leak details
        write_status(
            {
                "status": "FAILED",
                "reason": f"LLM baseline call failed: {type(exc).__name__}",
                "note": "No simulated fallback used.",
                **sample_meta,
            }
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
