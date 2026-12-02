"""The remaining per-person scans: same results, and fast in large projects.

Four places looked every person (or every family or event) up by scanning the
whole project, which made them quadratic:

* "Välj huvudperson" (birth and death years per person),
* the person picker in the photo editor ("Personer på fotot"),
* the relationship calculator (life years, twice per person),
* research labels (a person lookup rebuilt for every family and event).

Each now builds its lookup once. These tests compare with the old way of
looking things up and guard the speed at 3,000 persons.
"""

from __future__ import annotations

import time

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from PySide6.QtWidgets import QApplication

from slaktbusken.model.event import DateValue, Event, Participant
from slaktbusken.model.family import Family, FamilyPartner
from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData, ProjectMetadata
from slaktbusken.services import research_entities as re_mod
from slaktbusken.services.research_entities import _all_labels, entity_choices, entity_label
from slaktbusken.ui.dialogs.relationship_dialog import RelationshipDialog
from slaktbusken.ui.dialogs.select_main_person_dialog import SelectMainPersonDialog
from slaktbusken.ui.person_list_panel import events_by_participant, get_person_birth_death_years
from slaktbusken.ui.widgets.person_list_widget import PersonListWidget, _person_display_name
from slaktbusken.ui.widgets.search_combo_box import sort_by_display_text
from tests.benchmarks.synthetic_project import generate_project


@pytest.fixture(scope="module", autouse=True)
def qapp():
    return QApplication.instance() or QApplication([])


# ---------------------------------------------------------------------------
# Generated projects with the awkward cases
# ---------------------------------------------------------------------------

_IDS = ["p1", "p2", "p3", "p4"]
_DATES = st.one_of(
    st.none(),
    st.builds(lambda v, q: DateValue(value=v, precision="year", qualifier=q),
              st.sampled_from(["1850", "1851-02-03", "1899", "", "18"]),
              st.sampled_from(["exact", "before", "about"])),
)


@st.composite
def _projects(draw) -> ProjectData:
    persons = [
        Person(id=draw(st.sampled_from(_IDS)), sex="U",
               names=draw(st.lists(st.builds(
                   lambda g, s: Name(type="birth", given=g, surname=s),
                   st.sampled_from(["", "Anna*", "Bo"]), st.sampled_from(["", "Ek"])), max_size=2)))
        for _ in range(draw(st.integers(0, 6)))  # duplicate ids on purpose
    ]
    events = [
        Event(id=draw(st.sampled_from(["e1", "e2", "e3", "e4", "e5", "e6"])),
              type=draw(st.sampled_from(["birth", "death", "marriage", "baptism"])),
              participants=[Participant(person_id=pid, role="x")
                            for pid in draw(st.lists(st.sampled_from(_IDS + ["ghost"]), max_size=3))],
              date=draw(_DATES))
        for _ in range(draw(st.integers(0, 10)))
    ]
    families = [
        Family(id=draw(st.sampled_from(["f1", "f2", "f3"])),
               partners=[FamilyPartner(person_id=pid, role="partner")
                         for pid in draw(st.lists(st.sampled_from(_IDS + ["ghost"]), max_size=3))],
               children=[])
        for _ in range(draw(st.integers(0, 4)))
    ]
    return ProjectData(project=ProjectMetadata(title="T"), persons=persons,
                       events=events, families=families)


# ---------------------------------------------------------------------------
# Birth and death years ("Välj huvudperson", the photo person picker)
# ---------------------------------------------------------------------------


@given(_projects())
@settings(max_examples=150, deadline=None)
def test_own_events_give_the_same_years_as_all_events(data: ProjectData) -> None:
    own = events_by_participant(data.events)
    for person in data.persons:
        assert get_person_birth_death_years(person, own.get(person.id, [])) == \
            get_person_birth_death_years(person, data.events)


@given(_projects())
@settings(max_examples=150, deadline=None)
def test_valj_huvudperson_lists_the_same_rows(data: ProjectData) -> None:
    dialog = SelectMainPersonDialog(data.persons, data.events)
    expected = []
    for person in data.persons:
        if not person.names:
            continue
        name = person.names[0]
        birth, death = get_person_birth_death_years(person, data.events)  # old lookup
        part = f"{name.surname}, {name.given}"
        if birth or death:
            text = f"{part} ({birth or '?'}\u2013{death})" if death else f"{part} ({birth or '?'}\u2013)"
        else:
            text = part
        expected.append((person.id, text, f"{name.surname} {name.given} {birth} {death}".lower(),
                         name.surname.lower() + name.given.lower()))
    expected.sort(key=lambda x: x[3])
    assert dialog._display_data == [(a, b, c) for a, b, c, _ in expected]


