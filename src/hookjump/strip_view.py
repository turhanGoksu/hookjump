"""Shows the strip (hookjump.strip) just under the hook, for a few seconds.

A borderless panel that never takes the focus and lets clicks through, drawn
with hookjump.draw at the Windows strip's sizes. It shows only while the hook
itself can be seen, so not over a full-screen app, whose menu bar is hidden.
With the Mac's Reduce motion on, nothing slides or shakes: it only fades.
"""

import time

import objc
from AppKit import (
    NSBackingStoreBuffered,
    NSBezierPath,
    NSColor,
    NSMakeRect,
    NSPanel,
    NSScreen,
    NSStatusWindowLevel,
    NSView,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSWindowCollectionBehaviorStationary,
    NSWindowOcclusionStateVisible,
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

from hookjump import draw, fonts, sea, strip

_LEFT, _RIGHT, _LINE_Y = 16.0, 304.0, 42.0
_RADIUS = 12.0
_SCALE = 0.6  # the hook and the float, at this much of their panel size
_WORDS_UNDER_LINE = 74.0  # below a hook hanging from the float
_FRAME_S = 1 / 60


class StripView(NSView):
    """Draws one moment of a strip."""

    def initWithFrame_(self, frame):  # noqa: N802
        self = objc.super(StripView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.strip_scene = None
        self.strip_moment = None
        return self

    def isFlipped(self):  # noqa: N802  y downwards, as in hookjump.draw
        return True

    def drawRect_(self, _dirty):  # noqa: N802
        scene, moment = self.strip_scene, self.strip_moment
        if scene is None or moment is None:
            return
        width, height = strip.WIDTH, strip.HEIGHT
        # The water, with rounded corners and a contour line round it.
        shape = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(0.5, 0.5, width - 1, height - 1), _RADIUS, _RADIUS
        )
        draw.color(sea.WATER).setFill()
        shape.fill()
        draw.stroke(shape, sea.CONTOUR, 1)

        draw.text(
            scene.title,
            fonts.font("barlow", 17),
            (14, 7, width - 28, 24),
            sea.INK,
            True,
        )
        words_top = 34.0
        if scene.has_line:
            duration = scene.duration_ms

            def x_at(ms: float) -> float:
                return _LEFT + (_RIGHT - _LEFT) * min(1.0, max(0.0, ms / duration))

            hook_x = x_at(moment.hook_ms) if moment.hook_ms is not None else _RIGHT
            # The line: solid to the hook, dotted after it, as on the phone.
            draw.line(_LEFT, _LINE_Y, hook_x, _LINE_Y, sea.INK, 2)
            if hook_x < _RIGHT:
                draw.line(hook_x, _LINE_Y, _RIGHT, _LINE_Y, sea.INK, 2, dotted=True)

            float_x = None
            if moment.float_ms is not None:
                float_x = x_at(moment.float_ms) + moment.wiggle
            if moment.hook_ms is not None:
                # Under the float, the hook hangs from it, as on a real line;
                # apart from it, the hook hangs from the line itself.
                under = 0.0
                if float_x is not None:
                    under = min(1.0, max(0.0, 1 - abs(float_x - hook_x) / 16))
                # A new pin's hook comes down from above, and shows as it comes.
                hook_y = _LINE_Y + 11 * under - (1 - moment.hook_depth) * 30
                draw.hook(hook_x, hook_y, _SCALE, 0.3 + 0.7 * moment.hook_depth)
            if float_x is not None:
                draw.float_(float_x, _LINE_Y, _SCALE)
            words_top = _WORDS_UNDER_LINE
        box = (14, words_top, width - 28, height - words_top - 4)
        draw.text(scene.words, fonts.font("plex", 11.5), box, sea.INK, False)


class _Tick(NSObject):
    def initWithOwner_(self, owner):  # noqa: N802
        self = objc.super(_Tick, self).init()
        if self is None:
            return None
        self.owner = owner
        return self

    def fire_(self, _timer):  # noqa: N802
        self.owner.step()


class StripWindow:
    """The strip's panel: made once, shown again after each key."""

    def __init__(self) -> None:
        panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, strip.WIDTH, strip.HEIGHT),
            NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel,
            NSBackingStoreBuffered,
            True,
        )
        panel.setOpaque_(False)
        panel.setBackgroundColor_(NSColor.clearColor())
        panel.setHasShadow_(True)
        panel.setIgnoresMouseEvents_(True)  # clicks go through to what is below
        panel.setLevel_(NSStatusWindowLevel)
        panel.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorStationary
            | NSWindowCollectionBehaviorIgnoresCycle
        )
        panel.setHidesOnDeactivate_(False)  # hookjump is never the active app
        panel.setReleasedWhenClosed_(False)
        self._view = StripView.alloc().initWithFrame_(
            NSMakeRect(0, 0, strip.WIDTH, strip.HEIGHT)
        )
        panel.setContentView_(self._view)
        self._panel = panel
        self._tick = _Tick.alloc().initWithOwner_(self)
        self._timer = None
        self._scene: strip.Scene | None = None
        self._started = 0.0
        self._still = False

    def show(self, scene: strip.Scene, hook_button) -> bool:
        """Show the strip under the hook; False when the hook cannot be seen."""
        hook = hook_button.window()
        if hook is None or not hook.occlusionState() & NSWindowOcclusionStateVisible:
            return False
        screen = hook.screen() or NSScreen.mainScreen()
        visible = screen.visibleFrame()
        x, y = strip.place(
            NSMaxX(hook.frame()), NSMinX(visible), NSMaxX(visible), NSMaxY(visible)
        )
        self._panel.setFrameOrigin_(NSMakePoint(x, y))
        self._scene = scene
        self._started = time.monotonic()
        workspace = NSWorkspace.sharedWorkspace()
        self._still = bool(workspace.accessibilityDisplayShouldReduceMotion())
        self.step()
        self._panel.orderFrontRegardless()
        if self._timer is None:
            self._timer = (
                NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
                    _FRAME_S, self._tick, "fire:", None, True
                )
            )
            # In the common modes too, so it plays while a menu is open elsewhere.
            NSRunLoop.currentRunLoop().addTimer_forMode_(
                self._timer, NSRunLoopCommonModes
            )
        return True

    def step(self) -> None:
        """Draw the strip as it is now, and hide it once it has gone."""
        if self._scene is None:
            return
        moment = strip.at(self._scene, time.monotonic() - self._started, self._still)
        if moment.done:
            self._panel.orderOut_(None)
            if self._timer is not None:
                self._timer.invalidate()
                self._timer = None
            self._scene = None
            return
        self._panel.setAlphaValue_(moment.alpha)
        self._view.strip_scene = self._scene
        self._view.strip_moment = moment
        self._view.setNeedsDisplay_(True)
