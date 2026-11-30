"""The sea panel, opened by a click on the hook.

The playing song as a line through the phone's water, what the hook is, the
song buttons, and Jump and Pin; a click on the line pins that second. A
window just under the hook, as Windows' stands above the clock: it closes when
clicked away from, with Esc, or with another click on the hook, and Tab,
Return and Space work its buttons, without taking the keyboard from the app in
front for longer than it is open.

While the song plays, the sea moves as on the phone (hookjump.motion): the
contours swell and drift, the surface rolls, the current bends the line, the
float bobs and tilts and glides after a seek, bubbles rise from the hook; a
new pin is cast, a removed one reeled in. Nothing moves with the Mac's Reduce
motion on, and nothing is drawn while nothing moves.

What goes where is decided in hookjump.panel; this draws it as the Windows
app's PanelWindow.cs does, and passes on what is pressed.
"""

import math
import time
from collections.abc import Callable

import objc
from AppKit import (
    NSAffineTransform,
    NSBackingStoreBuffered,
    NSBezierPath,
    NSColor,
    NSCursor,
    NSEventModifierFlagShift,
    NSMakeRect,
    NSPanel,
    NSScreen,
    NSStatusWindowLevel,
    NSTrackingActiveAlways,
    NSTrackingArea,
    NSTrackingInVisibleRect,
    NSTrackingMouseEnteredAndExited,
    NSTrackingMouseMoved,
    NSView,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSWindowCollectionBehaviorMoveToActiveSpace,
    NSWindowCollectionBehaviorTransient,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
    NSWorkspace,
)
from Foundation import (
    NSMakePoint,
    NSMaxX,
    NSMaxY,
    NSMinX,
    NSObject,
    NSRunLoop,
    NSRunLoopCommonModes,
    NSTimer,
)

from hookjump import draw, fonts, panel, sea
from hookjump.adapters.turntable import SongControl
from hookjump.chart import Chart
from hookjump.motion import LEAP as _LEAP
from hookjump.motion import (
    RIPPLE_SECONDS,
    HookChange,
    HookFrame,
    HookWords,
    SeaClock,
    bob,
    glide_offset,
    glide_settled,
    line_sway,
    tilt,
)
from hookjump.panel import Box, Part, TimeKind
from hookjump.placement import under_hook
from hookjump.playback import unix_ms
from hookjump.words import clock

_RADIUS = 12.0
_FRAME_S = 1 / 60  # while a pin is cast or reeled, or the float glides
_SEA_S = 1 / 30  # while only the sea moves, slowly: half the work
# While only the sea moves, only its band is drawn again: the words and the
# buttons above and below it stay as they are, and words are the costly part.
_BAND_TOP, _BAND_BOTTOM = panel.SEA_TOP - 10, panel.TIMES_TOP + 20
_STILL_S = 0.1  # with motion off, the float still moves on between reports
_ESC, _TAB, _RETURN, _ENTER, _SPACE = 53, 48, 36, 76, 49


class _Window(NSPanel):
    """A borderless panel that can still take the keyboard, for Tab and Esc."""

    def canBecomeKeyWindow(self):  # noqa: N802
        return True

    def canBecomeMainWindow(self):  # noqa: N802
        return False


class _Watch(NSObject):
    """Hears the panel lose the keyboard: it was clicked away from."""

    def initWithOwner_(self, owner):  # noqa: N802
        self = objc.super(_Watch, self).init()
        if self is None:
            return None
        self.owner = owner
        return self

    def windowDidResignKey_(self, _note):  # noqa: N802
        self.owner.hide()

    def fire_(self, _timer):  # noqa: N802
        self.owner.tick()


