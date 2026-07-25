"""Resolve the app theme setting to the colours the custom-drawn UI should use.

The theme setting is "light", "dark" or "system" (see ``Application._apply_theme``,
which themes the Qt application itself). The diagram canvas, person boxes and the
person list draw with their own colours, so they need to know whether the
*effective* theme is light or dark; for "system" that follows the OS colour scheme.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

LIGHT = "light"
DARK = "dark"
SYSTEM = "system"


def effective_theme(theme: str | None) -> str:
    """Return LIGHT or DARK for a theme setting ("light", "dark" or "system").

    "system" (and anything unrecognised) follows the operating system's colour
    scheme when Qt can report it, falling back to the palette's window
    lightness, and to LIGHT when there is no application instance.
    """
    if theme in (LIGHT, DARK):
        return theme
    app = QGuiApplication.instance()
    if app is None:
        return LIGHT
    scheme = getattr(app.styleHints(), "colorScheme", None)
    if scheme is not None:
        value = scheme()
        if value == Qt.ColorScheme.Dark:
            return DARK
        if value == Qt.ColorScheme.Light:
            return LIGHT
    window = app.palette().window().color()
    return DARK if window.lightness() < 128 else LIGHT
