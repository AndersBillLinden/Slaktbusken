"""Speed of the person list rebuild, and that it shows the same.

The person list is rebuilt after every "Spara" in the person editor. Its
helpers used to scan all events (and rebuild an event lookup) for every person,
which took about a minute and a half for 3,500 persons. The list is now built
from lookups made once per rebuild. These tests compare the result with a
verbatim copy of the old algorithm and guard the speed.
"""

from __future__ import annotations

import time

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from slaktbusken.model.date_semantics import display_year, format_date_sv
from slaktbusken.model.event import DateValue, Event, Participant, PlaceRef
from slaktbusken.model.family import Family, FamilyPartner
from slaktbusken.model.person import Name, Person
from slaktbusken.model.place import Place
from slaktbusken.ui.person_list_panel import build_person_display_list
from tests.benchmarks.synthetic_project import generate_project


# ---------------------------------------------------------------------------
# The old algorithm, copied verbatim (one full scan per person)
# ---------------------------------------------------------------------------


def _old_birth_death_years(person, events):
    birth_year = ""
    death_year = ""
    has_birth_event = False
    has_death_event = False
    for event in events:
        for participant in event.participants:
            if participant.person_id == person.id:
                if event.type == "birth" and not has_birth_event:
                    has_birth_event = True
                    if event.date is not None:
                        birth_year = display_year(event.date) or ""
                    if not birth_year:
                        birth_year = "?"
                elif event.type == "death" and not has_death_event:
                    has_death_event = True
                    if event.date is not None:
                        death_year = display_year(event.date) or ""
                    if not death_year:
                        death_year = "?"
                break
        if has_birth_event and has_death_event:
            break
    return birth_year, death_year


def _old_details(person, events, place_by_id):
    birth_date = birth_place = death_date = death_place = ""
    for event in events:
        for participant in event.participants:
            if participant.person_id == person.id:
                if event.type == "birth" and not birth_date:
                    if event.date is not None:
                        birth_date = format_date_sv(event.date)
                    if event.place is not None:
                        place = place_by_id.get(event.place.place_id)
                        if place is not None:
                            birth_place = place.name
                elif event.type == "death" and not death_date:
                    if event.date is not None:
                        death_date = format_date_sv(event.date)
                    if event.place is not None:
                        place = place_by_id.get(event.place.place_id)
                        if place is not None:
                            death_place = place.name
                break
        if birth_date and death_date:
            break
    return birth_date, birth_place, death_date, death_place


def _old_marriage_year(person, events, families):
    event_by_id = {e.id: e for e in events}
    for family in families:
        if not any(p.person_id == person.id for p in family.partners):
            continue
        for event_id in family.event_ids:
            event = event_by_id.get(event_id)
            if event and event.type == "marriage" and event.date:
                year = display_year(event.date) or ""
                if year:
                    return year
    for event in events:
        if event.type == "marriage" and event.date:
            for participant in event.participants:
                if participant.person_id == person.id:
                    year = display_year(event.date) or ""
                    if year:
                        return year
    return ""


def _old_event_types(person, events, families):
    event_types = set()
    for event in events:
        for participant in event.participants:
            if participant.person_id == person.id:
                event_types.add(event.type)
                break
    event_by_id = {e.id: e for e in events}
    for family in families:
        if not any(p.person_id == person.id for p in family.partners):
            continue
        for event_id in family.event_ids:
            event = event_by_id.get(event_id)
            if event:
                event_types.add(event.type)
    return event_types


def _old_parish_names(person, events, places):
    place_by_id = {p.id: p for p in places}
    person_place_ids = set()
    for event in events:
        if event.place is None:
            continue
        for participant in event.participants:
            if participant.person_id == person.id:
                person_place_ids.add(event.place.place_id)
                break
    parish_names = set()
    for place_id in person_place_ids:
        place = place_by_id.get(place_id)
        if place is None:
            continue
        if place.type == "parish":
            parish_names.add(place.name.lower())
        elif place.type in ("church", "cemetery") and place.parent_place_id:
            parent = place_by_id.get(place.parent_place_id)
            if parent and parent.type == "parish":
                parish_names.add(parent.name.lower())
    return parish_names


