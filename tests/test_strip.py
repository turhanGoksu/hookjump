"""The strip's scenes, timing and place: the Windows app's StripTest, on the Mac."""

import math

import pytest

from hookjump import strip
from hookjump.adapters.turntable import Reading
from hookjump.booth import Jumped, Pinned
from hookjump.core.models import JumpResult, Pin, Status
from hookjump.playback import Landing
from hookjump.strip import SECONDS, Scene, at, for_jump, for_pin, place

JUMP = Scene("Sorma", 279267, 140000, 103500, True, False, "Jumped to 1:43.")
PIN = Scene("Sorma", 279267, 72000, 72000, False, True, "Pinned 1:12.")
NO_JUMP = Scene("Sorma", 279267, 140000, None, False, False, "No jump.")


def test_it_comes_in_stays_to_be_read_and_goes():
    assert at(JUMP, 0).alpha == 0
    assert at(JUMP, 1.0).alpha == 1
    assert 0.4 <= at(JUMP, SECONDS - 0.2).alpha <= 0.6
    assert at(JUMP, SECONDS).done
    assert not at(JUMP, SECONDS - 0.01).done


def test_a_jump_slides_the_float_to_the_hook():
    assert at(JUMP, 0.05).float_ms == 140000
    assert 103500 <= at(JUMP, 0.3).float_ms < 140000
    # It starts fast and settles onto the hook: a quarter of the time covers
    # more than half the way.
    quarter = at(JUMP, 0.1 + 0.7 / 4).float_ms
    assert 0.5 <= (140000 - quarter) / (140000 - 103500) <= 0.7
    assert at(JUMP, 1.0).float_ms == pytest.approx(103500, abs=1e-3)
    assert at(JUMP, 0.3).hook_ms == 103500
    assert at(JUMP, 0.3).hook_depth == 1  # the hook was already there


def test_a_pin_drops_the_hook_where_the_float_is():
    assert at(PIN, 0.05).hook_depth == 0
    assert 0.01 <= at(PIN, 0.3).hook_depth <= 0.99
    assert at(PIN, 1.0).hook_depth == pytest.approx(1, abs=1e-6)
    assert at(PIN, 0.3).float_ms == 72000
    assert at(PIN, 0.2).wiggle == 0  # a pin is no refusal: the float stays still


def test_nowhere_to_go_shakes_the_float_and_shows_no_hook():
    assert at(NO_JUMP, 0.3).hook_ms is None
    assert at(NO_JUMP, 0.3).float_ms == 140000
    assert at(NO_JUMP, 0.05).wiggle == 0  # first the strip comes in
    assert at(NO_JUMP, 0.2).wiggle != 0
    # Each swing is smaller than the one before, then it stops.
    first = abs(at(NO_JUMP, 0.1 + 0.7 / 8).wiggle)
    third = abs(at(NO_JUMP, 0.1 + 0.7 * 5 / 8).wiggle)
    assert 0.01 <= third <= first / 2
    assert at(NO_JUMP, 1.0).wiggle == 0
    assert at(JUMP, 0.2).wiggle == 0  # a jump that lands does not shake


@pytest.mark.parametrize("duration", [None, 0])  # no length: nothing can be placed
def test_a_song_of_unknown_length_has_no_line_only_words(duration):
    frame = at(Scene("Sorma", duration, 140000, 103500, True, False, "w"), 0.5)
    assert frame.float_ms is None and frame.hook_ms is None
    assert frame.alpha == 1


def test_with_reduce_motion_everything_is_where_it_ends_up():
    assert at(JUMP, 0.05, still=True).float_ms == 103500
    assert at(PIN, 0.05, still=True).hook_depth == 1
    assert all(at(NO_JUMP, t / 10, still=True).wiggle == 0 for t in range(26))
    assert at(JUMP, 0.05, still=True).alpha == at(JUMP, 0.05).alpha  # it still fades


# Which scene a key shows ---------------------------------------------------

SORMA = Reading("spotify:track:1", "Sorma", "Pinhani", 279267, True, 140000)


def test_a_jump_that_landed_slides_from_where_playback_was():
    jumped = Jumped(JumpResult(Status.PERSONAL, 103500), Landing.LANDED, SORMA)
    assert for_jump(jumped) == Scene(
        "Sorma",
        279267,
        140000,
        103500,
        True,
        False,
        "Jumped to 1:43: the part you replay most.",
    )


@pytest.mark.parametrize(
    "landing", [Landing.SLIPPED, Landing.TRACK_CHANGED, Landing.NO_PLAYER]
)
def test_a_jump_that_did_not_land_shows_the_hook_but_keeps_the_float(landing):
    scene = for_jump(Jumped(JumpResult(Status.PINNED, 72000), landing, SORMA))
    assert not scene.moves
    assert (scene.from_ms, scene.to_ms) == (140000, 72000)
    assert scene.words.startswith("Tried 1:12")
    assert at(scene, 0.2).wiggle != 0  # it shakes: nothing moved


def test_a_jump_with_nowhere_to_go_has_no_hook():
    scene = for_jump(Jumped(JumpResult(Status.NO_DATA), None, SORMA))
    assert not scene.moves and scene.to_ms is None
    assert scene.words == "No jump: nothing pinned or learned for this song yet."


def test_a_jump_with_spotify_closed_names_no_song():
    scene = for_jump(Jumped(JumpResult(Status.PLAYER_UNAVAILABLE), None, None))
    assert scene.title == "hookjump"
    assert not scene.has_line
    assert scene.words.startswith("No jump:")


@pytest.mark.parametrize(
    ("typed", "words"),
    [
        (False, "Pinned 1:12. The jump lands 1.5 s before it."),
        (True, "Pinned 1:12. The jump lands right there."),
    ],
)
def test_a_pin_drops_the_hook_on_the_song(typed, words):
    scene = for_pin(Pinned(Pin(72000, typed), SORMA))
    assert scene == Scene("Sorma", 279267, 72000, 72000, False, True, words)


def test_no_pin_with_nothing_playing_shows_only_words():
    # The reading may still hold a song that has just ended; with no pin it is
    # not shown.
    scene = for_pin(Pinned(None, SORMA))
    assert scene.title == "hookjump"
    assert not scene.has_line and not scene.hook_drops
    assert scene.words == "Nothing pinned: Spotify is not playing anything."


def test_a_song_without_a_title_is_called_hookjump():
    untitled = Reading("spotify:track:1", None, None, 279267, True, 140000)
    assert for_jump(Jumped(JumpResult(Status.NO_DATA), None, untitled)).title == (
        "hookjump"
    )


# Where it goes --------------------------------------------------------------


def test_it_hangs_under_the_menu_bar_with_its_right_edge_under_the_hook():
    x, y = place(1200, 0, 1440, 875)
    assert x + strip.WIDTH == 1200
    assert y + strip.HEIGHT == 875 - 6


def test_it_stays_on_the_screen_near_its_right_edge():
    x, _ = place(1438, 0, 1440, 875)
    assert x + strip.WIDTH == 1440 - 8


def test_it_stays_on_the_screen_near_its_left_edge():
    x, _ = place(100, 0, 1440, 875)
    assert x == 8


def test_it_follows_a_second_screen_to_the_left():
    # A screen left of the main one has negative x: the strip goes with it.
    x, _ = place(-200, -1920, 0, 1055)
    assert x + strip.WIDTH == -200
    assert not math.isnan(x)
