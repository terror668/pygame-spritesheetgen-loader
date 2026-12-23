"""Headless smoke test of the three ways to load a sheet.

    python examples/demo.py --headless 3   # no window: step the animations and print what is drawn
    python examples/demo.py                # opens a small window (Esc closes it)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ASSETS = Path(__file__).resolve().parent / "assets"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--headless", type=int, default=0, metavar="N", help="step the animations N times without opening a window")
    args = parser.parse_args()

    import pygame

    from pygame_spritesheetgen import AnimatedSprite, SpriteSheetLoader

    headless = args.headless > 0
    pygame.init()
    screen = pygame.display.set_mode((420, 150)) if not headless else None
    hero = AnimatedSprite(SpriteSheetLoader.load(ASSETS / "hero_walk" / "sheet.json"))
    slime = AnimatedSprite(SpriteSheetLoader.load(ASSETS / "slime" / "slime.json"), "bounce")
    ball = AnimatedSprite(SpriteSheetLoader.from_grid(ASSETS / "runner.png", 6, frame_rate=12, animation_name="roll"), "roll")
    flash = AnimatedSprite(SpriteSheetLoader.load(ASSETS / "packed" / "atlas.json"), "all", pad=True)
    for sprite, x in ((hero, 30), (slime, 110), (ball, 180), (flash, 260)):
        sprite.rect.topleft = (x, 100)
    group = pygame.sprite.Group(hero, slime, ball, flash)

    steps = args.headless if headless else None
    clock = pygame.time.Clock()
    while steps is None or steps > 0:
        dt = clock.tick(60) / 1000 if not headless else 0.1
        if not headless:
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    return 0
        group.update(dt)
        if headless:
            steps -= 1
            print(" ".join(f"{s.animation.name}[{s.index}] {s.image.get_size()[0]}x{s.image.get_size()[1]}" for s in group))
        else:
            screen.fill((24, 28, 36))
            group.draw(screen)
            pygame.display.flip()
    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
