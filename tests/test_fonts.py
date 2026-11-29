"""The phone's typefaces are there, and macOS loads each of them by name."""

import pytest

from hookjump import fonts


def test_every_face_has_its_file():
    for file, _name in fonts.FACES.values():
        assert (fonts.font_dir() / file).is_file(), file


def test_every_face_loads_by_name():
    pytest.importorskip("CoreText")
    pytest.importorskip("AppKit")
    families = {"barlow": "Barlow Condensed", "plex": "IBM Plex Mono"}
    for face, (_file, name) in fonts.FACES.items():
        loaded = fonts.font(face, 13)
        # The face itself, not the system font standing in for it.
        assert loaded.fontName() == name
        assert loaded.familyName() == families[face.split("_")[0]]
        assert loaded.pointSize() == 13


def test_loading_again_changes_nothing():
    pytest.importorskip("CoreText")
    fonts.load()
    fonts.load()
    assert fonts.font("plex", 11).fontName() == "IBMPlexMono-Regular"
