"""Simulated creator pricing. These are not market quotations."""

from __future__ import annotations

PRICING_LABEL = "SIMULATED"


def simulated_price_inr(subscribers: float) -> float:
    """Deterministic simulated price for one sponsored video post.

    Clearly labelled SIMULATED everywhere it is returned.
    """
    raw = 12_000.0 + 0.04 * max(float(subscribers), 0.0)
    capped = min(175_000.0, raw)
    return float(round(capped / 1000.0) * 1000.0)
