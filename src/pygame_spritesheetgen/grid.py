"""Cutting a uniform grid of equally sized cells into frames."""

from __future__ import annotations

import os

from ._check import _Context, boolean, integer, pair, plain_path, point, positive, text
from .error import INVALID_OPTION, SpriteSheetError
from .model import Animation, Frame, Point, Rect, SheetMeta, Size, SpriteSheet
from .png import read_png_header

#: Frame rate used when neither the source nor the caller states one.
DEFAULT_FRAME_RATE = 10.0


def _dims(value, ctx: _Context, minimum: int) -> tuple[int, int]:
    """A ``(width, height)`` pair given as a tuple, list or ``{"w": .., "h": ..}`` object."""
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return (integer(value[0], ctx.at("[0]"), minimum), integer(value[1], ctx.at("[1]"), minimum))
    if isinstance(value, dict):
        return (integer(value.get("w"), ctx.at("w"), minimum), integer(value.get("h"), ctx.at("h"), minimum))
    if hasattr(value, "w") and hasattr(value, "h"):  # a Size
        return (integer(value.w, ctx.at("w"), minimum), integer(value.h, ctx.at("h"), minimum))
    ctx.fail(f"must be a (width, height) pair, got {type(value).__name__}")


def parse_grid(
    *,
    columns: int,
    rows: int | None = None,
    frame_count: int | None = None,
    spacing=0,
    offset=0,
    cell_size=None,
    size=None,
    image="sheet.png",
    frame_prefix="frame_",
    animation_name="default",
    frame_rate: float = DEFAULT_FRAME_RATE,
    loop: bool = True,
    pivot=None,
    _code: str = INVALID_OPTION,
) -> SpriteSheet:
    """Cuts a uniform grid into frames and wraps them in one animation.

    Frames are read left to right, then top to bottom, and named ``<frame_prefix><index>``
    with the index zero-padded to at least two digits (``frame_00`` … ``frame_07``).
    The last row may stay partly unused: ``frame_count`` frames are cut from the
    ``columns × rows`` grid.

    ``spacing`` (gap between cells) and ``offset`` (empty margin before the first
    cell) are each one number for both axes or an ``(x, y)`` pair. Give either the
    cell size or the size of the whole sheet; in the second case each cell takes an
    equal share of what is left.

    The sheet's image is recorded as ``image``, a file name or path. Bad arguments
    raise ``SpriteSheetError`` with code ``invalid-option``.
    """
    ctx = _Context(_code)
    columns = integer(columns, ctx.at("columns"), 1)
    rows = 1 if rows is None else integer(rows, ctx.at("rows"), 1)
    cells = columns * rows
    frame_count = cells if frame_count is None else integer(frame_count, ctx.at("frame_count"), 1)
    if frame_count > cells:
        raise SpriteSheetError(_code, f"frame_count ({frame_count}) exceeds the {columns}×{rows} grid ({cells} cells).")
    gap = pair(spacing, ctx.at("spacing"))
    start = pair(offset, ctx.at("offset"))
    sheet_size = None if size is None else Size(*_dims(size, ctx.at("size"), 1))
    if cell_size is None:
        if sheet_size is None:
            raise SpriteSheetError(_code, "Give either the cell size (cell_size) or the size of the whole sheet (size).")
        cell_w = (sheet_size.w - 2 * start[0] - (columns - 1) * gap[0]) // columns
        cell_h = (sheet_size.h - 2 * start[1] - (rows - 1) * gap[1]) // rows
    else:
        cell_w, cell_h = _dims(cell_size, ctx.at("cell_size"), 1)
    if cell_w < 1 or cell_h < 1:
        raise SpriteSheetError(
            _code,
            f"No room for {columns}×{rows} cells of at least 1px inside {sheet_size.w}×{sheet_size.h} with this offset and spacing.",
        )
    extent = Size(2 * start[0] + columns * cell_w + (columns - 1) * gap[0], 2 * start[1] + rows * cell_h + (rows - 1) * gap[1])
    if sheet_size is not None and (extent.w > sheet_size.w or extent.h > sheet_size.h):
        raise SpriteSheetError(
            _code,
            f"The {columns}×{rows} grid of {cell_w}×{cell_h} cells ({extent.w}×{extent.h}) does not fit inside the {sheet_size.w}×{sheet_size.h} sheet.",
        )
    prefix = text(frame_prefix, ctx.at("frame_prefix"), allow_empty=True)
    pad = max(2, len(str(frame_count - 1)))
    piv = None if pivot is None else point(pivot, ctx.at("pivot"))
    frames = tuple(
        Frame(
            name=f"{prefix}{index:0{pad}d}",
            rect=Rect(start[0] + index % columns * (cell_w + gap[0]), start[1] + index // columns * (cell_h + gap[1]), cell_w, cell_h),
            pivot=piv,
            index=index,
        )
        for index in range(frame_count)
    )
    animation = Animation(
        text(animation_name, ctx.at("animation_name")),
        frames,
        positive(frame_rate, ctx.at("frame_rate")),
        boolean(loop, ctx.at("loop")),
    )
    meta = SheetMeta(image=None if image is None else plain_path(image, ctx.at("image")), size=sheet_size or extent)
    return SpriteSheet(meta, frames, (animation,))


def grid_from_png(
    png,
    *,
    columns: int,
    rows: int | None = None,
    frame_count: int | None = None,
    spacing=0,
    offset=0,
    cell_size=None,
    animation_name: str = "default",
    frame_prefix: str = "frame_",
    frame_rate: float = DEFAULT_FRAME_RATE,
    loop: bool = True,
    pivot=None,
) -> SpriteSheet:
    """Lays a grid over a PNG, taking the sheet's pixel size from the file's header.

    ``png`` is a path, bytes or a binary file object. Without ``cell_size`` the cells
    divide the image evenly; with it, the grid must fit inside the image.
    """
    header = read_png_header(png)
    if cell_size is None:
        cell_size = None  # derived from the image size below
    return parse_grid(
        columns=columns,
        rows=rows,
        frame_count=frame_count,
        spacing=spacing,
        offset=offset,
        cell_size=cell_size,
        size=Size(header.width, header.height),
        image=png if isinstance(png, (str, os.PathLike)) else None,
        frame_prefix=frame_prefix,
        animation_name=animation_name,
        frame_rate=frame_rate,
        loop=loop,
        pivot=pivot,
    )