class PanelView(NSView):
    """Passes the panel's events to its SeaPanel, and lets it draw."""

    def initWithFrame_(self, frame):  # noqa: N802
        self = objc.super(PanelView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.owner = None
        return self

    def isFlipped(self):  # noqa: N802  y downwards, as in hookjump.panel
        return True

    def acceptsFirstResponder(self):  # noqa: N802
        return True

    def acceptsFirstMouse_(self, _event):  # noqa: N802  the first click acts
        return True

    def updateTrackingAreas(self):  # noqa: N802
        objc.super(PanelView, self).updateTrackingAreas()
        for area in list(self.trackingAreas()):
            self.removeTrackingArea_(area)
        options = (
            NSTrackingMouseMoved
            | NSTrackingMouseEnteredAndExited
            | NSTrackingActiveAlways
            | NSTrackingInVisibleRect
        )
        self.addTrackingArea_(
            NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
                self.bounds(), options, self, None
            )
        )

    def mouseMoved_(self, event):  # noqa: N802
        self.owner.pointer(*self._at(event))

    def mouseExited_(self, _event):  # noqa: N802
        self.owner.pointer_left()

    def mouseDown_(self, event):  # noqa: N802
        self.owner.mouse_down(*self._at(event))

    def mouseUp_(self, event):  # noqa: N802
        self.owner.mouse_up(*self._at(event))

    def keyDown_(self, event):  # noqa: N802
        shift = bool(event.modifierFlags() & NSEventModifierFlagShift)
        if not self.owner.key(event.keyCode(), shift):
            objc.super(PanelView, self).keyDown_(event)

    def drawRect_(self, dirty):  # noqa: N802
        self.owner.draw(dirty)

    @objc.python_method
    def _at(self, event) -> tuple[float, float]:
        point = self.convertPoint_fromView_(event.locationInWindow(), None)
        scale = self.owner.scale
        return point.x / scale, point.y / scale  # back to the grid's points


