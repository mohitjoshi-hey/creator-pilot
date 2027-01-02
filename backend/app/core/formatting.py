"""Indian-format number and example-list text helpers."""

from __future__ import annotations


def _group_indian(digits: str) -> str:
    if len(digits) <= 3:
        return digits
    last_three = digits[-3:]
    rest = digits[:-3]
    groups: list[str] = []
    while len(rest) > 2:
        groups.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.insert(0, rest)
    return ",".join([*groups, last_three])


def format_number(value: float | int, decimals: int = 0) -> str:
    """Format a number with Indian digit grouping, e.g. ``12,34,567`` or ``1,234.5``."""
    amount = float(value)
    sign = "−" if amount < 0 else ""
    if decimals <= 0:
        return f"{sign}{_group_indian(str(abs(round(amount))))}"
    whole, _, fraction = f"{abs(amount):.{decimals}f}".partition(".")
    return f"{sign}{_group_indian(whole)}.{fraction}"


def format_views(value: float | int) -> str:
    """Format a view or attention count with Indian digit grouping."""
    return format_number(value, 0)


def format_inr(value: float | int) -> str:
    """Format a rupee amount with Indian digit grouping, e.g. ``₹12,34,567``."""
    amount = round(float(value))
    sign = "−" if amount < 0 else ""
    return f"{sign}₹{_group_indian(str(abs(amount)))}"


def example_allowances(counts: list[int], limit: int = 5) -> list[int]:
    """Share a total example budget across non-empty lists, one each first."""
    allowances = [0] * len(counts)
    active = [index for index, count in enumerate(counts) if count > 0]
    remaining = limit
    for index in active:
        if remaining <= 0:
            break
        allowances[index] = 1
        remaining -= 1
    for index in active:
        if remaining <= 0:
            break
        extra = min(counts[index] - allowances[index], remaining)
        allowances[index] += extra
        remaining -= extra
    return allowances


def examples_phrase(total: int, examples: list[str]) -> str:
    """Pair an omitted-item count with the examples that are shown."""
    if total <= 0:
        return ""
    shown = len(examples)
    listed = ", ".join(examples)
    if shown == 0:
        return f"0 examples shown ({total} more not listed)"
    if total <= shown:
        return f"examples: {listed}"
    noun = "example" if shown == 1 else "examples"
    return f"{shown} {noun} shown: {listed} ({total - shown} more not listed)"
