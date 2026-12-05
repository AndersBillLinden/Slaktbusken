"""Unlimited depth ("Visa alla förfäder" / "Visa alla ättlingar").

A 40-generation father-to-son line is deeper than the 30-generation limit of
the depth spinboxes; with depth=None both views show every generation, and the
flags round-trip through settings and the settings dialog.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QApplication, QGraphicsScene

from slaktbusken.model.family import Family, FamilyPartner, ParentChildLink
from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData, ProjectMetadata
from slaktbusken.persistence.app_settings_io import AppSettings, AppSettingsService
from slaktbusken.persistence.settings_io import (
    DiagramSettings,
    PersonBoxConfig,
    PersonListConfig,
)
from slaktbusken.ui.views.ancestry_view import AncestryView
from slaktbusken.ui.views.descendants_view import DescendantsView
from slaktbusken.ui.widgets.person_box import PersonBoxItem

GENERATIONS = 40  # deeper than the 30-generation spinbox limit


@pytest.fixture(scope="module", autouse=True)
def qapp():
    return QApplication.instance() or QApplication([])


def _line_project() -> ProjectData:
    """p0 is the youngest; p(i+1) is the father of p(i)."""
    persons = [
        Person(id=f"p{i}", sex="M", names=[Name(type="birth", given=f"G{i}", surname="Lind")])
        for i in range(GENERATIONS + 1)
    ]
    families = [
        Family(
            id=f"f{i}",
            partners=[FamilyPartner(person_id=f"p{i + 1}", role="father")],
            children=[f"p{i}"],
            parent_child_links=[
                ParentChildLink(
                    child_id=f"p{i}", parent_id=f"p{i + 1}", parentage_type="biological"
                )
            ],
        )
        for i in range(GENERATIONS)
    ]
    return ProjectData(
        project=ProjectMetadata(title="Line", main_person_id="p0"),
        persons=persons,
        families=families,
    )


def _shown_ids(scene: QGraphicsScene) -> set[str]:
    return {
        item.person_id for item in scene.items() if isinstance(item, PersonBoxItem)
    }


def test_ancestry_unlimited_shows_every_generation() -> None:
    project = _line_project()
    limited, unlimited = QGraphicsScene(), QGraphicsScene()
    AncestryView().render(limited, project, "p0", PersonBoxConfig(name=True), depth=30)
    AncestryView().render(unlimited, project, "p0", PersonBoxConfig(name=True), depth=None)

    assert f"p{GENERATIONS}" not in _shown_ids(limited)
    assert _shown_ids(unlimited) == {f"p{i}" for i in range(GENERATIONS + 1)}


def test_descendants_unlimited_shows_every_generation() -> None:
    project = _line_project()
    top = f"p{GENERATIONS}"
    limited, unlimited = QGraphicsScene(), QGraphicsScene()
    DescendantsView().render(limited, project, top, PersonBoxConfig(name=True), depth=30)
    DescendantsView().render(unlimited, project, top, PersonBoxConfig(name=True), depth=None)

    assert "p0" not in _shown_ids(limited)
    assert _shown_ids(unlimited) == {f"p{i}" for i in range(GENERATIONS + 1)}


def test_unlimited_flags_roundtrip_through_app_settings() -> None:
    svc = AppSettingsService()
    settings = AppSettings(
        diagram_settings=DiagramSettings(ancestry_unlimited=True, descendants_unlimited=True)
    )
    loaded = svc._deserialize(svc._serialize(settings)).diagram_settings
    assert loaded.ancestry_unlimited and loaded.descendants_unlimited
    # Older settings files without the keys keep the limited default.
    assert not svc._deserialize({}).diagram_settings.ancestry_unlimited


def test_settings_dialog_unlimited_checkbox_disables_spinbox() -> None:
    from slaktbusken.ui.dialogs.settings_dialog import SettingsDialog

    svc = MagicMock()
    svc._settings = AppSettings()
    svc.get_startup_mode.return_value = "none"
    svc.get_default_project.return_value = None
    svc.get_default_folder.return_value = None

    dialog = SettingsDialog(
        PersonBoxConfig(),
        DiagramSettings(ancestry_unlimited=True),
        PersonListConfig(),
        app_settings_service=svc,
    )
    assert dialog._check_ancestry_unlimited.isChecked()
    assert not dialog._spin_ancestry.isEnabled()
    assert dialog._spin_descendants.isEnabled()

    dialog._check_descendants_unlimited.setChecked(True)
    assert not dialog._spin_descendants.isEnabled()
    result = dialog.diagram_settings
    assert result.ancestry_unlimited and result.descendants_unlimited
