"""TexturePacker JSON (hash and array) and Aseprite JSON."""

from __future__ import annotations

import re
from dataclasses import replace

from ._check import OPTION, SHEET, _Context, array, as_object, boolean, describe, integer, object, plain_path, point, positive, rect, size, text
from .error import INVALID_SHEET, SpriteSheetError
from .grid import DEFAULT_FRAME_RATE
from .model import Animation, Frame, Rect, SheetMeta, Size, SpriteSheet
from .order import natural_key

#: The four playback directions an Aseprite frame tag can have.
DIRECTIONS = ("forward", "reverse", "pingpong", "pingpong_reverse")

_SIZE_TEXT = re.compile(r"\s*(\d+)\s*[x×]\s*(\d+)\s*", re.IGNORECASE)


def parse_texture_packer(
    source,
    *,
    frame_rate: float | None = None,
    loop: bool | None = None,
    image: str | None = None,
    pivot=None,
    default_animation_name: str | None = None,
    sort_frames: bool = False,
) -> SpriteSheet:
    """Parses TexturePacker JSON (``frames`` as an object or an array) and Aseprite JSON.

    Animations come from an ``animations`` block (TexturePacker), or from
    ``meta.frameTags`` (Aseprite). A sheet that has neither gets one animation,
    ``"default"``, holding every frame in file order, or sorted by name with
    ``sort_frames=True``.

    Options fill in what the source leaves open: ``frame_rate`` (frames per second)
    and ``loop`` otherwise come from ``meta.frameRate`` / ``meta.loop``, or, failing
    that, from the frames' own durations and ``True``. ``image`` replaces a missing
    ``meta.image``. ``pivot`` is a normalised ``(x, y)`` applied to frames that state
    none. ``default_animation_name`` renames the fallback animation.
    """
    json = as_object(source)
    if "textures" in json:
        raise SpriteSheetError(
            INVALID_SHEET,
            'Multi-image atlases (a "textures" array) are not supported: export one image per JSON file.',
        )
    frames = _read_frames(json)
    if pivot is not None:
        given = point(pivot, OPTION.at("pivot"))
        frames = tuple(replace(frame, pivot=frame.pivot or given) for frame in frames)
    meta = _read_meta(json, image)
    if meta.size is not None:
        for frame in frames:
            box = frame.rect
            if box.x + box.w > meta.size.w or box.y + box.h > meta.size.h:
                raise SpriteSheetError(
                    INVALID_SHEET,
                    f'Frame "{frame.name}" extends outside the {meta.size.w}×{meta.size.h} sheet "{meta.image}".',
                )
    default_name = "default" if default_animation_name is None else text(default_animation_name, OPTION.at("default_animation_name"))
    animations = []
    for name, members in _read_lists(json, frames, default_name, sort_frames):
        animations.append(Animation(name, tuple(members), float(_frame_rate(frame_rate, meta, members)), _loop(loop, meta)))
    return SpriteSheet(meta, frames, tuple(animations))


def _read_frames(json: dict) -> tuple[Frame, ...]:
    raw = json.get("frames")
    if isinstance(raw, dict):
        entries = list(raw.items())
    elif isinstance(raw, list):
        entries = [(item.get("filename") if isinstance(item, dict) else None, item) for item in raw]
    elif raw is None:
        raise SpriteSheetError(INVALID_SHEET, 'Missing "frames".')
    else:
        raise SpriteSheetError(INVALID_SHEET, f'"frames" must be an object (JSON hash) or an array (JSON array) of frames, got {describe(raw)}.')
    if not entries:
        raise SpriteSheetError(INVALID_SHEET, '"frames" is empty.')
    return tuple(_read_frame(index, name, data) for index, (name, data) in enumerate(entries))


def _read_frame(index: int, name, data) -> Frame:
    name = text(name, SHEET.at("frame name"))
    ctx = SHEET.at(f'frame "{name}"')
    src = object(data, ctx)
    box = rect(src.get("frame"), ctx.at("frame"))
    rotated = src.get("rotated") is True
    trimmed = src.get("trimmed") is True
    if trimmed:
        source_size = _size(src.get("sourceSize"), ctx.at("sourceSize"))
        part = rect(src.get("spriteSourceSize"), ctx.at("spriteSourceSize"))
        # TexturePacker describes a rotated frame upright: "frame" and "spriteSourceSize"
        # both give its size before rotation.
        if (part.w, part.h) != (box.w, box.h):
            ctx.fail(f"spriteSourceSize ({part.w}×{part.h}) must match the frame ({box.w}×{box.h})")
        if part.x + part.w > source_size.w or part.y + part.h > source_size.h:
            ctx.fail(
                f"the trimmed frame ({part.w}×{part.h} at {part.x},{part.y}) does not fit inside sourceSize "
                f"({source_size.w}×{source_size.h})"
            )
    else:
        source_size, part = Size(box.w, box.h), Rect(0, 0, box.w, box.h)
    has_pivot = src.get("pivot") is not None
    raw_pivot = src["pivot"] if has_pivot else src.get("anchor")
    duration = src.get("duration")
    return Frame(
        name,
        # A frame packed rotated lies on its side in the sheet: its rectangle there is swapped.
        Rect(box.x, box.y, box.h, box.w) if rotated else box,
        rotated=rotated,
        trimmed=trimmed,
        source_size=source_size,
        sprite_source_size=part,
        pivot=None if raw_pivot is None else point(raw_pivot, ctx.at("pivot" if has_pivot else "anchor")),
        duration=None if duration is None else positive(duration, ctx.at("duration")),
        index=index,
    )


