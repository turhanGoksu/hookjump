"""The booth: where the turntable, the ear, the needle and the records meet.

Both doors (the hotkeys and the ``hookjump`` command) and the menu end here,
so a jump or a pin goes through the same few lines however it was asked for.
No UI and no player calls of its own: in tests it runs on a fake turntable.
"""

from collections.abc import Callable
from dataclasses import dataclass

from hookjump.adapters.storage import Store
from hookjump.adapters.turntable import Reading, SongControl, Turntable
from hookjump.chart import Chart, chart_for
from hookjump.core.heatmap import favorite
from hookjump.core.models import Favorite, JumpResult, Pin, Status
from hookjump.core.target import choose
from hookjump.face import Mood, mood
from hookjump.playback import Ear, Landing, Needle, unix_ms

PURGE_EVERY_MS = 60 * 60 * 1000


@dataclass(frozen=True)
class Jumped:
    result: JumpResult
    landing: Landing | None  # None when nothing was moved
    reading: Reading | None  # the song as it was when the jump was asked for


@dataclass(frozen=True)
class Pinned:
    pin: Pin | None  # None: nothing is playing, so nothing was pinned
    reading: Reading | None  # the song it was asked for on


@dataclass(frozen=True)
class Record:
    """What is kept about one song, for the listener to see."""

    title: str | None  # None when the song was not played since names were kept
    artist: str | None
    pin: Pin | None
    favorite: Favorite | None
    seeks: int  # how many seeks are kept
    listens: int  # in how many different listens
    ignored: bool


class Booth:
    def __init__(
        self, store: Store, turntable: Turntable, clock: Callable[[], int] = unix_ms
    ) -> None:
        self._store = store
        self._turntable = turntable
        self._clock = clock
        self._ear = Ear(turntable, clock)
        self._needle = Needle(turntable, self._ear)
        self._track: str | None = None  # the track of the listen going on
        self._purged_at = 0
        self.reading: Reading | None = None  # the latest, for the menu and the panel
        self._read_at = clock()  # when it was read, so the panel's float moves on
        # Samples left from the last run belong to listens that are over.
        store.process()

    def tick(self) -> None:
        """Listen once; call about every second while the app runs."""
        before = self.reading
        self.reading, sample = self._ear.listen()
        self._read_at = self._clock()
        sample_id = self._store.add_sample(sample)
        if sample.track_id != self._track:
            # A new track: the listen before it is over, so learn from it. The
            # new listen starts at this sample and waits for its own end.
            self._store.process(before_id=sample_id)
            self._track = sample.track_id
            self._name(before)  # it may be kept now, so it may be named
        self._name(self.reading)
        now = self._clock()
        if now - self._purged_at >= PURGE_EVERY_MS:
            self._store.purge_samples(now)
            self._purged_at = now

    def jump(self) -> Jumped:
        reading = self._turntable.read()
        if reading is None or reading.track_id is None:
            return Jumped(JumpResult(Status.PLAYER_UNAVAILABLE), None, reading)
        track = reading.track_id
        result = choose(
            track_loaded=True,
            pin=self._store.pin(track),
            favorite=favorite(self._store.seeks(track)),
        )
        landing = None
        if result.target_ms is not None:
            landing = self._needle.drop(track, result.target_ms)
        return Jumped(result, landing, reading)

    def pin(self) -> Pinned:
        """Pin where the playing track is now (the pin hotkey)."""
        reading = self._turntable.read()
        if reading is None or reading.track_id is None or reading.position_ms is None:
            return Pinned(None, reading)
        return self._pin(reading, Pin(reading.position_ms, typed=False))

    def pin_at(self, position_ms: int, exact: bool = True) -> Pinned:
        """Pin a chosen time: typed as 1:23 (exact, no lead-in), or clicked on
        the menu's line (``exact=False``: a pixel is about a second, so the
        jump lands early, as for the hotkey)."""
        reading = self._turntable.read()
        if reading is None or reading.track_id is None:
            return Pinned(None, reading)
        return self._pin(reading, Pin(position_ms, typed=exact))

    def chart(self) -> Chart | None:
        """The playing song for the sea panel; None with nothing to draw."""
        reading = self.reading
        if reading is None or reading.track_id is None:
            return None
        track = reading.track_id
        seeks = self._store.seeks(track)
        return chart_for(
            reading,
            self._read_at,
            self._store.pin(track),
            favorite(seeks),
            seeks,
            ignored=self._store.is_ignored(track),
            learning_paused=self._store.learning_paused(),
        )

    def control(self, what: SongControl) -> None:
        """One of the panel's song buttons: the player's own, as on the phone."""
        self._turntable.control(what)

    def mood(self) -> Mood:
        track = self.reading.track_id if self.reading else None
        known = track is not None and (
            self._store.pin(track) is not None
            or favorite(self._store.seeks(track)) is not None
        )
        return mood(
            playing_track=track is not None,
            learning_paused=self._store.learning_paused(),
            spot_known=known,
        )

    def records(self) -> list[Record]:
        """Every song something is kept about, named ones first, by title."""
        records = []
        for kept in self._store.kept():
            seeks = self._store.seeks(kept.track_id)
            records.append(
                Record(
                    kept.title,
                    kept.artist,
                    kept.pin,
                    favorite(seeks),
                    len(seeks),
                    len({seek.listen for seek in seeks}),
                    kept.ignored,
                )
            )
        return records

    def _name(self, reading: Reading | None) -> None:
        # The store keeps it only if something else is kept about the song.
        if reading is not None and reading.track_id is not None:
            self._store.name(reading.track_id, reading.title, reading.artist)

    def _pin(self, reading: Reading, pin: Pin) -> Pinned:
        assert reading.track_id is not None
        self._store.set_pin(reading.track_id, pin)
        self._name(reading)
        return Pinned(pin, reading)