class SeaPanel:
    """The panel: made once, opened and closed by clicks on the hook."""

    def __init__(self, press: Callable[[Part, int | None], None]) -> None:
        self._press = press
        window = _Window.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, panel.WIDTH, panel.FULL_HEIGHT),
            NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel,
            NSBackingStoreBuffered,
            True,
        )
        window.setOpaque_(False)
        window.setBackgroundColor_(NSColor.clearColor())
        window.setHasShadow_(True)
        window.setLevel_(NSStatusWindowLevel)
        window.setCollectionBehavior_(
            NSWindowCollectionBehaviorMoveToActiveSpace
            | NSWindowCollectionBehaviorTransient
            | NSWindowCollectionBehaviorIgnoresCycle
            | NSWindowCollectionBehaviorFullScreenAuxiliary
        )
        window.setHidesOnDeactivate_(False)  # hookjump is never the active app
        window.setReleasedWhenClosed_(False)
        self._watch = _Watch.alloc().initWithOwner_(self)
        window.setDelegate_(self._watch)
        view = PanelView.alloc().initWithFrame_(
            NSMakeRect(0, 0, panel.WIDTH, panel.FULL_HEIGHT)
        )
        view.owner = self
        window.setContentView_(view)
        self._window, self._view = window, view
        self._timer = None
        self._hook_button = None
        self.chart: Chart | None = None
        self._keys: tuple[str | None, str | None] = (None, None)
        self._answer: str | None = None
        self._hover = self._down = self._focus = Part.NONE
        self._focus_shown = False
        self._pointer_x: float | None = None
        self._closed_at = 0.0
        self.scale = 1.0  # of the grid's size; set by the screen it opens on
        # Motion, slow and calm as on the phone, and none with Reduce motion.
        self._motion = False
        self._sea = SeaClock()
        self._last_frame = 0.0
        self._interval = 0.0  # the timer's; 0 while it is stopped
        self._seen: HookWords | None = None
        self._change: HookChange | None = None
        self._change_at = 0.0
        self._target_x: float | None = None  # where the float should be
        self._drawn_x: float | None = None  # and where it was drawn
        self._glide_from = 0.0
        self._glide_at = 0.0
        self._gliding = False

    @property
    def visible(self) -> bool:
        return bool(self._window.isVisible())

    # Opening and closing -------------------------------------------------------

    def toggle(self, chart: Chart | None, keys, hook_button) -> None:
        """A click on the hook: opens the panel, or closes it if open.
        ``keys``: the jump and pin shortcuts as words, or None."""
        if self.visible:
            self.hide()
        elif panel.opens_on_click(_now_ms(), self._closed_at):
            self.show(chart, keys, hook_button)

    def show(self, chart: Chart | None, keys, hook_button) -> None:
        self._hook_button = hook_button
        self._keys = keys
        self._answer = None
        self._focus, self._focus_shown = Part.NONE, False
        self._hover, self._down, self._pointer_x = Part.NONE, Part.NONE, None
        workspace = NSWorkspace.sharedWorkspace()
        self._motion = not workspace.accessibilityDisplayShouldReduceMotion()
        # What is there when it opens is simply there: only changes move.
        self._seen = HookWords.of(chart) if chart else None
        self._change = None
        self._target_x = self._drawn_x = None
        self._gliding = False
        self._last_frame = time.monotonic()
        self.chart = chart
        self._place()
        self._window.makeKeyAndOrderFront_(None)
        self._window.makeFirstResponder_(self._view)
        self._schedule()

    def update(self, chart: Chart | None) -> None:
        """The song as it is now; a song starting or ending changes the
        height, and a new or removed pin is cast or reeled."""
        if not self.visible:
            return
        resized = (chart is None) != (self.chart is None)
        self.chart = chart
        if resized:
            self._place()
        after = HookWords.of(chart) if chart else None
        if after is not None:
            change = HookChange.of(self._seen, after, self._motion)
            if change is not None:
                self._change, self._change_at = change, time.monotonic()
        self._seen = after
        self._schedule()
        self.redraw()

    def say(self, words: str) -> None:
        """What a press or a key did, said in the panel while it is open."""
        self._answer = words
        self.redraw()

    def hide(self) -> None:
        if not self.visible:
            return
        self._window.orderOut_(None)
        self._stop()
        self._closed_at = _now_ms()
        self._hover, self._down, self._pointer_x = Part.NONE, Part.NONE, None

    def redraw(self) -> None:
        self._view.setNeedsDisplay_(True)

    def _redraw_sea(self) -> None:
        """Only the band the sea moves in."""
        top, bottom = _BAND_TOP * self.scale, _BAND_BOTTOM * self.scale
        band = NSMakeRect(0, top, panel.WIDTH * self.scale, bottom - top)
        self._view.setNeedsDisplayInRect_(band)

    def _place(self) -> None:
        """Under the hook, on the hook's screen, at that screen's size."""
        hook = self._hook_button.window() if self._hook_button else None
        screen = (hook.screen() if hook else None) or NSScreen.mainScreen()
        visible = screen.visibleFrame()
        # Asked anew each time: the hook may be on another screen now.
        self.scale = panel.scale_for(visible.size.height)
        width = panel.WIDTH * self.scale
        height = panel.height_for(self.chart is not None) * self.scale
        hook_right = NSMaxX(hook.frame()) if hook else NSMaxX(visible)
        x, y = under_hook(
            hook_right,
            NSMinX(visible),
            NSMaxX(visible),
            NSMaxY(visible),
            width,
            height,
        )
        self._window.setFrame_display_(NSMakeRect(x, y, width, height), True)
        self._view.setFrame_(NSMakeRect(0, 0, width, height))
        self.redraw()

    # When it draws: every frame while something moves, now and then while
    # only the float goes on with the song, and not at all when nothing moves.

    def tick(self) -> None:
        now = time.monotonic()
        playing = self.chart is not None and self.chart.playing
        elapsed_ms = int((now - self._last_frame) * 1000)
        self._sea.advance(elapsed_ms, playing, self._motion)
        self._last_frame = now
        if self._quick() or not self._motion:
            self.redraw()
        elif playing:
            self._redraw_sea()
        self._schedule()

    def _moving(self) -> bool:
        """Anything moving: a quick move, or the sea of a playing song."""
        playing = self.chart is not None and self.chart.playing
        return self._quick() or (self._motion and playing)

    def _quick(self) -> bool:
        """A cast or a reel, the ripple after a cast, or a gliding float."""
        change = self._change
        if change is not None:
            ripple = RIPPLE_SECONDS if change.cast else 0
            if _since(self._change_at) < change.seconds + ripple:
                return True
        return self._gliding

    def _schedule(self) -> None:
        playing = self.chart is not None and self.chart.playing
        if not self.visible:
            wanted = 0.0
        elif self._quick():
            wanted = _FRAME_S
        elif self._motion and playing:
            wanted = _SEA_S
        else:
            wanted = _STILL_S if playing else 0.0
        if wanted == self._interval:
            return
        self._stop()
        if wanted:
            self._timer = (
                NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
                    wanted, self._watch, "fire:", None, True
                )
            )
            NSRunLoop.currentRunLoop().addTimer_forMode_(
                self._timer, NSRunLoopCommonModes
            )
            self._interval = wanted

    def _stop(self) -> None:
        if self._timer is not None:
            self._timer.invalidate()
            self._timer = None
        self._interval = 0.0

    # What it hears ---------------------------------------------------------------

    def _hit(self, x: float, y: float) -> Part:
        pinned = self.chart.pinned if self.chart else False
        return panel.hit(x, y, self.chart is not None, pinned)

    def pointer(self, x: float, y: float) -> None:
        hover = self._hit(x, y)
        pointer_x = None
        if hover is Part.LINE:
            pointer_x = min(max(x, panel.LINE_LEFT), panel.LINE_RIGHT)
        cursor = (
            NSCursor.arrowCursor()
            if hover is Part.NONE
            else NSCursor.pointingHandCursor()
        )
        cursor.set()
        if (hover, pointer_x) != (self._hover, self._pointer_x):
            self._hover, self._pointer_x = hover, pointer_x
            self.redraw()

    def pointer_left(self) -> None:
        self._hover, self._pointer_x = Part.NONE, None
        NSCursor.arrowCursor().set()
        self.redraw()

    def mouse_down(self, x: float, y: float) -> None:
        self._down = self._hit(x, y)
        self.redraw()

    def mouse_up(self, x: float, y: float) -> None:
        up = self._hit(x, y)
        if up is not Part.NONE and up is self._down:
            self._pressed(up, x)
        self._down = Part.NONE
        self.redraw()

    def key(self, code: int, shift: bool) -> bool:
        """Esc closes; Tab and Shift-Tab choose; Return and Space press."""
        if code == _ESC:
            self.hide()
            return True
        if code == _TAB:
            pinned = self.chart.pinned if self.chart else False
            self._focus = panel.next_focus(
                self._focus, shift, self.chart is not None, pinned
            )
            self._focus_shown = True
            self.redraw()
            return True
        if code in (_RETURN, _ENTER, _SPACE) and self._focus is not Part.NONE:
            self._pressed(self._focus, None)
            return True
        return False

    def _pressed(self, part: Part, x: float | None) -> None:
        if part is Part.LINE:
            if self.chart is not None and x is not None:
                self._press(part, panel.ms_at(x, self.chart.duration_ms))
            return
        self._press(part, None)

    # What it shows ---------------------------------------------------------------

    def draw(self, dirty=None) -> None:
        # Only the sea's band to draw again: what lies above and below it is
        # already there, and drawing it is left out.
        band_only = dirty is not None and (
            dirty.origin.y >= _BAND_TOP * self.scale - 1
            and dirty.origin.y + dirty.size.height <= _BAND_BOTTOM * self.scale + 1
        )
        grid = NSAffineTransform.transform()
        grid.scaleBy_(self.scale)
        grid.concat()
        height = panel.height_for(self.chart is not None)
        shape = draw.rounded(0.5, 0.5, panel.WIDTH - 1, height - 1, _RADIUS)
        draw.color(sea.WATER).setFill()
        shape.fill()
        draw.stroke(shape, sea.CONTOUR, 1)
        shape.addClip()  # the water's contours stay inside the round corners
        if self.chart is None:
            self._nothing()
        else:
            self._song(self.chart, band_only)

    def _nothing(self) -> None:
        draw.text(
            "Nothing playing",
            fonts.font("barlow_bold", 26),
            _box(panel.TITLE),
            sea.INK,
            True,
        )
        draw.text(
            "Play a song in Spotify, and it shows here as a line.",
            fonts.font("barlow_medium", 15),
            (panel.PAD, 48, panel.WIDTH - 2 * panel.PAD, 44),
            sea.INK,
            False,
        )

    def _song(self, chart: Chart, band_only: bool = False) -> None:
        now = chart.now_at(unix_ms())
        if not band_only:
            self._header(chart)
        self._water()
        # A cast or a reel on its way, if one is.
        frame = None
        change = self._change
        if change is not None and _since(self._change_at) < change.seconds:
            frame = change.at(_since(self._change_at))
        self._line(chart, now, frame)
        self._times(chart, now)
        if band_only:
            return
        # The old words fade out as a cast or a reel starts; the new ones come
        # once it is done.
        if frame is not None and change is not None:
            self._hook_words(change.before, frame.old_words, settled=False)
        words = frame.words if frame is not None else 1.0
        self._hook_words(HookWords.of(chart), words, settled=frame is None)
        if self._answer:
            draw.text(
                self._answer, fonts.font("plex", 11), _box(panel.ANSWER), sea.INK, False
            )
        playing = chart.playing
        self._song_button(panel.PREVIOUS, Part.PREVIOUS, SongControl.PREVIOUS, playing)
        self._song_button(
            panel.PLAY_PAUSE, Part.PLAY_PAUSE, SongControl.PLAY_PAUSE, playing
        )
        self._song_button(panel.NEXT, Part.NEXT, SongControl.NEXT, playing)
        self._button(panel.JUMP, "Jump", self._keys[0], Part.JUMP, filled=True)
        self._button(panel.PIN, "Pin", self._keys[1], Part.PIN, filled=False)

    def _header(self, chart: Chart) -> None:
        draw.text(
            chart.title, fonts.font("barlow_bold", 26), _box(panel.TITLE), sea.INK, True
        )
        # A setting left on should not be forgotten: say so by the artist, as
        # the phone does.
        right = panel.WIDTH - panel.PAD
        if chart.hook_ms is not None:
            if chart.ignored:
                right = _pill("Not tracking this song", right)
            if chart.learning_paused:
                right = _pill("Learning paused", right)
        if chart.artist:
            box = (
                panel.ARTIST.x,
                panel.ARTIST.y,
                right - panel.PAD - 8,
                panel.ARTIST.height,
            )
            draw.text(chart.artist, fonts.font("barlow_medium", 15), box, sea.INK, True)

    def _water(self) -> None:
        """The surface and the depth contours: the sea, not data. A current
        moves the contours sideways, each swells and settles in its own time,
        and the surface's waves roll by."""
        top, width = panel.SEA_TOP, panel.WIDTH
        sea_clock, moving = self._sea, self._motion
        breath, drift = sea_clock.cycle(9_000), sea_clock.cycle(16_000)
        swell = sea_clock.cycle(7_000)
        for i in range(3):
            cy = top + (i + 0.6) * (panel.SEA_BOTTOM - top) / 3
            swell_of = 1.0
            dx = 0.0
            if moving:
                swell_of = 0.75 + 0.35 * math.sin(2 * math.pi * (breath + i * 0.17))
                dx = math.sin(2 * math.pi * (drift + i / 3)) * 22
            a = 12 * swell_of * (1 if i % 2 == 0 else -1)
            points = [
                (-30, cy), (width * 0.2, cy - a), (width * 0.4, cy + a),
                (width * 0.62, cy), (width * 0.8, cy - a * 0.8),
                (width * 0.92, cy + a * 0.4), (width + 30, cy - a * 0.2),
            ]  # fmt: skip
            path = NSBezierPath.bezierPath()
            path.moveToPoint_(NSMakePoint(points[0][0] + dx, points[0][1]))
            for k in (1, 4):
                path.curveToPoint_controlPoint1_controlPoint2_(
                    NSMakePoint(points[k + 2][0] + dx, points[k + 2][1]),
                    NSMakePoint(points[k][0] + dx, points[k][1]),
                    NSMakePoint(points[k + 1][0] + dx, points[k + 1][1]),
                )
            draw.stroke(path, sea.CONTOUR, 1.2)
        # The surface: its waves, half a step up, half a step down, rolling by.
        step, rise = 32.0, 5.0
        surface = NSBezierPath.bezierPath()
        sx, up = -2 * step + (swell * 2 * step if moving else 0), True
        surface.moveToPoint_(NSMakePoint(sx, top))
        while sx < width + step:
            peak = top + (-rise if up else rise)
            handle = top + (peak - top) * 2 / 3  # a quadratic wave, as a cubic
            surface.curveToPoint_controlPoint1_controlPoint2_(
                NSMakePoint(sx + step, top),
                NSMakePoint(sx + step / 3, handle),
                NSMakePoint(sx + step * 2 / 3, handle),
            )
            sx, up = sx + step, not up
        draw.stroke(surface, sea.INK, 2)

    def _line(self, chart: Chart, now: int | None, frame: HookFrame | None) -> None:
        top, left, right = panel.SEA_TOP, panel.LINE_LEFT, panel.LINE_RIGHT

        def at(ms: int) -> float:
            return panel.x(ms, chart.duration_ms)

        def y_at(x: float) -> float:
            # The current bends the line a little; everything on it goes with it.
            return panel.LINE_Y + (line_sway(self._sea, x) if self._motion else 0)

        def along(path: NSBezierPath, start: float, end: float) -> None:
            x = start
            while x < end:
                following = min(end, x + 8)
                path.lineToPoint_(NSMakePoint(following, y_at(following)))
                x = following

        # The hook: a reel takes the old pin up and away; anything else is
        # the chart's own.
        change = self._change
        reeling = frame is not None and change is not None and not change.cast
        hook_ms = change.before.ms if reeling else chart.hook_ms
        hook_x = at(hook_ms) if hook_ms is not None else None
        # None: in the air.
        depth = (None if hook_x is None else 1.0) if frame is None else frame.depth
        split = hook_x if depth is not None else None

        # Minutes, as soundings at the foot of the water.
        for minute in range(60_000, chart.duration_ms, 60_000):
            x = at(minute)
            draw.line(x, panel.SEA_BOTTOM - 8, x, panel.SEA_BOTTOM - 2, sea.INK, 1.5)
        # The line comes down from the surface at 0:00 and runs along the
        # song: solid to the hook, dotted after it, as on the phone.
        path = NSBezierPath.bezierPath()
        path.moveToPoint_(NSMakePoint(left, top))
        path.lineToPoint_(NSMakePoint(left, panel.LINE_Y - 8))
        # A quarter round to the right; in a flipped view "clockwise" turns
        # the other way on the screen.
        path.appendBezierPathWithArcWithCenter_radius_startAngle_endAngle_clockwise_(
            NSMakePoint(left + 8, panel.LINE_Y - 8), 8, 180, 90, True
        )
        along(path, left + 8, split if split is not None else right)
        draw.stroke(path, sea.INK, 2)
        if split is not None and split < right:
            dots = NSBezierPath.bezierPath()
            dots.moveToPoint_(NSMakePoint(split, y_at(split)))
            along(dots, split, right)
            draw.dotted(dots, sea.INK, 2, (3, 7))

        # A cast or a reel: the hook in the air, and the splash at the surface.
        if frame is not None and frame.flight is not None and hook_x is not None:
            ax, ay, turn = _flight(hook_x, frame.flight)
            with draw.turned(ax, ay + 10, turn):
                draw.hook(ax, ay, 1)
        if frame is not None and frame.splash is not None and hook_x is not None:
            r = 4 + 16 * frame.splash
            ring = NSBezierPath.bezierPathWithOvalInRect_(
                NSMakeRect(hook_x - r, top - r, 2 * r, 2 * r)
            )
            draw.stroke(ring, sea.INK, 1.5, alpha=0.8 * (1 - frame.splash))

        # Where the listener rewound to (above) and skipped to (below).
        for ms in chart.rewinds:
            x = at(ms)
            draw.line(x, y_at(x) - 10, x, y_at(x) - 30, sea.INK, 3)
        for ms in chart.skips:
            x = at(ms)
            draw.line(x, y_at(x) + 10, x, y_at(x) + 24, sea.KELP, 3)
        # Where a click would pin.
        if self._pointer_x is not None:
            draw.line(
                self._pointer_x,
                top + 8,
                self._pointer_x,
                panel.SEA_BOTTOM - 10,
                sea.BUOY,
                1.5,
                alpha=0.6,
            )

        float_x = self._float_x(at(now)) if now is not None else None
        if depth is not None and hook_x is not None:
            # The hook hangs from the line; under the float, from the float.
            under = 0.0
            if float_x is not None:
                under = min(1.0, max(0.0, 1 - abs(float_x - hook_x) / 20))
            hang = y_at(hook_x) + 3 + 15 * under
            hook_y = top + (hang - top) * depth
            if frame is None:
                self._bubbles(hook_x, hook_y, chart.playing)
            draw.hook(hook_x, hook_y, 1)
            # The pin's ripple, once the hook has settled.
            if frame is None and change is not None and change.cast:
                after = _since(self._change_at) - change.seconds
                if after < RIPPLE_SECONDS:
                    q = after / RIPPLE_SECONDS
                    radius = 8 + 44 * q
                    ring = NSBezierPath.bezierPathWithOvalInRect_(
                        NSMakeRect(
                            hook_x - radius, hook_y - radius, 2 * radius, 2 * radius
                        )
                    )
                    draw.stroke(ring, sea.BUOY, 2, alpha=1 - q)

        # The float, where playback is: it bobs and tilts while the song plays.
        if float_x is not None:
            float_y = y_at(float_x) + (bob(self._sea) if self._motion else 0)
            with draw.turned(float_x, float_y, tilt(self._sea) if self._motion else 0):
                draw.float_(float_x, float_y, 1)

    def _float_x(self, target: float) -> float:
        """Where the float is drawn: where playback is, except just after a
        seek or a jump, when it glides there from where it was."""
        if (
            self._motion
            and self._target_x is not None
            and abs(target - self._target_x) > _LEAP
            and self._drawn_x is not None
        ):
            self._glide_from = self._drawn_x - target
            self._glide_at = time.monotonic()
            self._gliding = True
        self._target_x = target
        x = target
        if self._gliding:
            t = _since(self._glide_at)
            if glide_settled(self._glide_from, t):
                self._gliding = False
            else:
                x = target + glide_offset(self._glide_from, t)
        self._drawn_x = x
        return x

    def _bubbles(self, hook_x: float, hook_y: float, playing: bool) -> None:
        """Bubbles rise from the hook while the song plays."""
        if not self._motion or not playing:
            return
        rising = self._sea.cycle(7_000)
        for k in range(3):
            t = (rising - k * 0.09) / 0.45
            if t < 0 or t > 1:
                continue
            y = hook_y - 3 - 48 * t
            x = hook_x + 9 + math.sin(t * 2 * math.pi + k) * 3
            r = 2.2 + 0.6 * k
            ring = NSBezierPath.bezierPathWithOvalInRect_(
                NSMakeRect(x - r, y - r, 2 * r, 2 * r)
            )
            draw.stroke(ring, sea.INK, 1.2, alpha=0.45 * (1 - t))

    def _times(self, chart: Chart, now: int | None) -> None:
        pointer = None
        if self._pointer_x is not None:
            pointer = panel.ms_at(self._pointer_x, chart.duration_ms)
        for mark in panel.times(chart.duration_ms, now, pointer):
            lead = mark.kind in (TimeKind.POINTER, TimeKind.FLOAT)
            font = (
                fonts.font("plex_medium", panel.LEAD_SIZE)
                if lead
                else fonts.font("plex", panel.MARK_SIZE)
            )
            value = sea.BUOY if mark.kind is TimeKind.POINTER else sea.INK
            box = (
                mark.left - 4,
                panel.TIMES_TOP + (0 if lead else 1),
                mark.right - mark.left + 8,
                18,
            )
            draw.text(clock(mark.ms), font, box, value, True, center=True)

    def _hook_words(self, hook: HookWords, alpha: float, settled: bool) -> None:
        """What the hook is: its time, its name, and how the jump lands; a pin
        can be removed from here."""
        if alpha <= 0:
            return
        words = panel.HOOK_WORDS
        if hook.ms is not None:
            draw.text(
                clock(hook.ms),
                fonts.font("plex_medium", 20),
                _box(panel.HOOK_TIME),
                sea.BUOY,
                True,
                alpha=alpha,
            )
        else:
            words = Box(panel.PAD, words.y, words.right - panel.PAD, words.height)
        draw.text(
            hook.label,
            fonts.font("barlow", 17),
            (words.x, words.y, words.width, 22),
            sea.INK,
            True,
            alpha=alpha,
        )
        draw.text(
            hook.detail,
            fonts.font("barlow_medium", 14),
            (words.x, words.y + 21, words.width, 20),
            sea.INK,
            True,
            alpha=0.75 * alpha,
        )
        if not hook.pinned:
            return
        value = sea.INK if settled and self._hover is Part.REMOVE_PIN else sea.BUOY
        draw.text(
            "Remove pin",
            fonts.font("barlow", 14),
            _box(panel.REMOVE_PIN),
            value,
            True,
            alpha=alpha,
            underline=True,
        )
        if settled:
            self._focus_ring(Part.REMOVE_PIN, panel.REMOVE_PIN, 4)

    def _song_button(
        self, box: Box, part: Part, control: SongControl, playing: bool
    ) -> None:
        """A song button as the phone draws it: a ring of ink, its sign inside."""
        cx, cy, r = box.x + box.width / 2, box.y + box.height / 2, box.width / 2
        if self._hover is part:
            fill = sea.CONTOUR if self._down is part else sea.FOAM
            draw.color(fill).setFill()
            NSBezierPath.bezierPathWithOvalInRect_(
                NSMakeRect(cx - r, cy - r, 2 * r, 2 * r)
            ).fill()
        ring = NSBezierPath.bezierPathWithOvalInRect_(
            NSMakeRect(cx - r + 1, cy - r + 1, 2 * r - 2, 2 * r - 2)
        )
        draw.stroke(ring, sea.INK, 2)
        # The sign, in the phone's proportions of its square.
        s = 16.0
        x, y = cx - s / 2, cy - s / 2
        draw.color(sea.INK).setFill()

        def bar(left: float, width: float) -> None:
            NSBezierPath.fillRect_(
                NSMakeRect(x + s * left, y + s * 0.2, s * width, s * 0.6)
            )

        def triangle(*corners: float) -> None:
            path = NSBezierPath.bezierPath()
            path.moveToPoint_(NSMakePoint(x + s * corners[0], y + s * corners[1]))
            path.lineToPoint_(NSMakePoint(x + s * corners[2], y + s * corners[3]))
            path.lineToPoint_(NSMakePoint(x + s * corners[4], y + s * corners[5]))
            path.closePath()
            path.fill()

        if control is SongControl.PREVIOUS:
            bar(0.18, 0.1)
            triangle(0.82, 0.2, 0.82, 0.8, 0.32, 0.5)
        elif control is SongControl.NEXT:
            bar(0.72, 0.1)
            triangle(0.18, 0.2, 0.18, 0.8, 0.68, 0.5)
        elif playing:
            bar(0.26, 0.16)
            bar(0.58, 0.16)
        else:
            triangle(0.3, 0.18, 0.3, 0.82, 0.82, 0.5)
        self._focus_ring(part, box, r)

    def _button(
        self, box: Box, label: str, keys: str | None, part: Part, filled: bool
    ) -> None:
        """A button as the phone draws it: Jump filled with ink, Pin an
        outline; its key under its name."""
        shape = draw.rounded(box.x, box.y, box.width, box.height, 8)
        hover = self._hover is part
        pressed = hover and self._down is part
        if filled:
            draw.color(sea.INK, 0.86 if hover and not pressed else 1).setFill()
            shape.fill()
        else:
            if hover:
                draw.color(sea.CONTOUR if pressed else sea.FOAM).setFill()
                shape.fill()
            draw.stroke(shape, sea.INK, 2)
        ink = sea.FOAM if filled else sea.INK
        top = box.y + 9 if keys is None else box.y + 3
        draw.text(
            label,
            fonts.font("barlow_bold", 21),
            (box.x, top, box.width, 26),
            ink,
            True,
            center=True,
        )
        if keys is not None:
            draw.text(
                keys,
                fonts.font("plex", 10),
                (box.x, box.y + 27, box.width, 14),
                ink,
                True,
                alpha=0.8,
                center=True,
            )
        self._focus_ring(part, box, 8)

    def _focus_ring(self, part: Part, box: Box, radius: float) -> None:
        """The ring round what Tab chose, shown once the keyboard is used."""
        if not self._focus_shown or self._focus is not part:
            return
        ring = draw.rounded(
            box.x - 3, box.y - 3, box.width + 6, box.height + 6, radius + 3
        )
        draw.stroke(ring, sea.INK, 2)


