"""Demo creator catalog loading."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from app.core.config import CATALOG_PATH


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, Any]:
    with CATALOG_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def list_creators() -> list[dict[str, Any]]:
    return list(load_catalog().get("creators", []))


def get_creator(creator_id: str) -> dict[str, Any] | None:
    for creator in list_creators():
        if creator["id"] == creator_id:
            return creator
    return None