def _size(value, ctx: _Context) -> Size:
    """``{"w": .., "h": ..}``; older tools also write the size as text, ``"32x32"``."""
    if isinstance(value, str):
        match = _SIZE_TEXT.fullmatch(value)
        if match and int(match[1]) >= 1 and int(match[2]) >= 1:
            return Size(int(match[1]), int(match[2]))
    return size(value, ctx)


def _read_meta(json: dict, option_image) -> SheetMeta:
    raw = json.get("meta")
    raw = {} if raw is None else object(raw, SHEET.at("meta"))
    ctx = SHEET.at("meta")
    if option_image is not None:
        image = plain_path(option_image, OPTION.at("image"))
    elif raw.get("image") is None:
        raise SpriteSheetError(
            INVALID_SHEET,
            "The sheet does not name its image (meta.image is missing); pass image= to set it.",
        )
    else:
        image = text(raw["image"], ctx.at("image"))

    def string(key: str) -> str | None:
        value = raw.get(key)
        return None if value is None else text(value, ctx.at(key))

    return SheetMeta(
        image=image,
        size=None if raw.get("size") is None else size(raw["size"], ctx.at("size")),
        app=string("app"),
        version=string("version"),
        format=string("format"),
        scale=string("scale"),
        frame_rate=None if raw.get("frameRate") is None else positive(raw["frameRate"], ctx.at("frameRate")),
        loop=None if raw.get("loop") is None else boolean(raw["loop"], ctx.at("loop")),
    )


def _read_lists(json: dict, frames: tuple[Frame, ...], default_name: str, sort: bool) -> list[tuple[str, list[Frame]]]:
    """Every animation with its frames, in playback order."""
    if "animations" in json:
        raw = json["animations"]
        if not isinstance(raw, dict):
            raise SpriteSheetError(INVALID_SHEET, f'"animations" must be an object that maps animation names to frame names, got {describe(raw)}.')
        if not raw:
            raise SpriteSheetError(INVALID_SHEET, '"animations" is empty.')
        by_name = {frame.name: frame for frame in frames}
        lists = []
        for name, members in raw.items():
            ctx = SHEET.at(f'animations "{name}"')
            names = [text(member, ctx.at(f"[{i}]")) for i, member in enumerate(array(members, ctx))]
            if not names:
                ctx.fail("must list at least one frame")
            for frame_name in names:
                if frame_name not in by_name:
                    raise SpriteSheetError(INVALID_SHEET, f'Animation "{name}" references unknown frame "{frame_name}".')
            lists.append((name, [by_name[frame_name] for frame_name in names]))
        return lists
    meta = json.get("meta")
    tags = meta.get("frameTags") if isinstance(meta, dict) else None
    if tags is not None:
        lists = []
        for tag in array(tags, SHEET.at("meta.frameTags")):
            tag = object(tag, SHEET.at("meta.frameTags[]"))
            name = text(tag.get("name"), SHEET.at("meta.frameTags[].name"))
            ctx = SHEET.at(f'meta.frameTags "{name}"')
            first = integer(tag.get("from"), ctx.at("from"), 0)
            last = integer(tag.get("to"), ctx.at("to"), 0)
            if last < first or last >= len(frames):
                ctx.fail(f"must cover existing frames (from {first} to {last} of {len(frames)})")
            direction = tag.get("direction", "forward")
            if direction not in DIRECTIONS:
                ctx.at("direction").fail(f'must be one of {", ".join(DIRECTIONS)}, got {describe(direction)}')
            span = list(frames[first : last + 1])
            if direction == "reverse":
                span.reverse()
            elif direction == "pingpong":  # there and back, without repeating both ends
                span += span[-2:0:-1]
            elif direction == "pingpong_reverse":  # the same, starting from the last frame
                span = span[::-1] + span[1:-1]
            lists.append((name, span))
        return lists
    ordered = sorted(frames, key=lambda frame: natural_key(frame.name)) if sort else list(frames)
    return [(default_name, ordered)]


def _frame_rate(option, meta: SheetMeta, members: list[Frame]) -> float:
    """Frames per second: the caller's, the sheet's, the one the frame durations imply, or the default."""
    if option is not None:
        return positive(option, OPTION.at("frame_rate"))
    if meta.frame_rate is not None:
        return meta.frame_rate
    if all(member.duration is not None for member in members):
        return 1000.0 * len(members) / sum(member.duration for member in members)
    return DEFAULT_FRAME_RATE


def _loop(option, meta: SheetMeta) -> bool:
    if option is not None:
        return boolean(option, OPTION.at("loop"))
    return True if meta.loop is None else meta.loop


def is_texture_packer(json: dict) -> bool:
    """True for JSON with a ``frames`` object or array, or a Phaser-style ``textures`` array."""
    return "frames" in json or "textures" in json


__all__ = ["DIRECTIONS", "is_texture_packer", "parse_texture_packer"]
