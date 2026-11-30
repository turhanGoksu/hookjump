"""The sea panel's motions, as data: slow and calm, as on the phone.

A new pin is cast: the hook flies in over the water, splashes in at the
surface and sinks to its second. A removed pin is reeled in: the hook rises
to the surface and flies off. While the song plays, the sea moves with its
own clock: the current bends the line, the float bobs and tilts. After a seek
or a jump, the float glides to its new place on a soft spring.

The Windows app's PanelMotion.cs, with the phone's timings, so all three move
alike; hookjump.panel_view draws it. Nothing here moves with the Mac's Reduce
motion on: the caller passes ``motion=False``.
"""

import math
from dataclasses import dataclass

from hookjump.chart import Chart
from hookjump.panel import LINE_LEFT, LINE_RIGHT


@dataclass(frozen=True)
class HookWords:
    """What the hook is, as the panel shows it: what a cast or a reel changes."""

    title: str
    ms: int | None
    pinned: bool
    label: str
    detail: str

    @staticmethod
    def of(chart: Chart) -> "HookWords":
        return HookWords(
            chart.title,
            chart.hook_ms,
            chart.pinned,
            chart.hook_label,
            chart.hook_detail,
        )


@dataclass(frozen=True)
class HookFrame:
    """Where a cast or a reel is at one moment. Fractions run from 0 to 1;
    None leaves the part out."""

    flight: float | None  # the hook in the air: 0 far up to the right, 1 at the surface
    depth: float | None  # the hook in the water: 0 at the surface, 1 in its place
    splash: float | None  # the ring where the hook meets the surface, spreading
    words: float  # how visible the new words are
    old_words: float  # how visible the words from before are


CAST_SECONDS, REEL_SECONDS, RIPPLE_SECONDS = 1.3, 1.2, 1.1
_FLIGHT_PART, _SPLASH_PART, _RISE_PART = 0.27, 0.12, 0.55


@dataclass(frozen=True)
class HookChange:
    cast: bool  # a new pin; False: a removed one, reeled in
    before: HookWords

    @property
    def seconds(self) -> float:
        return CAST_SECONDS if self.cast else REEL_SECONDS

    @staticmethod
    def of(
        before: HookWords | None, after: HookWords, motion: bool
    ) -> "HookChange | None":
        """The change from one chart's hook to the next, or None when nothing
        moves: no motion wanted, another song, or a hook that is not a pin."""
        if not motion or before is None or before.title != after.title:
            return None
        if after.pinned and after.ms is not None and after.ms != before.ms:
            return HookChange(True, before)
        if before.pinned and not after.pinned and before.ms is not None:
            return HookChange(False, before)
        return None

    def at(self, seconds: float) -> HookFrame:
        """The cast or the reel ``seconds`` after it began."""
        p = min(1.0, max(0.0, seconds / self.seconds))
        # The old words fade out as it starts; the new ones come once it is done.
        words = min(1.0, max(0.0, (p - 0.85) / 0.15))
        old = 1 - p / 0.15 if p < 0.15 else 0.0
        if self.cast:
            if p < _FLIGHT_PART:
                return HookFrame(p / _FLIGHT_PART, None, None, words, old)
            t = (p - _FLIGHT_PART) / (1 - _FLIGHT_PART)
            splash = None
            if p < _FLIGHT_PART + _SPLASH_PART:
                splash = (p - _FLIGHT_PART) / _SPLASH_PART
            return HookFrame(None, 1 - (1 - t) ** 3, splash, words, old)
        if p < _RISE_PART:
            return HookFrame(None, 1 - (p / _RISE_PART) ** 3, None, words, old)
        up = (p - _RISE_PART) / _SPLASH_PART if p < _RISE_PART + _SPLASH_PART else None
        return HookFrame(1 - (p - _RISE_PART) / (1 - _RISE_PART), None, up, words, old)


class SeaClock:
    """The sea's own clock: it runs only while the song plays and motion is
    wanted, so a paused song stops the water where it is."""

    def __init__(self) -> None:
        self.ms = 0

    def advance(self, elapsed_ms: int, playing: bool, motion: bool) -> None:
        if playing and motion and elapsed_ms > 0:
            self.ms += elapsed_ms

    def cycle(self, period_ms: int) -> float:
        """Where the clock is in a cycle of this length, from 0 to 1."""
        return (self.ms % period_ms) / period_ms


def line_sway(sea: SeaClock, x: float) -> float:
    """How far the current bends the line at a point along it, in points:
    none at its two ends, most in the middle."""
    along = min(1.0, max(0.0, (x - LINE_LEFT) / (LINE_RIGHT - LINE_LEFT)))
    return math.sin(2 * math.pi * sea.cycle(11_000)) * 5 * math.sin(math.pi * along)


def bob(sea: SeaClock) -> float:
    """The float bobs up and down while the song plays, in points."""
    return math.sin(2 * math.pi * sea.cycle(2_600)) * 1.6


def tilt(sea: SeaClock) -> float:
    """And tilts a little, just after each bob, in degrees."""
    return math.sin(2 * math.pi * sea.cycle(2_600) + 0.6) * 4


# After a seek or a jump, the float glides to its new place instead of
# leaping; along normal playback it simply follows. A soft spring, as on the
# phone: it settles in under a second, overshooting a little.
_STIFFNESS, _DAMPING = 50.0, 0.85
_NATURAL = math.sqrt(_STIFFNESS)
_DAMPED = _NATURAL * math.sqrt(1 - _DAMPING * _DAMPING)
LEAP = 4.0  # a move between two frames this large, in points, is a seek


def glide_offset(start: float, seconds: float) -> float:
    """How far a float that started ``start`` points from its place still is."""
    if seconds <= 0:
        return start
    decay = math.exp(-_DAMPING * _NATURAL * seconds)
    turn = _DAMPED * seconds
    return (
        start
        * decay
        * (math.cos(turn) + _DAMPING * _NATURAL / _DAMPED * math.sin(turn))
    )


def glide_settled(start: float, seconds: float) -> bool:
    """Less than a third of a point to go, and no more moving to see."""
    envelope = 1 + _DAMPING * _NATURAL / _DAMPED
    return abs(start) * math.exp(-_DAMPING * _NATURAL * seconds) * envelope < 0.3
