"""Self-drawn geometric placeholder sheets for the examples and the tests.

Pure Python: a tiny RGBA canvas, three shape fillers and a PNG encoder. Running the
file writes every asset under ``examples/assets/``; the output is deterministic.
"""

from __future__ import annotations

import json
import math
import struct
import zlib
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"

TRANSPARENT = (0, 0, 0, 0)


class Canvas:
    """An RGBA image drawn pixel by pixel."""

    def __init__(self, width: int, height: int, fill=TRANSPARENT) -> None:
        self.width, self.height = width, height
        self.pixels = bytearray(bytes(fill) * width * height)

    def set(self, x: int, y: int, color) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self.pixels[(y * self.width + x) * 4 : (y * self.width + x) * 4 + 4] = bytes(color)

    def get(self, x: int, y: int) -> tuple:
        i = (y * self.width + x) * 4
        return tuple(self.pixels[i : i + 4])

    def rect(self, x: int, y: int, w: int, h: int, color) -> None:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, color)

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, color) -> None:
        for yy in range(self.height):
            for xx in range(self.width):
                if ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2 <= 1:
                    self.set(xx, yy, color)

    def circle(self, cx: float, cy: float, r: float, color) -> None:
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, points, color) -> None:
        """Filled polygon (even-odd rule), ``points`` being ``(x, y)`` vertices."""
        for yy in range(self.height):
            y = yy + 0.5
            xs = []
            for i, (x0, y0) in enumerate(points):
                x1, y1 = points[(i + 1) % len(points)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                for xx in range(math.ceil(a - 0.5), math.floor(b - 0.5) + 1):
                    self.set(xx, yy, color)

    def blit(self, other: "Canvas", x: int, y: int) -> None:
        for yy in range(other.height):
            for xx in range(other.width):
                color = other.get(xx, yy)
                if color[3]:
                    self.set(x + xx, y + yy, color)

    def rotated_cw(self) -> "Canvas":
        """A copy turned 90° clockwise, as TexturePacker packs rotated frames."""
        out = Canvas(self.height, self.width)
        for x in range(out.width):
            for y in range(out.height):
                out.set(x, y, self.get(y, self.height - 1 - x))
        return out


def encode_png(canvas: Canvas) -> bytes:
    """PNG bytes: 8-bit RGBA, no interlacing."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + bytes(canvas.pixels[y * canvas.width * 4 : (y + 1) * canvas.width * 4]) for y in range(canvas.height))
    header = struct.pack(">IIBBBBB", canvas.width, canvas.height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def _grid_sheet(frames, columns: int, spacing: int = 0) -> Canvas:
    w, h, rows = frames[0].width, frames[0].height, math.ceil(len(frames) / columns)
    sheet = Canvas(columns * w + (columns - 1) * spacing, rows * h + (rows - 1) * spacing)
    for i, frame in enumerate(frames):
        sheet.blit(frame, (i % columns) * (w + spacing), (i // columns) * (h + spacing))
    return sheet


def hero_walk():
    """Eight frames of a walking figure, as a SpriteSheetGen export folder."""
    frames = []
    for i in range(8):
        frame = Canvas(32, 32)
        swing = round(5 * math.sin(2 * math.pi * i / 8))
        frame.rect(12 + swing, 25, 3, 7, (40, 50, 90, 255))  # legs
        frame.rect(17 - swing, 25, 3, 7, (40, 50, 90, 255))
        frame.rect(11, 15, 10, 10, (60, 90, 200, 255))  # body
        frame.rect(22, 16, 3, 7, (60, 90, 200, 255))  # shield arm
        frame.circle(16, 9, 6, (250, 210, 140, 255))  # head
        frame.rect(11, 2, 10, 4, (200, 60, 60, 255))  # cap
        frames.append(frame)
    sheet = _grid_sheet(frames, 4)
    names = [f"hero_walk_{i:02d}" for i in range(8)]
    tp_frames = {
        name: {
            "frame": {"x": (i % 4) * 32, "y": (i // 4) * 32, "w": 32, "h": 32},
            "rotated": False,
            "trimmed": False,
            "spriteSourceSize": {"x": 0, "y": 0, "w": 32, "h": 32},
            "sourceSize": {"w": 32, "h": 32},
            "pivot": {"x": 0.5, "y": 1},
            "duration": 100,
        }
        for i, name in enumerate(names)
    }
    sheet_json = {
        "frames": tp_frames,
        "animations": {"hero_walk": names},
        "meta": {
            "app": "pygame-spritesheetgen-loader placeholders",
            "version": "1.0.0",
            "image": "sheet.png",
            "format": "RGBA8888",
            "size": {"w": 128, "h": 64},
            "scale": "1",
            "frameRate": 10,
            "loop": True,
        },
    }
    export_json = {
        "processor": "pygame-spritesheetgen-loader placeholders 1.0.0",
        "sourceFrames": 8,
        "decodedFrames": 8,
        "frameCount": 8,
        "fps": 10,
        "width": 128,
        "height": 64,
        "frameWidth": 32,
        "frameHeight": 32,
        "columns": 4,
        "rows": 2,
        "animationName": "hero_walk",
        "settings": {"ends": False},
        "files": ["sheet.png", "sheet.json", "export.json"],
    }
    return {
        "hero_walk/sheet.png": encode_png(sheet),
        "hero_walk/sheet.json": json.dumps(sheet_json, indent=2).encode() + b"\n",
        "hero_walk/export.json": json.dumps(export_json, indent=2).encode() + b"\n",
    }


def slime():
    """A six-frame squash-and-stretch blob in the Aseprite JSON layout, with frame tags."""
    frames = []
    for squash, lift in ((0, 0), (2, 0), (4, 2), (5, 5), (4, 2), (2, 0)):
        frame = Canvas(24, 20)
        frame.ellipse(12, 18 - lift - (8 - squash) / 2, 10 + squash, 8 - squash, (90, 200, 90, 255))
        frame.rect(8, 10 - lift, 2, 3, (20, 40, 20, 255))  # eyes
        frame.rect(14, 10 - lift, 2, 3, (20, 40, 20, 255))
        frames.append(frame)
    sheet = _grid_sheet(frames, 6)
    durations = (120, 120, 150, 200, 150, 120)
    ase_frames = {
        f"slime {i}.aseprite": {
            "frame": {"x": i * 24, "y": 0, "w": 24, "h": 20},
            "rotated": False,
            "trimmed": False,
            "spriteSourceSize": {"x": 0, "y": 0, "w": 24, "h": 20},
            "sourceSize": {"w": 24, "h": 20},
            "duration": durations[i],
        }
        for i in range(6)
    }
    ase_json = {
        "frames": ase_frames,
        "meta": {
            "app": "pygame-spritesheetgen-loader placeholders (Aseprite JSON layout)",
            "version": "1.0.0",
            "image": "slime.png",
            "format": "RGBA8888",
            "size": {"w": 144, "h": 20},
            "scale": "1",
            "frameTags": [
                {"name": "idle", "from": 0, "to": 3, "direction": "forward"},
                {"name": "bounce", "from": 0, "to": 5, "direction": "pingpong"},
                {"name": "back", "from": 1, "to": 4, "direction": "reverse"},
                {"name": "sway", "from": 2, "to": 4, "direction": "pingpong_reverse"},
            ],
        },
    }
    return {"slime/slime.png": encode_png(sheet), "slime/slime.json": json.dumps(ase_json, indent=2).encode() + b"\n"}


def atlas():
    """A packed sheet in TexturePacker's array layout: one frame trimmed, one rotated, one half transparent."""
    sheet = Canvas(96, 40)
    box = Canvas(16, 16)
    box.rect(0, 0, 16, 16, (230, 50, 50, 255))
    sheet.blit(box, 0, 0)
    tri = Canvas(20, 20)
    tri.polygon([(10, 0), (20, 10), (0, 10)], (50, 200, 90, 255))  # drawn part: 20 wide, 11 tall, at (0, 0)
    sheet.blit(tri, 20, 0)
    bar = Canvas(30, 6)
    for x in range(30):  # red at the left end, blue at the right end: shows the rotation is undone
        bar.rect(x, 0, 1, 6, (round(240 - 8 * x), 40, round(8 * x), 255))
    sheet.blit(bar.rotated_cw(), 42, 0)  # lies on its side: 6 wide, 30 tall
    sheet.rect(50, 0, 8, 8, (255, 255, 255, 128))  # half transparent
    atlas_json = {
        "frames": [
            {
                "filename": "box.png",
                "frame": {"x": 0, "y": 0, "w": 16, "h": 16},
                "rotated": False,
                "trimmed": False,
                "spriteSourceSize": {"x": 0, "y": 0, "w": 16, "h": 16},
                "sourceSize": {"w": 16, "h": 16},
                "anchor": {"x": 0.5, "y": 1},
            },
            {
                "filename": "tri.png",
                "frame": {"x": 20, "y": 0, "w": 20, "h": 11},
                "rotated": False,
                "trimmed": True,
                "spriteSourceSize": {"x": 0, "y": 0, "w": 20, "h": 11},
                "sourceSize": {"w": 20, "h": 20},
            },
            {
                # TexturePacker states a rotated frame upright: w/h are its size before rotation.
                "filename": "bar.png",
                "frame": {"x": 42, "y": 0, "w": 30, "h": 6},
                "rotated": True,
                "trimmed": True,
                "spriteSourceSize": {"x": 0, "y": 2, "w": 30, "h": 6},
                "sourceSize": {"w": 30, "h": 10},
            },
            {
                "filename": "dot_half.png",
                "frame": {"x": 50, "y": 0, "w": 8, "h": 8},
                "rotated": False,
                "trimmed": False,
                "spriteSourceSize": {"x": 0, "y": 0, "w": 8, "h": 8},
                "sourceSize": {"w": 8, "h": 8},
            },
        ],
        "animations": {"flash": ["box.png", "dot_half.png"], "all": ["box.png", "tri.png", "bar.png", "dot_half.png"]},
        "meta": {
            "app": "pygame-spritesheetgen-loader placeholders (TexturePacker JSON array layout)",
            "version": "1.0.0",
            "image": "atlas.png",
            "format": "RGBA8888",
            "size": {"w": 96, "h": 40},
            "scale": "1",
        },
    }
    return {"packed/atlas.png": encode_png(sheet), "packed/atlas.json": json.dumps(atlas_json, indent=2).encode() + b"\n"}


def runner():
    """A plain grid PNG with no JSON: a ball bouncing across six frames."""
    frames = []
    for i, lift in enumerate((0, 6, 10, 12, 10, 6)):
        frame = Canvas(24, 32)
        frame.circle(12, 28 - lift, 6, (250, 170, 40, 255))
        frame.rect(5, 30, 14, 2, (90, 90, 90, 255))  # ground
        frames.append(frame)
    return {"runner.png": encode_png(_grid_sheet(frames, 6))}


def build() -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for builder in (hero_walk, slime, atlas, runner):
        files.update(builder())
    return files


def write(root: Path = ASSETS) -> list[Path]:
    written = []
    for name, data in build().items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        written.append(path)
    return written


if __name__ == "__main__":
    for path in write():
        print(path)
