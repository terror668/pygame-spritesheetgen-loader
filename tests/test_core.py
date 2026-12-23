"""Parsers, grid, PNG header, ordering and timing: none of this needs Pygame."""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import zlib

import pytest

import pygame_spritesheetgen as psg
from pygame_spritesheetgen import (
    DEFAULT_FRAME_RATE,
    INVALID_OPTION,
    INVALID_PNG,
    INVALID_SHEET,
    NOT_FOUND,
    OUTSIDE_IMAGE,
    AnimationPlayer,
    Rect,
    Size,
    UNKNOWN_FORMAT,
    SpriteSheetError,
    grid_from_png,
    load_sprite_sheet,
    natural_key,
    parse_export_manifest,
    parse_grid,
    parse_sprite_sheet,
    parse_texture_packer,
    read_png_header,
    read_png_size,
)

from .conftest import ASSETS

HERO = ASSETS / "hero_walk"


def frame(x=0, y=0, w=32, h=32, **extra):
    return {"frame": {"x": x, "y": y, "w": w, "h": h}, "rotated": False, "trimmed": False, "spriteSourceSize": {"x": 0, "y": 0, "w": w, "h": h}, "sourceSize": {"w": w, "h": h}, **extra}


def hash_sheet(**meta):
    return {"frames": {name: frame(x=index * 32, duration=100) for index, name in enumerate(("a", "b", "c"))}, "meta": {"app": "TexturePacker", "image": "sheet.png", "size": {"w": 96, "h": 32}, **meta}}


def grid(**options):
    """parse_grid with 32×32 cells when the test names neither cells nor a sheet size."""
    options.setdefault("cell_size", (32, 32)) if "cell_size" not in options and "size" not in options else None
    return parse_grid(**options)


def raises(source, code, fragment="", **options):
    with pytest.raises(SpriteSheetError) as info:
        parse_sprite_sheet(source, **options)
    assert info.value.code == code
    assert fragment in str(info.value), str(info.value)
    return info.value


# ---- TexturePacker JSON


def test_hash_layout_gives_one_looping_default_animation():
    sheet = parse_sprite_sheet(hash_sheet())
    assert sheet.frame_names == ("a", "b", "c")
    assert sheet.frame("b").rect == Rect(32, 0, 32, 32) and sheet.frame("b").index == 1
    assert sheet.animation_names == ("default",)
    animation = sheet.animation()
    assert [f.name for f in animation.frames] == ["a", "b", "c"]
    assert animation.frame_rate == 10 and animation.loop  # 100 ms per frame implies 10 fps
    assert (sheet.meta.image, sheet.meta.app, sheet.meta.size) == ("sheet.png", "TexturePacker", Size(96, 32))
    with pytest.raises(SpriteSheetError) as info:
        sheet.frame("zzz")
    assert info.value.code == NOT_FOUND


def test_array_layout_with_animations_block():
    sheet = parse_texture_packer(ASSETS / "packed" / "atlas.json", image="atlas.png")
    assert sheet.animation_names == ("flash", "all")
    assert [f.name for f in sheet.animation("flash").frames] == ["box.png", "dot_half.png"]
    assert sheet.animation().frame_rate == DEFAULT_FRAME_RATE  # no timing anywhere in the file
    box, tri, bar = sheet.frame("box.png"), sheet.frame("tri.png"), sheet.frame("bar.png")
    assert box.pivot == psg.Point(0.5, 1) and box.anchor() == (8.0, 16.0)  # anchor is read like pivot
    assert tri.trimmed and (tri.rect, tri.size, tri.source_size) == (Rect(20, 0, 20, 11), Size(20, 11), Size(20, 20))
    assert tri.anchor(pad=True) is None
    assert bar.trimmed and bar.rotated


