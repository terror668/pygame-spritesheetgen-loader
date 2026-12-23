"""Load sprite sheets into Pygame: slice frames, play animations.

    from pygame_spritesheetgen import SpriteSheetLoader, AnimatedSprite

    loader = SpriteSheetLoader.load("assets/knight_walk/sheet.json")   # or export.json
    walk = AnimatedSprite(loader, "knight_walk")

Parsing works without Pygame (:func:`parse_sprite_sheet`, :func:`load_sprite_sheet`,
:func:`parse_grid`); only ``SpriteSheetLoader`` and ``AnimatedSprite`` need it, and
they import it on first use.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .error import (
    INVALID_JSON,
    INVALID_OPTION,
    INVALID_PNG,
    INVALID_SHEET,
    MISSING_IMAGE,
    NOT_FOUND,
    OUTSIDE_IMAGE,
    UNKNOWN_FORMAT,
    SpriteSheetError,
)
from .grid import DEFAULT_FRAME_RATE, grid_from_png, parse_grid
from .manifest import is_export_manifest, parse_export_manifest
from .model import Animation, Frame, Point, Rect, SheetMeta, Size, SpriteSheet
from .order import natural_key
from .parser import load_sprite_sheet, parse_sprite_sheet
from .png import PngHeader, read_png_header, read_png_size
from .player import AnimationPlayer
from .texturepacker import DIRECTIONS, is_texture_packer, parse_texture_packer

__version__ = "1.0.0"

__all__ = [
    "AnimatedSprite",
    "Animation",
    "AnimationPlayer",
    "DIRECTIONS",
    "DEFAULT_FRAME_RATE",
    "Frame",
    "PngHeader",
    "Point",
    "Rect",
    "SheetMeta",
    "Size",
    "SpriteSheet",
    "SpriteSheetError",
    "SpriteSheetLoader",
    "grid_from_png",
    "is_export_manifest",
    "is_texture_packer",
    "load_sprite_sheet",
    "natural_key",
    "parse_export_manifest",
    "parse_grid",
    "parse_sprite_sheet",
    "parse_texture_packer",
    "read_png_header",
    "read_png_size",
]

if TYPE_CHECKING:  # imported on first use, since they need Pygame
    from .sheet_loader import SpriteSheetLoader
    from .sprites import AnimatedSprite

_LAZY = {"SpriteSheetLoader": "sheet_loader", "AnimatedSprite": "sprites"}


def __getattr__(name: str) -> Any:
    module = _LAZY.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from importlib import import_module

    value = getattr(import_module(f".{module}", __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY))


# Re-exported for branching on ``SpriteSheetError.code``.
CODES = {
    INVALID_JSON,
    UNKNOWN_FORMAT,
    INVALID_SHEET,
    INVALID_OPTION,
    INVALID_PNG,
    MISSING_IMAGE,
    NOT_FOUND,
    OUTSIDE_IMAGE,
}
