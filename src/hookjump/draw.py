"""Drawing the phone's sea on the Mac: its hook, its float and its words.

The same shapes and sizes as the Windows app's Draw.cs, so the strip and the
panel look alike on both. Coordinates go downwards, as in a flipped NSView.
"""

from contextlib import contextmanager

from AppKit import (
    NSAffineTransform,
    NSBezierPath,
    NSButtLineCapStyle,
    NSColor,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSGraphicsContext,
    NSLineBreakByTruncatingTail,
    NSLineBreakByWordWrapping,
    NSMakeRect,
    NSMutableParagraphStyle,
    NSParagraphStyleAttributeName,
    NSRoundLineCapStyle,
    NSRoundLineJoinStyle,
    NSStringDrawingTruncatesLastVisibleLine,
    NSStringDrawingUsesLineFragmentOrigin,
    NSTextAlignmentCenter,
    NSUnderlineStyleAttributeName,
    NSUnderlineStyleSingle,
)
from Foundation import NSMakePoint, NSString

from hookjump import sea


@contextmanager
def turned(x: float, y: float, degrees: float):
    """Draw what is inside turned round (x, y); clockwise on the screen, as in
    a flipped view."""
    NSGraphicsContext.saveGraphicsState()
    turn = NSAffineTransform.transform()
    turn.translateXBy_yBy_(x, y)
    turn.rotateByDegrees_(degrees)
    turn.translateXBy_yBy_(-x, -y)
    turn.concat()
    try:
        yield
    finally:
        NSGraphicsContext.restoreGraphicsState()


def color(value: int, alpha: float = 1.0) -> NSColor:
    """One of hookjump.sea's colors, this visible (0 to 1)."""
    red, green, blue = sea.rgb(value)
    return NSColor.colorWithSRGBRed_green_blue_alpha_(red, green, blue, alpha)


def stroke(path: NSBezierPath, value: int, width: float, alpha: float = 1.0) -> None:
    """Draw a path's outline with round ends and corners, as Windows' pens do."""
    path.setLineWidth_(width)
    path.setLineCapStyle_(NSRoundLineCapStyle)
    path.setLineJoinStyle_(NSRoundLineJoinStyle)
    color(value, alpha).setStroke()
    path.stroke()


def line(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    value: int,
    width: float,
    dots: tuple[float, float] | None = None,
    alpha: float = 1.0,
) -> None:
    """A straight line; ``dots``: dotted, so long and so far apart, in points."""
    path = NSBezierPath.bezierPath()
    path.moveToPoint_(NSMakePoint(x1, y1))
    path.lineToPoint_(NSMakePoint(x2, y2))
    if dots is None:
        stroke(path, value, width, alpha)
        return
    # Square-ended dots, as Windows draws them; round ends would lengthen them.
    path.setLineDash_count_phase_(list(dots), 2, 0)
    path.setLineWidth_(width)
    path.setLineCapStyle_(NSButtLineCapStyle)
    color(value, alpha).setStroke()
    path.stroke()


def dotted(
    path: NSBezierPath, value: int, width: float, dots: tuple[float, float]
) -> None:
    """Draw a path dotted, with square-ended dots as Windows draws them."""
    path.setLineDash_count_phase_(list(dots), 2, 0)
    path.setLineWidth_(width)
    path.setLineCapStyle_(NSButtLineCapStyle)
    color(value).setStroke()
    path.stroke()


def rounded(x: float, y: float, width: float, height: float, radius: float):
    """A rectangle with round corners, as a path."""
    return NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        NSMakeRect(x, y, width, height), radius, radius
    )


def hook(hx: float, hy: float, scale: float, alpha: float = 1.0) -> None:
    """The phone's hook, its eye at (hx, hy), opening to the left."""

    def s(value: float) -> float:
        return value * scale

    path = NSBezierPath.bezierPath()
    path.moveToPoint_(NSMakePoint(hx, hy))
    path.lineToPoint_(NSMakePoint(hx, hy + s(18)))
    # Down through the bottom of the bend: in a flipped view, counterclockwise
    # angles turn clockwise on the screen.
    path.appendBezierPathWithArcWithCenter_radius_startAngle_endAngle_clockwise_(
        NSMakePoint(hx - s(11), hy + s(18)), s(11), 0, 180, False
    )
    path.lineToPoint_(NSMakePoint(hx - s(22), hy + s(12)))
    path.lineToPoint_(NSMakePoint(hx - s(16), hy + s(18)))
    stroke(path, sea.BUOY, s(3.5), alpha)
    eye = NSBezierPath.bezierPathWithOvalInRect_(
        NSMakeRect(hx - s(4.5), hy - s(7.5), s(9), s(9))
    )
    color(sea.WATER).setFill()
    eye.fill()
    stroke(eye, sea.BUOY, s(3), alpha)


def float_(fx: float, fy: float, scale: float) -> None:
    """The phone's float: red, with a band of foam round its middle."""
    color(sea.BUOY).setFill()
    NSBezierPath.bezierPathWithOvalInRect_(
        NSMakeRect(fx - 10 * scale, fy - 15 * scale, 20 * scale, 30 * scale)
    ).fill()
    color(sea.FOAM).setFill()
    NSBezierPath.fillRect_(
        NSMakeRect(fx - 10 * scale, fy - 2 * scale, 20 * scale, 4 * scale)
    )


def text(
    words: str,
    font,
    box: tuple[float, float, float, float],
    value: int,
    one_line: bool,
    alpha: float = 1.0,
    center: bool = False,
    underline: bool = False,
) -> None:
    """Words in a box (x, y, width, height), cut with "…" when they do not fit."""
    style = NSMutableParagraphStyle.alloc().init()
    style.setLineBreakMode_(
        NSLineBreakByTruncatingTail if one_line else NSLineBreakByWordWrapping
    )
    if center:
        style.setAlignment_(NSTextAlignmentCenter)
    attributes = {
        NSFontAttributeName: font,
        NSForegroundColorAttributeName: color(value, alpha),
        NSParagraphStyleAttributeName: style,
    }
    if underline:
        attributes[NSUnderlineStyleAttributeName] = NSUnderlineStyleSingle
    NSString.stringWithString_(words).drawWithRect_options_attributes_(
        NSMakeRect(*box),
        NSStringDrawingUsesLineFragmentOrigin | NSStringDrawingTruncatesLastVisibleLine,
        attributes,
    )


def measure(words: str, font) -> float:
    """How wide the words are in this font, in points."""
    return (
        NSString.stringWithString_(words)
        .sizeWithAttributes_({NSFontAttributeName: font})
        .width
    )