def test_rotated_frame_lies_on_its_side_in_the_sheet():
    # TexturePacker states a rotated frame upright: "frame" and "spriteSourceSize" give its size
    # before rotation (checked against a real TexturePacker export).
    sheet = parse_sprite_sheet(
        {
            "frames": {
                "score-0.png": {
                    "frame": {"x": 1138, "y": 1223, "w": 45, "h": 58},
                    "rotated": True,
                    "trimmed": True,
                    "spriteSourceSize": {"x": 12, "y": 21, "w": 45, "h": 58},
                    "sourceSize": {"w": 70, "h": 100},
                }
            },
            "meta": {"image": "sprites.png"},
        }
    )
    score = sheet.frame("score-0.png")
    assert score.rect == Rect(1138, 1223, 58, 45)  # 58 wide, 45 tall in the atlas
    assert (score.size, score.source_size, score.sprite_source_size) == (Size(45, 58), Size(70, 100), Rect(12, 21, 45, 58))
    raises({"frames": {"x": frame(0, 0, 20, 10, rotated=True, trimmed=True, spriteSourceSize={"x": 0, "y": 0, "w": 10, "h": 20}, sourceSize={"w": 20, "h": 20})}, "meta": {"image": "a.png"}}, INVALID_SHEET, "spriteSourceSize (10×20) must match the frame (20×10)")
    raises({"frames": {"x": frame(0, 0, 20, 10, trimmed=True, spriteSourceSize={"x": 15, "y": 0, "w": 20, "h": 10}, sourceSize={"w": 20, "h": 20})}, "meta": {"image": "a.png"}}, INVALID_SHEET, "does not fit inside sourceSize")


def test_source_size_written_as_text_is_accepted():
    sheet = parse_sprite_sheet({"frames": {"x": frame(0, 0, 4, 4, trimmed=True, sourceSize="8x8")}, "meta": {"image": "a.png"}})
    assert sheet.frame("x").source_size == Size(8, 8)


@pytest.mark.parametrize(
    "source, code, fragment",
    [
        ("{not json", "invalid-json", "Invalid JSON"),
        ("[1, 2]", "invalid-json", "must be an object"),
        ("[]", "invalid-json", "must be an object"),
        ({"frames": None, "meta": {"image": "a.png"}}, INVALID_SHEET, 'Missing "frames"'),
        ({"frames": [], "meta": {"image": "a.png"}}, INVALID_SHEET, '"frames" is empty'),
        ({"frames": "a", "meta": {"image": "a.png"}}, INVALID_SHEET, '"frames" must be an object (JSON hash) or an array'),
        ({"frames": {}, "meta": {"image": "a.png"}}, INVALID_SHEET, '"frames" is empty'),
        ({"frames": {"a": frame(w=0)}, "meta": {"image": "a.png"}}, INVALID_SHEET, 'frame "a".frame.w: must be a number ≥ 1, got 0'),
        ({"frames": {"a": frame(x=-1)}, "meta": {"image": "a.png"}}, INVALID_SHEET, 'frame "a".frame.x: must be a number ≥ 0'),
        ({"frames": {"a": frame(duration=0)}, "meta": {"image": "a.png"}}, INVALID_SHEET, 'frame "a".duration: must be a number > 0'),
        ({"frames": {"a": frame(pivot={"x": "c", "y": 1})}, "meta": {"image": "a.png"}}, INVALID_SHEET, 'frame "a".pivot.x: must be a finite number'),
        ({"frames": [dict(filename="a", **frame()), dict(filename="a", **frame())], "meta": {"image": "a.png"}}, INVALID_SHEET, 'Duplicate frame name "a"'),
        ({"frames": {"a": frame()}, "meta": {}}, INVALID_SHEET, "meta.image is missing"),
        ({"frames": {"a": frame()}, "meta": {"image": "a.png", "size": {"w": 10, "h": 10}}}, INVALID_SHEET, 'Frame "a" extends outside the 10×10 sheet'),
        ({"frames": {"a": frame()}, "meta": {"image": "a.png", "frameRate": 0}}, INVALID_SHEET, "meta.frameRate: must be a number > 0"),
        ({"frames": {"a": frame()}, "animations": {"go": ["zzz"]}, "meta": {"image": "a.png"}}, INVALID_SHEET, 'Animation "go" references unknown frame "zzz"'),
        ({"frames": {"a": frame()}, "animations": {"go": []}, "meta": {"image": "a.png"}}, INVALID_SHEET, "must list at least one frame"),
        ({"frames": {"a": frame()}, "animations": [], "meta": {"image": "a.png"}}, INVALID_SHEET, '"animations" must be an object'),
        ({"textures": [{"image": "a.png", "frames": []}]}, INVALID_SHEET, "Multi-image atlases"),
        ({"hello": 1}, UNKNOWN_FORMAT, "Unrecognised sprite sheet JSON"),
        ("NaN", "invalid-json", "Invalid JSON"),
    ],
)
def test_bad_sources_name_the_value_that_failed(source, code, fragment):
    raises(source, code, fragment)


