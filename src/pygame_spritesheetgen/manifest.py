"""``export.json``: the manifest the SpriteSheetGen CLI and MCP server write next to a sheet.

It records the sheet as one uniform grid, with the frame rate and the animation's name::

    {"frameWidth": 32, "frameHeight": 32, "columns": 4, "rows": 2, "frameCount": 8,
     "fps": 10, "width": 128, "height": 64, "animationName": "knight_walk",
     "settings": {"ends": false}}

``settings.ends`` marks a move that plays once (an attack, a jump) instead of looping.
"""

from __future__ import annotations

from ._check import OPTION, SHEET, _is_number, as_object, boolean, integer, object, plain_path, positive, text
from .error import INVALID_SHEET, UNKNOWN_FORMAT, SpriteSheetError
from .grid import parse_grid
from .model import SpriteSheet

#: The image ``export.json`` is written next to.
SHEET_IMAGE = "sheet.png"


def is_export_manifest(json: dict) -> bool:
    """True for an object with numeric ``frameWidth``, ``frameHeight`` and ``columns``."""
    return all(_is_number(json.get(key)) for key in ("frameWidth", "frameHeight", "columns"))


def parse_export_manifest(
    source,
    *,
    frame_rate: float | None = None,
    loop: bool | None = None,
    image: str | None = None,
    pivot=None,
) -> SpriteSheet:
    """Parses a SpriteSheetGen ``export.json`` into one animation on a uniform grid.

    The frames are named ``<animationName>_00`` …, as in the ``sheet.json`` that
    ships with the same export, so either file can drive the same code. ``image``
    is ``sheet.png`` unless given; when the file is loaded with
    :func:`load_sprite_sheet`, that name is resolved next to the JSON file.
    ``frame_rate`` and ``loop`` override ``fps`` and ``settings.ends``.
    """
    json = as_object(source)
    if not is_export_manifest(json):
        raise SpriteSheetError(
            UNKNOWN_FORMAT,
            "Not a SpriteSheetGen export.json: expected numeric frameWidth, frameHeight and columns.",
        )

    def whole(key: str) -> int:
        return integer(json.get(key), SHEET.at(key), 1)

    width, height = json.get("width"), json.get("height")
    if (width is None) != (height is None):
        SHEET.fail("width and height must be given together")
    name = "animation" if json.get("animationName") is None else text(json["animationName"], SHEET.at("animationName"))
    settings = json.get("settings")
    settings = {} if settings is None else object(settings, SHEET.at("settings"))
    ends = settings.get("ends")
    once = False if ends is None else boolean(ends, SHEET.at("settings.ends"))
    if frame_rate is None:
        if json.get("fps") is None:
            SHEET.at("fps").fail("must be a number > 0, got None (or pass frame_rate=)")
        rate = positive(json["fps"], SHEET.at("fps"))
    else:
        rate = positive(frame_rate, OPTION.at("frame_rate"))
    return parse_grid(
        columns=whole("columns"),
        rows=None if json.get("rows") is None else whole("rows"),
        frame_count=None if json.get("frameCount") is None else whole("frameCount"),
        cell_size=(whole("frameWidth"), whole("frameHeight")),
        size=None if width is None else (whole("width"), whole("height")),
        image=SHEET_IMAGE if image is None else plain_path(image, OPTION.at("image")),
        frame_prefix=f"{name}_",
        animation_name=name,
        frame_rate=rate,
        loop=not once if loop is None else boolean(loop, OPTION.at("loop")),
        pivot=pivot,
        _code=INVALID_SHEET,
    )


__all__ = ["SHEET_IMAGE", "is_export_manifest", "parse_export_manifest"]
