"""Tests for resolve_person_place_targets."""

from __future__ import annotations

from slaktbusken.model.event import Event, Participant, PlaceRef
from slaktbusken.model.person import Person
from slaktbusken.model.place import Place
from slaktbusken.model.project import ProjectData
from slaktbusken.services.map_data_service import resolve_person_place_targets


def _person(pid: str = "per1") -> Person:
    return Person(id=pid, sex="U", names=[])


def _event(eid: str, etype: str, person_id: str, place_id: str) -> Event:
    return Event(
        id=eid,
        type=etype,
        participants=[Participant(person_id=person_id, role="principal")],
        place=PlaceRef(place_id=place_id),
    )


def test_returns_birth_then_death() -> None:
    birth = Place(id="pb", type="ort", name="Ljusdal")
    death = Place(id="pd", type="ort", name="Gävle", latitude=60.6, longitude=17.1)
    data = ProjectData(
        persons=[_person()],
        places=[birth, death],
        events=[
            _event("e1", "birth", "per1", "pb"),
            _event("e2", "death", "per1", "pd"),
        ],
    )

    targets = resolve_person_place_targets(data, "per1")

    assert [t.place.id for t in targets] == ["pb", "pd"]
    assert targets[0].label == "Födelseort"
    assert targets[1].label == "Dödsort"


def test_places_returned_regardless_of_coordinates() -> None:
    birth = Place(id="pb", type="ort", name="Ljusdal")  # no coordinates
    data = ProjectData(
        persons=[_person()],
        places=[birth],
        events=[_event("e1", "birth", "per1", "pb")],
    )

    targets = resolve_person_place_targets(data, "per1")

    assert len(targets) == 1
    assert targets[0].place.latitude is None


def test_same_place_for_birth_and_death_returned_once() -> None:
    place = Place(id="p", type="ort", name="Ljusdal")
    data = ProjectData(
        persons=[_person()],
        places=[place],
        events=[
            _event("e1", "birth", "per1", "p"),
            _event("e2", "death", "per1", "p"),
        ],
    )

    targets = resolve_person_place_targets(data, "per1")

    assert len(targets) == 1
    assert targets[0].place.id == "p"
    assert "Födelse" in targets[0].label and "dödsort" in targets[0].label


def test_no_events_returns_empty() -> None:
    data = ProjectData(persons=[_person()], places=[], events=[])
    assert resolve_person_place_targets(data, "per1") == []


def test_event_without_place_is_ignored() -> None:
    data = ProjectData(
        persons=[_person()],
        places=[],
        events=[
            Event(
                id="e1",
                type="birth",
                participants=[Participant(person_id="per1", role="principal")],
                place=None,
            )
        ],
    )
    assert resolve_person_place_targets(data, "per1") == []


def test_only_matching_person_is_considered() -> None:
    place = Place(id="p", type="ort", name="Ljusdal")
    data = ProjectData(
        persons=[_person("per1"), _person("per2")],
        places=[place],
        events=[_event("e1", "birth", "per2", "p")],
    )
    assert resolve_person_place_targets(data, "per1") == []
