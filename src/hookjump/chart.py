"""The playing song as plain data for a drawing: the sea panel's line.

The counterpart of the phone's Chart.kt and the Windows app's Chart.cs: where
playback is, where the jump goes, where the listener rewound to and skipped
to, and what the hook is. Drawing it is in hookjump.panel_view; this module
only decides what goes where.
"""

from dataclasses import dataclass

from hookjump.adapters.turntable import Reading
from hookjump.core.models import Favorite, Pin, SeekEvent


@dataclass(frozen=True)
class Chart:
    title: str
    artist: str | None
    duration_ms: int
    position_ms: int | None  # where playback was at position_at_ms
    position_at_ms: int  # Unix milliseconds
    playing: bool
    hook_ms: int | None  # the pin or the learned spot, before any lead-in
    pinned: bool  # the hook is a pin, which the listener can remove
    hook_label: str  # what the hook is, or what to do when there is none
    hook_detail: str
    rewinds: tuple[int, ...]  # where the listener rewound to
    skips: tuple[int, ...]  # where they skipped forward to
    ignored: bool = False  # the listener chose not to track this song
    learning_paused: bool = False  # nothing is being learned from any song

    def now_at(self, clock_ms: int) -> int | None:
        """Where playback is at ``clock_ms``, moving on while it plays."""
        if self.position_ms is None:
            return None
        if not self.playing or clock_ms <= self.position_at_ms:
            return self.position_ms
        return min(self.duration_ms, self.position_ms + clock_ms - self.position_at_ms)


def chart_for(
    reading: Reading | None,
    read_at_ms: int,
    pin: Pin | None,
    favorite: Favorite | None,
    seeks: list[SeekEvent],
    ignored: bool = False,
    learning_paused: bool = False,
) -> Chart | None:
    """None when there is no track with a known length to draw."""
    if reading is None or reading.track_id is None or not reading.duration_ms:
        return None
    if pin is not None:
        hook_ms: int | None = pin.at_ms
        label = "Your pinned spot"
        detail = (
            "the jump lands right there"
            if pin.typed
            else "the jump lands 1.5 s before it"
        )
    elif favorite is not None:
        hook_ms = favorite.target_ms
        label = "The part you replay most"
        detail = f"learned from {favorite.listens} listens"
    # With no hook, say why: learning may be off for this song or for all.
    elif ignored:
        hook_ms, label, detail = (
            None,
            "Not learning from this song",
            "a pin still works",
        )
    elif learning_paused:
        hook_ms, label, detail = None, "Learning is paused", "a pin still works"
    else:
        hook_ms, label, detail = (
            None,
            "Nothing learned yet",
            "press Pin at the part you love",
        )
    return Chart(
        title=reading.title or reading.artist or "Unknown track",
        artist=None if reading.title is None else reading.artist,
        duration_ms=reading.duration_ms,
        position_ms=reading.position_ms,
        position_at_ms=read_at_ms,
        playing=reading.playing,
        hook_ms=hook_ms,
        pinned=pin is not None,
        hook_label=label,
        hook_detail=detail,
        rewinds=tuple(s.to_ms for s in seeks if s.to_ms < s.from_ms),
        skips=tuple(s.to_ms for s in seeks if s.to_ms >= s.from_ms),
        ignored=ignored,
        learning_paused=learning_paused,
    )


def fraction(ms: int, duration_ms: int) -> float:
    """Where ``ms`` sits along the line, from 0.0 at the start to 1.0 at the end."""
    return min(1.0, max(0.0, ms / duration_ms))


def ms_at(fraction_: float, duration_ms: int) -> int:
    """The moment under a point of the line, to the whole second."""
    # Half a second rounds up, as on the phone and on Windows; Python's round()
    # would round it to even.
    seconds = int(min(1.0, max(0.0, fraction_)) * duration_ms / 1000 + 0.5)
    return min(seconds * 1000, duration_ms)
