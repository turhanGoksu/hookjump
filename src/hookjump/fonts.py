"""The phone's typefaces on the Mac: Barlow Condensed and IBM Plex Mono.

They ship inside the package with their licences (SIL Open Font License):
pyproject.toml takes them from their one copy in the repository, under
android/, as the Windows app does. They are loaded for hookjump alone, for as
long as it runs: nothing is installed on the Mac.
"""

from functools import lru_cache
from pathlib import Path

# Each face: its file, and the PostScript name macOS knows it by. As on the
# phone and on Windows: Barlow Condensed Bold for titles and buttons, SemiBold
# for what the hook is, Medium for the artist and details; IBM Plex Mono for
# times and small words.
FACES = {
    "barlow_bold": ("barlow_condensed_bold.ttf", "BarlowCondensed-Bold"),
    "barlow": ("barlow_condensed_semibold.ttf", "BarlowCondensed-SemiBold"),
    "barlow_medium": ("barlow_condensed_medium.ttf", "BarlowCondensed-Medium"),
    "plex": ("ibm_plex_mono_regular.ttf", "IBMPlexMono-Regular"),
    "plex_medium": ("ibm_plex_mono_medium.ttf", "IBMPlexMono-Medium"),
}

_loaded = False


def font_dir() -> Path:
    """Where the font files are: in the package, or in a checkout, under android/."""
    shipped = Path(__file__).parent / "fonts"
    if shipped.is_dir():
        return shipped
    checkout = Path(__file__).resolve().parents[2]
    return checkout / "android" / "app" / "src" / "main" / "res" / "font"


def load() -> None:
    """Make the faces available to this process only. Calling it again does nothing."""
    global _loaded
    if _loaded:
        return
    from CoreText import CTFontManagerRegisterFontsForURL, kCTFontManagerScopeProcess
    from Foundation import NSURL

    for file, _name in FACES.values():
        url = NSURL.fileURLWithPath_(str(font_dir() / file))
        CTFontManagerRegisterFontsForURL(url, kCTFontManagerScopeProcess, None)
    _loaded = True


@lru_cache(maxsize=64)
def font(face: str, size: float):
    """One of FACES at this size, as an NSFont; made once, then kept."""
    from AppKit import NSFont

    load()
    _file, name = FACES[face]
    loaded = NSFont.fontWithName_size_(name, size)
    # Never expected (tests/test_fonts.py loads every face), but a missing
    # face must not take the menu bar app down with it.
    return loaded if loaded is not None else NSFont.systemFontOfSize_(size)