def test_a_sheet_may_not_repeat_an_animation_name():
    animation = parse_texture_packer(hash_sheet()).animation()
    with pytest.raises(SpriteSheetError) as info:
        psg.SpriteSheet(psg.SheetMeta(image="a.png"), animation.frames, (animation, animation))
    assert info.value.code == INVALID_SHEET and 'Duplicate animation name "default"' in str(info.value)


def test_options_fill_in_what_the_source_leaves_open():
    source = {"frames": {"b": frame(32), "a": frame()}, "meta": {"size": {"w": 64, "h": 32}}}
    raises(source, INVALID_SHEET, "meta.image is missing")
    sheet = parse_texture_packer(source, image="x.png", frame_rate=24, loop=False, pivot=(0, 0.5), sort_frames=True, default_animation_name="all")
    assert sheet.meta.image == "x.png"
    assert [f.name for f in sheet.animation("all").frames] == ["a", "b"]  # sorted, not as written
    assert (sheet.animation().frame_rate, sheet.animation().loop) == (24, False)
    assert sheet.frame("a").pivot == psg.Point(0, 0.5)
    assert parse_texture_packer(hash_sheet(), loop=None).animation().loop is True


@pytest.mark.parametrize("options", [{"columns": 0}, {"frame_rate": "x"}, {"loop": 3}, {"pivot": (1, "y")}, {"default_animation_name": ""}])
def test_bad_options_are_reported_as_such(options):
    key = next(iter(options))
    with pytest.raises(SpriteSheetError) as info:
        grid(columns=options.get("columns", 2)) if key == "columns" else parse_texture_packer(hash_sheet(), **options)
    assert info.value.code == INVALID_OPTION and str(info.value).startswith(key if key != "pivot" else "pivot.")


# ---- Aseprite JSON


def test_aseprite_tags_directions_and_durations():
    sheet = parse_sprite_sheet(ASSETS / "slime" / "slime.json")
    names = ["slime %d.aseprite" % i for i in range(6)]
    assert sheet.frame_names == tuple(names)  # file order, not alphabetical
    assert sheet.animation_names == ("idle", "bounce", "back", "sway")
    idle = sheet.animation("idle")
    assert [f.name for f in idle.frames] == names[:4]
    assert idle.durations_ms == (120, 120, 150, 200) and idle.frame_rate == pytest.approx(1000 * 4 / 590)
    assert [f.name for f in sheet.animation("bounce").frames] == names + names[-2:0:-1]
    assert [f.name for f in sheet.animation("back").frames] == names[4:0:-1]
    assert [f.name for f in sheet.animation("sway").frames] == names[4:1:-1] + names[3:4]
    assert all(a.loop for a in sheet.animations)


@pytest.mark.parametrize("tag, fragment", [({"name": "t", "from": 0, "to": 3}, "of 3"), ({"name": "t", "from": 2, "to": 1}, "of 3"), ({"name": "t", "from": 0, "to": 2, "direction": "loop"}, 'must be one of forward'), ({"from": 0, "to": 2}, "meta.frameTags[].name")])
def test_bad_frame_tags(tag, fragment):
    source = hash_sheet()
    source["meta"]["frameTags"] = [tag]
    raises(source, INVALID_SHEET, fragment)


# ---- SpriteSheetGen export.json


def test_export_manifest_is_one_grid_animation():
    sheet = parse_sprite_sheet(HERO / "export.json")
    assert sheet.animation_names == ("hero_walk",)
    assert sheet.frame_names == tuple(f"hero_walk_{i:02d}" for i in range(8))
    assert sheet.frame("hero_walk_05").rect == Rect(32, 32, 32, 32)
    assert (sheet.meta.image, sheet.meta.size) == ("sheet.png", Size(128, 64))
    assert (sheet.animation().frame_rate, sheet.animation().loop) == (10, True)
    raises({"frameWidth": 32, "frameHeight": 32}, UNKNOWN_FORMAT, "Unrecognised")


def test_export_json_matches_the_sheet_json_beside_it():
    from_json, from_manifest = load_sprite_sheet(HERO / "sheet.json"), load_sprite_sheet(HERO / "export.json")
    assert [f.rect for f in from_json.frames] == [f.rect for f in from_manifest.frames]
    assert from_json.animation().durations_ms == from_manifest.animation().durations_ms == (100.0,) * 8