def _pill(words: str, right: float) -> float:
    """A word in an outline, ending at ``right``; returns where the next one ends."""
    font = fonts.font("barlow_medium", 12)
    width = draw.measure(words, font) + 14
    x = right - width
    draw.stroke(draw.rounded(x, panel.ARTIST.y + 1, width, 19, 9.5), sea.INK, 1.5)
    draw.text(
        words, font, (x, panel.ARTIST.y + 3, width, 18), sea.INK, True, center=True
    )
    return x - 6


def _box(box: Box) -> tuple[float, float, float, float]:
    return box.x, box.y, box.width, box.height


def _now_ms() -> float:
    return time.monotonic() * 1000


def _since(moment: float) -> float:
    """Seconds since a time.monotonic() moment."""
    return time.monotonic() - moment


def _flight(hook_x: float, t: float) -> tuple[float, float, float]:
    """The hook over the water: from up to the right (0) to the surface above
    its spot (1), turning once. Its eye's place, and how far it has turned."""
    sx = min(panel.WIDTH - 30, hook_x + 170)
    sy = panel.SEA_TOP - 6
    fx = sx + (hook_x - sx) * t
    fy = sy + (panel.SEA_TOP - sy) * t - math.sin(math.pi * t) * 48
    return fx, fy - 10, 360 * t
