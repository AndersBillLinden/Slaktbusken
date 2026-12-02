"""Speed of the event editor's participant list, and that it shows the same.

The participant person combo used to look every person's birth and death up
by scanning all events (persons x events), which took most of a minute for a
few thousand persons when "Lägg till händelse" was opened and again on every
change of "Händelsetyp". It now builds one index per fill. These tests check
that the index gives exactly the old answers and that the editor stays fast.
"""

from __future__ import annotations

import time

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from PySide6.QtWidgets import QApplication

from slaktbusken.model.event import DateValue, Event, Participant
from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData, ProjectMetadata
from slaktbusken.ui.editors.event_editor import EventEditor, _LifeYearIndex, is_plausible_parent
from slaktbusken.ui.widgets.search_combo_box import sort_by_display_text
from tests.benchmarks.synthetic_project import generate_project


@pytest.fixture(scope="module", autouse=True)
def qapp():
    return QApplication.instance() or QApplication([])


# ---------------------------------------------------------------------------
# The index gives the same answers as scanning the events
# ---------------------------------------------------------------------------

_IDS = ["p1", "p2", "p3", "p4"]
_DATES = st.one_of(
    st.none(),
    st.builds(lambda v: DateValue(value=v, precision="year"),
              st.sampled_from(["1914", "1914-03-05", "18", "abcd", ""])),
    st.builds(lambda v: DateValue(value=v, precision="year", qualifier="before"), st.just("1850")),
)


@st.composite
def _projects(draw) -> ProjectData:
    persons = [
        Person(
            id=draw(st.sampled_from(_IDS)),
            sex="U",
            names=draw(st.lists(
                st.builds(lambda g, s: Name(type="birth", given=g, surname=s),
                          st.sampled_from(["", "Anna", "Bo"]), st.sampled_from(["", "Ek"])),
                max_size=2,
            )),
        )
        for _ in range(draw(st.integers(0, 6)))  # duplicate ids on purpose
    ]
    events = [
        Event(
            id=f"e{i}",
            type=draw(st.sampled_from(["birth", "death", "marriage", "baptism"])),
            participants=[
                Participant(person_id=pid, role="principal")
                for pid in draw(st.lists(st.sampled_from(_IDS + ["ghost"]), max_size=3))
            ],
            date=draw(_DATES),
        )
        for i in range(draw(st.integers(0, 10)))
    ]
    return ProjectData(project=ProjectMetadata(title="T"), persons=persons, events=events)


@given(_projects())
@settings(max_examples=150, deadline=None)
def test_the_index_agrees_with_scanning_the_events(data: ProjectData) -> None:
    editor = EventEditor(data)
    index = _LifeYearIndex(data)
    for person_id in _IDS + ["ghost"]:
        for event_type in ("birth", "death"):
            assert index.year(person_id, event_type) == editor._person_event_year(person_id, event_type)
        assert editor._get_person_display(person_id, index) == editor._get_person_display(person_id)


def test_a_first_birth_without_year_wins_over_a_later_dated_one() -> None:
    data = ProjectData(
        project=ProjectMetadata(title="T"),
        persons=[Person(id="p1", sex="U", names=[Name(type="birth", given="Anna", surname="")])],
        events=[
            Event(id="e1", type="birth", participants=[Participant("p1", "principal")], date=None),
            Event(id="e2", type="birth", participants=[Participant("p1", "principal")],
                  date=DateValue(value="1914", precision="year")),
        ],
    )
    index = _LifeYearIndex(data)
    assert index.year("p1", "birth") == ""
    assert EventEditor(data)._get_person_display("p1", index) == "Anna"


# ---------------------------------------------------------------------------
# The participant combo
# ---------------------------------------------------------------------------


def _combo_rows(editor: EventEditor) -> list[tuple[str, str]]:
    combo = editor._ui.participant_person_combo
    return [(combo.itemText(i), combo.itemData(i)) for i in range(combo.count())]


