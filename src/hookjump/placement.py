"""Where hookjump's windows hang: just under the hook in the menu bar.

The strip and the sea panel both open there, their right edge under the
hook's right edge, kept on the hook's screen. As on Windows, where both stand
above the clock. In macOS screen points, y upwards.
"""

GAP = 6.0  # between the menu bar and the window
MARGIN = 8.0  # kept from the screen's edges


def under_hook(
    hook_right: float,
    screen_left: float,
    screen_right: float,
    below_menu_bar: float,
    width: float,
    height: float,
) -> tuple[float, float]:
    """Where a window's lower left corner goes."""
    x = min(hook_right, screen_right - MARGIN) - width
    x = max(x, screen_left + MARGIN)
    return x, below_menu_bar - GAP - height
