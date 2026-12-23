"""The Pygame adapter: slicing ``Surface`` objects and playing them."""

from __future__ import annotations

import io
import json

import pytest

pytest.importorskip("pygame", reason="the Pygame adapter needs Pygame")  # the core tests run without it

from pygame_spritesheetgen import MISSING_IMAGE, NOT_FOUND, OUTSIDE_IMAGE, Size, SpriteSheetError  # noqa: E402
from pygame_spritesheetgen.sheet_loader import SpriteSheetLoader  # noqa: E402
from pygame_spritesheetgen.sprites import AnimatedSprite

from .conftest import ASSETS, placeholders

HERO = ASSETS / "hero_walk"
ATLAS = ASSETS / "packed"


def code_of(call, *args, **kwargs):
    with pytest.raises(SpriteSheetError) as info:
        call(*args, **kwargs)
    return info.value.code


def test_load_json_and_slice_views(pygame_mod, display):
    loader = SpriteSheetLoader.load(HERO / "sheet.json")
    assert loader.surface.get_size() == (128, 64) and loader.surface.get_bitsize() == 32  # converted for a window
    frame = loader.frame("hero_walk_02")
    assert frame.get_size() == (32, 32) and frame.get_parent() is loader.surface  # a view: nothing is copied
    assert frame.get_at((16, 9)) == (250, 210, 140, 255)  # the head
    assert frame.get_at((2, 20))[3] == 0  # transparent background stays transparent
    assert loader.frame_at(-1).get_size() == loader.frame("hero_walk_07").get_size()
    assert loader.frame_at(4).get_offset() == (0, 32)
    assert len(loader.frames()) == 8 and [f.get_size() for f in loader.frames()] == [(32, 32)] * 8
    assert loader.anchor("hero_walk_00") == (16.0, 32.0)  # pivot (0.5, 1): the feet
    assert loader.anchor("hero_walk_00", pad=True) == (16.0, 32.0)
    assert code_of(loader.frame, "nope") == NOT_FOUND and code_of(loader.frames, "nope") == NOT_FOUND
    assert repr(loader).startswith("<SpriteSheetLoader 8 frames")


def test_copies_are_surfaces_of_their_own(pygame_mod):
    loader = SpriteSheetLoader.load(HERO / "export.json")  # export.json names sheet.png next to it
    view = loader.frame("hero_walk_00")
    assert view.get_parent() is loader.surface and loader.surface.get_bitsize() == 32
    own = loader.frame("hero_walk_00", copy=True)
    assert own.get_parent() is None and pygame_mod.image.tobytes(own, "RGBA") == pygame_mod.image.tobytes(view, "RGBA")
    assert loader.frame("hero_walk_00").get_at((16, 9)) == (250, 210, 140, 255)
    copying = SpriteSheetLoader(loader.sheet, loader.surface, copy=True)
    assert copying.frames()[0].get_parent() is None


def test_rotated_frame_is_turned_upright(pygame_mod, display):
    loader = SpriteSheetLoader.load(ATLAS / "atlas.json")
    bar = loader.frame("bar.png")
    assert bar.get_size() == (30, 6)
    left, right = bar.get_at((0, 3)), bar.get_at((29, 3))
    assert left[0] > 220 and left[2] < 40 and right[2] > 200 and right[0] < 40  # red end left, blue end right
    assert loader.surface.subsurface((42, 0, 6, 30)).get_size() == (6, 30)  # on its side in the sheet


def test_trimmed_frame_and_padding(pygame_mod, display):
    loader = SpriteSheetLoader.load(ATLAS / "atlas.json")
    tri = loader.frame("tri.png")
    assert tri.get_size() == (20, 11) and tri.get_at((10, 3)) == (50, 200, 90, 255) and tri.get_at((0, 0))[3] == 0
    padded = loader.frame("tri.png", pad=True)
    assert padded.get_size() == (20, 20) and padded.get_flags() & pygame_mod.SRCALPHA
    assert padded.get_at((10, 3)) == (50, 200, 90, 255) and padded.get_at((10, 15))[3] == 0
    assert loader.frame("box.png", pad=True).get_size() == (16, 16)  # never trimmed: padding changes nothing
    bar = loader.frame("bar.png", pad=True)  # rotated and trimmed: turned, then put back
    assert bar.get_size() == (30, 10) and bar.get_at((0, 0))[3] == 0 and bar.get_at((0, 2))[0] > 220 and bar.get_at((29, 7))[2] > 200
    assert [f.get_size() for f in loader.frames("all", pad=True)] == [(16, 16), (20, 20), (30, 10), (8, 8)]


def test_semi_transparent_pixels_keep_their_alpha(pygame_mod, display):
    loader = SpriteSheetLoader.load(ATLAS / "atlas.json")
    dot = loader.frame("dot_half.png")
    assert dot.get_flags() & pygame_mod.SRCALPHA and dot.get_at((4, 4)) == (255, 255, 255, 128)
    assert loader.frame("dot_half.png", pad=True).get_at((4, 4)) == (255, 255, 255, 128)


