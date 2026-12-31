"""Label exported unclear creator titles with Gemini outside the build sandbox.

This script reads only the temporary git-ignored title export, never the raw
pickle. It writes a resumable checkpoint containing only pseudonymous creator ID,
topic label and confidence. Titles are never printed, logged or saved in the
checkpoint. Once every exported creator is labelled and the optional Gemini
self-consistency recheck finishes, the temporary title file is deleted. That
recheck compares Gemini with itself on the same titles; it is not ground-truth
accuracy.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_demo_catalog as catalog_build  # noqa: E402

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_BATCH_SIZE = 20
DEFAULT_MAX_BATCHES = 10
# Observed free-tier limits rejected calls spaced 4s apart; 12s (5 RPM) is safe.
DEFAULT_MIN_INTERVAL_SECONDS = 12.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_WAIT_SECONDS = 20.0
DEFAULT_AUDIT_SIZE = 30
DEFAULT_AUDIT_BATCH_SIZE = 10


class RateLimiter:
    """Simple client-side throttle to stay under free-tier requests per minute."""

    def __init__(
        self,
        min_interval_seconds: float,
        *,
        sleep_fn: Any = time.sleep,
        clock_fn: Any = time.monotonic,
    ) -> None:
        self.min_interval_seconds = max(0.0, float(min_interval_seconds))
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._last_call: float | None = None

    def wait(self) -> None:
        now = self._clock()
        if self._last_call is not None and self.min_interval_seconds > 0:
            wait_seconds = self.min_interval_seconds - (now - self._last_call)
            if wait_seconds > 0:
                self._sleep(wait_seconds)
                now = self._clock()
        self._last_call = now


def load_title_export(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return []
    rows = payload.get("creators", []) if isinstance(payload, dict) else []
    exported: list[dict[str, Any]] = []
    if not isinstance(rows, list):
        return exported
    for row in rows:
        if not isinstance(row, dict):
            continue
        creator_id = str(row.get("creator_id", "")).strip()
        titles = row.get("titles", [])
        if not creator_id or not isinstance(titles, list):
            continue
        exported.append(
            {
                "creator_id": creator_id,
                "titles": [str(title) for title in titles if str(title).strip()],
            }
        )
    return exported


def load_checkpoint(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return {}
    raw = payload.get("labels", {}) if isinstance(payload, dict) else {}
    if not isinstance(raw, dict):
        return {}
    labels: dict[str, dict[str, Any]] = {}
    for creator_id, entry in raw.items():
        if not isinstance(entry, dict):
            continue
        topic = str(entry.get("topic", "")).strip().lower()
        if topic not in catalog_build.FIXED_TOPICS:
            continue
        try:
            confidence = float(entry.get("confidence", 0.5))
        except TypeError, ValueError:
            confidence = 0.5
        labels[str(creator_id)] = {
            "topic": topic,
            "confidence": round(max(0.05, min(1.0, confidence)), 2),
        }
    return labels


def save_checkpoint(path: Path, labels: dict[str, dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "labels": {
            creator_id: {
                "topic": entry["topic"],
                "confidence": entry["confidence"],
            }
            for creator_id, entry in sorted(labels.items())
        }
    }
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(path)


def _parse_label_rows(
    text: str,
    batch: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    labels: dict[str, dict[str, Any]] = {}
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        return labels
    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return labels
    rows = parsed.get("labels", []) if isinstance(parsed, dict) else []
    if not isinstance(rows, list):
        return labels
    for row in rows:
        if not isinstance(row, dict):
            continue
        index = row.get("index")
        if not isinstance(index, int) or not 0 <= index < len(batch):
            continue
        topic = str(row.get("topic", "")).strip().lower()
        if topic not in catalog_build.FIXED_TOPICS:
            continue
        try:
            confidence = float(row.get("confidence", 0.5))
        except TypeError, ValueError:
            confidence = 0.5
        labels[batch[index]["creator_id"]] = {
            "topic": topic,
            "confidence": round(max(0.05, min(1.0, confidence)), 2),
        }
    return labels


def request_labels(
    client: Any,
    model_name: str,
    batch: list[dict[str, Any]],
    types_module: Any,
) -> dict[str, dict[str, Any]]:
    payload = [{"index": index, "titles": item["titles"]} for index, item in enumerate(batch)]
    prompt = (
        "Classify each creator from these video titles into exactly one fixed topic: "
        f"{json.dumps(list(catalog_build.FIXED_TOPICS))}. Use 'other' only when unclear. "
        'Return strict JSON: {"labels":[{"index":0,"topic":"tech","confidence":0.8}]}. '
        "Return one entry for every index. Confidence must be between 0 and 1. "
        "Do not include creator names, channel names or URLs.\n"
        f"Items: {json.dumps(payload, ensure_ascii=False)}"
    )
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types_module.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.0,
        ),
    )
    return _parse_label_rows(getattr(response, "text", "") or "", batch)


def _audit_labels(
    client: Any,
    model_name: str,
    labels: dict[str, dict[str, Any]],
    titles_by_id: dict[str, list[str]],
    *,
    types_module: Any,
    limiter: RateLimiter,
    audit_size: int,
    audit_batch_size: int,
    rng: random.Random,
) -> dict[str, Any]:
    candidate_ids = sorted(creator_id for creator_id in labels if creator_id in titles_by_id)
    checked_ids = rng.sample(candidate_ids, min(audit_size, len(candidate_ids)))
    checked = 0
    agreed = 0
    disagreements: list[str] = []
    if checked_ids:
        batch_size = max(1, audit_batch_size)
        for start in range(0, len(checked_ids), batch_size):
            batch_ids = checked_ids[start : start + batch_size]
            batch = [
                {"creator_id": creator_id, "titles": titles_by_id[creator_id]}
                for creator_id in batch_ids
            ]
            limiter.wait()
            recheck = request_labels(client, model_name, batch, types_module)
            for creator_id in batch_ids:
                fresh = recheck.get(creator_id)
                if fresh is None:
                    continue
                checked += 1
                if fresh["topic"] == labels[creator_id]["topic"]:
                    agreed += 1
                else:
                    disagreements.append(creator_id)
    agreement_rate = round(agreed / checked, 3) if checked else None
    return {
        "requested": min(audit_size, len(candidate_ids)),
        "checked": checked,
        "agreed": agreed,
        "agreement_rate": agreement_rate,
        "disagreement_examples": disagreements[:5],
    }


def _is_retryable_error(exc: Exception) -> bool:
    status = getattr(exc, "status", None)
    if status is None:
        status = getattr(exc, "code", None)
    if isinstance(status, int):
        return status in {429, 500, 502, 503, 504}
    return type(exc).__name__ in {"ServerError", "TimeoutError", "ConnectionError"}


def _error_label(exc: Exception) -> str:
    status = getattr(exc, "status", None)
    if status is None:
        status = getattr(exc, "code", None)
    if status is not None:
        return f"{type(exc).__name__}({status})"
    return type(exc).__name__


def run_labelling(
    client: Any,
    *,
    model_name: str = DEFAULT_GEMINI_MODEL,
    titles_path: Path = catalog_build.UNCLEAR_TITLES_PATH,
    labels_path: Path = catalog_build.UNCLEAR_LABELS_PATH,
    batch_size: int = DEFAULT_BATCH_SIZE,
    max_batches: int = DEFAULT_MAX_BATCHES,
    min_interval_seconds: float = DEFAULT_MIN_INTERVAL_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    retry_wait_seconds: float = DEFAULT_RETRY_WAIT_SECONDS,
    audit_size: int = DEFAULT_AUDIT_SIZE,
    audit_batch_size: int = DEFAULT_AUDIT_BATCH_SIZE,
    cleanup_titles: bool = True,
    sleep_fn: Any = time.sleep,
    clock_fn: Any = time.monotonic,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    if not titles_path.exists():
        labels = load_checkpoint(labels_path)
        return {
            "status": "no_titles",
            "labels_added": 0,
            "labelled_total": len(labels),
            "remaining": 0,
            "batches_attempted": 0,
            "audit": None,
            "titles_deleted": False,
            "error": None,
        }

    from google.genai import types

    items = load_title_export(titles_path)
    labels = load_checkpoint(labels_path)
    initial_count = len(labels)
    pending = [item for item in items if item["creator_id"] not in labels]
    limiter = RateLimiter(min_interval_seconds, sleep_fn=sleep_fn, clock_fn=clock_fn)
    batches_attempted = 0
    error: str | None = None
    batch_size = max(1, batch_size)
    for start in range(0, len(pending), batch_size):
        if batches_attempted >= max_batches:
            break
        batch = pending[start : start + batch_size]
        batches_attempted += 1
        new_labels: dict[str, dict[str, Any]] = {}
        for attempt in range(max(1, max_retries + 1)):
            limiter.wait()
            try:
                new_labels = request_labels(client, model_name, batch, types)
                error = None
                break
            except Exception as exc:  # noqa: BLE001 - save progress and let caller resume
                error = _error_label(exc)
                if attempt >= max_retries or not _is_retryable_error(exc):
                    break
                sleep_fn(max(0.0, retry_wait_seconds) * (2**attempt))
        if error is not None:
            break
        labels.update(new_labels)
        save_checkpoint(labels_path, labels)

    if labels and labels_path.exists():
        save_checkpoint(labels_path, labels)
    remaining_ids = [item["creator_id"] for item in items if item["creator_id"] not in labels]
    remaining = len(remaining_ids)
    audit: dict[str, Any] | None = None
    titles_deleted = False
    status = "partial"
    if remaining == 0 and error is None:
        titles_by_id = {item["creator_id"]: item["titles"] for item in items}
        if audit_size > 0:
            try:
                audit = _audit_labels(
                    client,
                    model_name,
                    labels,
                    titles_by_id,
                    types_module=types,
                    limiter=limiter,
                    audit_size=audit_size,
                    audit_batch_size=audit_batch_size,
                    rng=rng or random.Random(20261230),
                )
            except Exception as exc:  # noqa: BLE001 - keep titles so audit can be retried
                error = f"audit:{_error_label(exc)}"
                status = "audit_pending"
        if status != "audit_pending":
            if cleanup_titles and titles_path.exists():
                titles_path.unlink()
                titles_deleted = True
            status = "complete"
    elif error is not None:
        status = "stopped_on_error"
    return {
        "status": status,
        "labels_added": len(labels) - initial_count,
        "labelled_total": len(labels),
        "remaining": remaining,
        "batches_attempted": batches_attempted,
        "audit": audit,
        "titles_deleted": titles_deleted,
        "error": error,
    }


def _load_env_file() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(Path(__file__).resolve().parent.parent / "backend/.env")
    except Exception:  # noqa: BLE001 - environment variables remain usable
        return


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Label exported unclear creator titles with Gemini in batches."
    )
    parser.add_argument("--titles-file", type=Path, default=catalog_build.UNCLEAR_TITLES_PATH)
    parser.add_argument("--labels-file", type=Path, default=catalog_build.UNCLEAR_LABELS_PATH)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument(
        "--max-batches",
        type=int,
        default=int(os.environ.get("GEMINI_MAX_BATCHES", str(DEFAULT_MAX_BATCHES))),
    )
    parser.add_argument(
        "--min-interval-seconds",
        type=float,
        default=float(
            os.environ.get("GEMINI_MIN_INTERVAL_SECONDS", str(DEFAULT_MIN_INTERVAL_SECONDS))
        ),
    )
    parser.add_argument("--max-retries", type=int, default=DEFAULT_MAX_RETRIES)
    parser.add_argument("--retry-wait-seconds", type=float, default=DEFAULT_RETRY_WAIT_SECONDS)
    parser.add_argument("--audit-size", type=int, default=DEFAULT_AUDIT_SIZE)
    parser.add_argument("--audit-batch-size", type=int, default=DEFAULT_AUDIT_BATCH_SIZE)
    parser.add_argument("--model", default=None)
    parser.add_argument("--keep-titles", action="store_true")
    args = parser.parse_args(argv)

    _load_env_file()
    if not os.environ.get("GEMINI_API_KEY"):
        print(
            "No Gemini API key is available in the environment; exported titles remain "
            "for resumable outside-sandbox labelling."
        )
        return 2
    if not args.titles_file.exists():
        print("No exported unclear-titles file found; nothing to label.")
        return 0

    from google import genai

    try:
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    except Exception as exc:  # noqa: BLE001 - never print key or raw exception details
        print(f"Could not initialise Gemini client ({type(exc).__name__}).")
        return 2

    model_name = args.model or os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
    stats = run_labelling(
        client,
        model_name=model_name,
        titles_path=args.titles_file,
        labels_path=args.labels_file,
        batch_size=args.batch_size,
        max_batches=args.max_batches,
        min_interval_seconds=args.min_interval_seconds,
        max_retries=args.max_retries,
        retry_wait_seconds=args.retry_wait_seconds,
        audit_size=args.audit_size,
        audit_batch_size=args.audit_batch_size,
        cleanup_titles=not args.keep_titles,
    )
    print(f"Status: {stats['status']}")
    print(
        f"Labels added this run: {stats['labels_added']}; total saved labels: "
        f"{stats['labelled_total']}; remaining: {stats['remaining']}"
    )
    print(f"Gemini batches attempted: {stats['batches_attempted']}")
    if stats["error"]:
        print(f"Stopped with error type: {stats['error']} (progress saved; rerun to resume)")
    if stats["audit"]:
        audit = stats["audit"]
        print(
            f"Gemini self-consistency recheck (same model, not ground-truth accuracy): "
            f"{audit['agreed']}/{audit['checked']} agreed "
            f"(agreement rate {audit['agreement_rate']})"
        )
        if audit["disagreement_examples"]:
            print(
                "Disagreement examples (pseudonymous IDs only): "
                + ", ".join(audit["disagreement_examples"])
            )
    print(f"Temporary title file deleted: {stats['titles_deleted']}")
    return 0 if stats["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
