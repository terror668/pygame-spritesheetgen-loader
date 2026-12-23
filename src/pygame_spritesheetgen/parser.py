"""Reading a sheet from a file, with the format told apart automatically."""

from __future__ import annotations

import os
from dataclasses import replace

from ._check import OPTION, as_object, load_path, plain_path
from .error import SpriteSheetError
from .manifest import is_export_manifest, parse_export_manifest
from .model import SpriteSheet
from .texturepacker import is_texture_packer, parse_texture_packer


def parse_sprite_sheet(
    source,
    *,
    frame_rate: float | None = None,
    loop: bool | None = None,
    image: str | None = None,
    pivot=None,
    default_animation_name: str | None = None,
    sort_frames: bool = False,
) -> SpriteSheet:
    """Parses JSON text (``str`` or ``bytes``), a ``dict`` or a text file object, telling the format apart.

    TexturePacker JSON (``frames`` as an object or an array, which includes Aseprite JSON)
    and a SpriteSheetGen ``export.json`` are recognised; anything else raises
    ``SpriteSheetError`` with code ``unknown-format``. The options are those of
    :func:`parse_texture_packer` and :func:`parse_export_manifest`.
    """
    json = as_object(source)
    if is_texture_packer(json):
        return parse_texture_packer(json, frame_rate=frame_rate, loop=loop, image=image, pivot=pivot, default_animation_name=default_animation_name, sort_frames=sort_frames)
    if is_export_manifest(json):
        return parse_export_manifest(json, frame_rate=frame_rate, loop=loop, image=image, pivot=pivot)
    raise SpriteSheetError(
        "unknown-format",
        'Unrecognised sprite sheet JSON: expected TexturePacker-style "frames" (object or array) '
        'or a SpriteSheetGen export.json (frameWidth, frameHeight, columns).',
    )


def load_sprite_sheet(path, *, image: str | None = None, **options) -> SpriteSheet:
    """Reads and parses a JSON file. The image it names is resolved next to that file.

    ``meta.image`` ends up pointing at the sheet image from the JSON file's folder
    (``/assets/knight_walk/sheet.json`` → ``/assets/knight_walk/sheet.png``), so
    ``SpriteSheetLoader.load`` can open it. An ``image`` given here is used as is.
    """
    path = os.fspath(path)
    text = load_path(path)
    if image is not None:
        image = plain_path(image, OPTION.at("image"))
    sheet = parse_sprite_sheet(text, image=image, **options)
    if image is None and sheet.meta.image is not None:
        folder = os.path.dirname(path)
        sheet = replace(sheet, meta=replace(sheet.meta, image=os.path.join(folder, sheet.meta.image) if folder else sheet.meta.image))
    return sheet


__all__ = ["load_sprite_sheet", "parse_sprite_sheet"]
