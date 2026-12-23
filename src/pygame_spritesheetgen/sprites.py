"""A ``pygame.sprite.Sprite`` whose image follows one of the sheet's animations."""

from __future__ import annotations

import pygame

from .error import INVALID_OPTION, SpriteSheetError
from .model import Animation
from .player import AnimationPlayer
from .sheet_loader import SpriteSheetLoader


class AnimatedSprite(pygame.sprite.Sprite):
    """Plays an animation of a :class:`SpriteSheetLoader` as a regular Pygame sprite.

        hero = AnimatedSprite(loader, "walk")      # first animation by default
        hero.rect.midbottom = (200, 240)
        hero.update(clock.tick() / 1000)           # each frame: seconds, not milliseconds

    ``update(dt)`` takes the time passed in **seconds**, the unit ``clock.tick()``
    divided by 1000 yields. With ``pad=True`` trimmed frames are padded to their
    original size, which keeps ``rect`` stable; frames that carry a pivot keep the
    pivot in place when the image changes.
    """

    def __init__(self, loader: SpriteSheetLoader, animation: str | None = None, *, pad: bool = False, copy: bool | None = None) -> None:
        super().__init__()
        #: The loader the images come from.
        self.loader = loader
        self._pad, self._copy = pad, copy
        self._images: list[pygame.Surface] = []
        self._anchors: list[tuple[float, float] | None] = []
        self._player: AnimationPlayer | None = None
        self._anchor: tuple[float, float] | None = None
        #: Whether ``update`` advances the animation.
        self.playing = True
        self.animation = None
        self.image = pygame.Surface((0, 0))
        self.rect = self.image.get_rect()
        self.play(animation)

    @property
    def animation(self) -> Animation | None:
        """The animation being played."""
        return self._animation

    @animation.setter
    def animation(self, value: Animation | None) -> None:
        self._animation = value

    def play(self, animation: str | None = None, *, restart: bool = False) -> None:
        """Starts (or resumes) playing; ``animation`` switches to another one by name."""
        if self._player is None or (animation is not None and animation != self.animation.name):
            self._animation = self.loader.sheet.animation(animation)
            self._player = AnimationPlayer(self._animation)
            self._images = self.loader.frames(self._animation, pad=self._pad, copy=self._copy)
            self._anchors = [frame.anchor(self._pad) for frame in self._animation.frames]
            self._show(0)
        elif restart:
            self._player.reset()
            self._show(0)
        self.playing = True

    def pause(self) -> None:
        """Stops advancing; ``play()`` continues from the current frame."""
        self.playing = False

    def stop(self) -> None:
        """Stops advancing and rewinds to the first frame."""
        self.playing = False
        self._player.reset()
        self._show(0)

    @property
    def finished(self) -> bool:
        """True once a non-looping animation has run to its end."""
        return self._player.finished

    @property
    def index(self) -> int:
        """Index of the frame shown, into ``animation.frames``."""
        return self._player.index

    @property
    def anchor(self) -> tuple[float, float] | None:
        """The pivot of the current frame in pixels from its top-left; ``None`` without a pivot."""
        return self._anchor

    def update(self, dt: float, *args) -> None:
        """Advances by ``dt`` seconds; call it once per frame with ``clock.tick() / 1000``."""
        self.advance(dt * 1000)

    def advance(self, dt_ms: float) -> None:
        """Advances by ``dt_ms`` milliseconds."""
        if self.playing and self._player.update(dt_ms):
            self._show(self._player.index)

    def _show(self, index: int) -> None:
        old, old_anchor = getattr(self, "rect", None), self._anchor
        new_anchor = self._anchors[index]
        self.image = self._images[index]
        self.rect = self.image.get_rect()
        if old is not None:
            if old_anchor is not None and new_anchor is not None:  # keep the pivot where it is
                self.rect.topleft = (round(old.left + old_anchor[0] - new_anchor[0]), round(old.top + old_anchor[1] - new_anchor[1]))
            else:
                self.rect.topleft = old.topleft
        self._anchor = new_anchor


__all__ = ["AnimatedSprite"]
