"""The booth, end to end on a fake turntable and a real store."""

from pathlib import Path

import pytest
from fakes import FakeTurntable, ManualClock

from hookjump.adapters.storage import Store
from hookjump.adapters.turntable import SongControl
from hookjump.booth import PURGE_EVERY_MS, Booth
from hookjump.core.models import Pin, PlaybackSample, Status
from hookjump.face import Mood
from hookjump.playback import Landing

REWIND = [130000, 131000, 105000, 106000]  # one rewind to 1:45


class Rig:
    def __init__(self, tmp_path: Path) -> None:
        self.store = Store(tmp_path / "hookjump.db")
        self.player = FakeTurntable("a", 30000)
        self.clock = ManualClock()
        self.booth = Booth(self.store, self.player, self.clock)

    def play(self, track: str | None, positions: list[int]) -> None:
        """The listener plays ``track`` through these positions, one per second."""
        self.player.track = track
        for position in positions:
            self.player.position_ms = position
            self.booth.tick()
            self.clock.now += 1000


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    rig = Rig(tmp_path)
    yield rig
    rig.store.close()


def test_a_rewind_is_learned_when_the_track_changes(rig: Rig) -> None:
    rig.play("a", REWIND)
    assert rig.store.seeks("a") == []  # the listen is still going on
    rig.play("b", [1000])
    assert [(s.from_ms, s.to_ms) for s in rig.store.seeks("a")] == [(131000, 105000)]


def test_a_skip_right_after_a_track_starts_is_not_lost(rig: Rig) -> None:
    # Skipping the intro is common; the first two samples of a listen belong
    # together, so the listen must not be cut after its first sample.
    rig.play("a", [30000])
    rig.play("b", [1000, 60000, 61000])
    rig.play("a", [31000])
    assert [(s.from_ms, s.to_ms) for s in rig.store.seeks("b")] == [(1000, 60000)]


def test_nothing_known_is_no_data_and_nothing_moves(rig: Rig) -> None:
    rig.play("a", [30000])
    jumped = rig.booth.jump()
    assert jumped.result.status is Status.NO_DATA and jumped.landing is None
    assert rig.player.places == 0
    assert jumped.reading is not None and jumped.reading.position_ms == 30000


def test_two_listens_teach_the_favorite(rig: Rig) -> None:
    for _ in range(2):
        rig.play("a", REWIND)
        rig.play("b", [1000])
    rig.play("a", [30000])
    jumped = rig.booth.jump()
    assert (jumped.result.status, jumped.result.target_ms) == (Status.PERSONAL, 103500)
    assert jumped.landing is Landing.LANDED and rig.player.position_ms == 103500


def test_a_hotkey_pin_wins_and_its_jump_is_never_learned(rig: Rig) -> None:
    rig.play("a", [106000, 106200])
    pinned = rig.booth.pin()
    assert pinned.pin == Pin(106200, typed=False)
    assert rig.store.pin("a") == pinned.pin
    rig.play("b", [1000])  # another song, then track a again from the start
    rig.play("a", [30000, 31000])
    jumped = rig.booth.jump()
    assert (jumped.result.status, jumped.result.target_ms) == (Status.PINNED, 104700)
    rig.play("a", [104700, 105700, 106700])  # playback goes on from the jump
    rig.play("b", [1000])
    # The pin was set with a hotkey, and the jump back was hookjump's own: the
    # heatmap learned no seek from either.
    assert rig.store.seeks("a") == []


def test_a_removed_pin_gives_the_jump_back_to_what_was_learned(rig: Rig) -> None:
    for _ in range(2):
        rig.play("a", REWIND)
        rig.play("b", [5000, 6000])
    rig.play("a", [30000])
    rig.booth.pin_at(60000)
    assert rig.booth.jump().result.status is Status.PINNED
    rig.store.clear_pin("a")  # This Song › Remove the Pin
    jumped = rig.booth.jump()
    assert (jumped.result.status, jumped.result.target_ms) == (Status.PERSONAL, 103500)


def test_forgetting_what_was_learned_keeps_the_pin_and_learns_again(
    rig: Rig,
) -> None:
    for _ in range(2):
        rig.play("a", REWIND)
        rig.play("b", REWIND)
    rig.play("a", [30000])
    assert rig.booth.chart().hook_ms == 105000
    rig.store.forget_learned("a")  # This Song › Forget What Was Learned
    chart = rig.booth.chart()
    assert (chart.hook_ms, chart.rewinds) == (None, ())  # the learned spot is gone
    assert len(rig.store.seeks("b")) == 2  # the other song keeps what it taught

    rig.booth.pin_at(60000)
    rig.store.forget_learned("a")
    assert rig.store.pin("a") == Pin(60000, typed=True)  # a choice, not learning
    rig.store.clear_pin("a")
    rig.play("b", [5000])  # a's listen ends: learned again from here on
    rig.play("a", REWIND)
    rig.play("b", [5000])
    assert rig.store.seeks("a") != []


def test_an_ignored_song_keeps_its_pin_learns_nothing_and_can_be_tracked_again(
    rig: Rig,
) -> None:
    rig.play("a", REWIND)
    rig.play("b", [5000])
    rig.play("a", [30000])
    rig.booth.pin_at(60000)
    rig.store.ignore("a")  # This Song › Don't Track This Song
    chart = rig.booth.chart()
    assert chart.ignored and chart.hook_ms == 60000  # the pin stays
    assert rig.store.seeks("a") == []
    rig.play("a", REWIND)
    rig.play("b", [5000])
    assert rig.store.seeks("a") == []  # nothing learned while not tracked
    rig.play("a", [30000])
    rig.store.unignore("a")
    assert not rig.booth.chart().ignored


