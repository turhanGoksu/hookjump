"""What hookjump says, against spec/vectors/words.json: the same words as the
phone and Windows say."""

import pytest
from spec_vectors import cases

from hookjump import words
from hookjump.adapters.turntable import Reading
from hookjump.booth import Record
from hookjump.chart import chart_for
from hookjump.core.models import Favorite, Pin

SONG = Reading("spotify:track:1", "Sorma", "Pinhani", 279267, True, 61000)


def _pin(data: dict | None) -> Pin | None:
    return Pin(data["at_ms"], data["typed"]) if data else None


def _favorite(data: dict | None) -> Favorite | None:
    if data is None:
        return None
    return Favorite(data["target_ms"], data["points"], data["listens"])


def say(case: dict):
    kind = case["say"]
    if kind == "clock":
        return words.clock(case["ms"])
    if kind == "jump":
        return words.describe_jump(case["status"], case["target_ms"], case["landing"])
    if kind == "pin":
        return words.describe_pin(case["pinned_ms"], case["exact"])
    if kind == "remove_pin":
        return words.describe_remove_pin(case["done"])
    if kind == "forget_song":
        return words.describe_forget(case["done"])
    if kind == "forget_learned":
        return words.describe_forget_learned(case["every_song"])
    if kind == "ignore":
        return words.describe_ignore(case["done"])
    if kind == "track_again":
        return words.describe_track_again(case["done"])
    if kind == "pause":
        return words.describe_pause(case["paused"])
    if kind == "delete_everything":
        return words.DELETED_EVERYTHING
    if kind == "typed_time":
        return words.describe_typed_time(case["ms"], case["duration_ms"])
    if kind == "song_changed":
        return words.SONG_CHANGED
    if kind == "hook":
        chart = chart_for(
            SONG,
            0,
            _pin(case["pin"]),
            _favorite(case["favorite"]),
            [],
            ignored=case["ignored"],
            learning_paused=case["learning_paused"],
        )
        return {"label": chart.hook_label, "detail": chart.hook_detail}
    if kind == "record":
        record = Record(
            "Sorma",
            "Pinhani",
            _pin(case["pin"]),
            _favorite(case["favorite"]),
            case["seeks"],
            case["listens"],
            case["ignored"],
        )
        return words.describe_record(record)
    raise AssertionError(f"no sentence called {kind}")


@pytest.mark.parametrize("case", cases("words.json"))
def test_words(case):
    assert say(case) == case["expected"]