@given(_projects())
@settings(max_examples=150, deadline=None)
def test_photo_person_picker_lists_the_same_names(data: ProjectData) -> None:
    widget = PersonListWidget(data)
    combo = widget._person_combo
    shown = [(combo.itemText(i), combo.itemData(i)) for i in range(1, combo.count())]
    expected = sort_by_display_text(
        [(_person_display_name(p, data.events), p.id) for p in data.persons],
        lambda r: r[0],
        lambda r: r[1],
    )
    assert shown == expected


# ---------------------------------------------------------------------------
# Relationship calculator
# ---------------------------------------------------------------------------


@given(_projects())
@settings(max_examples=150, deadline=None)
def test_life_years_in_one_pass_agree_with_the_per_person_lookup(data: ProjectData) -> None:
    table = RelationshipDialog._life_years_by_person(data)
    for person_id in _IDS + ["ghost", "nobody"]:
        assert table.get(person_id, "") == RelationshipDialog._get_life_years(person_id, data)


@given(_projects())
@settings(max_examples=100, deadline=None)
def test_relationship_dialog_shows_the_same_names(data: ProjectData) -> None:
    dialog = RelationshipDialog(data)
    expected = sorted(data.persons, key=lambda p: RelationshipDialog._person_display_name(p, data))
    assert [p.id for p in dialog._persons] == [p.id for p in expected]
    combo = dialog._combo_a
    texts = [combo.itemText(i) for i in range(combo.count())]
    for person in expected:
        assert RelationshipDialog._person_display_name(person, data) in texts


# ---------------------------------------------------------------------------
# Research labels
# ---------------------------------------------------------------------------


def _old_all_labels(data: ProjectData, entity_type: str) -> dict[str, str]:
    """The labels as they were built before: a person lookup per family/event."""
    if entity_type == "family":
        return {f.id: re_mod._family_label(data, f) for f in data.families}
    if entity_type == "event":
        return {e.id: re_mod._event_label(data, e) for e in data.events}
    return _all_labels(data, entity_type)


@given(_projects())
@settings(max_examples=150, deadline=None)
def test_research_labels_are_unchanged(data: ProjectData) -> None:
    for entity_type in ("person", "family", "event"):
        labels = _all_labels(data, entity_type)
        assert labels == _old_all_labels(data, entity_type)
        for entity_id in ["p1", "p2", "f1", "f2", "f3", "e1", "e3", "e6", "missing"]:
            assert entity_label(data, entity_type, entity_id) == labels.get(entity_id)


def test_entity_label_covers_every_type() -> None:
    data = generate_project(persons=80, candidates=5)
    for entity_type, items in [
        ("person", data.persons), ("family", data.families), ("event", data.events),
        ("place", data.places), ("source", data.sources), ("media", data.media),
        ("dna_match", data.dna_matches), ("dna_cluster", data.dna_clusters),
    ]:
        labels = _all_labels(data, entity_type)
        for item in items[:20]:
            assert entity_label(data, entity_type, item.id) == labels[item.id], entity_type
        assert entity_label(data, entity_type, "does-not-exist") is None
    assert entity_label(data, "unknown_type", "x") is None


# ---------------------------------------------------------------------------
# Timing (3000 persons, about 14 000 events)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def large_project() -> ProjectData:
    return generate_project(persons=3000, candidates=10)


def _timed(fn) -> float:
    start = time.perf_counter()
    fn()
    return time.perf_counter() - start


def test_valj_huvudperson_opens_quickly(large_project) -> None:
    elapsed = _timed(lambda: SelectMainPersonDialog(large_project.persons, large_project.events))
    assert elapsed < 3.0, f"{elapsed:.2f} s"


def test_photo_person_picker_fills_quickly(large_project) -> None:
    elapsed = _timed(lambda: PersonListWidget(large_project))
    assert elapsed < 3.0, f"{elapsed:.2f} s"


def test_relationship_calculator_opens_quickly(large_project) -> None:
    elapsed = _timed(lambda: RelationshipDialog(large_project))
    assert elapsed < 3.0, f"{elapsed:.2f} s"


def test_research_labels_are_quick(large_project) -> None:
    family = large_project.families[len(large_project.families) // 2]
    event = large_project.events[len(large_project.events) // 2]
    elapsed = _timed(lambda: (
        entity_choices(large_project, "event"),
        entity_choices(large_project, "family"),
        [entity_label(large_project, "family", family.id) for _ in range(50)],
        [entity_label(large_project, "event", event.id) for _ in range(50)],
    ))
    assert elapsed < 3.0, f"{elapsed:.2f} s"