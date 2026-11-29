"""The sea panel's grid and what is where on it, as data.

The panel opens with a click on the hook: the playing song as a line through
the phone's water, as on the strip, where the listener rewound to above it,
where they skipped to below it, the hook hanging from it; what the hook is;
the song buttons; Jump and Pin. hookjump.panel_view draws it; this module
decides what goes where, and is tested without a screen.

A wide, low grid that suits a laptop's screen: the song buttons, Jump and
Pin share one row at the foot, under what the hook is. The Windows app's
Panel.cs is to follow it, so the two panels look alike. Points, y downwards
from the panel's top left corner.
"""

from dataclasses import dataclass
from enum import Enum

from hookjump.chart import fraction
from hookjump.chart import ms_at as chart_ms_at
from hookjump.words import clock

WIDTH, PAD = 560.0, 20.0
FULL_HEIGHT, MESSAGE_HEIGHT = 346.0, 112.0

# The water and the line through it.
SEA_TOP, SEA_BOTTOM, LINE_Y, LINE_LEFT, LINE_RIGHT = 80.0, 194.0, 134.0, 30.0, 530.0
REACH = 18.0  # how far above or below the line a click still pins
TIMES_TOP = 197.0
# IBM Plex Mono is monospaced: each character is 0.6 of the size wide.
MARK_SIZE, LEAD_SIZE = 11.0, 12.0


class Part(Enum):
    """A part of the panel that takes a click or a key; NONE is the rest."""

    NONE = "none"
    LINE = "line"
    REMOVE_PIN = "remove_pin"
    PREVIOUS = "previous"
    PLAY_PAUSE = "play_pause"
    NEXT = "next"
    JUMP = "jump"
    PIN = "pin"


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height

    def contains(self, x: float, y: float) -> bool:
        return self.x <= x < self.right and self.y <= y < self.bottom


TITLE = Box(PAD, 12, WIDTH - 2 * PAD, 34)
ARTIST = Box(PAD, 46, WIDTH - 2 * PAD, 22)
HOOK_TIME = Box(PAD, 224, 62, 28)
HOOK_WORDS = Box(PAD + 64, 224, 220, 40)
REMOVE_PIN = Box(PAD + 64, 262, 84, 20)
ANSWER = Box(320, 226, WIDTH - 320 - PAD, 50)  # what a press did, beside the hook

# The foot: the song buttons, round, as on the phone, then Jump and Pin.
_ROW = 286.0
SONG_BUTTON, SONG_GAP = 40.0, 12.0
PREVIOUS = Box(PAD, _ROW + 2, SONG_BUTTON, SONG_BUTTON)
PLAY_PAUSE = Box(PAD + SONG_BUTTON + SONG_GAP, _ROW + 2, SONG_BUTTON, SONG_BUTTON)
NEXT = Box(PAD + 2 * (SONG_BUTTON + SONG_GAP), _ROW + 2, SONG_BUTTON, SONG_BUTTON)

_BUTTONS_LEFT = NEXT.right + 20
_HALF = (WIDTH - PAD - _BUTTONS_LEFT - 12) / 2
JUMP = Box(_BUTTONS_LEFT, _ROW, _HALF, 44)
PIN = Box(_BUTTONS_LEFT + _HALF + 12, _ROW, _HALF, 44)


class TimeKind(Enum):
    """What a time under the line is."""

    POINTER = "pointer"  # where a click would pin
    FLOAT = "float"  # where playback is
    START = "start"
    END = "end"
    MINUTE = "minute"


@dataclass(frozen=True)
class TimeMark:
    """A time written under the line, from left to right."""

    ms: int
    kind: TimeKind
    left: float
    right: float


# How big the panel is drawn: this share of its screen's usable height, so it
# looks the same on any screen; chosen on a 13.6-inch MacBook Air, where it is
# 420 x 259 points. Never so small that the times cannot be read, nor huge on
# a large display.
SCREEN_SHARE = 0.31
MIN_SCALE, MAX_SCALE = 0.7, 1.25


