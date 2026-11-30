"""The menu bar app: the hook, its panel and menu, the strip, the hotkeys and
door 2 around a booth.

Everything runs on the main thread: a one-second timer ticks the booth, the
hotkeys and the door call jump and pin, and the menu is filled just before it
opens (changing a menu while it is open is what crashes rumps, issue #228).
"""

import os
import sys
import traceback
from collections.abc import Callable
from pathlib import Path

from AppKit import (
    NSAlert,
    NSApp,
    NSApplication,
    NSColor,
    NSEventMaskLeftMouseDown,
    NSEventMaskRightMouseDown,
    NSEventModifierFlagControl,
    NSEventTypeRightMouseDown,
    NSFont,
    NSMakeRect,
    NSMenu,
    NSMenuItem,
    NSStatusBar,
    NSTextField,
    NSVariableStatusItemLength,
    NSView,
)
from Foundation import NSObject, NSRunLoop, NSRunLoopCommonModes, NSTimer
from PyObjCTools import AppHelper

from hookjump import app_bundle, strip
from hookjump.adapters.carbon_hotkeys import CarbonHotkeys, HotkeyError
from hookjump.adapters.keyboard import types_something
from hookjump.adapters.spotify import Spotify, SpotifyNotInstalled
from hookjump.adapters.storage import Store, default_path
from hookjump.adapters.turntable import SongControl
from hookjump.booth import Booth
from hookjump.door import DoorKeeper, knock
from hookjump.face import Mood
from hookjump.icon import hook_icon
from hookjump.panel import Part
from hookjump.panel_view import SeaPanel
from hookjump.recorder import record
from hookjump.shortcut import DEFAULTS, Shortcut, to_hold, unheld
from hookjump.strip_view import StripWindow
from hookjump.words import (
    DELETED_EVERYTHING,
    NOTHING_KEPT,
    NOTHING_LEAVES,
    SONG_CHANGED,
    describe_forget,
    describe_forget_learned,
    describe_ignore,
    describe_jump,
    describe_pause,
    describe_pin,
    describe_record,
    describe_remove_pin,
    describe_track_again,
    describe_typed_time,
    parse_clock,
    record_name,
    shorten,
    unnamed_songs,
)

TICK_S = 1.0
_NAMES = ("jump", "pin")
_DEFAULTS = DEFAULTS
_ACCESSORY = 1  # NSApplicationActivationPolicyAccessory: no Dock icon
_FIRST_BUTTON = 1000  # NSAlertFirstButtonReturn
_CRITICAL = 2  # NSAlertStyleCritical
_SONG_BUTTONS = {
    Part.PREVIOUS: SongControl.PREVIOUS,
    Part.PLAY_PAUSE: SongControl.PLAY_PAUSE,
    Part.NEXT: SongControl.NEXT,
}


class _Call(NSObject):
    """Objective-C target for timers and menu items: calls a Python function."""

    def initWithFunction_(self, function):  # noqa: N802
        self = self.init()
        self._function = function
        return self

    def fire_(self, _sender):  # noqa: N802
        self._function()


class _MenuWatch(NSObject):
    """The menu's delegate: fill it just before it opens, know while it is open."""

    def initWithOwner_(self, owner):  # noqa: N802
        self = self.init()
        self._owner = owner
        return self

    def menuNeedsUpdate_(self, _menu):  # noqa: N802
        self._owner.fill_menu()

    def menuWillOpen_(self, _menu):  # noqa: N802
        self._owner.menu_open = True

    def menuDidClose_(self, _menu):  # noqa: N802
        self._owner.menu_open = False


class _Fill(NSObject):
    """A submenu's delegate: fill it only when it opens, so a long list of
    songs never slows down the menu above it."""

    def initWithFunction_(self, function):  # noqa: N802
        self = self.init()
        self._function = function
        return self

    def menuNeedsUpdate_(self, menu):  # noqa: N802
        self._function(menu)


