"""Ordering frame names the way people read them."""

from __future__ import annotations

import re

_PARTS = re.compile(r"\d+|\D+")
_DIGITS = re.compile(r"\d+")


def natural_key(name: str) -> tuple:
    """Sort key that compares runs of digits as numbers.

    ``"walk_2"`` sorts before ``"walk_10"``, while plain strings still sort
    alphabetically: ``sorted(names, key=natural_key)``.
    """
    return tuple((0, int(part), "") if _DIGITS.fullmatch(part) else (1, 0, part) for part in _PARTS.findall(name))