def test_grid_over_a_png_and_over_a_surface(pygame_mod):
    loader = SpriteSheetLoader.from_grid(ASSETS / "runner.png", 6, frame_rate=12, animation_name="roll", frame_prefix="ball_")
    assert loader.sheet.frame_names == tuple(f"ball_{i:02d}" for i in range(6)) and loader.sheet.meta.size == Size(144, 32)
    assert loader.frame("ball_03").get_size() == (24, 32)
    assert loader.frame("ball_03").get_at((12, 28 - 12)) == (250, 170, 40, 255)  # the ball at its highest point
    assert loader.frames("roll")[0].get_at((12, 28)) == (250, 170, 40, 255)
    surface = pygame_mod.Surface((96, 64), pygame_mod.SRCALPHA)
    surface.fill((10, 200, 10, 255), (24, 0, 24, 32))
    from_surface = SpriteSheetLoader.from_grid(surface, 4, rows=2, pivot=(0.5, 1))
    assert len(from_surface) == 8 and from_surface.frame_at(1).get_at((12, 16)) == (10, 200, 10, 255)
    assert from_surface.anchor("frame_01") == (12.0, 32.0) and from_surface.sheet.meta.image is None
    spaced = SpriteSheetLoader.from_grid(ASSETS / "runner.png", 3, spacing=(24, 0), cell_size=(24, 32))
    assert spaced.sheet.frame("frame_01").rect.as_tuple() == (48, 0, 24, 32)


def test_image_must_match_the_json(pygame_mod):
    data = json.loads((HERO / "sheet.json").read_text())
    with pytest.raises(SpriteSheetError) as info:
        SpriteSheetLoader.load(HERO / "sheet.json", image=str(ATLAS / "atlas.png"))
    assert info.value.code == OUTSIDE_IMAGE and "describes a 128×64 sheet" in str(info.value) and "is 96×40" in str(info.value)
    sheet = __import__("pygame_spritesheetgen").parse_texture_packer(data, image=str(HERO / "sheet.png"))
    with pytest.raises(SpriteSheetError) as info:
        SpriteSheetLoader(sheet, pygame_mod.Surface((10, 10)))
    assert info.value.code == OUTSIDE_IMAGE and "is 10×10" in str(info.value)
    data["meta"]["size"] = {"w": 10, "h": 10}
    data["frames"]["hero_walk_00"]["frame"] = {"x": 120, "y": 60, "w": 32, "h": 32}
    with pytest.raises(SpriteSheetError) as info:
        parse = __import__("pygame_spritesheetgen").parse_texture_packer(data, image=str(HERO / "sheet.png"))
    assert info.value.code == "invalid-sheet" and 'Frame "hero_walk_00"' in str(info.value) and "extends outside the 10×10 sheet" in str(info.value)
    assert code_of(SpriteSheetLoader.load, HERO / "sheet.json", image=str(ASSETS / "nope.png")) == MISSING_IMAGE
    assert code_of(SpriteSheetLoader.load, ATLAS / "atlas.json", image=42) == "invalid-option"


def test_loads_headless_without_a_window(pygame_mod):
    pygame_mod.display.quit()  # no video mode: converting is impossible, loading is not
    loader = SpriteSheetLoader.load(HERO / "sheet.json")
    assert loader.surface.get_flags() & pygame_mod.SRCALPHA and loader.frame("hero_walk_00").get_at((16, 9)) == (250, 210, 140, 255)


def test_animated_sprite_follows_the_clock(pygame_mod, display):
    sprite = AnimatedSprite(SpriteSheetLoader.load(HERO / "sheet.json"))  # 10 fps
    assert sprite.image.get_size() == (32, 32) and sprite.index == 0 and sprite.animation.name == "hero_walk"
    sprite.rect.midbottom = (100, 200)
    assert sprite.anchor == (16.0, 32.0)
    sprite.update(0.09)
    assert sprite.index == 0
    sprite.update(0.02)
    assert sprite.index == 1 and sprite.rect.midbottom == (100, 200)  # same size, same anchor: no drift
    sprite.advance(350)
    assert sprite.index == 4
    sprite.pause()
    sprite.update(1)
    assert sprite.index == 4
    sprite.play()
    sprite.update(0.1)
    assert sprite.index == 5
    sprite.stop()
    assert sprite.index == 0 and not sprite.playing
    sprite.update(10)
    assert sprite.index == 0


def test_animated_sprite_switches_animations_and_ends_one_offs(pygame_mod, display, tmp_path):
    loader = SpriteSheetLoader.load(ATLAS / "atlas.json")
    sprite = AnimatedSprite(loader, "flash", pad=True)
    assert sprite.image.get_size() == (16, 16) and sprite.anchor == (8.0, 16.0)
    sprite.rect.midbottom = (50, 60)
    sprite.update(0.1)
    assert sprite.index == 1 and sprite.rect.topleft == (42, 44)  # the next frame has no pivot: the corner stays
    sprite.play("all", restart=True)
    assert sprite.index == 0 and sprite.animation.name == "all" and len(sprite._images) == 4
    sprite.update(0.1)
    assert sprite.index == 1 and sprite.image.get_size() == (20, 20)
    with pytest.raises(SpriteSheetError) as info:
        sprite.play("nope")
    assert info.value.code == NOT_FOUND
    data = json.loads((HERO / "export.json").read_text())
    data["settings"]["ends"] = True
    (tmp_path / "export.json").write_text(json.dumps(data))
    (tmp_path / "sheet.png").write_bytes((HERO / "sheet.png").read_bytes())
    jump = AnimatedSprite(SpriteSheetLoader.load(tmp_path / "export.json"), copy=True)
    jump.update(0.7)
    assert jump.index == 7 and not jump.finished
    jump.update(0.1)
    assert jump.finished and jump.index == 7
    jump.update(5)
    assert jump.index == 7
    jump.play(restart=True)
    assert jump.index == 0 and not jump.finished


def test_sprites_work_in_a_group(pygame_mod):
    group = pygame_mod.sprite.Group(AnimatedSprite(SpriteSheetLoader.from_grid(ASSETS / "runner.png", 6, frame_rate=50)))
    group.update(0.06)
    assert group.sprites()[0].index == 3