class MenuBar:
    def __init__(self, store: Store, booth: Booth) -> None:
        self._store = store
        self._booth = booth
        self._player_problem: str | None = None
        self._hotkey_problem: str | None = None
        self._wanted = _DEFAULTS  # the shortcuts kept; self.keys, those bound
        self._last_answer: str | None = None
        self._mood: Mood | None = None
        self._keep: list[NSObject] = []  # Objective-C targets must stay alive
        # Targets of the current menu only: replaced at every fill, so opening
        # the menu all day does not pile them up (the leak in rumps, #232).
        self._menu_targets: list[NSObject] = []
        self.menu_open = False

        self._item = NSStatusBar.systemStatusBar().statusItemWithLength_(
            NSVariableStatusItemLength
        )
        self._item.button().setImagePosition_(1)  # the hook alone: NSImageOnly
        self._strip = StripWindow()
        self._menu = NSMenu.alloc().init()
        watch = _MenuWatch.alloc().initWithOwner_(self)
        self._keep.append(watch)
        self._menu.setDelegate_(watch)
        # A click on the hook opens the sea panel; a right click or a
        # Control-click opens the menu, as on Windows.
        self._panel = SeaPanel(self._panel_pressed)
        clicks = _Call.alloc().initWithFunction_(self._hook_clicked)
        self._keep.append(clicks)
        button = self._item.button()
        button.setTarget_(clicks)
        button.setAction_("fire:")
        button.sendActionOn_(NSEventMaskLeftMouseDown | NSEventMaskRightMouseDown)

        self._hotkeys: CarbonHotkeys | None = None
        try:
            self._hotkeys = CarbonHotkeys()
        except HotkeyError as error:
            self._hotkey_problem = f"{error}. Use the command: hookjump jump"
        stored = (self._store.shortcut(name) for name in _NAMES)
        self._use(
            tuple(
                Shortcut.from_int(value) if value else default
                for value, default in zip(stored, _DEFAULTS, strict=True)
            )
        )
        self._door = DoorKeeper(self._on_knock)

        # In the common modes, not only the default one: a scheduled timer stops
        # while a menu is open, and the first try lost 3-11 s of samples so.
        timer = NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
            TICK_S, self._target(self.tick), "fire:", None, True
        )
        NSRunLoop.currentRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)
        self.tick()

    # Called every second, and by the hotkeys and the door ------------------

    def tick(self) -> None:
        try:
            self._booth.tick()
            self._player_problem = None
        except PermissionError as error:
            self._player_problem = str(error)
        except Exception:  # noqa: BLE001  one bad second must not stop the app
            traceback.print_exc()
        self._show_mood(Mood.RESTING if self._player_problem else self._booth.mood())
        if self._panel.visible:  # the float moves along while the panel is open
            self._panel.update(self._booth.chart())

    def jump(self) -> dict:
        try:
            jumped = self._booth.jump()
        except PermissionError as error:
            self._player_problem = str(error)
            return {"status": "player_unavailable"}
        result = jumped.result
        landing = jumped.landing.value if jumped.landing else None
        self._last_answer = describe_jump(
            result.status.value, result.target_ms, landing
        )
        self._show_strip(strip.for_jump(jumped))
        return {
            "status": result.status.value,
            "target_ms": result.target_ms,
            "landing": landing,
        }

    def pin(self) -> dict:
        try:
            pinned = self._booth.pin()
        except PermissionError as error:
            self._player_problem = str(error)
            return {}
        return self._pinned(pinned)

    def quit(self) -> None:
        self._panel.hide()
        if self._hotkeys:
            self._hotkeys.unbind_all()
        self._door.close()
        self._store.close()
        NSStatusBar.systemStatusBar().removeStatusItem_(self._item)
        AppHelper.stopEventLoop()

    # The face and the menu ----------------------------------------------------

    def _on_knock(self, action: str) -> dict:
        return self.jump() if action == "jump" else self.pin()

    def _show_mood(self, mood: Mood) -> None:
        if mood is not self._mood:
            self._item.button().setImage_(hook_icon(mood))
            self._mood = mood

    def _show_strip(self, scene: strip.Scene) -> None:
        # While the panel is open, it says what happened itself. Not over the
        # open menu either, which hangs from the hook too; its first line says
        # what happened anyway.
        if self._panel.visible:
            self._panel.update(self._booth.chart())
            self._panel.say(scene.words)
        elif not self.menu_open:
            self._strip.show(scene, self._item.button())

    # The hook: a click opens the panel, a right click the menu -----------------

    def _hook_clicked(self) -> None:
        event = NSApp.currentEvent()
        right = event is not None and (
            event.type() == NSEventTypeRightMouseDown
            or bool(event.modifierFlags() & NSEventModifierFlagControl)
        )
        if right:
            self._panel.hide()
            # Given the menu for this one click, the hook opens it as usual.
            self._item.setMenu_(self._menu)
            self._item.button().performClick_(None)
            self._item.setMenu_(None)
        else:
            self._panel.toggle(
                self._booth.chart(), self._key_words(), self._item.button()
            )

    def _key_words(self) -> tuple[str | None, str | None]:
        """The jump and pin keys, for the panel's buttons; none when unbound."""
        if self._hotkeys is None or self._hotkey_problem:
            return None, None
        jump, pin = self.keys
        return (str(jump) if jump else None), (str(pin) if pin else None)

    def _panel_pressed(self, part: Part, ms: int | None) -> None:
        if part is Part.LINE and ms is not None:
            self._pinned(self._booth.pin_at(ms, exact=False))
        elif part is Part.REMOVE_PIN:
            reading = self._booth.reading
            if reading is not None and reading.track_id is not None:
                self._remove_pin(reading.track_id)
                self._panel.say(self._last_answer or "")
        elif part is Part.JUMP:
            self.jump()
        elif part is Part.PIN:
            self.pin()
        elif part in _SONG_BUTTONS:
            self._booth.control(_SONG_BUTTONS[part])
            self.tick()  # the play button's sign follows soon
        self._panel.update(self._booth.chart())

    # The menu: what was last said, then what can be done -------------------

    def fill_menu(self) -> None:
        self._menu.removeAllItems()
        self._menu_targets = []
        notes = [
            self._last_answer,
            self._player_problem,
            self._hotkey_problem,
            unheld(self._wanted, self.keys),
        ]
        for index, note in enumerate(notes):
            if note:
                self._note(self._menu, note if index == 0 else f"⚠︎ {note}")
        if any(notes):
            self._menu.addItem_(NSMenuItem.separatorItem())

        reading = self._booth.reading
        track = reading.track_id if reading else None
        if track is not None:
            song = NSMenu.alloc().init()
            self._action(song, "Pin at a Time…", lambda: self._pin_typed(track))
            if self._store.pin(track) is not None:
                self._action(song, "Remove the Pin", lambda: self._remove_pin(track))
            ignored = self._store.is_ignored(track)
            if not ignored:  # a song not tracked has learned nothing to forget
                self._action(
                    song,
                    "Forget What Was Learned",
                    lambda: self._forget_learned(track),
                )
            self._action(song, "Forget This Song", lambda: self._forget(track))
            if ignored:
                self._action(song, "Track This Song Again", lambda: self._track(track))
            else:
                self._action(song, "Don't Track This Song", lambda: self._ignore(track))
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                "This Song", None, ""
            )
            item.setSubmenu_(song)
            self._menu.addItem_(item)
        pause = self._action(self._menu, "Pause Learning", self._toggle_pause)
        pause.setState_(1 if self._store.learning_paused() else 0)
        kept = NSMenu.alloc().init()
        fill = _Fill.alloc().initWithFunction_(self._fill_kept)
        self._menu_targets.append(fill)  # a menu does not keep its delegate alive
        kept.setDelegate_(fill)
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "What hookjump Keeps", None, ""
        )
        item.setSubmenu_(kept)
        self._menu.addItem_(item)

        self._menu.addItem_(NSMenuItem.separatorItem())
        jump_key, pin_key = self.keys
        keys = NSMenu.alloc().init()
        self._action(
            keys,
            f"Change the Jump Shortcut{f' ({jump_key})' if jump_key else ''}…",
            lambda: self._change(0),
        )
        self._action(
            keys,
            f"Change the Pin Shortcut{f' ({pin_key})' if pin_key else ''}…",
            lambda: self._change(1),
        )
        if self.keys != _DEFAULTS:
            self._action(
                keys, "Reset to {} and {}".format(*_DEFAULTS), self._reset_keys
            )
        held = [f"{k} {w}" for k, w in ((jump_key, "jump"), (pin_key, "pin")) if k]
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            f"Shortcuts: {' · '.join(held) or 'none'}", None, ""
        )
        item.setSubmenu_(keys)
        self._menu.addItem_(item)
        login = self._action(self._menu, "Open at Login", self._toggle_login)
        bundle = self._bundle()
        login.setState_(1 if bundle and app_bundle.opens_at_login(bundle) else 0)
        self._menu.addItem_(NSMenuItem.separatorItem())
        self._action(self._menu, "Forget Everything Learned…", self._forget_all_learned)
        self._action(self._menu, "Delete Everything…", self._delete_everything)
        self._action(self._menu, "Quit hookjump", self.quit, key="q")

    def _fill_kept(self, menu: NSMenu) -> None:
        """Each named song, with what is kept about it one level further; the
        songs kept before names were, in one line: they get a name when they
        play again."""
        menu.removeAllItems()
        records = self._booth.records()
        if not records:
            for line in NOTHING_KEPT:
                self._note(menu, line)
        unnamed = 0
        for song in records:
            name = record_name(song)
            if name is None:
                unnamed += 1
                continue
            facts = NSMenu.alloc().init()
            for line in describe_record(song):
                self._note(facts, line)
            short = shorten(name)
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                short, None, ""
            )
            if short != name:
                item.setToolTip_(name)  # the whole name, on hover
            item.setSubmenu_(facts)
            menu.addItem_(item)
        if unnamed:
            self._note(menu, unnamed_songs(unnamed))
        menu.addItem_(NSMenuItem.separatorItem())
        self._note(menu, NOTHING_LEAVES)

    # What the menu does ---------------------------------------------------------

    def _pin_typed(self, track: str) -> None:
        # A problem stays in the dialog to be fixed, as on Windows: it opens
        # again with the words typed, and what is wrong with them in red.
        text, problem = "", None
        while True:
            typed = self._ask(
                "Pin at a time", "When does your favorite part start?", text, problem
            )
            if typed is None:
                return
            text = typed
            ms = parse_clock(text)
            reading = self._booth.reading
            same = reading is not None and reading.track_id == track
            problem = describe_typed_time(ms, reading.duration_ms if same else None)
            if problem is None:
                break
        if not self._booth.reading or self._booth.reading.track_id != track:
            self._last_answer = SONG_CHANGED
        else:
            self._pinned(self._booth.pin_at(ms, exact=True))

    def _pinned(self, pinned) -> dict:  # Pinned -> the door's reply
        at_ms = pinned.pin.at_ms if pinned.pin else None
        exact = bool(pinned.pin and pinned.pin.typed)
        self._last_answer = describe_pin(at_ms, exact)
        self._show_mood(self._booth.mood())
        self._show_strip(strip.for_pin(pinned))
        return {"pinned_ms": at_ms}

    def _remove_pin(self, track: str) -> None:
        self._store.clear_pin(track)
        self._last_answer = describe_remove_pin(True)
        self._show_mood(self._booth.mood())

    def _forget(self, track: str) -> None:
        self._store.forget_track(track)
        self._last_answer = describe_forget(True)
        self._show_mood(self._booth.mood())

    def _ignore(self, track: str) -> None:
        self._store.ignore(track)
        self._last_answer = describe_ignore(True)
        self._show_mood(self._booth.mood())

    def _track(self, track: str) -> None:
        self._store.unignore(track)
        self._last_answer = describe_track_again(True)

    def _toggle_pause(self) -> None:
        paused = not self._store.learning_paused()
        self._store.set_learning_paused(paused)
        self._last_answer = describe_pause(paused)
        self._show_mood(self._booth.mood())

    def _bundle(self) -> Path | None:
        """hookjump.app, when this runs from it (its launcher says so)."""
        path = os.environ.get("HOOKJUMP_BUNDLE")
        return Path(path) if path else None

    def _toggle_login(self) -> None:
        bundle = self._bundle()
        if bundle is None:
            self._tell(
                "Open at login needs hookjump.app",
                "hookjump is running from a terminal now. Run hookjump install"
                " once; then open hookjump.app and turn this on in its menu.",
            )
            return
        on = not app_bundle.opens_at_login(bundle)
        try:
            app_bundle.open_at_login(on, bundle)
        except app_bundle.InstallError as error:
            self._last_answer = str(error)
            return
        self._last_answer = (
            "hookjump opens when you log in."
            if on
            else "hookjump no longer opens at login."
        )

    def _forget_learned(self, track: str) -> None:
        self._store.forget_learned(track)
        self._last_answer = describe_forget_learned(every_song=False)
        self._show_mood(self._booth.mood())

    def _forget_all_learned(self) -> None:
        if self._confirm(
            "Forget what hookjump learned?",
            "Where you rewound or skipped to in every song, and the playback"
            " positions it learns from. Your pins, the songs you asked it not to"
            " track and its settings stay. This cannot be undone.",
            "Forget",
        ):
            self._store.forget_learned()
            self._last_answer = describe_forget_learned(every_song=True)
            self._show_mood(self._booth.mood())

    def _delete_everything(self) -> None:
        if self._confirm(
            "Delete everything hookjump knows?",
            "Your pins, everything learned from your listening, the songs you asked"
            " it not to track and its settings. This cannot be undone.",
            "Delete Everything",
        ):
            self._store.forget_all()
            self._last_answer = DELETED_EVERYTHING
            self._use(_DEFAULTS)  # the stored shortcuts went with the settings
            self._show_mood(self._booth.mood())

    # Shortcuts --------------------------------------------------------------------

    def _bind(self, keys: tuple[Shortcut | None, Shortcut | None]) -> bool:
        if self._hotkeys is None:
            return False
        self._hotkeys.unbind_all()
        try:
            for key, action in zip(keys, (self.jump, self.pin), strict=True):
                if key is not None:
                    self._hotkeys.bind(key, action)
        except HotkeyError as error:
            self._hotkeys.unbind_all()
            self._hotkey_problem = f"{error}. Use the command: hookjump jump"
            return False
        self._hotkey_problem = None
        return True

    def _use(self, wanted: tuple[Shortcut, Shortcut]) -> None:
        """Bind ``wanted``, but not a chosen one that would take a character."""
        self._wanted = wanted
        self.keys = to_hold(wanted, types_something)
        self._bind(self.keys)

    def _change(self, index: int) -> None:
        old = self.keys
        if self._hotkeys:
            self._hotkeys.unbind_all()  # or pressing the old one would jump
        what = ("jump to the best part", "pin the playing spot")[index]
        new = record(what, old[index], old[1 - index])
        if new is None:
            self._bind(old)
            return
        keys = (new, old[1]) if index == 0 else (old[0], new)
        if self._bind(keys):
            self.keys = keys
            wanted = list(self._wanted)
            wanted[index] = new
            self._wanted = (wanted[0], wanted[1])
            self._store.set_shortcut(_NAMES[index], new.to_int())
            self._last_answer = f"{new} now {('jumps', 'pins')[index]}."
        else:  # macOS refused it (15.0 and 15.1 refuse ⌥ alone): keep the old pair
            self._bind(old)
            stays = f"; {old[index]} stays." if old[index] else "."
            self._last_answer = f"macOS did not accept {new}{stays}"

    def _reset_keys(self) -> None:
        for name in _NAMES:
            self._store.set_shortcut(name, 0)
        self._use(_DEFAULTS)
        if self.keys == _DEFAULTS:
            self._last_answer = "Shortcuts are {} and {} again.".format(*_DEFAULTS)

    # Small helpers ----------------------------------------------------------------

    def _ask(
        self, title: str, question: str, text: str = "", problem: str | None = None
    ) -> str | None:
        alert = NSAlert.alloc().init()
        alert.setMessageText_(title)
        alert.setInformativeText_(question)
        alert.addButtonWithTitle_("Pin")
        alert.addButtonWithTitle_("Cancel")
        width, below = 240, 22 if problem else 0
        box = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, width, 24 + below))
        field = NSTextField.alloc().initWithFrame_(NSMakeRect(0, below, 140, 24))
        field.setPlaceholderString_("1:23")
        field.setStringValue_(text)
        box.addSubview_(field)
        if problem:
            # What is wrong, under the box, in red: the dialog asks again.
            note = NSTextField.labelWithString_(problem)
            note.setFrame_(NSMakeRect(0, 0, width, 18))
            note.setTextColor_(NSColor.systemRedColor())
            note.setFont_(NSFont.systemFontOfSize_(NSFont.smallSystemFontSize()))
            box.addSubview_(note)
        alert.setAccessoryView_(box)
        alert.window().setInitialFirstResponder_(field)
        # An app without a Dock icon must step forward, or the alert opens
        # behind the other windows (what happens to rumps, issue #225).
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        if alert.runModal() != _FIRST_BUTTON:
            return None
        return str(field.stringValue())

    def _tell(self, title: str, text: str) -> None:
        alert = NSAlert.alloc().init()
        alert.setMessageText_(title)
        alert.setInformativeText_(text)
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        alert.runModal()

    def _confirm(self, title: str, text: str, button: str) -> bool:
        alert = NSAlert.alloc().init()
        alert.setAlertStyle_(_CRITICAL)
        alert.setMessageText_(title)
        alert.setInformativeText_(text)
        action = alert.addButtonWithTitle_(button)
        alert.addButtonWithTitle_("Cancel")  # Esc
        # Red, and not on Return: a slip of the key must not delete what
        # cannot come back, as on Windows, where Cancel is the default.
        action.setHasDestructiveAction_(True)
        action.setKeyEquivalent_("")
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        return alert.runModal() == _FIRST_BUTTON

    def _note(self, menu: NSMenu, text: str) -> None:
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(text, None, "")
        item.setEnabled_(False)
        menu.addItem_(item)

    def _action(
        self, menu: NSMenu, title: str, function: Callable[[], None], key: str = ""
    ) -> NSMenuItem:
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            title, "fire:", key
        )
        target = _Call.alloc().initWithFunction_(function)
        self._menu_targets.append(target)
        item.setTarget_(target)
        menu.addItem_(item)
        return item

    def _target(self, function: Callable[[], None]) -> NSObject:
        target = _Call.alloc().initWithFunction_(function)
        self._keep.append(target)
        return target


def run() -> int:
    """Start the menu bar app; returns when it quits."""
    if knock("ping", timeout_s=0.5) is not None:
        print("hookjump is already running.", file=sys.stderr)
        return 1
    try:
        spotify = Spotify()
    except SpotifyNotInstalled:
        print("hookjump needs the Spotify desktop app.", file=sys.stderr)
        return 1
    NSApplication.sharedApplication().setActivationPolicy_(_ACCESSORY)
    store = Store(default_path())
    bar = MenuBar(store, Booth(store, spotify))
    held = [f"{k} {w}" for k, w in zip(bar.keys, ("jumps", "pins"), strict=True) if k]
    keys = f": {', '.join(held)}" if held else ""
    print(f"hookjump is running{keys}. Quit from the hook.", flush=True)
    AppHelper.runEventLoop(installInterrupt=True)
    return 0
