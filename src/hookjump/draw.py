"""Drawing the phone's sea on the Mac: its hook, its float and its words.

The same shapes and sizes as the Windows app's Draw.cs, so the strip and the
panel look alike on both. Coordinates go downwards, as in a flipped NSView.
"""

from AppKit import (
    NSBezierPath,
    NSColor,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSLineBreakByTruncatingTail,
    NSLineBreakByWordWrapping,
    NSMakeRect,
    NSMutableParagraphStyle,
    NSParagraphStyleAttributeName,
    NSRoundLineCapStyle,
    NSRoundLineJoinStyle,
    NSStringDrawingTruncatesLastVisibleLine,
    NSStringDrawingUsesLineFragmentOrigin,
)
from Foundation import NSMakePoint, NSString

from hookjump import sea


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
    dotted: bool = False,
) -> None:
    """A straight line; dotted: 2-point dots 5 points apart, as on the phone."""
    path = NSBezierPath.bezierPath()
    path.moveToPoint_(NSMakePoint(x1, y1))
    path.lineToPoint_(NSMakePoint(x2, y2))
    if dotted:
        path.setLineDash_count_phase_([width, width * 2.5], 2, 0)
    stroke(path, value, width)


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
    words: str, font, box: tuple[float, float, float, float], value: int, one_line: bool
) -> None:
    """Words in a box (x, y, width, height), cut with "…" when they do not fit."""
    style = NSMutableParagraphStyle.alloc().init()
    style.setLineBreakMode_(
        NSLineBreakByTruncatingTail if one_line else NSLineBreakByWordWrapping
    )
    attributes = {
        NSFontAttributeName: font,
        NSForegroundColorAttributeName: color(value),
        NSParagraphStyleAttributeName: style,
    }
    NSString.stringWithString_(words).drawWithRect_options_attributes_(
        NSMakeRect(*box),
        NSStringDrawingUsesLineFragmentOrigin | NSStringDrawingTruncatesLastVisibleLine,
        attributes,
    )