def scale_for(usable_height: float) -> float:
    """How much of its grid's size the panel is drawn at on this screen."""
    wanted = SCREEN_SHARE * usable_height / FULL_HEIGHT
    return min(MAX_SCALE, max(MIN_SCALE, wanted))


def height_for(has_chart: bool) -> float:
    """With nothing playing, the panel only says so, and is short."""
    return FULL_HEIGHT if has_chart else MESSAGE_HEIGHT


def x(ms: int, duration_ms: int) -> float:
    """Where a moment of the song is along the line."""
    return LINE_LEFT + (LINE_RIGHT - LINE_LEFT) * fraction(ms, duration_ms)


def ms_at(x_: float, duration_ms: int) -> int:
    """The moment under a point of the line, to the whole second."""
    return chart_ms_at((x_ - LINE_LEFT) / (LINE_RIGHT - LINE_LEFT), duration_ms)


def hit(x_: float, y: float, has_chart: bool, pinned: bool) -> Part:
    """What is under the pointer."""
    if not has_chart:
        return Part.NONE
    if LINE_LEFT - 6 <= x_ <= LINE_RIGHT + 6 and abs(y - LINE_Y) <= REACH:
        return Part.LINE
    if pinned and REMOVE_PIN.contains(x_, y):
        return Part.REMOVE_PIN
    songs = (
        (PREVIOUS, Part.PREVIOUS),
        (PLAY_PAUSE, Part.PLAY_PAUSE),
        (NEXT, Part.NEXT),
    )
    for box, part in songs:
        if _round(box, x_, y):
            return part
    if JUMP.contains(x_, y):
        return Part.JUMP
    if PIN.contains(x_, y):
        return Part.PIN
    return Part.NONE


def next_focus(current: Part, backwards: bool, has_chart: bool, pinned: bool) -> Part:
    """Where Tab (or Shift-Tab, backwards) goes next: through what can be
    pressed, round and round."""
    if not has_chart:
        return Part.NONE
    order = [Part.PREVIOUS, Part.PLAY_PAUSE, Part.NEXT, Part.JUMP, Part.PIN]
    if pinned:
        order.insert(0, Part.REMOVE_PIN)
    if current not in order:
        return order[-1] if backwards else order[0]
    step = -1 if backwards else 1
    return order[(order.index(current) + step) % len(order)]


def times(
    duration_ms: int, float_ms: int | None, pointer_ms: int | None
) -> list[TimeMark]:
    """The times written under the line. The pointer's time comes first while
    it is over the line, then where playback is, then the line's start and
    end, then the minutes; each makes way for those before it."""
    marks: list[TimeMark] = []

    def add(ms: int, kind: TimeKind) -> None:
        size = LEAD_SIZE if kind in (TimeKind.POINTER, TimeKind.FLOAT) else MARK_SIZE
        width = len(clock(ms)) * 0.6 * size
        if kind is TimeKind.START:
            left = LINE_LEFT
        elif kind is TimeKind.END:
            left = LINE_RIGHT - width
        else:
            left = min(
                max(x(ms, duration_ms) - width / 2, PAD / 2), WIDTH - PAD / 2 - width
            )
        gap = 8
        if any(left < m.right + gap and m.left < left + width + gap for m in marks):
            return
        marks.append(TimeMark(ms, kind, left, left + width))

    if pointer_ms is not None:
        add(pointer_ms, TimeKind.POINTER)
    if float_ms is not None:
        add(float_ms, TimeKind.FLOAT)
    add(0, TimeKind.START)
    add(duration_ms, TimeKind.END)
    for minute in range(60_000, duration_ms, 60_000):
        add(minute, TimeKind.MINUTE)
    return marks


def opens_on_click(now_ms: float, closed_at_ms: float) -> bool:
    """A click on the hook while the panel is open closes it first, and then
    reaches the hook too: that click must not open it again."""
    return now_ms - closed_at_ms > 300


def _round(box: Box, x_: float, y: float) -> bool:
    """Inside a round button: its corners take no click."""
    dx, dy = x_ - (box.x + box.width / 2), y - (box.y + box.height / 2)
    return dx * dx + dy * dy <= box.width * box.width / 4
