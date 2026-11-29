"""The phone's colors, for everything hookjump draws on the Mac.

The same sea as the Android screen (FishingLineScreen.kt) and the Windows app
(Sea.cs): one fixed look on a pale sea, in light and dark mode alike, so the
three look like one app. tests/test_sea.py holds them together.
"""

WATER = 0xDCEAE6  # the sea
INK = 0x12304A  # the line, the words
BUOY = 0xB5301F  # the float, the hook
CONTOUR = 0xB4D0CA  # the depth lines
KELP = 0x2F7D73  # where the listener skipped to
FOAM = 0xF4F8F6  # the float's band


def rgb(color: int) -> tuple[float, float, float]:
    """A color as red, green and blue from 0 to 1."""
    red, green, blue = (color >> 16) & 0xFF, (color >> 8) & 0xFF, color & 0xFF
    return red / 255, green / 255, blue / 255
