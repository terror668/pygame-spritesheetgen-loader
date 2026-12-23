"""The package as shipped: metadata, README claims, examples that run."""

from __future__ import annotations

import io
import re
import subprocess
import sys
from pathlib import Path

import pytest

import pygame_spritesheetgen as psg

from .conftest import ASSETS, ROOT, placeholders

README = (ROOT / "README.md").read_text(encoding="utf-8")
SOURCE = list((ROOT / "src" / "pygame_spritesheetgen").glob("*.py"))


def test_metadata_is_complete():
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert f'version = "{psg.__version__}"' in pyproject
    assert 'license = "MIT"' in pyproject and 'requires-python = ">=3.10"' in pyproject
    assert (ROOT / "src" / "pygame_spritesheetgen" / "py.typed").is_file()
    assert (ROOT / "LICENSE").read_text().startswith("MIT License")
    assert psg.__version__ in (ROOT / "CHANGELOG.md").read_text()


def test_readme_names_the_site_once_up_front_and_nowhere_else():
    assert README.count("spritesheetgen.com") == 2  # the home page and the sheet cutter, side by side
    intro = README.split("\n\n")[1]
    assert "spritesheetgen.com" in intro and "/sprite-sheet-cutter/" in intro
    assert "spritesheetgen.com" not in README.replace(intro, "")


def test_readme_quick_start_is_the_documented_api():
    for name in ("SpriteSheetLoader.load", "AnimatedSprite", "from_grid", "pad=True", "parse_sprite_sheet", "load_sprite_sheet", "SpriteSheetError", "code"):
        assert name in README, name


@pytest.mark.parametrize("forbidden", [r"\burllib\b", r"\brequests\b", r"http\.client", r"\bsocket\b", r"\bsubprocess\b", r"/Users/", r"/home/", r"[A-Z]:\\\\", r"https?://(?!github\.com/terror668)"])
def test_source_neither_reaches_the_network_nor_hardcodes_paths(forbidden):
    for path in SOURCE:
        code = path.read_text(encoding="utf-8")
        code = re.sub(r'^\s*#.*$', "", code, flags=re.M)  # comments may cite a URL
        assert not re.search(forbidden, code), f"{path.name}: {forbidden}"


def test_public_api_matches_the_docs():
    assert sorted(psg.__all__) == sorted(set(psg.__all__))
    for name in psg.__all__:
        if name in ("SpriteSheetLoader", "AnimatedSprite"):
            pytest.importorskip("pygame")  # the two names that import Pygame on first use
        assert getattr(psg, name) is not None, name
    assert "SpriteSheetLoader" in dir(psg) and "AnimatedSprite" in dir(psg)
    assert psg.CODES == {"invalid-json", "unknown-format", "invalid-sheet", "invalid-option", "invalid-png", "missing-image", "not-found", "outside-image"}
    with pytest.raises(AttributeError):
        psg.not_a_thing


def test_assets_are_what_the_generator_draws(pygame_mod):
    pytest.importorskip("pygame")
    built = placeholders.build()
    on_disk = {path.relative_to(ASSETS).as_posix(): path for path in ASSETS.rglob("*.*")}  # one separator on every OS
    assert set(built) == set(on_disk)
    for name, data in built.items():
        if name.endswith(".png"):
            fresh, shipped = pygame_mod.image.load(io.BytesIO(data)), pygame_mod.image.load(on_disk[name])
            assert (fresh.get_size(), pygame_mod.image.tostring(fresh, "RGBA")) == (shipped.get_size(), pygame_mod.image.tostring(shipped, "RGBA")), name
        else:
            assert on_disk[name].read_bytes() == data, name


def test_demo_runs_headless():
    pytest.importorskip("pygame")
    run = subprocess.run([sys.executable, str(ROOT / "examples" / "demo.py"), "--headless", "3"], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    lines = [line for line in run.stdout.splitlines() if "hero_walk[" in line]
    assert len(lines) == 3 and lines[0].startswith("hero_walk[1]") and "hero_walk[3]" in lines[2]
    generator = subprocess.run([sys.executable, str(ROOT / "examples" / "placeholders.py")], capture_output=True, text=True, timeout=60)
    assert generator.returncode == 0 and generator.stdout.count("sheet.png") == 1
