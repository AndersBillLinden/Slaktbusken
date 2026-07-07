"""Importer for the Släktbuske anträd-text format.

Translates the structured output of :mod:`slaktbusken.anttext.parser` into
App_JSON entities (:class:`Person`, :class:`Event`, :class:`Place`,
:class:`Family`) and merges them into an existing :class:`ProjectData`.

Relationship codes drive the family structure. For a record with code ``C``
whose final step is:

* ``F`` / ``M`` — the record is a *parent* of the path-parent person;
* ``B`` / ``S`` — the record is a *sibling* of the path-parent person (shares
  the same child family);
* ``s`` / ``d`` — the record is a *child* of the path-parent person.

The importer reuses the GEDCOM place-hierarchy builder
(:func:`slaktbusken.gedcom.translation.place_translation.map_place_to_hierarchy_with_leaf`)
so that ``socken, län, land`` tails become linked ``land > län > socken``
places, deduplicated against the project.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from slaktbusken.anttext.parser import (
    SEX_BY_LETTER,
    AntextEvent,
    AntextRecord,
    AntextTree,
    ParseResult,
    parse_antext,
)
from slaktbusken.gedcom.importer import ImportResult
from slaktbusken.gedcom.translation.models import GedcomPlace
from slaktbusken.gedcom.translation.place_translation import (
    map_place_to_hierarchy_with_leaf,
)
from slaktbusken.model.event import DateValue, Event, Participant, PlaceRef
from slaktbusken.model.family import Family, FamilyPartner, ParentChildLink
from slaktbusken.model.id_generator import IDGenerator
from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData

# Steps that go "up" (record is a parent of its path-parent).
_PARENT_STEPS = {"F", "M"}
# Steps that go "sideways" (record is a sibling of its path-parent).
_SIBLING_STEPS = {"B", "S"}
# Steps that go "down" (record is a child of its path-parent).
_CHILD_STEPS = {"s", "d"}


@dataclass
class _FamilyBuilder:
    """Accumulates partners and children for one family before materialisation."""

    partners: dict[str, str] = field(default_factory=dict)  # person_id -> role
    children: list[str] = field(default_factory=list)

    def add_partner(self, person_id: str, role: str) -> None:
        if person_id not in self.partners:
            self.partners[person_id] = role

    def add_child(self, person_id: str) -> None:
        if person_id not in self.children:
            self.children.append(person_id)


class AntextImporter:
    """Imports anträd-text into an existing :class:`ProjectData` in place."""

    def __init__(self, project_data: ProjectData) -> None:
        """Initialize with the project to import into (modified in place)."""
        self._project_data = project_data

        existing_ids: set[str] = set()
        for coll in (
            project_data.persons,
            project_data.families,
            project_data.events,
            project_data.places,
        ):
            for entity in coll:
                existing_ids.add(entity.id)
        self._id_gen = IDGenerator(existing_ids)

        self._warnings: list[str] = []
        self._persons_added = 0
        self._families_added = 0
        self._events_added = 0
        self._places_added = 0

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def import_text(self, text: str) -> ImportResult:
        """Parse and import anträd-text, returning a result summary.

        Args:
            text: The full anträd-text file contents.

        Returns:
            An :class:`ImportResult` with counts and Swedish warnings.

        Raises:
            AntextParseError: On a hard structural violation (propagated).
        """
        parse_result: ParseResult = parse_antext(text)
        self._warnings.extend(parse_result.warnings)

        for tree in parse_result.trees:
            self._import_tree(tree)

        return ImportResult(
            persons_added=self._persons_added,
            families_added=self._families_added,
            events_added=self._events_added,
            places_added=self._places_added,
            warnings=list(self._warnings),
        )

    # ------------------------------------------------------------------
    # Tree import
    # ------------------------------------------------------------------

    def _import_tree(self, tree: AntextTree) -> None:
        """Import one tree: create persons, events, then family links."""
        code_to_person: dict[str, str] = {}

        # Pass 1 — persons + birth/death events.
        for record in tree.records:
            person_id = self._create_person(record)
            code_to_person[record.code] = person_id

        # Pass 2 — family relationships derived from the code paths.
        self._build_families(tree, code_to_person)

    def _create_person(self, record: AntextRecord) -> str:
        """Create a Person (and birth/death events) from a record."""
        person_id = self._id_gen.generate("person")

        # Store the given name with its tilltalsnamn '*' marker preserved.
        name = Name(type="birth", given=record.given_raw, surname=record.surname)
        person = Person(
            id=person_id,
            sex=record.sex,
            names=[name],
            notes=record.note or "",
            occupation=record.occupation,
            personnummer=record.personnummer,
        )
        self._project_data.persons.append(person)
        self._persons_added += 1

        if record.birth is not None:
            self._create_event("birth", person_id, record.birth)
        if record.death is not None:
            self._create_event("death", person_id, record.death)

        return person_id

    def _create_event(
        self,
        event_type: str,
        person_id: str,
        occurrence: AntextEvent,
    ) -> None:
        """Create a birth/death Event with an optional date and place."""
        date: Optional[DateValue] = None
        if occurrence.date is not None:
            date = DateValue(
                value=occurrence.date.value,
                precision=occurrence.date.precision,
            )

        place_ref: Optional[PlaceRef] = None
        if occurrence.place_tail:
            place_id = self._resolve_place(occurrence.place_tail)
            if place_id is not None:
                place_ref = PlaceRef(place_id=place_id)

        # A bare event with neither date nor place carries no information.
        if date is None and place_ref is None:
            return

        event = Event(
            id=self._id_gen.generate("event"),
            type=event_type,
            participants=[Participant(person_id=person_id, role="subject")],
            date=date,
            place=place_ref,
        )
        self._project_data.events.append(event)
        self._events_added += 1

    def _resolve_place(self, place_tail: str) -> Optional[str]:
        """Resolve a ``socken, län, land`` tail to a leaf place ID.

        Creates any missing hierarchy nodes (reusing the GEDCOM place builder)
        and returns the ID of the most specific (leaf) place.
        """
        gedcom_place = GedcomPlace(original=place_tail)
        levels = [lv for lv in gedcom_place.levels if lv.strip()]
        if not levels:
            return None

        new_places, leaf_id = map_place_to_hierarchy_with_leaf(
            gedcom_place,
            self._project_data.places,
            [],  # no translation-file mappings for anträd-text
            self._id_gen,
        )
        for place in new_places:
            self._project_data.places.append(place)
            self._places_added += 1
        return leaf_id

    # ------------------------------------------------------------------
    # Family construction
    # ------------------------------------------------------------------

    def _build_families(
        self,
        tree: AntextTree,
        code_to_person: dict[str, str],
    ) -> None:
        """Derive families and parent-child links from the code paths."""
        builders: dict[str, _FamilyBuilder] = {}

        def child_family(anchor: str) -> _FamilyBuilder:
            """The family in which ``anchor`` (and its siblings) are children."""
            key = "C:" + anchor
            builder = builders.get(key)
            if builder is None:
                builder = _FamilyBuilder()
                builders[key] = builder
                # The anchor person themselves is a child of this family.
                if anchor in code_to_person:
                    builder.add_child(code_to_person[anchor])
            return builder

        def descendant_family(parent_code: str) -> _FamilyBuilder:
            """The family in which ``parent_code`` is the (known) parent."""
            key = "D:" + parent_code
            builder = builders.get(key)
            if builder is None:
                builder = _FamilyBuilder()
                builders[key] = builder
                parent_id = code_to_person.get(parent_code)
                if parent_id is not None:
                    builder.add_partner(parent_id, self._parent_role(parent_code))
            return builder

        for record in tree.records:
            code = record.code
            if code == "":
                continue  # the root has no relationship to materialise

            person_id = code_to_person[code]
            steps = _split_code(code)
            last_letter = steps[-1][0]
            parent_code = _serialize(steps[:-1])

            if last_letter in _PARENT_STEPS:
                # Record is a parent of the path-parent person.
                builder = child_family(_anchor(parent_code, code_to_person))
                role = "father" if last_letter == "F" else "mother"
                builder.add_partner(person_id, role)
                if parent_code in code_to_person:
                    builder.add_child(code_to_person[parent_code])
            elif last_letter in _SIBLING_STEPS:
                # Record shares the path-parent's child family.
                builder = child_family(_anchor(parent_code, code_to_person))
                builder.add_child(person_id)
            elif last_letter in _CHILD_STEPS:
                # Record is a child of the path-parent person.
                builder = descendant_family(parent_code)
                builder.add_child(person_id)

        self._materialise_families(builders)

    def _materialise_families(self, builders: dict[str, _FamilyBuilder]) -> None:
        """Turn accumulated builders into Family records with parent links."""
        for builder in builders.values():
            if not builder.partners and len(builder.children) < 2:
                # Nothing to relate: no parents and fewer than two siblings.
                continue

            partners = [
                FamilyPartner(person_id=pid, role=role)
                for pid, role in builder.partners.items()
            ]
            # Parent-child links are only meaningful when the parents are known.
            # A parentless sibling group is still grouped via ``children``.
            links: list[ParentChildLink] = []
            for child_id in builder.children:
                for partner in partners:
                    links.append(
                        ParentChildLink(
                            child_id=child_id,
                            parent_id=partner.person_id,
                            parentage_type="biological",
                        )
                    )

            family = Family(
                id=self._id_gen.generate("family"),
                partners=partners,
                children=list(builder.children),
                parent_child_links=links,
            )
            self._project_data.families.append(family)
            self._families_added += 1

    def _parent_role(self, parent_code: str) -> str:
        """Partner role for a person acting as a parent via an s/d step.

        Derived from the sex the parent code's final step letter implies
        (F/B/s → father, M/S/d → mother); the root (no code) is unknown.
        """
        steps = _split_code(parent_code)
        if not steps:
            return "partner"
        sex = SEX_BY_LETTER.get(steps[-1][0], "U")
        if sex == "M":
            return "father"
        if sex == "F":
            return "mother"
        return "partner"


# ---------------------------------------------------------------------------
# Code-path helpers (operate on canonical code strings)
# ---------------------------------------------------------------------------


def _split_code(code: str) -> list[tuple[str, int]]:
    """Split a canonical code into ``(letter, ordinal)`` steps."""
    import re

    steps: list[tuple[str, int]] = []
    for letter, digits in re.findall(r"([FMBSsd])(\d*)", code):
        steps.append((letter, int(digits) if digits else 1))
    return steps


def _serialize(steps: list[tuple[str, int]]) -> str:
    """Serialize steps back to a canonical code string."""
    return "".join(
        letter + (str(ordinal) if ordinal > 1 else "") for letter, ordinal in steps
    )


def _anchor(code: str, code_to_person: dict[str, str]) -> str:
    """Return the ancestor-line anchor of ``code``.

    A sibling step (``B``/``S``) shares the child family of its path-parent, so
    trailing sibling steps are stripped until an ancestor/descendant node (or
    the root) is reached.
    """
    steps = _split_code(code)
    while steps and steps[-1][0] in _SIBLING_STEPS:
        steps = steps[:-1]
    return _serialize(steps)
