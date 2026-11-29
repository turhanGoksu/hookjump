"""The hook's mood in the menu bar."""

import pytest

from hookjump.face import Mood, mood


@pytest.mark.parametrize(
    ("playing", "paused", "known", "expected"),
    [
        (True, False, True, Mood.KNOWN),
        (True, False, False, Mood.UNKNOWN),
        (True, True, True, Mood.RESTING),
        (False, False, True, Mood.RESTING),
    ],
)
def test_mood(playing: bool, paused: bool, known: bool, expected: Mood) -> None:
    assert (
        mood(playing_track=playing, learning_paused=paused, spot_known=known)
        == expected
    )
