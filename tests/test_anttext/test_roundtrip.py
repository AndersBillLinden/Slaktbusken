"""Round-trip tests for the anträd-text format against the reference fixture."""

from __future__ import annotations

from pathlib import Path

from slaktbusken.anttext.exporter import AntextExporter
from slaktbusken.anttext.importer import AntextImporter
from slaktbusken.anttext.parser import (
    code_indent,
    data_indent,
    parse_antext,
    read_antext_file,
)
from slaktbusken.model.project import ProjectData

FIXTURE = Path(__file__).parent.parent / "fixtures" / "anttext" / "slaktforskning.antext"


def _tree(records, *, title: str, root: str) -> str:
    lines = [f"# {title}", "=" * 40, root]
    for code, data in records:
        d = sum(1 for c in code if c.isalpha())
        lines.append(code_indent(d) + code)
        lines.append(data_indent(d) + data)
    return "\n".join(lines) + "\n"


def _fixture_text() -> str:
    return read_antext_file(FIXTURE)


def test_fixture_parses_without_warnings():
    result = parse_antext(_fixture_text())
    assert result.warnings == []
    assert len(result.trees) == 7


def test_fixture_imports_without_warnings():
    pd = ProjectData()
    result = AntextImporter(pd).import_text(_fixture_text())
    assert result.warnings == []
    # 235 persons across the seven trees (see the reference file).
    assert result.persons_added == 235
    assert result.families_added > 0
    assert result.events_added > 0
    assert result.places_added > 0


def test_export_is_idempotent():
    """import → export → import → export must be byte-identical."""
    pd1 = ProjectData()
    AntextImporter(pd1).import_text(_fixture_text())
    pd1.project.main_person_id = pd1.persons[0].id
    text1, _ = AntextExporter().build_text(pd1)

    pd2 = ProjectData()
    AntextImporter(pd2).import_text(text1)
    pd2.project.main_person_id = pd2.persons[0].id
    text2, _ = AntextExporter().build_text(pd2)

    assert text1 == text2


def test_single_tree_roundtrips_to_canonical_text():
    """A canonical single tree survives import → export unchanged."""
    sample = _tree(
        [
            ("F", "Far Persson, f. 1940-02-02 Borgunda, Skaraborgs län, Sverige; yrke: soldat"),
            ("FF", "Farfar Larsson, f. 1910-03-03"),
            ("FFB", "Farfars bror, f. 1912-04-04"),
            ("M", "Mor Andersdotter, f. 1945-07-07 Skallsjö, Älvsborgs län, Sverige"),
        ],
        title="Rot Person",
        root="Rot Person, f. 1970-01-01",
    )

    pd = ProjectData()
    AntextImporter(pd).import_text(sample)
    pd.project.main_person_id = pd.persons[0].id
    text, _ = AntextExporter().build_text(pd)
    assert text == sample
