"""Tests for the anträd-text importer."""

from __future__ import annotations

from slaktbusken.anttext.importer import AntextImporter
from slaktbusken.anttext.parser import code_indent, data_indent
from slaktbusken.model.project import ProjectData
from slaktbusken.services.validation_service import ValidationService


def _import(text: str) -> ProjectData:
    pd = ProjectData()
    AntextImporter(pd).import_text(text)
    return pd


def _disp(person) -> str:
    name = person.names[0]
    return f"{name.given} {name.surname}".strip()


def _tree(records, *, title: str = "Rot", root: str = "Rot Person, f. 1970-01-01") -> str:
    lines = [f"# {title}", "=" * 40, root]
    for code, data in records:
        d = sum(1 for c in code if c.isalpha())
        lines.append(code_indent(d) + code)
        lines.append(data_indent(d) + data)
    return "\n".join(lines)


SAMPLE = _tree([
    ("F", "Far Persson, f. 1940-02-02 Borgunda, Skaraborgs län, Sverige; yrke: soldat"),
    ("FF", "Farfar Larsson, f. 1910-03-03"),
    ("FFB", "Farfars bror, f. 1912-04-04"),
    ("FFBd", "Kusindotter, f. 1945-05-05; not: barnlös"),
    ("FFS", "Farfars syster, f. 1914-06-06"),
    ("M", "Mor Andersdotter, f. 1945-07-07 Skallsjö, Älvsborgs län, Sverige"),
])


def test_person_count_and_fields():
    pd = _import(SAMPLE)
    assert len(pd.persons) == 7
    byname = {_disp(p): p for p in pd.persons}
    far = byname["Far Persson"]
    assert far.sex == "M"
    assert far.occupation == "soldat"
    kusin = byname["Kusindotter"]
    assert kusin.sex == "F"
    assert kusin.notes == "barnlös"


def test_personnummer_imported():
    pd = _import("\n".join([
        "# Rot", "=" * 40,
        "Rot Person, f. 1970-01-01; pnr: 19700101-1234",
    ]))
    assert pd.persons[0].personnummer == "19700101-1234"


def test_place_hierarchy_built_and_deduped():
    pd = _import(SAMPLE)
    by = {(p.name, p.type): p for p in pd.places}
    # Sverige created once and shared by both counties.
    assert ("Sverige", "country") in by
    # Swedish region levels: län ("lan") above socken; Sverige under Europa.
    assert ("Skaraborgs län", "lan") in by
    assert ("Borgunda", "socken") in by
    assert by[("Sverige", "country")].parent_place_id == by[("Europa", "continent")].id
    assert by[("Skaraborgs län", "lan")].parent_place_id == by[("Sverige", "country")].id
    assert by[("Borgunda", "socken")].parent_place_id == by[("Skaraborgs län", "lan")].id
    # Exactly one Sverige even though two births reference it.
    assert sum(1 for p in pd.places if p.name == "Sverige") == 1


def test_parent_and_sibling_families():
    pd = _import(SAMPLE)
    byname = {_disp(p): p.id for p in pd.persons}

    def family_with_child(child_id):
        return [f for f in pd.families if child_id in f.children]

    # Rot's parents are Far and Mor.
    rot_fams = family_with_child(byname["Rot Person"])
    assert len(rot_fams) == 1
    partner_ids = {p.person_id for p in rot_fams[0].partners}
    assert byname["Far Persson"] in partner_ids and byname["Mor Andersdotter"] in partner_ids

    # Farfar, his brother and his sister share one parentless sibling family.
    ff = byname["Farfar Larsson"]
    sib_fam = family_with_child(ff)
    assert len(sib_fam) == 1
    assert not sib_fam[0].partners  # unknown parents
    assert byname["Farfars bror"] in sib_fam[0].children
    assert byname["Farfars syster"] in sib_fam[0].children


def test_child_step_creates_descendant_family():
    pd = _import(SAMPLE)
    byname = {_disp(p): p.id for p in pd.persons}
    # Kusindotter (FFBd) is a child of Farfars bror (FFB).
    fam = [f for f in pd.families if byname["Kusindotter"] in f.children]
    assert len(fam) == 1
    assert byname["Farfars bror"] in {p.person_id for p in fam[0].partners}


def test_imported_project_passes_validation():
    pd = _import(SAMPLE)
    errors = ValidationService().validate_project(pd)
    # The clean sample has complete places, so no validation errors.
    assert errors == []