def test_export_manifest_options_and_errors(tmp_path):
    data = json.loads((HERO / "export.json").read_text())
    data["settings"]["ends"] = True
    assert parse_export_manifest(data).animation().loop is False
    assert parse_export_manifest(data, loop=True).animation().loop is True
    assert parse_export_manifest(data, frame_rate=30).animation().frame_rate == 30
    assert parse_export_manifest(data, image="other.png").meta.image == "other.png"
    assert parse_export_manifest(data, pivot=(0.5, 1)).frame("hero_walk_00").pivot == psg.Point(0.5, 1)
    path = tmp_path / "export.json"
    path.write_text(json.dumps({**data, "animationName": "jump"}))
    assert load_sprite_sheet(path).animation_names == ("jump",)
    assert load_sprite_sheet(path).meta.image.endswith("sheet.png")
    for key, value, fragment in (("frameCount", 9, "frame_count (9) exceeds the 4×2 grid"), ("fps", 0, "fps: must be a number > 0"), ("columns", 2.5, "columns: must be an integer ≥ 1, got 2.5"), ("width", 0, "width: must be an integer ≥ 1"), ("rows", 0, "rows: must be an integer ≥ 1, got 0"), ("frameWidth", 0, "frameWidth: must be an integer ≥ 1")):
        with pytest.raises(SpriteSheetError) as info:
            parse_export_manifest({**data, key: value})
        assert fragment in str(info.value), (key, str(info.value))
    with pytest.raises(SpriteSheetError) as info:
        parse_export_manifest({k: v for k, v in data.items() if k != "fps"})
    assert "fps" in str(info.value)
    with pytest.raises(SpriteSheetError) as info:
        parse_export_manifest({k: v for k, v in data.items() if k != "width"})
    assert "width and height must be given together" in str(info.value)
    with pytest.raises(SpriteSheetError) as info:
        parse_export_manifest({**data, "frameRate": 1}, frame_rate=-1)
    assert info.value.code == INVALID_OPTION and "frame_rate" in str(info.value)


# ---- uniform grids


def test_grid_cells_and_names():
    sheet = parse_grid(columns=8, rows=2, cell_size=(32, 32))
    assert len(sheet) == 16 and sheet.frame_names[9] == "frame_09"
    assert sheet.frame("frame_09").rect == Rect(32, 32, 32, 32)
    assert sheet.animation().frame_rate == 10 and sheet.animation("default").loop
    assert (sheet.meta.image, sheet.meta.size) == ("sheet.png", Size(256, 64))
    ten = parse_grid(columns=4, rows=3, frame_count=10, frame_prefix="run_", spacing=2, offset=(1, 1), cell_size=(32, 32))
    assert [f.name for f in ten.frames] == [f"run_{i:02d}" for i in range(10)]  # the last row stays partly unused
    assert ten.frame("run_05").rect == Rect(1 + 34, 1 + 34, 32, 32) and ten.frame("run_00").rect == Rect(1, 1, 32, 32)
    assert parse_grid(columns=101, cell_size=(1, 1)).frame_names[-1] == "frame_100"  # three digits when needed


def test_grid_cells_derived_from_the_sheet_size():
    sheet = parse_grid(columns=2, size=(65, 32), frame_rate=12, loop=False, animation_name="hit", pivot=(0.5, 0))
    assert sheet.frame("frame_00").rect == Rect(0, 0, 32, 32) and sheet.frame("frame_01").rect == Rect(32, 0, 32, 32)
    assert sheet.frame("frame_00").pivot == psg.Point(0.5, 0)
    assert (sheet.animation("hit").frame_rate, sheet.animation("hit").loop) == (12, False)
    assert grid_from_png(ASSETS / "runner.png", columns=6, frame_prefix="ball_").frame("ball_03").rect == Rect(72, 0, 24, 32)
    runner = grid_from_png(ASSETS / "runner.png", columns=6, cell_size=(24, 32))
    assert runner.meta.size == Size(144, 32) and runner.meta.image == str(ASSETS / "runner.png")


