"""What a key combination types on the listener's keyboards, as macOS says.

A shortcut recorder needs it: on a Turkish Q keyboard ⌥Q types "@", and taking
⌥Q as a hotkey would leave the listener unable to type "@". Every keyboard
layout the listener has turned on is asked, not only the one in use: on
ABC - QWERTZ, ⌥L types "@" too, and a hotkey holds on whichever one is in use.
Asked of macOS (UCKeyTranslate), so it is right for any layout, not a table
we keep. As on Windows, any character counts, even a rare one like ⌥F's "ƒ".
"""

import ctypes
import ctypes.util
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager

from hookjump.shortcut import Shortcut

_SHIFT_OPTION = 0x0200 | 0x0800  # the only modifiers that change typed text
_COMMAND_CONTROL = 0x0100 | 0x1000
_KEY_DOWN = 0  # kUCKeyActionDown


def typed_by(shortcut: Shortcut) -> tuple[str | None, bool]:
    """(the text it types, or None; whether it starts an accent instead).

    The answer of the first keyboard where it does either, the one in use
    first.
    """
    if shortcut.modifiers & _COMMAND_CONTROL:
        return None, False  # ⌘ and ⌃ combinations type nothing
    with _layouts() as layouts:
        for layout in layouts:
            text, dead_key = _typed_on(layout, shortcut)
            if text or dead_key:
                return text, dead_key
    return None, False


def types_something(shortcut: Shortcut) -> bool:
    """Whether it types a character, or starts an accent, on any keyboard."""
    return typed_by(shortcut) != (None, False)


@contextmanager
def _layouts() -> Iterator[list[int]]:
    """The key layouts of the keyboard in use and of every one turned on.

    The one in use comes first, and is asked apart: an input method (Pinyin,
    Kana) has no key layout of its own and types with one that may not be on
    the list. The layouts are valid only inside the ``with``.
    """
    carbon = ctypes.cdll.LoadLibrary(ctypes.util.find_library("Carbon"))
    foundation = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
    carbon.TISCopyCurrentKeyboardLayoutInputSource.restype = ctypes.c_void_p
    carbon.TISCreateInputSourceList.restype = ctypes.c_void_p
    carbon.TISCreateInputSourceList.argtypes = [ctypes.c_void_p, ctypes.c_bool]
    carbon.TISGetInputSourceProperty.restype = ctypes.c_void_p
    carbon.TISGetInputSourceProperty.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    foundation.CFArrayGetCount.restype = ctypes.c_long
    foundation.CFArrayGetCount.argtypes = [ctypes.c_void_p]
    foundation.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
    foundation.CFArrayGetValueAtIndex.argtypes = [ctypes.c_void_p, ctypes.c_long]
    foundation.CFDataGetBytePtr.restype = ctypes.c_void_p
    foundation.CFDataGetBytePtr.argtypes = [ctypes.c_void_p]
    foundation.CFRelease.argtypes = [ctypes.c_void_p]
    key = ctypes.c_void_p.in_dll(carbon, "kTISPropertyUnicodeKeyLayoutData")

    def layout_of(source: int) -> int | None:
        data = carbon.TISGetInputSourceProperty(source, key)
        return foundation.CFDataGetBytePtr(data) if data else None

    current = carbon.TISCopyCurrentKeyboardLayoutInputSource()
    enabled = carbon.TISCreateInputSourceList(None, False)  # those turned on
    try:
        sources = [current] if current else []
        if enabled:
            count = foundation.CFArrayGetCount(enabled)
            sources += [
                foundation.CFArrayGetValueAtIndex(enabled, i) for i in range(count)
            ]
        # Input methods and palettes have no key layout: they type nothing.
        yield [layout for layout in map(layout_of, sources) if layout]
    finally:
        for owned in (current, enabled):
            if owned:
                foundation.CFRelease(owned)


def _typed_on(layout: int, shortcut: Shortcut) -> tuple[str | None, bool]:
    carbon = ctypes.cdll.LoadLibrary(ctypes.util.find_library("Carbon"))
    carbon.LMGetKbdType.restype = ctypes.c_uint8
    dead, length, chars = ctypes.c_uint32(0), ctypes.c_ulong(0), (ctypes.c_uint16 * 4)()
    carbon.UCKeyTranslate(
        ctypes.c_void_p(layout),
        ctypes.c_uint16(shortcut.key_code),
        ctypes.c_uint16(_KEY_DOWN),
        ctypes.c_uint32((shortcut.modifiers & _SHIFT_OPTION) >> 8),
        ctypes.c_uint32(carbon.LMGetKbdType()),
        ctypes.c_uint32(0),  # dead keys on: an accent key reports itself
        ctypes.byref(dead),
        ctypes.c_ulong(len(chars)),
        ctypes.byref(length),
        chars,
    )
    if length.value == 0 and dead.value:
        return None, True
    # F1-F12 and the arrows give control codes: those type nothing.
    typed = (chr(chars[i]) for i in range(length.value))
    text = "".join(c for c in typed if unicodedata.category(c) != "Cc")
    return text or None, False
