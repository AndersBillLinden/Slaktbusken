"""Tests for the DNA editor Matchningar tab Profil 1/2 search pickers.

Feature: person-picker-search-sort (Requirements 2.1-2.6).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from PySide6.QtWidgets import QApplication

from slaktbusken.model.dna import DnaCompany, DnaProfile
from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData, ProjectMetadata
from slaktbusken.services.residence_query import swedish_sort_key
from slaktbusken.ui.dialogs.dna_match_dialog import _profile_display_label
from slaktbusken.ui.editors.dna_editor import DnaEditor
from slaktbusken.ui.widgets.search_combo_box import SearchComboBox


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _person(pid: str, given: str, surname: str) -> Person:
    return Person(
        id=pid, sex="F", names=[Name(type="birth", given=given, surname=surname)]
    )


def _project() -> ProjectData:
    persons = [
        _person("p1", "Ann-Charlotte", "Berg"),
        _person("p2", "Charlotte", "Dahl"),
        _person("p3", "Per-Anders", "Ek"),
        _person("p4", "Olle", "Andersson"),
        _person("p5", "Zeta", "Zorn"),
    ]
    profiles = [
        DnaProfile(
            id=f"prof_{p.id}",
            person_id=p.id,
            company_id="c1",
            test_type="autosomal",
            kit_name=f"Kit {p.id}",
        )
        for p in persons
    ]
    # Reverse so the data order differs from the sorted order.
    return ProjectData(
        project=ProjectMetadata(title="T"),
        persons=persons,
        dna_companies=[DnaCompany(id="c1", name="TestDNA")],
        dna_profiles=list(reversed(profiles)),
    )


def _editor(qtbot) -> DnaEditor:
    editor = DnaEditor(project_data=_project(), project_path=None)
    qtbot.addWidget(editor)
    return editor


def _combos(editor: DnaEditor):
    return (editor._ui.match_profile1_combo, editor._ui.match_profile2_combo)


class TestProfilePickersAreSearchBoxes:
    def test_both_combos_are_search_combo_boxes(self, qtbot):
        for combo in _combos(_editor(qtbot)):
            assert isinstance(combo, SearchComboBox)

    @pytest.mark.parametrize(
        "needle, expected",
        [
            ("charlott", {"prof_p1", "prof_p2"}),
            ("anders", {"prof_p3", "prof_p4"}),
        ],
    )
    def test_search_finds_all_containing_entries(self, qtbot, needle, expected):
        for combo in _combos(_editor(qtbot)):
            found = {combo.itemData(i) for i in combo.matching_indexes(needle)}
            assert found == expected

    def test_search_matches_kit_name(self, qtbot):
        for combo in _combos(_editor(qtbot)):
            found = {combo.itemData(i) for i in combo.matching_indexes("kit p5")}
            assert found == {"prof_p5"}

    def test_selection_returns_profile_id(self, qtbot):
        editor = _editor(qtbot)
        for combo in _combos(editor):
            idx = combo.findData("prof_p3")
            assert idx >= 0
            combo.setCurrentIndex(idx)
            assert combo.currentData() == "prof_p3"

    def test_typed_unique_text_resolves_to_profile_id(self, qtbot):
        for combo in _combos(_editor(qtbot)):
            combo.setEditText("Zorn")
            combo._resolve_typed_text()
            assert combo.currentData() == "prof_p5"

    def test_entries_sorted_and_selection_kept_on_refresh(self, qtbot):
        editor = _editor(qtbot)
        combo = editor._ui.match_profile1_combo
        combo.setCurrentIndex(combo.findData("prof_p4"))
        editor._refresh_profile_combos()
        assert combo.currentData() == "prof_p4"
        texts = [
            combo.itemText(i)
            for i in range(combo.count())
            if combo.itemData(i)
        ]
        keys = [swedish_sort_key(t) for t in texts]
        assert keys == sorted(keys)
        assert len(texts) == 5


_name_text = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzåäöABCÅÄÖ")),
    min_size=1,
    max_size=10,
)
_kit_text = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzåäö0123456789")),
    min_size=1,
    max_size=10,
)


@settings(max_examples=100, deadline=None)
@given(given_name=_name_text, surname=_name_text, kit=_kit_text)
def test_property_3_profile_label_holds_person_name_and_kit(
    given_name: str, surname: str, kit: str
) -> None:
    """Feature: person-picker-search-sort, Property 3: Profile label holds
    person name and kit.

    **Validates: Requirements 2.3**
    """
    project = ProjectData(
        project=ProjectMetadata(title="T"),
        persons=[_person("p", given_name, surname)],
        dna_companies=[DnaCompany(id="c", name="Co")],
    )
    profile = DnaProfile(
        id="x", person_id="p", company_id="c", test_type="autosomal", kit_name=kit
    )
    label = _profile_display_label(profile, project)
    assert given_name.strip() in label
    assert surname.strip() in label
    assert kit in label
