"""Unit tests for EventEditor participant role suggestion for family events.

Verifies that the participant role input is pre-filled with the default role of
a family event type, never overwrites a typed role, follows type changes,
is offered again after a participant is added, is applied when an existing
family event is opened, and that family events stay out of the placement
parent logic.

Covers Requirements 1.1-1.5, 2.1-2.4, 3.1, 3.2.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from slaktbusken.model.event import Event, Participant
from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData
from slaktbusken.ui.editors.event_editor import (
    EVENT_TYPE_ROLES,
    FAMILY_EVENT_TYPES,
    PLACEMENT_PARENT_ROLES,
    EventEditor,
    _suggested_participant_role,
)


@pytest.fixture(scope="session", autouse=True)
def qapp():
    """Create a QApplication instance for the test session."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture()
def project_data() -> ProjectData:
    """Return project data with two persons."""
    pd = ProjectData()
    pd.persons.append(
        Person(
            id="p1",
            sex="male",
            names=[Name(type="birth", given="Erik", surname="Larsson")],
        )
    )
    pd.persons.append(
        Person(
            id="p2",
            sex="female",
            names=[Name(type="birth", given="Karin", surname="Nilsson")],
        )
    )
    return pd


def _select_type(editor: EventEditor, event_type: str) -> None:
    """Select the given event type in the editor's type combo."""
    index = editor._ui.type_combo.findData(event_type)
    assert index >= 0, f"event type {event_type!r} not registered in combo"
    editor._ui.type_combo.setCurrentIndex(index)


def _role_text(editor: EventEditor) -> str:
    return editor._ui.participant_role_input.text().strip()


class TestFamilyRolePrefill:
    """Requirements 1.1-1.3: the role input is pre-filled per family type."""

    @pytest.mark.parametrize(
        ("event_type", "expected"),
        [
            ("marriage", "make/maka"),
            ("divorce", "make/maka"),
            ("divorce_filed", "make/maka"),
            ("engagement", "förlovad"),
            ("custom_family_event", "deltagare"),
        ],
    )
    def test_prefill_for_family_type(
        self, project_data: ProjectData, event_type: str, expected: str
    ) -> None:
        editor = EventEditor(project_data)
        _select_type(editor, event_type)
        assert _role_text(editor) == expected

    @pytest.mark.parametrize("event_type", FAMILY_EVENT_TYPES)
    def test_suggestion_equals_subject_default_role(self, event_type: str) -> None:
        assert _suggested_participant_role(event_type) == EVENT_TYPE_ROLES[event_type]

    def test_non_family_type_has_no_suggestion(self) -> None:
        assert _suggested_participant_role("birth") is None
        assert _suggested_participant_role("") is None


class TestTypedRoleKept:
    """Requirement 2.1: a typed role survives a type change."""

    def test_typed_role_not_overwritten(self, project_data: ProjectData) -> None:
        editor = EventEditor(project_data)
        editor._ui.participant_role_input.setText("vittne")
        _select_type(editor, "marriage")
        assert _role_text(editor) == "vittne"
        _select_type(editor, "engagement")
        assert _role_text(editor) == "vittne"
        _select_type(editor, "birth")
        assert _role_text(editor) == "vittne"


class TestTypeSwitching:
    """Requirements 2.2-2.4: the suggestion follows the event type."""

    def test_marriage_to_engagement_replaces(self, project_data: ProjectData) -> None:
        editor = EventEditor(project_data)
        _select_type(editor, "marriage")
        _select_type(editor, "engagement")
        assert _role_text(editor) == "förlovad"

    def test_marriage_to_foster_home_to_birth(
        self, project_data: ProjectData
    ) -> None:
        editor = EventEditor(project_data)
        _select_type(editor, "marriage")
        assert _role_text(editor) == "make/maka"
        _select_type(editor, "foster_home")
        assert _role_text(editor) == "fosterförälder"
        _select_type(editor, "birth")
        assert _role_text(editor) == ""

    def test_foster_home_to_marriage_replaces(
        self, project_data: ProjectData
    ) -> None:
        editor = EventEditor(project_data)
        _select_type(editor, "foster_home")
        _select_type(editor, "marriage")
        assert _role_text(editor) == "make/maka"

    def test_marriage_to_birth_clears(self, project_data: ProjectData) -> None:
        editor = EventEditor(project_data)
        _select_type(editor, "marriage")
        _select_type(editor, "birth")
        assert _role_text(editor) == ""


class TestOfferedAgainAfterAdd:
    """Requirement 1.5: the suggestion returns after a participant is added."""

    def test_role_reoffered_after_add(self, project_data: ProjectData) -> None:
        editor = EventEditor(project_data)
        _select_type(editor, "marriage")
        combo = editor._ui.participant_person_combo
        combo.setCurrentIndex(combo.findData("p2"))
        editor._on_add_participant()

        table = editor._ui.participants_table
        roles = [table.item(r, 1).text() for r in range(table.rowCount())]
        assert "make/maka" in roles
        assert _role_text(editor) == "make/maka"


class TestExistingFamilyEvent:
    """Requirement 1.4: opening an existing family event pre-fills the role."""

    @pytest.mark.parametrize(
        ("event_type", "expected"),
        [("marriage", "make/maka"), ("engagement", "förlovad")],
    )
    def test_existing_event_prefills(
        self, project_data: ProjectData, event_type: str, expected: str
    ) -> None:
        event = Event(
            id="e1",
            type=event_type,
            participants=[Participant(person_id="p1", role=expected)],
        )
        editor = EventEditor(project_data, event=event)
        assert _role_text(editor) == expected


class TestNoParentFiltering:
    """Requirements 3.1, 3.2: family events stay out of the parent logic."""

    def test_placement_roles_have_no_family_keys(self) -> None:
        assert not set(FAMILY_EVENT_TYPES) & set(PLACEMENT_PARENT_ROLES)

    @pytest.mark.parametrize("event_type", FAMILY_EVENT_TYPES)
    def test_family_event_person_list_not_filtered(
        self, project_data: ProjectData, event_type: str
    ) -> None:
        editor = EventEditor(project_data, subject_person_id="p1")
        _select_type(editor, event_type)
        assert editor._current_placement_child_birth_year() is None
        combo = editor._ui.participant_person_combo
        ids = {combo.itemData(i) for i in range(combo.count())}
        assert ids == {"", "p1", "p2"}
