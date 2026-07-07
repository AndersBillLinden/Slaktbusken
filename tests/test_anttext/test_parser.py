"""Tests for the anträd-text parser (strict grammar)."""

from __future__ import annotations

import pytest

from slaktbusken.anttext.parser import (
    AntextParseError,
    code_indent,
    data_indent,
    parse_antext,
)


def _depth(code: str) -> int:
    return sum(1 for c in code if c.isalpha())


def _tree(records, *, title: str = "Rot", root: str = "Rot Person, f. 1900") -> str:
    """Build a tree string from (code, data) pairs using space indentation."""
    lines = [f"# {title}", "=" * 40, root]
    for code, data in records:
        d = _depth(code)
        lines.append(code_indent(d) + code)
        lines.append(data_indent(d) + data)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Structure
# ---------------------------------------------------------------------------


def test_parses_root_and_records():
    text = _tree([
        ("F", "Far Persson, f. 1870-05-01 Borgunda, Skaraborgs län, Sverige"),
        ("M", "Mor Andersdotter, f. 1875"),
    ])
    result = parse_antext(text)
    assert result.warnings == []
    assert len(result.trees) == 1
    tree = result.trees[0]
    assert tree.title == "Rot"
    codes = [r.code for r in tree.records]
    assert codes == ["", "F", "M"]


def test_multiple_trees_split_on_header():
    text = "\n".join([
        "# Ett",
        "=" * 40,
        "A B, f. 1900",
        "# Två",
        "=" * 40,
        "C D, f. 1901",
    ])
    result = parse_antext(text)
    assert [t.title for t in result.trees] == ["Ett", "Två"]


def test_indentation_uses_two_spaces_per_step():
    text = _tree([("F", "Far, f. 1870"), ("FF", "Farfar, f. 1840")])
    lines = text.splitlines()
    assert lines[3] == "  F"            # 2 spaces
    assert lines[4] == "   Far, f. 1870"  # 3 spaces
    assert lines[5] == "    FF"          # 4 spaces
    assert lines[6] == "     Farfar, f. 1840"  # 5 spaces


def test_text_before_first_header_is_error():
    with pytest.raises(AntextParseError):
        parse_antext("skräp\n# Rot\n" + "=" * 40 + "\nA B, f. 1900")


def test_header_without_separator_is_error():
    with pytest.raises(AntextParseError):
        parse_antext("# Rot\nA B, f. 1900")


def test_code_without_data_line_is_error():
    text = "\n".join(["# Rot", "=" * 40, "Rot Person, f. 1900", code_indent(1) + "F"])
    with pytest.raises(AntextParseError):
        parse_antext(text)


def test_code_followed_by_code_is_error():
    text = "\n".join([
        "# Rot", "=" * 40, "Rot Person, f. 1900",
        code_indent(1) + "F",
        code_indent(1) + "M",
    ])
    with pytest.raises(AntextParseError):
        parse_antext(text)


# ---------------------------------------------------------------------------
# Codes, sex, ordinals
# ---------------------------------------------------------------------------


def test_sex_from_final_letter():
    text = _tree([
        ("F", "Far, f. 1870"),
        ("M", "Mor, f. 1872"),
        ("FB", "Farbror, f. 1868"),
        ("FS", "Faster, f. 1866"),
    ])
    recs = {r.code: r for r in parse_antext(text).trees[0].records}
    assert recs[""].sex == "U"
    assert recs["F"].sex == "M"
    assert recs["M"].sex == "F"
    assert recs["FB"].sex == "M"
    assert recs["FS"].sex == "F"


def test_ordinal_codes_canonicalised():
    text = _tree([
        ("F", "Far, f. 1870"),
        ("FB", "Bror ett, f. 1868"),
        ("FB2", "Bror två, f. 1866"),
    ])
    codes = [r.code for r in parse_antext(text).trees[0].records]
    assert "FB" in codes and "FB2" in codes


# ---------------------------------------------------------------------------
# Person line: dates, places, tail fields
# ---------------------------------------------------------------------------


def test_birth_death_dates_and_precision():
    far = parse_antext(_tree([("F", "Far, f. 1870-05-01, d. 1930")])).trees[0].records[1]
    assert far.birth.date.value == "1870-05-01"
    assert far.birth.date.precision == "day"
    assert far.death.date.value == "1930"
    assert far.death.date.precision == "year"


def test_place_tail_after_date():
    far = parse_antext(
        _tree([("F", "Far, f. 1870-05-01 Borgunda, Skaraborgs län, Sverige")])
    ).trees[0].records[1]
    assert far.birth.place_tail == "Borgunda, Skaraborgs län, Sverige"


def test_place_only_event_without_date():
    far = parse_antext(
        _tree([("F", "Far, f. Bergsjö, Gävleborgs län, Sverige")])
    ).trees[0].records[1]
    assert far.birth.date is None
    assert far.birth.place_tail == "Bergsjö, Gävleborgs län, Sverige"


def test_tail_fields_parsed():
    far = parse_antext(_tree([
        ("F", "Far, f. 1870; yrke: soldat; pnr: 18700501-0000; not: en anteckning; med semikolon"),
    ])).trees[0].records[1]
    assert far.occupation == "soldat"
    assert far.personnummer == "18700501-0000"
    # The note keeps a semicolon that is not a known field label.
    assert far.note == "en anteckning; med semikolon"


def test_tilltalsnamn_marker_preserved_and_cleaned():
    far = parse_antext(_tree([("F", "Karl* Erik Andersson, f. 1870")])).trees[0].records[1]
    assert far.given_raw == "Karl* Erik"   # marker preserved
    assert far.given == "Karl Erik"          # marker stripped
    assert far.surname == "Andersson"
