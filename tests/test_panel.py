"""The sea panel's grid as data: the Windows app's PanelTest, on the Mac."""

import pytest

from hookjump import panel
from hookjump.panel import Part, TimeKind

SORMA = 279267  # 4:39


def test_the_line_runs_from_the_start_to_the_end_of_the_song():
    assert panel.x(0, SORMA) == panel.LINE_LEFT
    assert panel.x(SORMA, SORMA) == panel.LINE_RIGHT
    assert panel.x(SORMA + 5000, SORMA) == panel.LINE_RIGHT  # never past its end
    assert panel.ms_at(panel.LINE_LEFT - 4, SORMA) == 0
    assert panel.ms_at(panel.LINE_RIGHT + 4, SORMA) == 279_000  # the last whole second


def test_a_click_on_the_line_pins_the_whole_second_under_it():
    x = panel.x(103_400, SORMA)
    assert panel.hit(x, panel.LINE_Y + panel.REACH, True, False) is Part.LINE
    assert panel.ms_at(x, SORMA) == 103_000
    assert panel.hit(x, panel.LINE_Y + panel.REACH + 1, True, False) is Part.NONE
    # The very start and end take a click too; the line down from the surface does not.
    assert panel.hit(panel.LINE_LEFT - 5, panel.LINE_Y, True, False) is Part.LINE
    assert panel.hit(panel.LINE_RIGHT + 5, panel.LINE_Y, True, False) is Part.LINE
    assert panel.hit(panel.LINE_LEFT - 8, panel.LINE_Y, True, False) is Part.NONE
    assert panel.hit(panel.LINE_RIGHT + 8, panel.LINE_Y, True, False) is Part.NONE
    assert panel.hit(panel.LINE_LEFT, panel.SEA_TOP + 10, True, False) is Part.NONE


def test_the_buttons_and_the_remove_link_take_their_clicks():
    assert panel.hit(panel.JUMP.x + 1, panel.JUMP.y + 1, True, False) is Part.JUMP
    assert panel.hit(panel.PIN.right - 1, panel.PIN.bottom - 1, True, False) is Part.PIN
    between = (panel.JUMP.right + panel.PIN.x) / 2
    assert panel.hit(between, panel.JUMP.y + 10, True, False) is Part.NONE
    link = (panel.REMOVE_PIN.x + 4, panel.REMOVE_PIN.y + 4)
    assert panel.hit(*link, True, pinned=True) is Part.REMOVE_PIN
    assert panel.hit(*link, True, pinned=False) is Part.NONE  # no pin, no link


def test_the_song_buttons_jump_and_pin_share_the_foot():
    def middle(box):
        return box.x + box.width / 2, box.y + box.height / 2

    songs = [panel.PREVIOUS, panel.PLAY_PAUSE, panel.NEXT]
    # In a row, evenly spaced, from the left edge, then Jump and Pin.
    gaps = [middle(b)[0] - middle(a)[0] for a, b in zip(songs, songs[1:], strict=False)]
    assert gaps[0] == gaps[1]
    assert panel.PREVIOUS.x == panel.PAD
    assert panel.NEXT.right < panel.JUMP.x < panel.PIN.x
    assert panel.PIN.right == panel.WIDTH - panel.PAD
    # One row: the song buttons sit level with Jump and Pin.
    assert middle(panel.PLAY_PAUSE)[1] == middle(panel.JUMP)[1]
    for box, part in zip(
        songs, (Part.PREVIOUS, Part.PLAY_PAUSE, Part.NEXT), strict=True
    ):
        x, y = middle(box)
        assert panel.hit(x, y, True, False) is part
        assert panel.hit(x + box.width / 2 - 1, y, True, False) is part  # its edge
        # A corner is outside the circle.
        assert panel.hit(box.x + 2, box.y + 2, True, False) is Part.NONE
    # Under what the hook is, and inside the panel.
    assert panel.JUMP.y >= panel.REMOVE_PIN.bottom
    assert panel.JUMP.bottom + panel.PAD / 2 <= panel.FULL_HEIGHT


def test_the_panel_is_wide_and_low():
    assert panel.WIDTH / panel.FULL_HEIGHT > 1.5
    # What a press did is said beside the hook, not over the buttons.
    assert panel.ANSWER.x >= panel.HOOK_WORDS.right
    assert panel.ANSWER.bottom <= panel.JUMP.y


