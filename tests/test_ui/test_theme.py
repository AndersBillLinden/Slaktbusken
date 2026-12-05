"""Theme switching must not leave the classic beige palette behind.

Regression: ``style().standardPalette()`` is the classic Windows palette
(window #d4d0c8). Applying it for the "system" and "light" themes gave a beige
window, and with Windows in dark mode the natively drawn menus, tabs and combo
boxes turned white on that beige.
"""

from __future__ import annotations

import pytest
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication

from slaktbusken.app import Application

CLASSIC_BEIGE = "#d4d0c8"


def _apply(theme: str) -> None:
    # _apply_theme only uses the QApplication instance, not the Application.
    Application._apply_theme(None, theme)  # type: ignore[arg-type]


@pytest.fixture
def restore_theme(qapp: QApplication):
    original = QPalette(qapp.palette())
    yield
    _apply("system")
    qapp.setPalette(original)
    qapp.setStyleSheet("")


@pytest.mark.parametrize("theme", ["system", "light"])
def test_light_and_system_theme_do_not_use_classic_beige(
    qapp: QApplication, restore_theme, theme: str
) -> None:
    _apply(theme)
    assert qapp.palette().window().color().name() != CLASSIC_BEIGE
    assert qapp.styleSheet() == ""


def test_switching_from_dark_back_to_system_restores_the_platform_palette(
    qapp: QApplication, restore_theme
) -> None:
    _apply("system")
    before = qapp.palette().window().color().name()
    _apply("dark")
    assert qapp.palette().window().color().name() == "#353535"
    assert qapp.styleSheet() != ""
    _apply("system")
    assert qapp.palette().window().color().name() == before
    assert qapp.styleSheet() == ""


def test_dark_theme_text_is_light_on_dark(qapp: QApplication, restore_theme) -> None:
    _apply("dark")
    palette = qapp.palette()
    assert palette.windowText().color().lightness() > palette.window().color().lightness()
    assert palette.text().color().lightness() > palette.base().color().lightness()

# ---------------------------------------------------------------------------
# Custom-drawn parts (diagram canvas, person boxes, person list) follow the theme
# ---------------------------------------------------------------------------


def test_effective_theme_resolves_system(qapp: QApplication, restore_theme) -> None:
    from slaktbusken.ui.theme import DARK, LIGHT, effective_theme

    assert effective_theme("light") == LIGHT
    assert effective_theme("dark") == DARK
    # "system" follows the scheme/palette in effect.
    _apply("dark")
    assert effective_theme("system") == DARK
    _apply("light")
    assert effective_theme("system") == LIGHT


def test_person_list_stripes_follow_theme(qapp: QApplication) -> None:
    from unittest.mock import MagicMock

    from slaktbusken.ui.person_list_panel import PersonListPanel

    panel = PersonListPanel(app=MagicMock())

    panel.set_theme("light")
    light_qss = panel._tree_widget.styleSheet()
    # White/light-grey rows with dark text.
    assert "#ffffff" in light_qss and "#f0f0f0" in light_qss and "#000000" in light_qss

    panel.set_theme("dark")
    dark_qss = panel._tree_widget.styleSheet()
    # Dark rows with light text.
    assert "#232323" in dark_qss and "#2d2d2d" in dark_qss and "#dcdcdc" in dark_qss

    # After toggling back to light, text must be dark again (not left light on
    # a light background).
    panel.set_theme("light")
    back = panel._tree_widget.styleSheet()
    assert "#000000" in back and "#dcdcdc" not in back

    # Row colours must survive a compact-mode toggle (the earlier bug).
    panel._apply_compact_mode(True)
    assert "#ffffff" in panel._tree_widget.styleSheet()


def test_person_and_placeholder_boxes_follow_theme(qapp: QApplication) -> None:
    import slaktbusken.ui.widgets.person_box as pb
    import slaktbusken.ui.widgets.placeholder_box as ph

    pb.set_person_box_theme("dark")
    ph.set_placeholder_box_theme("dark")
    # Dark boxes: darker fill, lighter text than the light defaults.
    assert pb._BG_COLOR.lightness() < 128
    assert pb._TEXT_COLOR.lightness() > 128
    assert ph._BG_COLOR.lightness() < 128

    pb.set_person_box_theme("light")
    ph.set_placeholder_box_theme("light")
    assert pb._BG_COLOR.lightness() > 128
    assert pb._TEXT_COLOR.lightness() < 128
    assert ph._BG_COLOR.lightness() > 128


def test_settings_dialog_emits_theme_changed_for_live_preview(qapp: QApplication) -> None:
    from unittest.mock import MagicMock

    from slaktbusken.persistence.app_settings_io import AppSettings
    from slaktbusken.persistence.settings_io import (
        DiagramSettings,
        PersonBoxConfig,
        PersonListConfig,
    )
    from slaktbusken.ui.dialogs.settings_dialog import SettingsDialog

    svc = MagicMock()
    svc._settings = AppSettings(theme="light")
    svc.get_startup_mode.return_value = "none"
    svc.get_default_project.return_value = None
    svc.get_default_folder.return_value = None

    dialog = SettingsDialog(
        PersonBoxConfig(), DiagramSettings(), PersonListConfig(),
        app_settings_service=svc,
    )

    emissions: list[str] = []
    dialog.theme_changed.connect(emissions.append)

    # No emission should have occurred during construction.
    assert emissions == []

    combo = dialog._theme_combo
    combo.setCurrentIndex(combo.findData("dark"))
    assert emissions == ["dark"]

    combo.setCurrentIndex(combo.findData("system"))
    assert emissions == ["dark", "system"]


def test_diagram_panel_canvas_follows_theme(qapp: QApplication) -> None:
    from slaktbusken.persistence.settings_io import DiagramSettings
    from slaktbusken.ui.diagram_panel import DiagramPanel

    panel = DiagramPanel()
    panel.set_diagram_settings(DiagramSettings(background_color="#abcdef"))

    panel.set_theme("light")
    assert panel.scene.backgroundBrush().color().name() == "#abcdef"

    panel.set_theme("dark")
    assert panel.scene.backgroundBrush().color().name() == "#2b2b2b"

    panel.set_theme("light")
    assert panel.scene.backgroundBrush().color().name() == "#abcdef"


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_checked_toolbar_button_label_is_readable(
    qapp: QApplication, restore_theme, theme: str
) -> None:
    """The active-view toolbar button (e.g. Antavla) must not be white on white.

    Regression: with only a border in the toolbar's :checked rule, the Windows 11
    style drew the checked label white on a white button in the light theme.
    """
    from unittest.mock import MagicMock

    from slaktbusken.ui.main_window import MainWindow

    _apply(theme)
    window = MainWindow(MagicMock())
    window.show()
    window.action_view_ancestry.setChecked(True)
    qapp.processEvents()
    try:
        button = window.toolbar.widgetForAction(window.action_view_ancestry)
        image = button.grab().toImage()
        lightness = [
            image.pixelColor(x, y).lightness()
            for x in range(image.width())
            for y in range(image.height())
        ]
        # Clear contrast between the label and its background.
        assert max(lightness) - min(lightness) > 120
        highlight = qapp.palette().highlight().color().name()
        centre = image.pixelColor(2, image.height() // 2).name()
        assert centre == highlight  # the checked button has the highlight fill
    finally:
        window.close()