def _expected_rows(editor: EventEditor, data: ProjectData) -> list[tuple[str, str]]:
    """The rows the old code produced, looking every person up one at a time.

    Same algorithm as before the change: for a placement type with a child
    whose birth year is known, implausible parents are left out.
    """
    child_birth_year = editor._current_placement_child_birth_year()
    rows = []
    for person in data.persons:
        if child_birth_year is not None:
            birth = editor._year_text_to_int(editor._person_event_year(person.id, "birth"))
            death = editor._year_text_to_int(editor._person_event_year(person.id, "death"))
            if not is_plausible_parent(birth, death, child_birth_year):
                continue
        rows.append((editor._get_person_display(person.id), person.id))
    # The picker lists persons in Swedish order, id as tiebreak.
    rows = sort_by_display_text(rows, lambda r: r[0], lambda r: r[1])
    return [("", "")] + rows


@pytest.fixture
def small_project() -> ProjectData:
    return generate_project(persons=60, candidates=2)


@pytest.mark.parametrize("event_type", ["adoption", "foster_home", "marriage", "birth", "flytt"])
def test_the_combo_lists_the_same_rows_as_before(small_project, event_type: str) -> None:
    editor = EventEditor(small_project, subject_person_id=small_project.persons[5].id)
    types = editor._ui.type_combo
    types.setCurrentIndex(types.findData(event_type))
    assert _combo_rows(editor) == _expected_rows(editor, small_project)
    assert editor._ui.participant_person_combo.currentIndex() == 0


def test_a_type_change_resets_the_choice_even_when_the_list_is_unchanged(small_project) -> None:
    editor = EventEditor(small_project, subject_person_id=small_project.persons[5].id)
    combo = editor._ui.participant_person_combo
    combo.setCurrentIndex(3)
    types = editor._ui.type_combo
    types.setCurrentIndex(types.findData("marriage"))
    assert combo.currentIndex() == 0
    assert _combo_rows(editor) == _expected_rows(editor, small_project)


def test_the_list_is_rebuilt_when_the_project_changes(small_project) -> None:
    editor = EventEditor(small_project, subject_person_id=small_project.persons[5].id)
    small_project.persons.append(
        Person(id="person_new", sex="F", names=[Name(type="birth", given="Ny", surname="Person")])
    )
    editor._refresh_participant_person_combo()
    rows = _combo_rows(editor)
    assert ("Ny Person", "person_new") in rows
    assert rows == _expected_rows(editor, small_project)


def test_the_list_is_rebuilt_when_the_combo_was_cleared_elsewhere(small_project) -> None:
    editor = EventEditor(small_project, subject_person_id=small_project.persons[5].id)
    editor._ui.participant_person_combo.clear()
    editor._refresh_participant_person_combo()
    assert _combo_rows(editor) == _expected_rows(editor, small_project)


# ---------------------------------------------------------------------------
# Timing (3000 persons, about 14 000 events)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def large_project() -> ProjectData:
    return generate_project(persons=3000, candidates=10)


def test_lagg_till_handelse_opens_quickly_in_a_large_project(large_project) -> None:
    person = large_project.persons[len(large_project.persons) // 2]
    start = time.perf_counter()
    EventEditor(project_data=large_project, event=None, subject_person_id=person.id)
    elapsed = time.perf_counter() - start
    # About 0.15 s on the development machine (it was about 35 s before).
    assert elapsed < 3.0, f"opening took {elapsed:.2f} s"


def test_changing_handelsetyp_is_quick_in_a_large_project(large_project) -> None:
    person = large_project.persons[len(large_project.persons) // 2]
    editor = EventEditor(project_data=large_project, event=None, subject_person_id=person.id)
    types = editor._ui.type_combo
    start = time.perf_counter()
    for key in ("marriage", "death", "flytt", "foster_home", "birth"):
        types.setCurrentIndex(types.findData(key))
    elapsed = time.perf_counter() - start
    # About 0.3 s for all five on the development machine (about 40 s before).
    assert elapsed < 3.0, f"five type changes took {elapsed:.2f} s"