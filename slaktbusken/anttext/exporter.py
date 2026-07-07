"""Exporter for the Släktbuske anträd-text format.

Produces a single anträd-text tree rooted at the project's main person. Each
reachable relative is assigned a relationship code by walking the family graph
(ancestors via ``F``/``M``, siblings via ``B``/``S``, descendants via
``s``/``d``), with ordinal suffixes disambiguating same-type relatives.

Because the app stores a flat family graph, export produces one tree per
project (rooted at the main person). Persons in disconnected components are not
reachable from the root and are reported as an omission — a round-trip is
therefore *idempotent* (export → import → export is stable) rather than
byte-identical to a hand-authored multi-tree file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from slaktbusken.anttext.parser import code_indent, data_indent
from slaktbusken.gedcom.exporter import ExportResult
from slaktbusken.model.event import Event
from slaktbusken.model.family import Family
from slaktbusken.model.person import Person
from slaktbusken.model.place import Place
from slaktbusken.model.project import ProjectData

_SEPARATOR = "=" * 40

# Roles that mark a partner as the father / mother of the family's children.
_FATHER_ROLES = {"father", "husband"}
_MOTHER_ROLES = {"mother", "wife"}


class AntextExporter:
    """Exports :class:`ProjectData` to a single anträd-text tree."""

    def __init__(self) -> None:
        """Initialise per-export lookup state."""
        self._persons: dict[str, Person] = {}
        self._events_by_person: dict[str, list[Event]] = {}
        self._places: dict[str, Place] = {}
        self._child_family: dict[str, Family] = {}
        self._parent_families: dict[str, list[Family]] = {}
        self._visited: set[str] = set()
        self._records: list[tuple[str, Person]] = []
        self._warnings: list[str] = []
        self._families_used: set[str] = set()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def export(self, project_data: ProjectData, output_path: Path) -> ExportResult:
        """Build the anträd-text and write it to ``output_path``."""
        text, result = self.build_text(project_data)
        output_path.write_text(text, encoding="utf-8")
        return result

    def build_text(self, project_data: ProjectData) -> tuple[str, ExportResult]:
        """Build the anträd-text string and an :class:`ExportResult`.

        Returns:
            (text, result) — the text always ends with a trailing newline.
        """
        self._build_indexes(project_data)

        root_id = self._select_root(project_data)
        if root_id is None:
            result = ExportResult(warnings=["Inga personer att exportera."])
            return "", result

        self._visited.clear()
        self._records.clear()
        self._families_used.clear()

        self._emit(root_id, "")
        self._emit_ancestors(root_id, "")
        self._emit_descendants(root_id, "")

        title = self._display_name(self._persons[root_id]) or "Namnlös"
        lines = [f"# {title}", _SEPARATOR]
        for code, person in self._records:
            if code == "":
                lines.append(self._person_line(person))
            else:
                depth = _code_length(code)
                lines.append(code_indent(depth) + code)
                lines.append(data_indent(depth) + self._person_line(person))
        text = "\n".join(lines) + "\n"

        omitted: dict[str, int] = {}
        unreachable = len(project_data.persons) - len(self._records)
        if unreachable > 0:
            omitted["personer utanför huvudpersonens träd"] = unreachable
            self._warnings.append(
                f"{unreachable} personer kunde inte nås från huvudpersonen och "
                "exporterades inte."
            )

        result = ExportResult(
            persons_exported=len(self._records),
            families_exported=len(self._families_used),
            sources_exported=0,
            omitted_elements=omitted,
            warnings=list(self._warnings),
        )
        return text, result

    # ------------------------------------------------------------------
    # Indexing
    # ------------------------------------------------------------------

    def _build_indexes(self, project_data: ProjectData) -> None:
        self._persons = {p.id: p for p in project_data.persons}
        self._places = {pl.id: pl for pl in project_data.places}

        self._events_by_person = {}
        for event in project_data.events:
            for participant in event.participants:
                self._events_by_person.setdefault(participant.person_id, []).append(event)

        self._child_family = {}
        self._parent_families = {}
        for family in project_data.families:
            for child_id in family.children:
                # First family wins for a given child (deterministic).
                self._child_family.setdefault(child_id, family)
            for partner in family.partners:
                self._parent_families.setdefault(partner.person_id, []).append(family)

    def _select_root(self, project_data: ProjectData) -> Optional[str]:
        main_id = project_data.project.main_person_id
        if main_id and main_id in self._persons:
            return main_id
        if project_data.persons:
            return project_data.persons[0].id
        return None

    # ------------------------------------------------------------------
    # Traversal
    # ------------------------------------------------------------------

    def _emit(self, person_id: str, code: str) -> bool:
        """Record a person under ``code`` if not already emitted.

        Returns True if this call emitted the person (first visit).
        """
        if person_id in self._visited:
            return False
        self._visited.add(person_id)
        self._records.append((code, self._persons[person_id]))
        return True

    def _emit_ancestors(self, person_id: str, code: str) -> None:
        """Emit parents (recursively) and siblings of ``person_id``."""
        family = self._child_family.get(person_id)
        if family is None:
            return
        self._families_used.add(family.id)

        # Parents: father first, then mother, each recursing up their line.
        parent_counter: dict[str, int] = {}
        for partner in _ordered_parents(family):
            if partner.person_id not in self._persons:
                continue
            letter = self._parent_letter(partner)
            pcode = code + _with_ordinal(letter, parent_counter)
            if self._emit(partner.person_id, pcode):
                self._emit_ancestors(partner.person_id, pcode)
                self._emit_descendants(partner.person_id, pcode)

        # Siblings: other children of the same family, plus their descendants.
        sib_counter: dict[str, int] = {}
        for child_id in family.children:
            if child_id == person_id or child_id not in self._persons:
                continue
            letter = self._sibling_letter(self._persons[child_id])
            scode = code + _with_ordinal(letter, sib_counter)
            if self._emit(child_id, scode):
                self._emit_descendants(child_id, scode)

    def _emit_descendants(self, person_id: str, code: str) -> None:
        """Emit children (recursively) of ``person_id``."""
        child_counter: dict[str, int] = {}
        for family in self._parent_families.get(person_id, []):
            self._families_used.add(family.id)
            for child_id in family.children:
                if child_id not in self._persons or child_id in self._visited:
                    continue
                letter = self._child_letter(self._persons[child_id])
                ccode = code + _with_ordinal(letter, child_counter)
                if self._emit(child_id, ccode):
                    self._emit_descendants(child_id, ccode)

    # ------------------------------------------------------------------
    # Code-letter helpers
    # ------------------------------------------------------------------

    def _parent_letter(self, partner) -> str:
        if partner.role in _FATHER_ROLES:
            return "F"
        if partner.role in _MOTHER_ROLES:
            return "M"
        # "partner" or unknown — fall back to sex.
        sex = self._persons[partner.person_id].sex
        if sex == "F":
            return "M"
        return "F"

    def _sibling_letter(self, person: Person) -> str:
        return "S" if person.sex == "F" else "B"

    def _child_letter(self, person: Person) -> str:
        return "d" if person.sex == "F" else "s"

    # ------------------------------------------------------------------
    # Person → data line
    # ------------------------------------------------------------------

    def _person_line(self, person: Person) -> str:
        name = self._display_name(person)
        parts = [name] if name else [""]
        head = name

        birth = self._find_event(person.id, "birth")
        death = self._find_event(person.id, "death")

        if birth is not None:
            head += ", f. " + self._format_event(birth)
        if death is not None:
            head += ", d. " + self._format_event(death)

        tail = ""
        if person.occupation:
            tail += f"; yrke: {person.occupation}"
        if person.personnummer:
            tail += f"; pnr: {person.personnummer}"
        if person.notes:
            tail += f"; not: {person.notes}"

        return head + tail

    def _display_name(self, person: Person) -> str:
        if not person.names:
            return ""
        name = person.names[0]
        return f"{name.given} {name.surname}".strip()

    def _find_event(self, person_id: str, event_type: str) -> Optional[Event]:
        for event in self._events_by_person.get(person_id, []):
            if event.type == event_type:
                return event
        return None

    def _format_event(self, event: Event) -> str:
        """Format an event as ``<datum> [<platssvans>]``."""
        parts: list[str] = []
        if event.date is not None and event.date.value:
            parts.append(event.date.value)
        if event.place is not None and event.place.place_id:
            tail = self._resolve_place_tail(event.place.place_id)
            if tail:
                parts.append(tail)
        return " ".join(parts)

    def _resolve_place_tail(self, place_id: str) -> str:
        """Walk the parent chain, most specific first, joined by ', '.

        Stops at the continent: an anträd-text tail ends with the country
        (``socken, län, land``), while the project nests countries under a
        continent.
        """
        names: list[str] = []
        current: Optional[str] = place_id
        seen: set[str] = set()
        while current is not None and current not in seen:
            seen.add(current)
            place = self._places.get(current)
            if place is None or place.type == "continent":
                break
            names.append(place.name)
            current = place.parent_place_id
        return ", ".join(names)


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------


def _ordered_parents(family: Family):
    """Yield partners father-first, then mother, then the rest."""
    fathers = [p for p in family.partners if p.role in _FATHER_ROLES]
    mothers = [p for p in family.partners if p.role in _MOTHER_ROLES]
    others = [
        p
        for p in family.partners
        if p.role not in _FATHER_ROLES and p.role not in _MOTHER_ROLES
    ]
    return fathers + mothers + others


def _with_ordinal(letter: str, counter: dict[str, int]) -> str:
    """Return ``letter`` plus an ordinal (2, 3, …) for repeats of the letter."""
    counter[letter] = counter.get(letter, 0) + 1
    n = counter[letter]
    return letter if n == 1 else f"{letter}{n}"


def _code_length(code: str) -> int:
    """Number of steps in a canonical code (letters, ignoring ordinal digits)."""
    return sum(1 for ch in code if ch.isalpha())