@pytest.mark.parametrize(
    "options, fragment",
    [
        ({"columns": 4, "rows": 1, "frame_count": 5}, "frame_count (5) exceeds the 4×1 grid"),
        ({"columns": 4, "cell_size": (40, 32), "size": (128, 32)}, "does not fit inside the 128×32 sheet"),
        ({"columns": 0}, "columns: must be an integer ≥ 1, got 0"),
        ({"columns": 2}, "Give either the cell size"),
        ({"columns": 4, "size": (3, 3)}, "No room for 4×1 cells"),
        ({"columns": 2, "cell_size": (8,), "size": (16, 16)}, "cell_size: must be a (width, height) pair"),
        ({"columns": 2, "cell_size": (8, 8), "spacing": -1}, "spacing: must be an integer ≥ 0, got -1"),
        ({"columns": 2, "cell_size": (8, 8), "frame_rate": 0}, "frame_rate: must be a number > 0"),
        ({"columns": 2, "cell_size": (8, 8), "animation_name": ""}, "animation_name: must be a non-empty string"),
    ],
)
def test_bad_grid_options(options, fragment):
    with pytest.raises(SpriteSheetError) as info:
        parse_grid(**options)
    assert info.value.code == INVALID_OPTION and fragment in str(info.value), str(info.value)


# ---- PNG header


def _png(width, height, depth, color, interlace=0, body=b"\x00\x00\x00\x00"):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, interlace)) + chunk(b"IDAT", body) + chunk(b"IEND", b"")


def test_png_header_from_path_bytes_and_file():
    path = ASSETS / "runner.png"
    expected = psg.PngHeader(144, 32, 8, 6, 0)
    assert read_png_header(path) == expected and expected.has_alpha and not expected.interlaced
    assert read_png_header(path.read_bytes()) == expected
    with open(path, "rb") as file:
        assert read_png_header(file) == expected and file.tell() == 33  # only the header was read
    assert read_png_size(path.read_bytes()) == Size(144, 32)
    assert read_png_header(_png(4, 2, 4, 3)).color_type == 3  # a palette file
    assert read_png_header(_png(4, 2, 16, 6, 1)).interlaced


