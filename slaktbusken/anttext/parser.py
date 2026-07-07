"""Parser for the Släktbuske anträd-text format.

The anträd-text format is a strict, human-readable ancestor-tree text format.

Structure
---------
A file is a sequence of *trees*. Every tree starts with a header::

    # <Titel>
    ========================================

(a ``#`` title line followed by a line of at least eight ``=`` characters).

Under the header the *root* person is written as a single data line at
indentation level 0. Every other person is written as **two lines**, indented
with leading spaces:

* a *code line* — ``2 * k`` leading spaces followed by a relationship code of
  ``k`` steps;
* a *data line* — ``2 * k + 1`` leading spaces followed by the person data.

Relationship code
-----------------
A code is a per-character path from the tree root. Each character is one step:

======  ==========  =========
Letter  Step        Swedish
======  ==========  =========
``F``   father      far
``M``   mother      mor
``B``   brother     bror
``S``   sister      syster
``s``   son         son
``d``   daughter    dotter
======  ==========  =========

So ``FF`` = farfar, ``FFB`` = farfars bror, ``FFBd`` = farfars brors dotter.
When a person has several relatives of the same type, the second and later get
an ordinal suffix: ``FFB``, ``FFB2``, ``FFB3``.

Person data line
----------------
::

    <Namn>[, f. <datum> [<platssvans>]][, d. <datum> [<platssvans>]]\
[; yrke: <yrke>][; pnr: <personnummer>][; not: <anteckning>]

* ``<Namn>`` — given names then surname; a trailing ``*`` on a given part
  marks the tilltalsnamn (see :mod:`slaktbusken.model.name_parser`).
* ``<datum>`` — ``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD``.
* ``<platssvans>`` — comma-separated, most specific first
  (``Borgunda, Skaraborgs län, Sverige``).
* the ``; yrke:``, ``; pnr:`` and ``; not:`` fields are optional labeled tails.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from slaktbusken.model.name_parser import parse_given_name

# ---------------------------------------------------------------------------
# Grammar constants
# ---------------------------------------------------------------------------

#: Leading spaces per code step (a code line of ``k`` steps is indented
#: ``INDENT_PER_STEP * k`` spaces; its data line one space more).
INDENT_PER_STEP = 2


def code_indent(depth: int) -> str:
    """Leading whitespace for a code line at the given code depth (steps)."""
    return " " * (INDENT_PER_STEP * depth)


def data_indent(depth: int) -> str:
    """Leading whitespace for the data line of a code at the given depth."""
    return " " * (INDENT_PER_STEP * depth + 1)


#: Legal relationship-step letters.
STEP_LETTERS = "FMBSsd"

#: Sex implied by the final step letter of a code.
SEX_BY_LETTER: dict[str, str] = {
    "F": "M", "B": "M", "s": "M",
    "M": "F", "S": "F", "d": "F",
}

#: A full relationship code: one or more steps, each a letter + optional ordinal.
_CODE_RE = re.compile(r"^(?:[FMBSsd]\d*)+$")

#: A single step within a code.
_STEP_RE = re.compile(r"([FMBSsd])(\d*)")

#: A separator line under a tree header (>= 8 '=' characters).
_SEPARATOR_RE = re.compile(r"^={8,}$")

#: Labeled tail fields; ``not`` is last and may itself contain ';'.
_TAIL_FIELD_RE = re.compile(r";\s*(yrke|pnr|not)\s*:")

#: Accepted date syntaxes and their precision.
_DATE_DAY_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")
_DATE_MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_DATE_YEAR_RE = re.compile(r"^(\d{4})$")


class AntextParseError(Exception):
    """Raised when an anträd-text file violates the strict grammar structurally."""

    def __init__(self, message: str, line_number: Optional[int] = None) -> None:
        """Initialize with a Swedish message and optional 1-based line number."""
        if line_number is not None:
            message = f"Rad {line_number}: {message}"
        super().__init__(message)
        self.message = message
        self.line_number = line_number


# ---------------------------------------------------------------------------
# Structured result dataclasses
# ---------------------------------------------------------------------------


@dataclass
class AntextDate:
    """A parsed date value with precision."""

    value: str
    precision: str  # "day" | "month" | "year"


@dataclass
class AntextEvent:
    """A birth or death occurrence: an optional date and place tail."""

    date: Optional[AntextDate] = None
    place_tail: Optional[str] = None


@dataclass
class AntextRecord:
    """One person parsed from the file.

    Attributes:
        code: The relationship code ("" for the tree root), canonicalised.
        given: Clean given-name string (tilltalsnamn ``*`` markers removed).
        given_raw: Given-name string with the ``*`` marker preserved.
        surname: The surname (last whitespace token of the name).
        sex: Sex implied by the final code letter; "U" for the root.
        birth: Birth occurrence, if present.
        death: Death occurrence, if present.
        occupation: The ``yrke`` field, if present.
        personnummer: The ``pnr`` field, if present.
        note: The ``not`` field, if present.
        line_number: 1-based line of the person data line.
    """

    code: str
    given: str
    given_raw: str
    surname: str
    sex: str
    birth: Optional[AntextEvent] = None
    death: Optional[AntextEvent] = None
    occupation: Optional[str] = None
    personnummer: Optional[str] = None
    note: Optional[str] = None
    line_number: int = 0


@dataclass
class AntextTree:
    """A single tree: a title and its ordered records (root first)."""

    title: str
    records: list[AntextRecord] = field(default_factory=list)


@dataclass
class ParseResult:
    """The full parse of a file: all trees plus soft warnings."""

    trees: list[AntextTree] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------


def read_antext_file(path: Path) -> str:
    """Read an anträd-text file as text, tolerating a UTF-8 BOM.

    Args:
        path: Path to the file.

    Returns:
        The decoded file contents.
    """
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return path.read_text(encoding="latin-1")


def parse_antext(text: str) -> ParseResult:
    """Parse anträd-text into structured trees.

    Args:
        text: The full file contents.

    Returns:
        A :class:`ParseResult` with the parsed trees and any soft warnings.

    Raises:
        AntextParseError: On a hard structural violation (missing header,
            missing separator, unpairable code/data lines).
    """
    warnings: list[str] = []
    # Number every line (1-based) and drop the trailing newline of each.
    raw_lines = text.split("\n")
    lines = [(i + 1, line.rstrip("\r")) for i, line in enumerate(raw_lines)]

    trees: list[AntextTree] = []
    idx = 0
    n = len(lines)

    # Content before the first header is illegal.
    first = _next_nonblank(lines, 0)
    if first is not None and not _is_header(lines[first][1]):
        raise AntextParseError(
            "Text före första trädrubriken (rader måste börja med '# <titel>').",
            lines[first][0],
        )

    while idx < n:
        idx = _skip_blank(lines, idx)
        if idx >= n:
            break

        lineno, content = lines[idx]
        if not _is_header(content):
            raise AntextParseError("Förväntade en trädrubrik '# <titel>'.", lineno)
        title = content[1:].strip()
        idx += 1

        # Separator line must immediately follow (allowing blank lines).
        sep_idx = _skip_blank(lines, idx)
        if sep_idx >= n or not _SEPARATOR_RE.match(lines[sep_idx][1].strip()):
            raise AntextParseError(
                "Trädrubrik måste följas av en avdelarlinje ('========').",
                lineno,
            )
        idx = sep_idx + 1

        # Collect the tree body up to the next header at indent 0.
        body_start = idx
        while idx < n and not _is_header(lines[idx][1]):
            idx += 1
        body = lines[body_start:idx]

        tree = _parse_tree_body(title, body, warnings)
        trees.append(tree)

    return ParseResult(trees=trees, warnings=warnings)


# ---------------------------------------------------------------------------
# Tree body parsing
# ---------------------------------------------------------------------------


def _parse_tree_body(
    title: str,
    body: list[tuple[int, str]],
    warnings: list[str],
) -> AntextTree:
    """Parse the record lines of a single tree body."""
    tree = AntextTree(title=title)
    seen_codes: set[str] = set()

    # Filter to non-blank lines, keeping their numbers.
    items = [(no, ln) for (no, ln) in body if ln.strip()]
    if not items:
        warnings.append(f"Trädet '{title}' saknar personer.")
        return tree

    pos = 0
    # The root data line comes first, at indentation 0, with no code line.
    root_no, root_line = items[0]
    root_indent = _leading_spaces(root_line)
    if root_indent != 0:
        warnings.append(
            f"Rad {root_no}: rotpersonen '{root_line.strip()}' bör ligga på "
            "indenteringsnivå 0."
        )
    root_record = _parse_person_line("", root_line.strip(), root_no, warnings)
    tree.records.append(root_record)
    seen_codes.add("")
    pos = 1

    # Remaining records come in (code line, data line) pairs.
    while pos < len(items):
        code_no, code_line = items[pos]
        code_token = code_line.strip()
        code_spaces = _leading_spaces(code_line)

        if not _CODE_RE.match(code_token):
            raise AntextParseError(
                f"Förväntade en relationskod men fann '{code_token}'.", code_no
            )

        steps, canonical, step_warnings = _parse_steps(code_token)
        for w in step_warnings:
            warnings.append(f"Rad {code_no}: {w}")

        expected_code_spaces = INDENT_PER_STEP * len(steps)
        if code_spaces != expected_code_spaces:
            warnings.append(
                f"Rad {code_no}: koden '{code_token}' har {len(steps)} steg men "
                f"{code_spaces} inledande mellanslag (förväntade "
                f"{expected_code_spaces})."
            )

        if pos + 1 >= len(items):
            raise AntextParseError(
                f"Relationskoden '{code_token}' saknar en efterföljande personrad.",
                code_no,
            )

        data_no, data_line = items[pos + 1]
        data_spaces = _leading_spaces(data_line)
        if _CODE_RE.match(data_line.strip()):
            raise AntextParseError(
                f"Relationskoden '{code_token}' följs av en till kod istället för "
                "en personrad.",
                data_no,
            )
        expected_data_spaces = expected_code_spaces + 1
        if data_spaces != expected_data_spaces:
            warnings.append(
                f"Rad {data_no}: personraden bör ha {expected_data_spaces} "
                f"inledande mellanslag (hade {data_spaces})."
            )

        if canonical in seen_codes:
            warnings.append(
                f"Rad {code_no}: dubblerad relationskod '{canonical}'."
            )
        parent_code = _parent_code(steps)
        if parent_code not in seen_codes:
            warnings.append(
                f"Rad {code_no}: koden '{canonical}' saknar en känd förälderkod "
                f"'{parent_code or '(rot)'}'."
            )

        record = _parse_person_line(
            canonical, data_line.strip(), data_no, warnings
        )
        tree.records.append(record)
        seen_codes.add(canonical)
        pos += 2

    return tree


# ---------------------------------------------------------------------------
# Code helpers
# ---------------------------------------------------------------------------


def _parse_steps(code: str) -> tuple[list[tuple[str, int]], str, list[str]]:
    """Parse a code into steps, its canonical form, and any soft warnings.

    Returns:
        (steps, canonical, warnings) where steps is a list of
        ``(letter, ordinal)`` and ordinal defaults to 1.
    """
    steps: list[tuple[str, int]] = []
    warnings: list[str] = []
    for letter, digits in _STEP_RE.findall(code):
        if digits == "":
            ordinal = 1
        else:
            ordinal = int(digits)
            if ordinal <= 1:
                warnings.append(
                    f"ordningstalet '{letter}{digits}' bör utelämnas (1) eller "
                    "vara minst 2."
                )
        steps.append((letter, ordinal))
    return steps, _serialize_steps(steps), warnings


def _serialize_steps(steps: list[tuple[str, int]]) -> str:
    """Serialize a step list back to its canonical code string."""
    out: list[str] = []
    for letter, ordinal in steps:
        out.append(letter + (str(ordinal) if ordinal > 1 else ""))
    return "".join(out)


def _parent_code(steps: list[tuple[str, int]]) -> str:
    """Return the canonical code of the path-parent (code minus last step)."""
    return _serialize_steps(steps[:-1]) if steps else ""


# ---------------------------------------------------------------------------
# Person data line parsing
# ---------------------------------------------------------------------------


def _parse_person_line(
    code: str,
    data: str,
    line_number: int,
    warnings: list[str],
) -> AntextRecord:
    """Parse a person data string into an :class:`AntextRecord`."""
    head, occupation, personnummer, note = _split_tail_fields(data, line_number, warnings)

    name_str, birth, death = _split_head(head, line_number, warnings)
    given, given_raw, surname = _split_name(name_str)

    if code == "":
        sex = "U"
    else:
        sex = SEX_BY_LETTER.get(_last_letter(code), "U")

    if not given and not surname:
        warnings.append(f"Rad {line_number}: personen saknar namn.")

    return AntextRecord(
        code=code,
        given=given,
        given_raw=given_raw,
        surname=surname,
        sex=sex,
        birth=birth,
        death=death,
        occupation=occupation,
        personnummer=personnummer,
        note=note,
        line_number=line_number,
    )


def _last_letter(code: str) -> str:
    """Return the final step letter of a canonical code (ignoring ordinals)."""
    for ch in reversed(code):
        if ch.isalpha():
            return ch
    return ""


def _split_tail_fields(
    data: str,
    line_number: int,
    warnings: list[str],
) -> tuple[str, Optional[str], Optional[str], Optional[str]]:
    """Split off the ``; yrke:`` / ``; pnr:`` / ``; not:`` labeled fields.

    Returns:
        (head, occupation, personnummer, note) — head is everything before the
        first labeled field; the note may itself contain ';'.
    """
    matches = list(_TAIL_FIELD_RE.finditer(data))
    if not matches:
        return data.strip(), None, None, None

    head = data[: matches[0].start()].strip()
    occupation: Optional[str] = None
    personnummer: Optional[str] = None
    note: Optional[str] = None

    for i, m in enumerate(matches):
        label = m.group(1)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(data)
        value = data[start:end].strip()
        if label == "yrke":
            occupation = value or None
        elif label == "pnr":
            personnummer = value or None
        elif label == "not":
            note = value or None

    return head, occupation, personnummer, note


def _split_head(
    head: str,
    line_number: int,
    warnings: list[str],
) -> tuple[str, Optional[AntextEvent], Optional[AntextEvent]]:
    """Split the head into (name, birth, death)."""
    # Death first: split on ", d. " (only the first occurrence).
    death_parts = re.split(r",\s*d\.\s*", head, maxsplit=1)
    pre_death = death_parts[0]
    death_str = death_parts[1] if len(death_parts) == 2 else None

    # Birth: split the remainder on ", f. ".
    birth_parts = re.split(r",\s*f\.\s*", pre_death, maxsplit=1)
    name_str = birth_parts[0].strip()
    birth_str = birth_parts[1] if len(birth_parts) == 2 else None

    birth = _parse_event_str(birth_str, line_number, warnings) if birth_str else None
    death = _parse_event_str(death_str, line_number, warnings) if death_str else None
    return name_str, birth, death


def _parse_event_str(
    s: str,
    line_number: int,
    warnings: list[str],
) -> AntextEvent:
    """Parse an event string ``"<datum> [<platssvans>]"``."""
    s = s.strip()
    if not s:
        return AntextEvent()

    m = re.match(r"^(\S+)(?:\s+(.*))?$", s)
    date_token = m.group(1) if m else s
    rest = (m.group(2) or "").strip() if m else ""

    date = _parse_date(date_token)
    if date is None:
        # No leading date. Because dates are strictly YYYY-shaped, an event may
        # legitimately record only a place ("f. Bergsjö, ...") — treat the whole
        # string as the place tail.
        return AntextEvent(date=None, place_tail=s or None)

    return AntextEvent(date=date, place_tail=rest or None)


def _parse_date(token: str) -> Optional[AntextDate]:
    """Parse a date token into an :class:`AntextDate`, or None if invalid."""
    if _DATE_DAY_RE.match(token):
        return AntextDate(value=token, precision="day")
    if _DATE_MONTH_RE.match(token):
        return AntextDate(value=token, precision="month")
    if _DATE_YEAR_RE.match(token):
        return AntextDate(value=token, precision="year")
    return None


def _split_name(name_str: str) -> tuple[str, str, str]:
    """Split a name into (clean given, raw given, surname).

    The surname is the last whitespace token; the given name is everything
    before it. A single-token name is treated as a surname. Tilltalsnamn ``*``
    markers on given parts are preserved in the raw form and stripped from the
    clean form.
    """
    tokens = name_str.split()
    if not tokens:
        return "", "", ""
    if len(tokens) == 1:
        return "", "", tokens[0]

    surname = tokens[-1]
    given_raw = " ".join(tokens[:-1])
    parsed = parse_given_name(given_raw)
    return parsed.display_string, given_raw, surname


# ---------------------------------------------------------------------------
# Low-level line helpers
# ---------------------------------------------------------------------------


def _leading_spaces(line: str) -> int:
    """Return the number of leading space characters."""
    return len(line) - len(line.lstrip(" "))


def _is_header(line: str) -> bool:
    """A header line starts with '#' and has no leading whitespace."""
    return line.startswith("#")


def _next_nonblank(lines: list[tuple[int, str]], start: int) -> Optional[int]:
    """Return the index of the next non-blank line at or after start, or None."""
    for i in range(start, len(lines)):
        if lines[i][1].strip():
            return i
    return None


def _skip_blank(lines: list[tuple[int, str]], start: int) -> int:
    """Return the index of the next non-blank line at or after start (or len)."""
    i = start
    while i < len(lines) and not lines[i][1].strip():
        i += 1
    return i
