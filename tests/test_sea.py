"""The Mac's colors are the phone's and the Windows app's: one app, three platforms."""

import re
from pathlib import Path

import pytest

from hookjump import sea

ROOT = Path(__file__).resolve().parents[1]
PHONE = ROOT / "android/app/src/main/kotlin/app/hookjump/FishingLineScreen.kt"
WINDOWS = ROOT / "windows" / "App" / "Sea.cs"

MAC = {
    "water": sea.WATER,
    "ink": sea.INK,
    "buoy": sea.BUOY,
    "contour": sea.CONTOUR,
    "kelp": sea.KELP,
    "foam": sea.FOAM,
}


def test_the_mac_has_the_phones_colors():
    if not PHONE.is_file():
        pytest.skip("the Android sources are not here (an sdist)")
    colors = re.findall(
        r"private val (\w+) = Color\(0xFF([0-9A-F]{6})\)", PHONE.read_text()
    )
    found = dict(colors)
    found["Water"] = found.pop("Sea")  # the phone calls the water itself "Sea"
    assert {name.lower(): int(value, 16) for name, value in found.items()} == MAC


def test_the_mac_has_the_windows_colors():
    if not WINDOWS.is_file():
        pytest.skip("the Windows sources are not here (an sdist)")
    pattern = r"public const uint (\w+) = 0xFF([0-9A-F]{6});"
    found = re.findall(pattern, WINDOWS.read_text())
    assert {name.lower(): int(value, 16) for name, value in found} == MAC


def test_rgb_reads_a_color_as_fractions():
    assert sea.rgb(0xFF8000) == (1.0, 128 / 255, 0.0)
    assert sea.rgb(sea.INK) == (0x12 / 255, 0x30 / 255, 0x4A / 255)
