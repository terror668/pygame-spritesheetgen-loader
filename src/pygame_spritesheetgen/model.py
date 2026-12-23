"""What every parser returns: plain immutable data, independent of Pygame."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator

from .error import INVALID_SHEET, NOT_FOUND, SpriteSheetError


@dataclass(frozen=True, slots=True)
class Rect:
    """A rectangle in pixels."""

    x: int
    y: int
    w: int
    h: int

    def as_tuple(self) -> tuple[int, int, int, int]:
        """``(x, y, w, h)``, the order Pygame functions take."""
        return (self.x, self.y, self.w, self.h)


@dataclass(frozen=True, slots=True)
class Size:
    """A size in pixels."""

    w: int
    h: int

    def as_tuple(self) -> tuple[int, int]:
        """``(w, h)``, the order Pygame functions take."""
        return (self.w, self.h)


@dataclass(frozen=True, slots=True)
class Point:
    """A normalised position: each axis runs from 0 to 1 across an image."""

    x: float
    y: float


@dataclass(frozen=True, slots=True)
class Frame:
    """One frame of the sheet.

    ``rect`` is where the frame's pixels are in the sheet image, as packed. A frame that
    was packed rotated (``rotated``) lies on its side there, so its ``rect`` is taller
    than wide while the frame itself (``size``) is wider than tall.

    A trimmed frame keeps only its drawn pixels: ``source_size`` is the size it had
    before trimming, and ``sprite_source_size`` says where in that image the drawn
    pixels sit (``x``, ``y``) and how large they are (``w``, ``h``). A frame that was
    not trimmed has ``sprite_source_size == Rect(0, 0, w, h)`` and ``source_size == size``.
    """

    name: str
    rect: Rect
    rotated: bool = False
    trimmed: bool = False
    source_size: Size | None = None
    sprite_source_size: Rect | None = None
    #: Normalised pivot, ``(0, 0)`` being the top-left corner, when the source states one.
    pivot: Point | None = None
    #: How long the frame shows, in milliseconds, when the source states it.
    duration: float | None = None
    #: Position of the frame in the sheet's frame list.
    index: int = 0

    def __post_init__(self) -> None:
        if self.source_size is None:
            object.__setattr__(self, "source_size", Size(self.rect.w, self.rect.h))
        if self.sprite_source_size is None:
            size = self.source_size
            object.__setattr__(self, "sprite_source_size", Rect(0, 0, size.w, size.h))

    @property
    def size(self) -> Size:
        """The frame's own size, upright: the drawn part of a trimmed frame."""
        part = self.sprite_source_size
        return Size(part.w, part.h)

    def anchor(self, pad: bool = False) -> tuple[float, float] | None:
        """Where the pivot lies inside the frame image, in pixels.

        ``None`` when the frame has no pivot. With ``pad=False`` the image is the
        trimmed frame, so the pivot moves with the drawn part.
        """
        if self.pivot is None:
            return None
        source, part = self.source_size, self.sprite_source_size
        x = self.pivot.x * source.w
        y = self.pivot.y * source.h
        return (x, y) if pad else (part.x + x, part.y + y)


@dataclass(frozen=True, slots=True)
class Animation:
    """Named frames in playback order, with their timing.

    ``durations_ms`` is one entry per frame: the frames' own ``duration`` when every
    frame states one (Aseprite, SpriteSheetGen), else ``1000 / frame_rate`` throughout.
    A non-looping animation (``loop=False``) holds its last frame when it ends.
    """

    name: str
    frames: tuple[Frame, ...]
    frame_rate: float
    loop: bool = True
    durations_ms: tuple[float, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not self.frames:
            raise SpriteSheetError(INVALID_SHEET, f'Animation "{self.name}" must list at least one frame.')
        if (
            isinstance(self.frame_rate, bool)
            or not isinstance(self.frame_rate, (int, float))
            or not self.frame_rate > 0
        ):
            raise SpriteSheetError(INVALID_SHEET, f'animation "{self.name}".frame_rate: must be a number > 0, got {self.frame_rate!r}')
        if all(frame.duration is not None for frame in self.frames):
            durations = tuple(float(frame.duration) for frame in self.frames)
        else:
            durations = (1000.0 / self.frame_rate,) * len(self.frames)
        object.__setattr__(self, "durations_ms", durations)

    @property
    def duration_ms(self) -> float:
        """One full run of the animation, in milliseconds."""
        return sum(self.durations_ms)

    def index_at(self, time_ms: float) -> int:
        """The frame shown ``time_ms`` after the animation started."""
        player = self.player()
        player.seek(time_ms)
        return player.index

    def player(self) -> "AnimationPlayer":
        """A fresh player positioned at the first frame."""
        from .player import AnimationPlayer  # imported here: the player module imports this one

        return AnimationPlayer(self)


@dataclass(frozen=True, slots=True)
class SheetMeta:
    """What the sheet says about itself."""

    #: File name or path of the sheet image, when it is known.
    image: str | None = None
    size: Size | None = None
    app: str | None = None
    version: str | None = None
    format: str | None = None
    scale: str | None = None
    frame_rate: float | None = None
    loop: bool | None = None


@dataclass(frozen=True, slots=True)
class SpriteSheet:
    """A parsed sheet: its frames, its animations and what it says about itself."""

    meta: SheetMeta
    frames: tuple[Frame, ...]
    animations: tuple[Animation, ...]
    _frames_by_name: dict[str, Frame] = field(init=False, repr=False, compare=False)
    _animations_by_name: dict[str, Animation] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        by_name: dict[str, Frame] = {}
        for frame in self.frames:
            if frame.name in by_name:
                raise SpriteSheetError(INVALID_SHEET, f'Duplicate frame name "{frame.name}".')
            by_name[frame.name] = frame
        animations: dict[str, Animation] = {}
        for animation in self.animations:
            if animation.name in animations:
                raise SpriteSheetError(INVALID_SHEET, f'Duplicate animation name "{animation.name}".')
            animations[animation.name] = animation
        object.__setattr__(self, "_frames_by_name", by_name)
        object.__setattr__(self, "_animations_by_name", animations)

    @property
    def frame_names(self) -> tuple[str, ...]:
        return tuple(frame.name for frame in self.frames)

    @property
    def animation_names(self) -> tuple[str, ...]:
        return tuple(animation.name for animation in self.animations)

    def frame(self, name: str) -> Frame:
        """The frame called ``name``."""
        try:
            return self._frames_by_name[name]
        except KeyError:
            known = ", ".join(self.frame_names[:8]) + (", …" if len(self.frames) > 8 else "")
            raise SpriteSheetError(NOT_FOUND, f'No frame named "{name}" in this sheet ({len(self.frames)} frames: {known}).') from None

    def animation(self, name: str | None = None) -> Animation:
        """The animation called ``name``; the sheet's first one when no name is given."""
        if name is None:
            return self.animations[0]
        if isinstance(name, Animation):
            return name
        try:
            return self._animations_by_name[name]
        except KeyError:
            raise SpriteSheetError(
                NOT_FOUND,
                f'No animation named "{name}" in this sheet (animations: {", ".join(self.animation_names) or "none"}).',
            ) from None

    def __len__(self) -> int:
        return len(self.frames)

    def __iter__(self) -> Iterator[Frame]:
        return iter(self.frames)
