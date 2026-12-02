"""Swedish order, substring search and selection in the type-to-search fields.

Covers ``PersonSearchWidget``, the parent picker of the person editor and the
person picker of the photo editor (``PersonListWidget``). All three list their
persons through ``sort_by_display_text``.

Feature: person-picker-search-sort
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData, ProjectMetadata
from slaktbusken.services.residence_query import swedish_sort_key
from slaktbusken.ui.editors.person_editor import PersonEditor
from slaktbusken.ui.widgets.person_list_widget import PersonListWidget, _person_display_name
from slaktbusken.ui.widgets.person_search_widget import PersonSearchWidget, _format_person_name


@pytest.fixture(scope="module", autouse=True)
def qapp():
    return QApplication.instance() or QApplication([])


def _person(pid: str, given: str, surname: str = "") -> Person:
    return Person(id=pid, sex="U", names=[Name(type="birth", given=given, surname=surname)])


def _project(persons: list[Person]) -> ProjectData:
    return ProjectData(project=ProjectMetadata(title="T"), persons=persons)


# Project order deliberately differs from Swedish order: å, ä, ö come after z.
_SWEDISH = [
    _person("p_o", "Östen"),
    _person("p_a", "Åke"),
    _person("p_z", "Zeta"),
    _person("p_ae", "Ärlig"),
    _person("p_b", "Anna"),
    _person("p_c", "Ann-Charlotte"),
    _person("p_d", "Charlotte"),
]
_EXPECTED_IDS = ["p_c", "p_b", "p_d", "p_z", "p_a", "p_ae", "p_o"]


# ---------------------------------------------------------------------------
# Field adapters: ids in shown order, substring matches, selection by text
# ---------------------------------------------------------------------------


class _SearchWidgetField:
    def __init__(self, persons: list[Person]) -> None:
        self.widget = PersonSearchWidget()
        self.widget.set_persons(persons)

    def ids(self) -> list[str]:
        return list(self.widget._name_to_id.values())

    def texts(self) -> list[str]:
        return list(self.widget._name_to_id.keys())

    def completions(self, text: str) -> list[str]:
        completer = self.widget._completer
        completer.setCompletionPrefix(text)
        return [
            completer.completionModel().index(i, 0).data()
            for i in range(completer.completionCount())
        ]

    def select(self, text: str) -> str | None:
        self.widget._on_completer_activated(text)
        return self.widget.selected_person_id()


class _ParentComboField:
    def __init__(self, persons: list[Person]) -> None:
        # A new person, so every project person is a candidate.
        self.editor = PersonEditor(_project(persons), person=None)
        self.combo = self.editor._parent_person_combo

    def ids(self) -> list[str]:
        return [self.combo.itemData(i) for i in range(1, self.combo.count())]

    def texts(self) -> list[str]:
        return [self.combo.itemText(i) for i in range(1, self.combo.count())]

    def completions(self, text: str) -> list[str]:
        completer = self.combo.completer()
        completer.setCompletionPrefix(text)
        return [
            completer.completionModel().index(i, 0).data()
            for i in range(completer.completionCount())
        ]

    def select(self, text: str) -> str | None:
        self.combo.setCurrentIndex(self.combo.findText(text))
        return self.combo.currentData()


class _PersonListField:
    def __init__(self, persons: list[Person]) -> None:
        self.widget = PersonListWidget(_project(persons))
        self.combo = self.widget._person_combo

    def ids(self) -> list[str]:
        return [self.combo.itemData(i) for i in range(1, self.combo.count())]

    def texts(self) -> list[str]:
        return [self.combo.itemText(i) for i in range(1, self.combo.count())]

    def completions(self, text: str) -> list[str]:
        completer = self.combo.completer()
        completer.setCompletionPrefix(text)
        return [
            completer.completionModel().index(i, 0).data()
            for i in range(completer.completionCount())
        ]

    def select(self, text: str) -> str | None:
        self.combo.setCurrentIndex(self.combo.findText(text))
        return self.combo.currentData()


_FIELDS = [_SearchWidgetField, _ParentComboField, _PersonListField]
_IDS = ["search_widget", "parent_combo", "person_list_combo"]


# ---------------------------------------------------------------------------
# Examples (Requirements 3.1-3.4)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("field_cls", _FIELDS, ids=_IDS)
def test_entries_are_in_swedish_order(field_cls) -> None:
    field = field_cls(list(_SWEDISH))
    assert field.ids() == _EXPECTED_IDS


@pytest.mark.parametrize("field_cls", _FIELDS, ids=_IDS)
def test_substring_search_finds_names_containing_the_text(field_cls) -> None:
    field = field_cls(list(_SWEDISH))
    found = field.completions("charlott")
    assert found == ["Ann-Charlotte", "Charlotte"]
    # Case-insensitive, and in Swedish order for the umlauts too.
    assert field.completions("ÄRL") == ["Ärlig"]
    assert field.completions("nobody") == []


@pytest.mark.parametrize("field_cls", _FIELDS, ids=_IDS)
def test_selecting_an_entry_gives_its_person_id(field_cls) -> None:
    field = field_cls(list(_SWEDISH))
    assert field.select("Östen") == "p_o"
    assert field.select("Ann-Charlotte") == "p_c"


def test_input_order_does_not_change_the_result() -> None:
    for field_cls in _FIELDS:
        assert field_cls(list(reversed(_SWEDISH))).ids() == _EXPECTED_IDS


def test_same_name_is_ordered_by_id() -> None:
    persons = [_person("p2", "Åsa", "Ek"), _person("p1", "Åsa", "Ek")]
    for field_cls in _FIELDS:
        assert field_cls(list(persons)).ids() == ["p1", "p2"]


def test_search_widget_selection_survives_sorting() -> None:
    field = _SearchWidgetField(list(_SWEDISH))
    field.widget.set_selected_person("p_a", list(_SWEDISH))
    assert field.widget._line_edit.text() == "Åke"
    assert field.widget.selected_person_id() == "p_a"


def test_parent_combo_excludes_the_edited_person_and_keeps_order() -> None:
    persons = list(_SWEDISH)
    editor = PersonEditor(_project(persons), person=persons[2])  # Zeta
    combo = editor._parent_person_combo
    assert [combo.itemData(i) for i in range(1, combo.count())] == [
        i for i in _EXPECTED_IDS if i != "p_z"
    ]
    assert combo.completer().filterMode() == Qt.MatchFlag.MatchContains


def test_sorting_does_not_reorder_the_project_data() -> None:
    persons = list(_SWEDISH)
    data = _project(persons)
    PersonListWidget(data)
    PersonEditor(data, person=None)
    assert [p.id for p in data.persons] == [p.id for p in _SWEDISH]


# ---------------------------------------------------------------------------
# Property 1: Pickers list entries in Swedish order (existing fields)
# ---------------------------------------------------------------------------

_NAME_PART = st.text(
    alphabet=list("abcdefgzABCZåäöÅÄÖé-"), min_size=1, max_size=8
).filter(lambda s: s.strip() != "" and s.strip("- ") != "")


@st.composite
def _persons(draw) -> list[Person]:
    n = draw(st.integers(0, 8))
    return [
        _person(f"p{i}", draw(_NAME_PART), draw(st.one_of(st.just(""), _NAME_PART)))
        for i in draw(st.permutations(range(n)))  # unique ids, shuffled
    ]


def _is_swedish_ordered(texts: list[str], ids: list[str]) -> bool:
    keys = [(swedish_sort_key(t), i) for t, i in zip(texts, ids)]
    return keys == sorted(keys)


@given(_persons())
@settings(max_examples=100, deadline=None)
def test_property_search_widget_lists_swedish_order(persons: list[Person]) -> None:
    """**Feature: person-picker-search-sort, Property 1: Pickers list entries in Swedish order**

    **Validates: Requirements 3.1**
    """
    widget = PersonSearchWidget()
    widget.set_persons(persons)
    by_id = {p.id: p for p in persons}
    ids = list(widget._name_to_id.values())
    assert sorted(ids) == sorted(by_id)
    assert _is_swedish_ordered([_format_person_name(by_id[i]) for i in ids], ids)


@given(_persons())
@settings(max_examples=100, deadline=None)
def test_property_parent_combo_lists_swedish_order(persons: list[Person]) -> None:
    """**Feature: person-picker-search-sort, Property 1: Pickers list entries in Swedish order**

    **Validates: Requirements 3.3**
    """
    field = _ParentComboField(persons)
    ids, texts = field.ids(), field.texts()
    assert sorted(ids) == sorted(p.id for p in persons)
    assert _is_swedish_ordered(texts, ids)


@given(_persons())
@settings(max_examples=100, deadline=None)
def test_property_person_list_combo_lists_swedish_order(persons: list[Person]) -> None:
    """**Feature: person-picker-search-sort, Property 1: Pickers list entries in Swedish order**

    **Validates: Requirements 3.4**
    """
    field = _PersonListField(persons)
    ids, texts = field.ids(), field.texts()
    assert sorted(ids) == sorted(p.id for p in persons)
    assert _is_swedish_ordered(texts, ids)
    by_id = {p.id: p for p in persons}
    assert texts == [_person_display_name(by_id[i], []) for i in ids]
