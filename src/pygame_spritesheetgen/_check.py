"""Validation helpers: every value taken from a file or a caller is checked through these."""

from __future__ import annotations

import json
import math
import os
from typing import Any

from .error import INVALID_JSON, INVALID_OPTION, INVALID_SHEET, SpriteSheetError
from .model import Point, Rect, Size


class _Context:
    """Where a value comes from, so an error can say ``frames.hero.frame.w: ...``."""

    __slots__ = ("code", "path")

    def __init__(self, code: str, path: str = "value") -> None:
        self.code = code
        self.path = path

    def at(self, key: str) -> "_Context":
        return _Context(self.code, key if self.path == "value" else f"{self.path}.{key}")

    def fail(self, message: str) -> None:
        raise SpriteSheetError(self.code, f"{self.path}: {message}")


#: Failures in values that come from a sheet file.
SHEET = _Context(INVALID_SHEET)
#: Failures in values that come from the caller.
OPTION = _Context(INVALID_OPTION)


def describe(value: Any) -> str:
    """How a value that failed a check is named in an error message."""
    if isinstance(value, str):
        return json.dumps(value if len(value) <= 40 else value[:40] + "…")
    if value is None or isinstance(value, (bool, int, float)):
        return str(value)
    if isinstance(value, list):
        return "an array"
    if isinstance(value, dict):
        return "an object"
    return type(value).__name__


def as_object(source: Any) -> dict:
    """JSON text is parsed, a ``dict`` passes through, anything else is an error."""
    value = source
    if isinstance(source, os.PathLike):  # a JSON file
        source = load_path(source)
    if isinstance(source, (bytes, bytearray, memoryview)):
        source = bytes(source).decode("utf-8-sig")
    if isinstance(source, str):
        try:
            value = json.loads(source, parse_constant=_reject_constant)
        except ValueError as e:
            raise SpriteSheetError(INVALID_JSON, f"Invalid JSON: {e}") from None
    elif hasattr(source, "read"):
        try:
            value = json.load(source, parse_constant=_reject_constant)
        except ValueError as e:
            raise SpriteSheetError(INVALID_JSON, f"Invalid JSON: {e}") from None
    return object(value, _Context(INVALID_JSON))


def load_path(path) -> str:
    """Text of a JSON file (a leading byte-order mark is tolerated)."""
    path = os.fspath(path)
    try:
        with open(path, encoding="utf-8-sig") as file:
            return file.read()
    except OSError as e:
        raise SpriteSheetError(INVALID_JSON, f"Cannot read {path!r}: {e.strerror or e}") from None
    except UnicodeDecodeError:
        raise SpriteSheetError(INVALID_JSON, f"Cannot read {path!r}: the file is not UTF-8 text, so it is not JSON.") from None


def _reject_constant(name: str) -> None:
    raise ValueError(f"{name} is not allowed in JSON")


def object(value: Any, ctx: _Context) -> dict:
    if not isinstance(value, dict):
        ctx.fail(f"must be an object, got {describe(value)}")
    return value


def array(value: Any, ctx: _Context) -> list:
    if not isinstance(value, list):
        ctx.fail(f"must be an array, got {describe(value)}")
    return value


def text(value: Any, ctx: _Context, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (value == "" and not allow_empty):
        ctx.fail(f"must be a {'' if allow_empty else 'non-empty '}string, got {describe(value)}")
    return value


def boolean(value: Any, ctx: _Context) -> bool:
    if not isinstance(value, bool):
        ctx.fail(f"must be a boolean, got {describe(value)}")
    return value


def _is_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value)


def number(value: Any, ctx: _Context, minimum: float) -> float | int:
    if not _is_number(value) or value < minimum:
        ctx.fail(f"must be a number ≥ {minimum}, got {describe(value)}")
    return value


def positive(value: Any, ctx: _Context) -> float | int:
    if not _is_number(value) or value <= 0:
        ctx.fail(f"must be a number > 0, got {describe(value)}")
    return value


def integer(value: Any, ctx: _Context, minimum: int) -> int:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        ctx.fail(f"must be an integer ≥ {minimum}, got {describe(value)}")
    return value


def rect(value: Any, ctx: _Context) -> Rect:
    r = object(value, ctx)
    return Rect(
        number(r.get("x"), ctx.at("x"), 0),
        number(r.get("y"), ctx.at("y"), 0),
        number(r.get("w"), ctx.at("w"), 1),
        number(r.get("h"), ctx.at("h"), 1),
    )


def size(value: Any, ctx: _Context) -> Size:
    s = object(value, ctx)
    return Size(number(s.get("w"), ctx.at("w"), 1), number(s.get("h"), ctx.at("h"), 1))


def point(value: Any, ctx: _Context) -> Point:
    if isinstance(value, (tuple, list)) and len(value) == 2:
        value = {"x": value[0], "y": value[1]}
    elif hasattr(value, "x") and hasattr(value, "y"):
        value = {"x": value.x, "y": value.y}
    p = object(value, ctx)
    for axis in ("x", "y"):
        if not _is_number(p.get(axis)):
            ctx.at(axis).fail(f"must be a finite number, got {describe(p.get(axis))}")
    return Point(float(p["x"]), float(p["y"]))


def pair(value: Any, ctx: _Context) -> tuple[int, int]:
    """One whole number for both axes, or ``{"x": .., "y": ..}``. ``None`` means zero."""
    if value is None:
        return (0, 0)
    if isinstance(value, dict):
        return (integer(value.get("x"), ctx.at("x"), 0), integer(value.get("y"), ctx.at("y"), 0))
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return (integer(value[0], ctx.at("x"), 0), integer(value[1], ctx.at("y"), 0))
    return (integer(value, ctx, 0), integer(value, ctx, 0))


def plain_path(value: Any, ctx: _Context) -> str:
    """A file name or path: a non-empty string (``os.PathLike`` is accepted)."""
    if isinstance(value, os.PathLike):
        value = os.fspath(value)
    return text(value, ctx)