def test_paused_learning_shows_on_the_chart_and_learns_nothing(rig: Rig) -> None:
    rig.store.set_learning_paused(True)
    rig.play("a", REWIND)
    rig.play("b", [5000])
    assert rig.store.seeks("a") == []
    assert rig.booth.chart().learning_paused
    rig.store.set_learning_paused(False)
    assert not rig.booth.chart().learning_paused


def test_a_typed_pin_is_exact(rig: Rig) -> None:
    rig.play("a", [30000])
    assert rig.booth.pin_at(83000).pin == Pin(83000, typed=True)
    assert rig.booth.jump().result.target_ms == 83000


def test_with_spotify_closed_nothing_happens_and_it_says_so(rig: Rig) -> None:
    rig.player.running = False
    jumped = rig.booth.jump()
    assert jumped.result.status is Status.PLAYER_UNAVAILABLE
    assert jumped.reading is None
    pinned = rig.booth.pin()
    assert pinned.pin is None and pinned.reading is None


def test_the_moods(rig: Rig) -> None:
    rig.play(None, [0])
    assert rig.booth.mood() is Mood.RESTING  # nothing playing
    rig.play("a", [30000])
    assert rig.booth.mood() is Mood.UNKNOWN
    rig.booth.pin()
    assert rig.booth.mood() is Mood.KNOWN
    rig.store.set_learning_paused(True)
    assert rig.booth.mood() is Mood.RESTING


def test_leftovers_of_the_last_run_are_learned_at_start(tmp_path: Path) -> None:
    store = Store(tmp_path / "hookjump.db")
    for i, position in enumerate(REWIND):
        store.add_sample(
            PlaybackSample(1_700_000_000_000 + i * 1000, "a", True, position)
        )
    Booth(store, FakeTurntable(), ManualClock())
    assert len(store.seeks("a")) == 1
    store.close()


def test_old_samples_are_purged_once_an_hour(rig: Rig) -> None:
    rig.clock.now -= 9 * 24 * PURGE_EVERY_MS  # nine days ago
    rig.play("a", REWIND)
    rig.play("b", [1000])  # processed now, still too young to purge
    before = count_samples(rig.store)
    rig.clock.now += 9 * 24 * PURGE_EVERY_MS  # back to today
    rig.play("b", [2000])
    assert count_samples(rig.store) < before


def count_samples(store: Store) -> int:
    return store._db.execute("SELECT COUNT(*) FROM samples").fetchone()[0]


def test_a_click_on_the_line_pins_approximately(rig: Rig) -> None:
    rig.play("a", [30000])
    assert rig.booth.pin_at(83000, exact=False).pin == Pin(83000, typed=False)
    assert rig.booth.jump().result.target_ms == 81500  # lands early, like the hotkey


def test_the_booth_names_songs_only_once_something_is_kept(rig: Rig) -> None:
    rig.play("a", REWIND)  # a rewind: a's listen is learned when b starts
    rig.play("b", [5000, 6000])  # only listened to
    rig.play("c", [1000])
    named = rig.store._db.execute("SELECT track_id, title FROM tracks").fetchall()
    assert named == [("a", "Title")]
    rig.booth.pin()  # c, pinned while it plays
    named = rig.store._db.execute("SELECT track_id FROM tracks ORDER BY 1").fetchall()
    assert named == [("a",), ("c",)]


def test_the_records_say_what_is_kept_song_by_song(rig: Rig) -> None:
    for _ in range(2):  # a: two rewinds in two listens, a favorite
        rig.play("a", REWIND)
        rig.play("b", [1000])
    rig.play("c", [40000])
    rig.booth.pin()  # c: a pin only
    rig.store.ignore("d")  # d: never played since, so no name
    rig.store.name("c", "Another", None)
    records = rig.booth.records()
    assert [(r.title, r.artist) for r in records] == [
        ("Another", None),
        ("Title", "Artist"),
        (None, None),
    ]
    another, title, unnamed = records
    assert another.pin == Pin(40000, typed=False) and another.favorite is None
    assert (title.favorite.target_ms, title.seeks, title.listens) == (105000, 2, 2)
    assert unnamed.ignored and (unnamed.seeks, unnamed.pin) == (0, None)


def test_a_song_not_tracked_is_listed_by_name(rig: Rig) -> None:
    rig.play("c", [1000])  # only listened to: not named
    rig.store.ignore("c")  # now something is kept about it
    rig.play("c", [2000])  # and the next reading names it
    [record] = rig.booth.records()
    assert record.ignored and (record.title, record.artist) == ("Title", "Artist")


def test_the_chart_draws_the_playing_song_with_its_pin(rig: Rig) -> None:
    rig.play("a", [30000])
    rig.booth.pin_at(83000)
    chart = rig.booth.chart()
    assert chart is not None
    assert (chart.title, chart.hook_ms, chart.pinned) == ("Title", 83000, True)
    assert chart.position_ms == 30000


def test_no_chart_with_spotify_closed(rig: Rig) -> None:
    rig.player.running = False
    rig.booth.tick()
    assert rig.booth.chart() is None


def test_the_song_buttons_go_to_the_player(rig: Rig) -> None:
    rig.booth.control(SongControl.NEXT)
    rig.booth.control(SongControl.PLAY_PAUSE)
    assert rig.player.controls == [SongControl.NEXT, SongControl.PLAY_PAUSE]
