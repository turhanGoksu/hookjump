"""What the strip shows after ⌥F or ⌥D, where, and when: kept apart from drawing.

The strip is a small piece of the phone's sea just under the hook: the song,
its line, and one move. After a jump that landed, the float slides to the
hook; a new pin's hook comes down into the water; where there is nowhere to
go, the float shakes. The words say the rest. It comes in, plays its move,
waits to be read and goes, all in SECONDS.

The same strip as the Windows app's (Strip.cs, StripWindow.cs), so the two
look alike; drawing it is in hookjump.strip_view.
"""

import math
from dataclasses import dataclass

from hookjump.booth import Jumped, Pinned
from hookjump.playback import Landing
from hookjump.words import describe_jump, describe_pin

SECONDS = 2.6
_FADE_IN, _FADE_OUT = 0.15, 0.4
_MOVE_START, _MOVE_LENGTH = 0.1, 0.7
NO_SONG = "hookjump"  # the title when no song can be named

WIDTH, HEIGHT = 320.0, 108.0  # points
_GAP = 6.0  # between the menu bar and the strip
_MARGIN = 8.0  # kept from the screen's edges


@dataclass(frozen=True)
class Scene:
    """What one strip shows. None leaves the part out."""

    title: str
    duration_ms: int | None
    from_ms: int | None  # where the float starts: where playback was
    to_ms: int | None  # where the hook is: the jump's target, or the new pin
    moves: bool  # the float slides from from_ms to to_ms (a jump that landed)
    hook_drops: bool  # the hook comes down into the water (a new pin)
    words: str

    @property
    def has_line(self) -> bool:
        """A line can be drawn only for a song of known length."""
        return self.duration_ms is not None and self.duration_ms > 0


@dataclass(frozen=True)
class Frame:
    """One moment of the strip."""

    alpha: float  # how visible the strip is, 0 to 1
    float_ms: float | None  # where the float is on the line; None for none
    hook_ms: float | None  # where the hook is; None for none
    hook_depth: float  # how far the hook has come down: 0 above the water, 1 in place
    wiggle: float  # a sideways shake of the float, in points: nothing moved
    done: bool


def for_jump(jumped: Jumped) -> Scene:
    """What a jump shows. The float slides to the hook only when Spotify did
    move there; a jump that did not land shows the hook it aimed at, and the
    float shaking where playback still is."""
    song = jumped.reading
    result = jumped.result
    landing = jumped.landing
    return Scene(
        title=(song.title if song else None) or NO_SONG,
        duration_ms=song.duration_ms if song else None,
        from_ms=song.position_ms if song else None,
        to_ms=result.target_ms,
        moves=landing is Landing.LANDED,
        hook_drops=False,
        words=describe_jump(
            result.status.value, result.target_ms, landing.value if landing else None
        ),
    )


def for_pin(pinned: Pinned) -> Scene:
    """What a pin shows: the hook comes down where it was pinned; with nothing
    playing, only the words."""
    pin = pinned.pin
    if pin is None:
        return Scene(NO_SONG, None, None, None, False, False, describe_pin(None))
    song = pinned.reading
    return Scene(
        title=(song.title if song else None) or NO_SONG,
        duration_ms=song.duration_ms if song else None,
        from_ms=pin.at_ms,
        to_ms=pin.at_ms,
        moves=False,
        hook_drops=True,
        words=describe_pin(pin.at_ms, pin.typed),
    )


def at(scene: Scene, t: float, still: bool = False) -> Frame:
    """The strip ``t`` seconds after it was asked for. ``still``: with the Mac's
    Reduce motion on, everything is shown where it ends up, and only fades."""
    if t >= SECONDS:
        return Frame(0.0, None, None, 1.0, 0.0, True)
    alpha = min(1.0, t / _FADE_IN, (SECONDS - t) / _FADE_OUT)
    move = (
        1.0
        if still
        else _ease_out(min(1.0, max(0.0, (t - _MOVE_START) / _MOVE_LENGTH)))
    )

    float_ms: float | None = scene.from_ms
    if scene.moves and scene.from_ms is not None and scene.to_ms is not None:
        float_ms = scene.from_ms + (scene.to_ms - scene.from_ms) * move

    depth = move if scene.hook_drops else 1.0
    # Nowhere to go: the float shakes twice, as if to say no.
    wiggle = 0.0
    shaking = not scene.moves and not scene.hook_drops and not still
    if shaking and _MOVE_START <= t < _MOVE_START + _MOVE_LENGTH:
        wiggle = (
            3 * math.sin((t - _MOVE_START) / _MOVE_LENGTH * 4 * math.pi) * (1 - move)
        )
    line = scene.has_line
    return Frame(
        alpha,
        float_ms if line else None,
        scene.to_ms if line else None,
        depth,
        wiggle,
        False,
    )


def place(
    hook_right: float, screen_left: float, screen_right: float, below_menu_bar: float
) -> tuple[float, float]:
    """Where the strip's lower left corner goes, in macOS screen points (y
    upwards): just under the menu bar, its right edge under the hook's right
    edge, and kept on the screen."""
    x = min(hook_right, screen_right - _MARGIN) - WIDTH
    x = max(x, screen_left + _MARGIN)
    return x, below_menu_bar - _GAP - HEIGHT


def _ease_out(x: float) -> float:
    return 1 - (1 - x) ** 3
