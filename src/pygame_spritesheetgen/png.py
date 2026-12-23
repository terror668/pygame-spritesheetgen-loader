"""Reading a PNG's dimensions and format from its header, without Pygame or Pillow."""

from __future__ import annotations

import os
import struct
import zlib
from dataclasses import dataclass

from .error import INVALID_PNG, SpriteSheetError
from .model import Size

_SIGNATURE = b"\x89PNG\r\n\x1a\n"
#: Signature, then the IHDR chunk in full: length, type, 13 data bytes, CRC.
_HEADER_LENGTH = 8 + 4 + 4 + 13 + 4

#: Bit depths each colour type allows, as laid out in the PNG specification.
_BIT_DEPTHS = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}


@dataclass(frozen=True, slots=True)
class PngHeader:
    """The IHDR chunk of a PNG file."""

    width: int
    height: int
    #: Bits per sample: 1, 2, 4, 8 or 16.
    bit_depth: int
    #: 0 grey, 2 RGB, 3 palette, 4 grey + alpha, 6 RGBA.
    color_type: int
    #: 0 for interlace method none, 1 for Adam7.
    interlace: int

    @property
    def interlaced(self) -> bool:
        return self.interlace == 1

    @property
    def has_alpha(self) -> bool:
        """True when the file can carry per-pixel transparency (palette files may also carry a ``tRNS`` chunk)."""
        return self.color_type in (4, 6)


def _head(source, length: int) -> bytes:
    if isinstance(source, (bytes, bytearray, memoryview)):
        return bytes(source[:length])
    if isinstance(source, (str, os.PathLike)):
        try:
            with open(source, "rb") as file:
                return file.read(length)
        except OSError as e:
            raise SpriteSheetError(INVALID_PNG, f"Cannot read {os.fspath(source)!r}: {e.strerror or e}") from None
    if hasattr(source, "read"):
        data = source.read(length)
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise SpriteSheetError(INVALID_PNG, "A file opened in text mode cannot be read as PNG; open it in binary mode.")
        return bytes(data)
    raise SpriteSheetError(INVALID_PNG, f"Expected a path, bytes or a binary file, got {type(source).__name__}")


def read_png_header(source) -> PngHeader:
    """Parses the header of a PNG given as a path, bytes or a binary file object.

    Only the first 33 bytes are read, so this is cheap on large sheets. Raises
    ``SpriteSheetError`` with code ``invalid-png`` for anything that is not a PNG
    with a sound ``IHDR`` chunk.
    """
    head = _head(source, _HEADER_LENGTH)
    if len(head) < _HEADER_LENGTH or not head.startswith(_SIGNATURE):
        raise SpriteSheetError(INVALID_PNG, "Not a PNG file: the PNG signature is missing or the file is shorter than 33 bytes.")
    length, kind = struct.unpack(">I4s", head[8:16])
    if length != 13 or kind != b"IHDR":
        raise SpriteSheetError(INVALID_PNG, "Not a PNG file: the first chunk must be a 13-byte IHDR.")
    if struct.unpack(">I", head[29:33])[0] != zlib.crc32(head[12:29]) & 0xFFFFFFFF:
        raise SpriteSheetError(INVALID_PNG, "Corrupt PNG file: the IHDR chunk's checksum does not match.")
    width, height, depth, color, compression, filter_method, interlace = struct.unpack(">IIBBBBB", head[16:29])
    if width == 0 or height == 0:
        raise SpriteSheetError(INVALID_PNG, f"Corrupt PNG file: width and height must be at least 1, got {width}×{height}.")
    if depth not in _BIT_DEPTHS.get(color, ()):
        raise SpriteSheetError(INVALID_PNG, f"Corrupt PNG file: bit depth {depth} is not allowed for colour type {color}.")
    if compression or filter_method or interlace not in (0, 1):
        raise SpriteSheetError(
            INVALID_PNG,
            f"Corrupt PNG file: compression {compression}, filter method {filter_method} and interlace {interlace} must be 0, 0 and 0 or 1.",
        )
    return PngHeader(width, height, depth, color, interlace)


def read_png_size(source) -> Size:
    """The pixel size of a PNG given as a path, bytes or a binary file object."""
    header = read_png_header(source)
    return Size(header.width, header.height)
