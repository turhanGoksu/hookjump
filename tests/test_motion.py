"""The panel's motions as data: the Windows app's PanelMotionTest, on the Mac."""

import math
from dataclasses import replace

import pytest

from hookjump import panel
from hookjump.motion import (
    CAST_SECONDS,
    REEL_SECONDS,
    HookChange,
    HookWords,
    SeaClock,
    bob,
    glide_offset,
    glide_settled,
    line_sway,
    tilt,
)

LEARNED = HookWords(
    "Sorma", 103_500, False, "The part you replay most", "learned from 3 listens"
)
PINNED = HookWords(
    "Sorma", 72_000, True, "Your pinned spot", "the jump lands 1.5 s before it"
)


def test_a_new_pin_is_cast_and_a_removed_one_reeled():
    assert HookChange.of(LEARNED, PINNED, True) == HookChange(True, LEARNED)
    moved = replace(PINNED, ms=80_000)
    assert HookChange.of(PINNED, moved, True) == HookChange(True, PINNED)
    assert HookChange.of(PINNED, LEARNED, True) == HookChange(False, PINNED)
    nothing = replace(LEARNED, ms=None)
    assert HookChange.of(PINNED, nothing, True) == HookChange(False, PINNED)


def test_nothing_moves_without_a_cause_or_without_motion():
    assert HookChange.of(PINNED, PINNED, True) is None  # the same pin, heard again
    # Learning moved the spot: no cast.
    assert HookChange.of(LEARNED, replace(LEARNED, ms=90_000), True) is None
    other_song = replace(PINNED, title="Ou", ms=10_000)
    assert HookChange.of(PINNED, other_song, True) is None
    assert HookChange.of(None, PINNED, True) is None  # the panel just opened
    assert HookChange.of(LEARNED, PINNED, motion=False) is None  # Reduce motion


def test_a_cast_flies_in_splashes_and_sinks_to_its_second():
    cast = HookChange(True, LEARNED)
    flying = cast.at(0.2)
    assert 0.5 <= flying.flight <= 0.6
    assert flying.depth is None  # in the air, not yet in the water
    landing = cast.at(0.4)
    assert landing.flight is None
    assert landing.splash is not None
    assert 0.01 <= landing.depth <= 0.99
    # It sinks fast, then settles: a sixth of the way in time is well past a
    # third in depth.
    assert cast.at(0.5).depth > 0.33
    settled = cast.at(CAST_SECONDS)
    assert settled.depth == pytest.approx(1, abs=1e-6)
    assert settled.splash is None


def test_a_reel_rises_to_the_surface_and_flies_off():
    reel = HookChange(False, PINNED)
    assert reel.at(0).depth == pytest.approx(1, abs=1e-6)  # starts in its place
    assert 0.7 <= reel.at(0.4).depth <= 0.99  # slow to start, faster near the top
    leaving = reel.at(0.75)
    assert leaving.depth is None
    assert 0.5 <= leaving.flight <= 0.99  # going back up to the right
    assert leaving.splash is not None
    assert reel.at(REEL_SECONDS).flight == pytest.approx(0, abs=1e-6)  # gone


def test_the_old_words_go_at_the_start_and_the_new_come_at_the_end():
    cast = HookChange(True, LEARNED)
    assert (cast.at(0).words, cast.at(0).old_words) == (0.0, 1.0)
    middle = cast.at(CAST_SECONDS / 2)
    assert (middle.words, middle.old_words) == (0.0, 0.0)
    assert cast.at(CAST_SECONDS * 0.8).words == 0  # not while the hook still sinks
    done = cast.at(CAST_SECONDS)
    assert (done.words, done.old_words) == (1.0, 0.0)


def test_the_sea_moves_only_while_the_song_plays_with_motion():
    sea = SeaClock()
    sea.advance(1_000, playing=False, motion=True)
    sea.advance(1_000, playing=True, motion=False)
    assert sea.ms == 0
    sea.advance(1_300, playing=True, motion=True)
    assert sea.cycle(2_600) == pytest.approx(0.5)
    sea.advance(2_600, True, True)
    assert sea.cycle(2_600) == pytest.approx(0.5)  # round and round


def test_the_current_bends_the_line_only_between_its_ends():
    sea = SeaClock()
    sea.advance(11_000 // 4, True, True)  # the current at its strongest
    assert line_sway(sea, panel.LINE_LEFT) == pytest.approx(0, abs=1e-4)
    assert line_sway(sea, panel.LINE_RIGHT) == pytest.approx(0, abs=1e-4)
    middle = (panel.LINE_LEFT + panel.LINE_RIGHT) / 2
    assert line_sway(sea, middle) == pytest.approx(5, abs=1e-4)


def test_the_float_bobs_and_tilts_a_little():
    sea = SeaClock()
    assert bob(sea) == pytest.approx(0, abs=1e-4)
    sea.advance(2_600 // 4, True, True)  # a quarter of a bob
    assert bob(sea) == pytest.approx(1.6, abs=1e-4)  # points
    # Degrees, a little after the bob.
    assert tilt(sea) == pytest.approx(4 * math.sin(math.pi / 2 + 0.6), abs=1e-4)


def test_after_a_seek_the_float_glides_in_and_settles():
    assert glide_offset(-120, 0) == -120
    assert -100 <= glide_offset(-120, 0.15) <= -10  # on its way
    assert abs(glide_offset(-120, 1.0)) < 1  # there within a second
    assert not glide_settled(-120, 0.3)
    assert glide_settled(-120, 1.2)
    assert glide_settled(0.1, 0)  # too small to see, even with the overshoot


@pytest.mark.parametrize("start", [-120, 300, -500])  # -500: the whole line
def test_once_settled_the_float_never_moves_visibly_again(start):
    # The spring overshoots: settling when the distance alone looks small
    # would leave the float still swinging, then snap it into place.
    settled = 0.0
    while not glide_settled(start, settled):
        settled += 0.01
    for step in range(300):
        t = settled + step * 0.01
        assert abs(glide_offset(start, t)) < 0.3, f"at {t:.2f} s"