def test_with_nothing_playing_nothing_takes_a_click():
    assert panel.hit(panel.JUMP.x + 1, panel.JUMP.y + 1, False, False) is Part.NONE
    assert panel.next_focus(Part.NONE, False, False, False) is Part.NONE
    assert panel.height_for(False) < panel.height_for(True)


def test_tab_goes_round_what_can_be_pressed():
    # In reading order: the song buttons, then Jump and Pin, and round again.
    order = [Part.PREVIOUS, Part.PLAY_PAUSE, Part.NEXT, Part.JUMP, Part.PIN]
    at = Part.NONE
    for expected in order + order:
        at = panel.next_focus(at, False, True, pinned=False)
        assert at is expected
    assert panel.next_focus(Part.NONE, True, True, False) is Part.PIN
    assert panel.next_focus(Part.JUMP, True, True, False) is Part.NEXT
    assert panel.next_focus(Part.NONE, False, True, pinned=True) is Part.REMOVE_PIN
    assert panel.next_focus(Part.PREVIOUS, True, True, pinned=True) is Part.REMOVE_PIN
    # The pin was removed meanwhile.
    assert panel.next_focus(Part.REMOVE_PIN, False, True, pinned=False) is Part.PREVIOUS


def test_under_the_line_the_start_the_end_and_each_minute_are_written():
    marks = panel.times(SORMA, None, None)
    assert [(m.ms, m.kind) for m in marks] == [
        (0, TimeKind.START),
        (SORMA, TimeKind.END),
        (60_000, TimeKind.MINUTE),
        (120_000, TimeKind.MINUTE),
        (180_000, TimeKind.MINUTE),
        (240_000, TimeKind.MINUTE),
    ]
    assert marks[0].left == panel.LINE_LEFT
    assert marks[1].right == pytest.approx(panel.LINE_RIGHT, abs=1e-3)


def test_the_playheads_time_comes_first_and_the_others_make_way():
    marks = panel.times(SORMA, 61_000, None)
    assert (marks[0].ms, marks[0].kind) == (61_000, TimeKind.FLOAT)
    # It is written larger, so it takes more room: four characters of Plex
    # Mono, each 0.6 of the size.
    assert marks[0].right - marks[0].left == pytest.approx(4 * 0.6 * panel.LEAD_SIZE)
    assert marks[1].right - marks[1].left == pytest.approx(4 * 0.6 * panel.MARK_SIZE)
    assert 60_000 not in [m.ms for m in marks]  # 1:00 would sit under 1:01
    assert 120_000 in [m.ms for m in marks]
    for first, second in zip(marks, marks[1:], strict=False):
        assert not (first.left < second.right and second.left < first.right)


def test_the_pointers_time_comes_before_the_playheads():
    marks = panel.times(SORMA, 100_000, 101_000)
    assert (marks[0].ms, marks[0].kind) == (101_000, TimeKind.POINTER)
    # Too close: the pointer's time says it.
    assert TimeKind.FLOAT not in [m.kind for m in marks]
    apart = panel.times(SORMA, 30_000, 200_000)
    assert [m.kind for m in apart[:2]] == [TimeKind.POINTER, TimeKind.FLOAT]


def test_a_time_near_the_edge_stays_inside_the_panel():
    start = panel.times(SORMA, 0, None)[0]
    assert start.left >= panel.PAD / 2
    end = panel.times(SORMA, SORMA, None)[0]
    assert end.right <= panel.WIDTH - panel.PAD / 2


def test_the_click_that_closed_the_panel_does_not_open_it_again():
    assert not panel.opens_on_click(10_200, 10_000)
    assert panel.opens_on_click(10_400, 10_000)


def test_the_panel_takes_the_same_share_of_every_screen():
    # A 13.6-inch MacBook Air with the Dock shown: 836 usable points.
    assert panel.scale_for(836) == pytest.approx(0.75, abs=0.01)
    assert panel.FULL_HEIGHT * panel.scale_for(836) == pytest.approx(259, abs=1)
    # A taller screen, a larger panel, in proportion.
    assert panel.scale_for(1200) / panel.scale_for(1000) == pytest.approx(1.2)
    # Never too small to read, nor huge on a large display.
    assert panel.scale_for(400) == panel.MIN_SCALE
    assert panel.scale_for(3000) == panel.MAX_SCALE
