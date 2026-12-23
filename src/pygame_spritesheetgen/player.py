"""Playing an animation's timing: which frame is due, and for how long."""

from __future__ import annotations

import copy
import math

from .error import INVALID_OPTION, SpriteSheetError
from .model import Animation, Frame


class AnimationPlayer:
    """Steps through an :class:`Animation` with the passage of time.

    The player keeps no images, so it runs wherever the animation's timing is
    needed, Pygame or not::

        player = sheet.animation("walk").player()
        player.update(16.7)          # advance by 16.7 ms
        player.frame.name            # the frame to draw now

    Time is given in milliseconds. ``loop=False`` animations end on their last
    frame and set ``finished``.
    """

    #: Index of the frame to draw, into ``animation.frames``.
    index: int

    #: True once a non-looping animation has run to its end.
    finished: bool

    def __init__(self, animation: Animation) -> None:
        self.animation = animation
        self._durations = animation.durations_ms
        self.reset()

    def reset(self) -> None:
        """Back to the first frame, ready to play again."""
        self.index = 0
        self.finished = False
        self._spent = 0.0  # time already shown of the current frame, in ms

    @property
    def frame(self) -> Frame:
        """The frame to draw now."""
        return self.animation.frames[self.index]

    @property
    def progress(self) -> float:
        """How far the current frame is through its own duration, from 0 to 1."""
        return 0.0 if self.finished else self._spent / self._durations[self.index]

    def update(self, dt_ms: float) -> bool:
        """Advances by ``dt_ms``. Returns True when the frame to draw changed.

        One call can step through several frames, or several loops. A call on a
        finished animation does nothing.
        """
        if isinstance(dt_ms, bool) or not isinstance(dt_ms, (int, float)) or not math.isfinite(dt_ms) or dt_ms < 0:
            raise SpriteSheetError(INVALID_OPTION, f"dt_ms: must be a finite number ≥ 0, got {dt_ms!r}")
        first = self.index
        if self.finished or dt_ms == 0:
            return False
        durations = self._durations
        last = len(durations) - 1
        spent = self._spent + dt_ms
        while True:
            current = durations[self.index]
            if spent < current:
                self._spent = spent
                break
            spent -= current
            if self.index < last:
                self.index += 1
            elif self.animation.loop:
                self.index = 0
            else:  # a one-off move ends on its last frame
                self.finished = True
                self._spent = 0.0
                break
        return self.index != first

    def seek(self, time_ms: float) -> None:
        """Jumps to the frame shown ``time_ms`` after the animation started.

        A looping animation wraps around; a non-looping one that has run out
        ends on its last frame, ``finished`` set.
        """
        if isinstance(time_ms, bool) or not isinstance(time_ms, (int, float)) or not math.isfinite(time_ms) or time_ms < 0:
            raise SpriteSheetError(INVALID_OPTION, f"time_ms: must be a finite number ≥ 0, got {time_ms!r}")
        durations = self._durations
        last = len(durations) - 1
        if self.animation.loop:
            time_ms %= sum(durations)
        if not self.animation.loop and time_ms >= sum(durations):
            self.index, self._spent, self.finished = last, 0.0, True
            return
        index = 0
        while time_ms >= durations[index] and index < last:
            time_ms -= durations[index]
            index += 1
        self.index, self._spent, self.finished = index, float(time_ms), False

    def copy(self) -> "AnimationPlayer":
        """An independent player at the same position."""
        return copy.copy(self)

    def __repr__(self) -> str:
        state = "finished" if self.finished else f"{self.progress:.0%} into frame"
        return f"<AnimationPlayer {self.animation.name!r} frame {self.index} of {len(self.animation.frames)}, {state}>"


__all__ = ["AnimationPlayer"]
