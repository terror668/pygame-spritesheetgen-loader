"""The Pygame adapter: one sheet ``Surface`` sliced into frame ``Surface`` objects.

Importing this module needs Pygame; the rest of the package does not.
"""

from __future__ import annotations

import os

import pygame

from .error import INVALID_OPTION, MISSING_IMAGE, OUTSIDE_IMAGE, SpriteSheetError
from .grid import DEFAULT_FRAME_RATE, grid_from_png, parse_grid
from .model import Frame, Size, SpriteSheet
from .parser import load_sprite_sheet


def load_surface(path, *, convert: bool = True) -> pygame.Surface:
    """Loads an image with ``pygame.image.load``.

    With ``convert`` it is also converted for fast blitting, which Pygame only
    allows once a window is open; without one the image is returned as loaded.
    Transparency survives either way: a PNG keeps its per-pixel alpha.
    """
    try:
        surface = pygame.image.load(path)
    except (pygame.error, OSError) as e:
        raise SpriteSheetError(MISSING_IMAGE, f"Cannot open the sheet image {os.fspath(path)!r}: {e}") from None
    if convert and pygame.display.get_surface() is not None:
        surface = surface.convert_alpha()
    return surface


class SpriteSheetLoader:
    """Slices one sheet ``Surface`` into frames, as laid out by a :class:`SpriteSheet`.

    Frames are returned as views into the sheet (``Surface.subsurface``), so
    slicing copies nothing; pass ``copy=True`` for surfaces of their own.
    """

    def __init__(self, sheet: SpriteSheet, surface: pygame.Surface, *, copy: bool = False) -> None:
        if not isinstance(surface, pygame.Surface):
            raise SpriteSheetError(INVALID_OPTION, f"surface: must be a pygame.Surface, got {type(surface).__name__}")
        width, height = surface.get_size()
        if sheet.meta.size is not None and sheet.meta.size.as_tuple() != (width, height):
            raise SpriteSheetError(
                OUTSIDE_IMAGE,
                f'The JSON describes a {sheet.meta.size.w}×{sheet.meta.size.h} sheet, but the image "{sheet.meta.image}" is {width}×{height}.',
            )
        for frame in sheet.frames:
            box = frame.rect
            if box.x + box.w > width or box.y + box.h > height:
                raise SpriteSheetError(
                    OUTSIDE_IMAGE, f'Frame "{frame.name}" ({box.w}×{box.h} at {box.x},{box.y}) lies outside the {width}×{height} image.'
                )
        #: The parsed sheet.
        self.sheet = sheet
        #: The sheet image.
        self.surface = surface
        #: Whether frames are returned as copies instead of views.
        self.copy = copy

    @classmethod
    def load(cls, path, *, image: str | None = None, convert: bool = True, copy: bool = False, **options) -> "SpriteSheetLoader":
        """Loads a JSON file and the sheet image it names (next to it, unless ``image`` says otherwise).

        ``path`` is a TexturePacker / Aseprite JSON or a SpriteSheetGen ``export.json``;
        the other options are those of :func:`parse_sprite_sheet`.
        """
        sheet = load_sprite_sheet(path, image=image, **options)
        if sheet.meta.image is None:
            raise SpriteSheetError(MISSING_IMAGE, f"{path}: the JSON does not name its image; pass image= to set it.")
        return cls(sheet, load_surface(sheet.meta.image, convert=convert), copy=copy)

    @classmethod
    def from_grid(cls, source, columns: int, **options) -> "SpriteSheetLoader":
        """Lays a uniform grid over an image, without a JSON file.

        ``source`` is a PNG path or a ``pygame.Surface``. Without ``cell_size``
        the cells divide the image evenly. ``options``: ``rows``, ``frame_count``,
        ``spacing``, ``offset``, ``cell_size``, ``frame_prefix``, ``animation_name``,
        ``frame_rate``, ``loop``, ``pivot`` (see :func:`parse_grid`), plus ``convert``
        and ``copy`` for a path.
        """
        convert, copy = options.pop("convert", True), options.pop("copy", False)
        if isinstance(source, pygame.Surface):
            sheet = parse_grid(columns=columns, size=Size(*source.get_size()), image=None, **options)
            return cls(sheet, source, copy=copy)
        sheet = grid_from_png(source, columns=columns, **options)
        return cls(sheet, load_surface(source, convert=convert), copy=copy)

    def frame(self, name: str, *, pad: bool = False, copy: bool | None = None) -> pygame.Surface:
        """The frame called ``name``.

        A frame that was packed rotated is turned upright. A trimmed frame shows its
        drawn pixels only; with ``pad=True`` it is put back on a transparent image of
        its original size (``source_size``), so every frame of an animation has one
        size and one anchor.
        """
        return self._slice(self.sheet.frame(name), pad, copy)

    def frame_at(self, index: int, *, pad: bool = False, copy: bool | None = None) -> pygame.Surface:
        """The ``index``-th frame of the sheet (negative counts from the end, as with lists)."""
        return self._slice(self.sheet.frames[index], pad, copy)

    def frames(self, animation: str | None = None, *, pad: bool = False, copy: bool | None = None) -> list[pygame.Surface]:
        """The frames of an animation in playback order (the sheet's first one by default)."""
        return [self._slice(frame, pad, copy) for frame in self.sheet.animation(animation).frames]

    def anchor(self, frame: str | Frame, *, pad: bool = False) -> tuple[float, float] | None:
        """Where the frame's pivot lies inside its image, in pixels; ``None`` if it has no pivot."""
        return (self.sheet.frame(frame) if isinstance(frame, str) else frame).anchor(pad)

    def _slice(self, frame: Frame, pad: bool, copy: bool | None) -> pygame.Surface:
        copy = self.copy if copy is None else copy
        image = self.surface.subsurface(frame.rect.as_tuple())
        if frame.rotated:  # packed rotated 90° clockwise: turn it back
            image = pygame.transform.rotate(image, 90)
            copy = False
        if pad and frame.trimmed:
            source = frame.source_size
            padded = pygame.Surface((source.w, source.h), pygame.SRCALPHA)
            padded.blit(image, (frame.sprite_source_size.x, frame.sprite_source_size.y))
            image, copy = padded, False
        elif copy:
            image = image.copy()
        return image

    def __len__(self) -> int:
        return len(self.sheet.frames)

    def __repr__(self) -> str:
        return f"<SpriteSheetLoader {len(self.sheet.frames)} frames, animations: {', '.join(self.sheet.animation_names)}>"


__all__ = ["SpriteSheetLoader", "load_surface"]
