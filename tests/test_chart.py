"""The chart, as data: the same cases as on the phone (ChartTest.kt) and Windows."""

from dataclasses import replace

from hookjump.adapters.turntable import Reading
from hookjump.chart import chart_for, fraction, ms_at
from hookjump.core.models import Favorite, Pin, SeekEvent

T0 = 1_700_000_000_000
PLAYING = Reading("a", "Alışamadım", "Ezhel", 153268, True, 40000)
SEEKS = [SeekEvent("a", 1, 130000, 105000), SeekEvent("a", 2, 10000, 60000)]


def test_a_pin_is_the_hook():
    chart = chart_for(PLAYING, T0, Pin(72000, typed=False), None, SEEKS)
    assert (chart.title, chart.artist, chart.hook_ms) == ("Alışamadım", "Ezhel", 72000)
    assert (chart.hook_label, chart.hook_detail) == (
        "Your pinned spot",
        "the jump lands 1.5 s before it",
    )
    assert chart.rewinds == (105000,)
    assert chart.skips == (60000,)
    assert chart.pinned
    assert not chart_for(PLAYING, T0, None, Favorite(105000, 6, 2), SEEKS).pinned


def test_a_typed_pin_says_so():
    chart = chart_for(PLAYING, T0, Pin(83000, typed=True), None, [])
    assert chart.hook_detail == "the jump lands right there"


def test_a_learned_favorite_says_how_it_was_learned():
    chart = chart_for(PLAYING, T0, None, Favorite(105000, 6, 2), SEEKS)
    assert (chart.hook_ms, chart.hook_label, chart.hook_detail) == (
        105000,
        "The part you replay most",
        "learned from 2 listens",
    )


def test_nothing_known_says_what_to_do():
    chart = chart_for(PLAYING, T0, None, None, [])
    assert chart.hook_ms is None
    assert chart.hook_label == "Nothing learned yet"


def test_with_no_hook_it_says_why_nothing_is_learned():
    ignored = chart_for(PLAYING, T0, None, None, [], ignored=True)
    assert (ignored.hook_label, ignored.hook_detail) == (
        "Not learning from this song",
        "a pin still works",
    )
    paused = chart_for(PLAYING, T0, None, None, [], learning_paused=True)
    assert (paused.hook_label, paused.hook_detail) == (
        "Learning is paused",
        "a pin still works",
    )
    # A pin is still the hook, whatever is learned or not.
    both = chart_for(PLAYING, T0, Pin(1000, False), None, [], True, True)
    assert both.hook_label == "Your pinned spot"


def test_no_chart_without_a_track_to_draw():
    assert chart_for(None, T0, None, None, []) is None
    assert chart_for(replace(PLAYING, track_id=None), T0, None, None, []) is None
    assert chart_for(replace(PLAYING, duration_ms=None), T0, None, None, []) is None


def test_a_missing_title_or_artist():
    no_title = chart_for(replace(PLAYING, title=None), T0, None, None, [])
    assert (no_title.title, no_title.artist) == ("Ezhel", None)
    nameless = replace(PLAYING, title=None, artist=None)
    assert chart_for(nameless, T0, None, None, []).title == "Unknown track"


def test_the_float_moves_on_while_playing_and_stops_at_the_end():
    chart = chart_for(PLAYING, T0, None, None, [])
    assert chart.now_at(T0 + 5000) == 45000
    assert chart.now_at(T0 + 600000) == 153268
    paused = chart_for(replace(PLAYING, playing=False), T0, None, None, [])
    assert paused.now_at(T0 + 5000) == 40000


def test_fraction_and_back():
    assert fraction(76634, 153268) == 0.5
    assert (fraction(-5, 153268), fraction(999999, 153268)) == (0.0, 1.0)
    assert ms_at(0.5, 153268) == 77000  # whole seconds
    assert ms_at(1.2, 153268) == 153000  # the end, to the whole second
    assert ms_at(1.0, 153600) == 153600  # rounding up never passes the end
    assert ms_at(-0.1, 153268) == 0
    assert ms_at(0.5, 5000) == 3000  # 2.5 s rounds up, as on Android, not to even