@pytest.mark.parametrize(
    "source, fragment",
    [
        (b"", "signature is missing"),
        (b"GIF89a" + b"\x00" * 40, "signature is missing"),
        (_png(4, 2, 8, 6)[:20], "signature is missing"),
        (b"\x89PNG\r\n\x1a\n" + b"\x00" * 25, "first chunk must be a 13-byte IHDR"),
        (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDx" + b"\x00" * 21, "first chunk must be a 13-byte IHDR"),
        (bytearray(_png(4, 2, 8, 6)[:29]) + b"\x00\x00\x00\x00", "checksum does not match"),
        (_png(0, 2, 8, 6), "width and height must be at least 1"),
        (_png(4, 2, 4, 2), "bit depth 4 is not allowed for colour type 2"),
        (_png(4, 2, 3, 6), "bit depth 3 is not allowed for colour type 6"),
        (42, "Expected a path, bytes or a binary file, got int"),
    ],
)
def test_files_that_are_not_png(source, fragment):
    with pytest.raises(SpriteSheetError) as info:
        read_png_header(source)
    assert info.value.code == INVALID_PNG and fragment in str(info.value), str(info.value)


def test_png_header_read_errors(tmp_path):
    missing = tmp_path / "nope.png"
    with pytest.raises(SpriteSheetError) as info:
        read_png_header(missing)
    assert info.value.code == INVALID_PNG and "Cannot read" in str(info.value)
    text_file = tmp_path / "sheet.png"
    text_file.write_text("not a png")
    with open(text_file, "r") as file, pytest.raises(SpriteSheetError) as info:
        read_png_header(file)
    assert "binary mode" in str(info.value)


# ---- ordering


def test_natural_order_compares_digit_runs_as_numbers():
    names = ["walk_10", "walk_2", "idle", "walk_1", "walk_01"]
    assert sorted(names, key=natural_key) == ["idle", "walk_1", "walk_01", "walk_2", "walk_10"]
    assert natural_key("a01") == natural_key("a1")  # same key, either order is fine


# ---- timing


def test_player_steps_frames_by_time():
    player = AnimationPlayer(grid(columns=10).animation())  # 100 ms per frame
    assert player.update(50) is False and player.index == 0 and player.progress == 0.5
    assert player.update(50) is True and player.index == 1 and player.progress == 0
    assert player.update(230) is True and player.index == 3
    assert player.update(1000) is False and player.index == 3  # exactly one loop later
    assert player.update(1700) is True and player.index == 0
    player.seek(950)
    assert player.index == 9 and player.frame.name == "frame_09"
    player.seek(1050)
    assert player.index == 0
    player.reset()
    assert player.index == 0 and not player.finished


def test_player_uses_each_frames_own_duration():
    player = AnimationPlayer(parse_sprite_sheet(ASSETS / "slime" / "slime.json").animation("idle"))
    assert player.update(119) is False and player.update(1) is True and player.index == 1
    assert player.update(420) is True and player.index == 3  # 120 + 150 → the 200 ms frame
    assert player.update(169) is True and player.index == 0  # its 200 ms end the loop


def test_one_off_animation_ends_on_its_last_frame():
    player = AnimationPlayer(grid(columns=3, loop=False).animation())
    assert player.update(250) is True and player.index == 2 and not player.finished
    assert player.update(49) is False and not player.finished
    assert player.update(1) is False and player.finished and player.index == 2 and player.progress == 0
    assert player.update(5000) is False and player.index == 2
    other = AnimationPlayer(grid(columns=1, loop=False).animation())
    assert other.update(100) is False and other.finished  # a single frame shows its duration, then ends
    looping = AnimationPlayer(grid(columns=3).animation())
    looping.seek(9_900)
    assert looping.index == 0 and not looping.finished


@pytest.mark.parametrize("bad", [-1, float("nan"), float("inf"), "1", None, True])
def test_player_rejects_impossible_time(bad):
    player = AnimationPlayer(grid(columns=3).animation())
    for call in (player.update, player.seek):
        with pytest.raises(SpriteSheetError) as info:
            call(bad)
        assert info.value.code == INVALID_OPTION


def test_player_copy_is_independent():
    player = AnimationPlayer(grid(columns=3).animation())
    player.update(250)
    clone = player.copy()
    assert clone.index == player.index == 2
    clone.update(50)
    assert (clone.index, player.index) == (0, 2)
    assert "frame 2" in repr(player)


def test_animation_validates_itself():
    with pytest.raises(SpriteSheetError):
        psg.Animation("empty", (), 10)
    with pytest.raises(SpriteSheetError):
        psg.Animation("rate", grid(columns=2).frames, 0)


# ---- files, and no Pygame anywhere above


def test_json_file_resolves_its_image_next_to_itself(tmp_path):
    assert load_sprite_sheet(HERO / "sheet.json").meta.image == str(HERO / "sheet.png")
    assert load_sprite_sheet(HERO / "export.json").meta.image == str(HERO / "sheet.png")
    assert load_sprite_sheet(HERO / "sheet.json", image="elsewhere.png").meta.image == "elsewhere.png"
    copy = tmp_path / "hero"
    copy.mkdir()
    (copy / "sheet.json").write_bytes(b"\xef\xbb\xbf" + (HERO / "sheet.json").read_bytes())  # a BOM is tolerated
    assert load_sprite_sheet(copy / "sheet.json").meta.image == str(copy / "sheet.png")
    with pytest.raises(SpriteSheetError) as info:
        load_sprite_sheet(tmp_path / "missing.json")
    assert info.value.code == "invalid-json" and "Cannot read" in str(info.value)
    with pytest.raises(SpriteSheetError) as info:
        load_sprite_sheet(ASSETS / "runner.png")
    assert info.value.code == "invalid-json"


def test_core_imports_and_parses_without_pygame():
    code = (
        "import builtins, sys\n"
        "real = builtins.__import__\n"
        "def blocked(name, *a, **k):\n"
        "    if name.split('.')[0] == 'pygame':\n"
        "        raise ImportError('pygame is not installed')\n"
        "    return real(name, *a, **k)\n"
        "builtins.__import__ = blocked\n"
        "import pygame_spritesheetgen as psg\n"
        "sheet = psg.parse_sprite_sheet('{\"frames\": {\"a\": {\"frame\": {\"x\": 0, \"y\": 0, \"w\": 3, \"h\": 4}}}}', image='a.png')\n"
        "assert sheet.frame('a').size == psg.Size(3, 4), sheet.frame('a').size\n"
        "assert 'pygame' not in sys.modules, 'the core imported pygame'\n"
        "print(psg.__version__)\n"
    )
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert run.stdout.strip() == psg.__version__
