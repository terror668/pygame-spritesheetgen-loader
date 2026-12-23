"""Shared setup: Pygame runs headless in tests and examples."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "examples" / "assets"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


placeholders = _load("placeholders", ROOT / "examples" / "placeholders.py")


@pytest.fixture(scope="session")
def pygame_mod():
    return pytest.importorskip("pygame")


@pytest.fixture()
def display(pygame_mod):
    pygame_mod.init()
    pygame_mod.display.set_mode((8, 8))
    yield pygame_mod
    pygame_mod.display.quit()
