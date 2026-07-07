"""Tests for the anträd-text exporter."""

from __future__ import annotations

from slaktbusken.anttext.exporter import AntextExporter
from slaktbusken.anttext.importer import AntextImporter
from slaktbusken.anttext.parser import code_indent, data_indent
from slaktbusken.model.project import ProjectData


def _tree(records, *, title: str = "Rot Person", root: str = "Rot Person, f. 1970-01-01") -> str:
    lines = [f"# {title}", "=" * 40, root]
    for code, data in records:
        d = sum(1 for c in code if c.isalpha())
        lines.append(code_indent(d) + code)
        lines.append(data_indent(d) + data)
    return "\n".join(lines) + "\n"


def _import(text: str) -> ProjectData:
    pd = ProjectData()
    AntextImporter(pd).import_text(text)
    pd.project.main_person_id = pd.persons[0].id
    return pd


def _record(code: str, data: str) -> str:
    d = sum(1 for c in code if c.isalpha())
    return f"{code_indent(d)}{code}\n{data_indent(d)}{data}"


SAMPLE = _tree([
    ("F", "Far Persson, f. 1940-02-02 Borgunda, Skaraborgs län, Sverige; yrke: soldat"),
    ("FF", "Farfar Larsson, f. 1910-03-03"),
    ("FFB", "Farfars bror, f. 1912-04-04"),
    ("M", "Mor Andersdotter, f. 1945-07-07"),
])


def test_export_header_and_root():
    pd = _import(SAMPLE)
    text, _ = AntextExporter().build_text(pd)
    lines = text.splitlines()
    assert lines[0] == "# Rot Person"
    assert set(lines[1]) == {"="}
    assert lines[2] == "Rot Person, f. 1970-01-01"


def test_export_reconstructs_codes_and_tail():
    pd = _import(SAMPLE)
    text, _ = AntextExporter().build_text(pd)
    assert _record("F", "Far Persson, f. 1940-02-02 Borgunda, Skaraborgs län, Sverige; yrke: soldat") in text
    assert _record("FF", "Farfar Larsson, f. 1910-03-03") in text
    # Farfar's brother is a sibling of Farfar → code FFB, one level deeper.
    assert _record("FFB", "Farfars bror, f. 1912-04-04") in text


def test_ordinal_for_two_same_sex_siblings():
    pd = _import(_tree([
        ("F", "Far, f. 1940"),
        ("FB", "Farbror ett, f. 1938"),
        ("FB2", "Farbror två, f. 1936"),
    ]))
    out, _ = AntextExporter().build_text(pd)
    assert code_indent(2) + "FB\n" in out
    assert code_indent(2) + "FB2\n" in out


def test_unreachable_persons_reported():
    pd = _import(SAMPLE)
    # Add an isolated person not connected to the root's component.
    from slaktbusken.model.person import Name, Person

    pd.persons.append(
        Person(id="person_999", sex="M", names=[Name(type="birth", given="Lös", surname="Person")])
    )
    _, result = AntextExporter().build_text(pd)
    assert result.omitted_elements
    assert any("nås" in w for w in result.warnings)


def test_empty_project_exports_nothing():
    pd = ProjectData()
    text, result = AntextExporter().build_text(pd)
    assert text == ""
    assert result.persons_exported == 0
