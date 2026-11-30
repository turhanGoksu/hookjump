"""Shortcuts as data: parsing, showing and storing them."""

import pytest

from hookjump.shortcut import (
    DEFAULTS,
    JUMP_DEFAULT,
    PIN_DEFAULT,
    Shortcut,
    to_hold,
    unheld,
    why_not,
)


def test_the_defaults() -> None:
    # The Windows app's Ctrl+Alt+F and Ctrl+Alt+D.
    assert str(Shortcut.parse(JUMP_DEFAULT)) == "⌃⌥F"
    assert str(Shortcut.parse(PIN_DEFAULT)) == "⌃⌥D"
    # The recorder would take them itself: ⌃ held, they type nothing.
    assert all(why_not(key, None, False) is None for key in DEFAULTS)


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("ctrl+cmd+p", "⌃⌘P"),
        ("CMD + Ctrl + P", "⌃⌘P"),  # case, spaces and order do not matter
        ("control+option+command+j", "⌃⌥⌘J"),
        ("alt+shift+right", "⌥⇧→"),
        ("cmd+space", "⌘Space"),
        ("ctrl+f5", "⌃F5"),
        ("opt+3", "⌥3"),
    ],
)
def test_parse_and_show(text: str, shown: str) -> None:
    assert str(Shortcut.parse(text)) == shown


def test_codes_match_carbon() -> None:
    shortcut = Shortcut.parse("opt+j")
    assert (shortcut.key_code, shortcut.modifiers) == (0x26, 0x0800)


@pytest.mark.parametrize("text", ["opt+j", "ctrl+opt+shift+cmd+up", "cmd+0"])
def test_stored_as_one_integer(text: str) -> None:
    shortcut = Shortcut.parse(text)
    assert Shortcut.from_int(shortcut.to_int()) == shortcut
    assert shortcut.to_int() > 0  # 0 means "not set" in the settings table


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("j", "needs ctrl, opt or cmd"),
        ("shift+j", "needs ctrl, opt or cmd"),
        ("opt+ğ", "unknown key"),
        ("hyper+j", "unknown modifier"),
    ],
)
def test_refused(text: str, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        Shortcut.parse(text)


CMD, SHIFT, OPT, CTRL = 1 << 20, 1 << 17, 1 << 19, 1 << 18  # AppKit flags


@pytest.mark.parametrize(
    ("key_code", "flags", "shown"),
    [(0x03, OPT, "⌥F"), (0x23, CTRL | CMD, "⌃⌘P"), (0x7C, OPT | SHIFT, "⌥⇧→"),
     (0x26, OPT | 0xFF, "⌥J")],  # other flag bits (caps lock...) are ignored
)  # fmt: skip
def test_from_a_key_press(key_code: int, flags: int, shown: str) -> None:
    assert str(Shortcut.from_cocoa(key_code, flags)) == shown


@pytest.mark.parametrize(
    ("key_code", "flags", "error"),
    [(0x03, 0, "hold"), (0x03, SHIFT, "hold"), (0x30, OPT, "use a letter")],
)  # 0x30 is Tab
def test_key_presses_refused(key_code: int, flags: int, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        Shortcut.from_cocoa(key_code, flags)


@pytest.mark.parametrize(
    ("text", "typed", "dead", "reason"),
    [
        ("cmd+c", None, False, "⌘C is Copy in every app."),
        ("shift+cmd+4", None, False, "⇧⌘4 is a screenshot in every app."),
        ("ctrl+r", None, False, "⌃R is history search (in Terminal) in every app."),
        ("opt+q", "@", False, "On your keyboard ⌥Q types “@”."),
        ("opt+t", "₺", False, "On your keyboard ⌥T types “₺”."),
        # A rare character too, as on Windows: someone types it.
        ("opt+f", "ƒ", False, "On your keyboard ⌥F types “ƒ”."),
        ("opt+a", "ą", False, "On your keyboard ⌥A types “ą”."),  # Polish Pro
        # A letter or a digit, as on Windows: the others each do something.
        ("opt+left", None, False, "Use a letter or a digit, with ⌃, ⌥ or ⌘."),
        ("ctrl+space", None, False, "Use a letter or a digit, with ⌃, ⌥ or ⌘."),
        ("ctrl+opt+f5", None, False, "Use a letter or a digit, with ⌃, ⌥ or ⌘."),
        # ⌘ alone, as Ctrl alone on Windows: nearly every letter is some app's.
        ("cmd+j", None, False, "⌘J is a shortcut in most apps."),
        ("cmd+5", None, False, "⌘5 is a shortcut in most apps."),
        ("opt+e", "", True, "On your keyboard ⌥E starts an accent, as in é."),
    ],
)
def test_harmful_shortcuts_are_refused(
    text: str, typed: str | None, dead: bool, reason: str
) -> None:
    assert why_not(Shortcut.parse(text), typed, dead) == reason


@pytest.mark.parametrize(
    "text", ["ctrl+opt+f", "ctrl+cmd+j", "ctrl+opt+cmd+p", "shift+cmd+j", "ctrl+opt+5"]
)
def test_safe_shortcuts_pass(text: str) -> None:
    # What each types was asked of the keyboards: nothing, on any of them.
    assert why_not(Shortcut.parse(text), None, False) is None


J, K = Shortcut.parse("opt+j"), Shortcut.parse("ctrl+cmd+k")


def test_a_chosen_shortcut_that_types_is_not_held() -> None:
    # Chosen before every character was refused, or a keyboard added since.
    types = {J}.__contains__
    held = to_hold((J, K), types)
    assert held == (None, K)
    assert unheld((J, K), held) == (
        "⌥J now types a character on your keyboard: change it in Shortcuts."
    )
    L = Shortcut.parse("opt+l")  # noqa: N806
    both = to_hold((J, L), {J, L}.__contains__)
    assert both == (None, None)
    assert unheld((J, L), both) == (
        "⌥J now types a character on your keyboard, and ⌥L now types a"
        " character on your keyboard: change them in Shortcuts."
    )


def test_a_chosen_shortcut_no_longer_accepted_is_not_held() -> None:
    # Taken before only letters and digits were, or ⌘ alone was refused.
    arrow, cmd = Shortcut.parse("ctrl+opt+right"), Shortcut.parse("cmd+j")
    held = to_hold((arrow, cmd), lambda key: False)
    assert held == (None, None)
    assert unheld((arrow, cmd), held) == (
        "⌃⌥→ is no longer accepted, and ⌘J is no longer accepted: change them"
        " in Shortcuts."
    )


def test_what_types_nothing_is_held_and_the_defaults_always() -> None:
    assert to_hold((K, DEFAULTS[1]), lambda key: False) == (K, DEFAULTS[1])
    # The defaults are never left: the keyboards are not even asked of them.
    assert to_hold(DEFAULTS, lambda key: True) == DEFAULTS
    assert unheld(DEFAULTS, DEFAULTS) is None
