"""Event editor participant picker: Swedish order, substring search, selection.

Feature: person-picker-search-sort (Requirements 1.1 - 1.6).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from PySide6.QtWidgets import QApplication

from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData, ProjectMetadata
from slaktbusken.services.residence_query import swedish_sort_key
from slaktbusken.ui.editors.event_editor import EventEditor
from slaktbusken.ui.widgets.search_combo_box import SearchComboBox, sort_by_display_text


@pytest.fixture(scope="module", autouse=True)
def qapp():
    return QApplication.instance() or QApplication([])


def _person(pid: str, given: str, surname: str = "") -> Person:
    return Person(id=pid, sex="U", names=[Name(type="birth", given=given, surname=surname)])


def _project(persons: list[Person]) -> ProjectData:
    return ProjectData(project=ProjectMetadata(title="T"), persons=persons)


def _rows(editor: EventEditor) -> list[tuple[str, str]]:
    combo = editor._ui.participant_person_combo
    return [(combo.itemText(i), combo.itemData(i)) for i in range(1, combo.count())]


# ---------------------------------------------------------------------------
# Examples
# ---------------------------------------------------------------------------


def test_the_participant_picker_is_a_search_combo_box() -> None:
    editor = EventEditor(_project([_person("p1", "Anna")]))
    assert isinstance(editor._ui.participant_person_combo, SearchComboBox)
    assert editor._ui.participant_person_combo.itemText(0) == ""


def test_swedish_letters_sort_after_z_and_a_before_o_within_them() -> None:
    names = ["Östen", "Åke", "Zorro", "Ärlig", "Anna", "Yngve"]
    persons = [_person(f"p{i}", n) for i, n in enumerate(names)]
    editor = EventEditor(_project(persons))
    assert [t for t, _ in _rows(editor)] == ["Anna", "Yngve", "Zorro", "Åke", "Ärlig", "Östen"]


def test_the_sort_ignores_case_and_uses_the_id_as_tiebreak() -> None:
    persons = [_person("p2", "bo"), _person("p3", "Bo"), _person("p1", "Anna"), _person("p0", "Bo")]
    editor = EventEditor(_project(persons))
    assert _rows(editor) == [("Anna", "p1"), ("Bo", "p0"), ("bo", "p2"), ("Bo", "p3")]


def test_sorting_does_not_change_the_project_order() -> None:
    persons = [_person("p1", "Östen"), _person("p2", "Anna")]
    data = _project(persons)
    EventEditor(data)
    assert [p.id for p in data.persons] == ["p1", "p2"]


def test_typing_finds_every_person_containing_the_text() -> None:
    persons = [
        _person("p1", "Ann-Charlotte"),
        _person("p2", "Charlotte"),
        _person("p3", "Per-Anders"),
        _person("p4", "Andersson"),
    ]
    combo = EventEditor(_project(persons))._ui.participant_person_combo
    found = {combo.itemData(i) for i in combo.matching_indexes("CHARLOTT")}
    assert found == {"p1", "p2"}
    found = {combo.itemData(i) for i in combo.matching_indexes("anders")}
    assert found == {"p3", "p4"}


def test_choosing_an_entry_gives_its_person_id() -> None:
    persons = [_person("p1", "Östen"), _person("p2", "Anna")]
    combo = EventEditor(_project(persons))._ui.participant_person_combo
    combo.setCurrentIndex(combo.findData("p1"))
    assert combo.currentData() == "p1"
    assert combo.currentText() == "Östen"


def test_typing_an_exact_name_and_leaving_the_field_selects_that_person() -> None:
    persons = [_person("p1", "Östen"), _person("p2", "Anna")]
    combo = EventEditor(_project(persons))._ui.participant_person_combo
    combo.setEditText("anna")
    combo._resolve_typed_text()
    assert combo.currentData() == "p2"


def test_unmatched_text_resets_to_the_current_choice() -> None:
    combo = EventEditor(_project([_person("p1", "Anna")]))._ui.participant_person_combo
    combo.setCurrentIndex(1)
    combo.setEditText("zzz")
    combo._resolve_typed_text()
    assert combo.currentData() == "p1"
    assert combo.currentText() == "Anna"


def test_adding_a_participant_resets_the_picker_to_the_empty_item() -> None:
    persons = [_person("p1", "Östen"), _person("p2", "Anna")]
    editor = EventEditor(_project(persons))
    combo = editor._ui.participant_person_combo
    combo.setCurrentIndex(combo.findData("p1"))
    editor._ui.participant_role_input.setText("witness")
    editor._on_add_participant()
    assert editor._ui.participants_table.rowCount() == 1
    assert combo.currentIndex() == 0
    assert combo.currentData() == ""
    assert [t for t, _ in _rows(editor)] == ["Anna", "Östen"]


def test_the_empty_item_adds_no_participant() -> None:
    editor = EventEditor(_project([_person("p1", "Anna")]))
    editor._ui.participant_role_input.setText("witness")
    editor._on_add_participant()
    assert editor._ui.participants_table.rowCount() == 0


# ---------------------------------------------------------------------------
# Property tests
# ---------------------------------------------------------------------------

_LETTERS = "abcxyzåäöÅÄÖABC-"
_TEXTS = st.text(alphabet=_LETTERS + " ", min_size=0, max_size=8)


# Feature: person-picker-search-sort, Property 1: Pickers list entries in Swedish order
@given(st.lists(st.tuples(_TEXTS, st.text(alphabet="0123456789", min_size=1, max_size=3)),
                max_size=15, unique_by=lambda t: t[1]))
@settings(max_examples=200, deadline=None)
def test_property_sort_by_display_text_is_in_swedish_order(items) -> None:
    """**Validates: Requirements 1.2, 2.2, 3.1, 3.3, 3.4**"""
    original = list(items)
    result = sort_by_display_text(items, lambda i: i[0], lambda i: i[1])
    assert items == original  # input untouched
    assert sorted(result) == sorted(original)  # same entries
    keys = [(swedish_sort_key(t), i) for t, i in result]
    assert keys == sorted(keys)


# Feature: person-picker-search-sort, Property 1: Pickers list entries in Swedish order
@given(st.lists(st.text(alphabet=_LETTERS, min_size=1, max_size=8), min_size=0, max_size=12))
@settings(max_examples=100, deadline=None)
def test_property_the_participant_picker_lists_in_swedish_order(names) -> None:
    """**Validates: Requirements 1.2**"""
    persons = [_person(f"p{i:03d}", n) for i, n in enumerate(names)]
    editor = EventEditor(_project(persons))
    rows = _rows(editor)
    assert len(rows) == len(persons)
    keys = [(swedish_sort_key(t), pid) for t, pid in rows]
    assert keys == sorted(keys)


# Feature: person-picker-search-sort, Property 2: Substring search finds every containing entry
@given(
    st.lists(_TEXTS, max_size=15),
    st.text(alphabet=_LETTERS, min_size=1, max_size=3),
)
@settings(max_examples=200, deadline=None)
def test_property_matching_indexes_finds_exactly_the_containing_entries(entries, typed) -> None:
    """**Validates: Requirements 1.3, 2.4, 2.5**"""
    combo = SearchComboBox()
    for entry in entries:
        combo.addItem(entry, entry)
    expected = [i for i, e in enumerate(entries) if typed.casefold() in e.casefold()]
    assert combo.matching_indexes(typed) == expected