def _old_fields(person, events, places, families) -> dict:
    place_by_id = {p.id: p for p in places}
    birth_year, death_year = _old_birth_death_years(person, events)
    birth_date, birth_place, death_date, death_place = _old_details(person, events, place_by_id)
    return {
        "birth_year": birth_year, "death_year": death_year,
        "birth_date": birth_date, "birth_place": birth_place,
        "death_date": death_date, "death_place": death_place,
        "marriage_year": _old_marriage_year(person, events, families),
        "event_types": _old_event_types(person, events, families),
        "parish_names": _old_parish_names(person, events, places),
    }


def _new_fields(info) -> dict:
    return {name: getattr(info, name) for name in (
        "birth_year", "death_year", "birth_date", "birth_place", "death_date",
        "death_place", "marriage_year", "event_types", "parish_names",
    )}


# ---------------------------------------------------------------------------
# Equivalence on generated projects
# ---------------------------------------------------------------------------

_PIDS = ["p1", "p2", "p3", "p4", "p5"]
_PLACES = [
    Place(id="pl1", type="parish", name="Ljusdal"),
    Place(id="pl2", type="church", name="Ljusdals kyrka", parent_place_id="pl1"),
    Place(id="pl3", type="cemetery", name="Kyrkogården", parent_place_id="pl1"),
    Place(id="pl4", type="farm", name="Gården", parent_place_id="pl1"),
    Place(id="pl5", type="parish", name="FORSA"),
]
_DATES = st.one_of(
    st.none(),
    st.builds(lambda v, q: DateValue(value=v, precision="year", qualifier=q),
              st.sampled_from(["1850", "1851-02-03", "18", ""]),
              st.sampled_from(["exact", "before", "about"])),
)


@st.composite
def _projects(draw):
    persons = [Person(id=pid, sex="U", names=[Name(type="birth", given=pid, surname="S")])
               for pid in _PIDS]
    events = [
        Event(
            id=f"e{i}",
            type=draw(st.sampled_from(["birth", "death", "marriage", "baptism", "divorce"])),
            participants=[Participant(person_id=pid, role="x")
                          for pid in draw(st.lists(st.sampled_from(_PIDS + ["ghost"]), max_size=3))],
            date=draw(_DATES),
            place=draw(st.one_of(st.none(), st.builds(
                lambda pid: PlaceRef(place_id=pid),
                st.sampled_from([p.id for p in _PLACES] + ["missing"])))),
        )
        for i in range(draw(st.integers(0, 14)))
    ]
    event_ids = [e.id for e in events] + ["dangling"]
    families = [
        Family(
            id=f"f{i}",
            partners=[FamilyPartner(person_id=pid, role="partner")
                      for pid in draw(st.lists(st.sampled_from(_PIDS), max_size=3))],
            children=[],
            event_ids=draw(st.lists(st.sampled_from(event_ids), max_size=4)),
        )
        for i in range(draw(st.integers(0, 4)))
    ]
    return persons, events, families


@given(_projects())
@settings(max_examples=200, deadline=None)
def test_the_list_shows_what_the_old_algorithm_showed(project) -> None:
    persons, events, families = project
    infos = {i.person_id: i for i in build_person_display_list(persons, events, _PLACES, families)}
    for person in persons:
        assert _new_fields(infos[person.id]) == _old_fields(person, events, _PLACES, families), person.id


def test_the_synthetic_project_shows_what_the_old_algorithm_showed() -> None:
    data = generate_project(persons=300, candidates=5)
    infos = {i.person_id: i for i in build_person_display_list(
        data.persons, data.events, data.places, data.families)}
    for person in data.persons:
        assert _new_fields(infos[person.id]) == _old_fields(
            person, data.events, data.places, data.families), person.id


# ---------------------------------------------------------------------------
# Timing (3000 persons, about 14 000 events)
# ---------------------------------------------------------------------------


def test_the_person_list_rebuilds_quickly_in_a_large_project() -> None:
    data = generate_project(persons=3000, candidates=10)
    start = time.perf_counter()
    build_person_display_list(
        data.persons, data.events, data.places, data.families,
        data.dna_clusters, data.dna_profiles, data.dna_companies,
        residences=data.residences,
    )
    elapsed = time.perf_counter() - start
    # About 0.3 s on the development machine (it was about 70 s before).
    assert elapsed < 3.0, f"rebuild took {elapsed:.2f} s"