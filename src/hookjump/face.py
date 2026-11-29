"""The hook's mood in the menu bar: its look tells the state.

A full hook carries bait: hookjump knows a spot in the playing track. An empty
hook knows nothing yet. A faded hook rests: learning is paused, or nothing is
playing. What a hotkey did is shown on the strip (hookjump.strip).

Plain data only; drawing the icon is in hookjump.icon.
"""

from enum import Enum


class Mood(Enum):
    """The look of the hook icon."""

    KNOWN = "known"  # a full hook: this track's spot is known (pinned or learned)
    UNKNOWN = "unknown"  # an empty hook: nothing known yet for this track
    RESTING = "resting"  # a faded hook: learning paused, or no track playing


def mood(*, playing_track: bool, learning_paused: bool, spot_known: bool) -> Mood:
    if not playing_track or learning_paused:
        return Mood.RESTING
    return Mood.KNOWN if spot_known else Mood.UNKNOWN
