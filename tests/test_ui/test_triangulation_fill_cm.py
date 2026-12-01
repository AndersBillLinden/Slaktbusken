"""Triangulation totals from pasted segments and the "Fyll i cM" button."""

from __future__ import annotations

import pytest

from slaktbusken.model.dna import DnaCompany, DnaMatch, DnaProfile
from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData, ProjectMetadata
from slaktbusken.services.dna_match_csv_parser import MatchSegmentRecord
from slaktbusken.services.triangulation_overlap import compute_triangulation_totals
from slaktbusken.ui.dialogs.dna_triangulation_dialog import DnaTriangulationDialog

MB = 1_000_000


def seg(chromosome: str, start: int, end: int, cm: float) -> MatchSegmentRecord:
    return MatchSegmentRecord(
        chromosome=chromosome, start_position=start, end_position=end,
        start_rsid="", end_rsid="", centimorgans=cm, snp_count=0,
    )


# ---------------------------------------------------------------------------
# The calculation
# ---------------------------------------------------------------------------


class TestOverlapTotals:
    def test_three_persons_share_the_part_they_all_cover(self) -> None:
        totals = compute_triangulation_totals({
            "Bo": [seg("5", 1 * MB, 3 * MB, 40.0), seg("7", 1 * MB, 2 * MB, 12.0)],
            "Cia": [seg("5", 2 * MB, 4 * MB, 30.0)],
            "Dan": [seg("5", 1_500_000, 3_500_000, 20.0)],
        })
        # Shared by all: chr 5, 2.0 - 3.0 Mb. Estimates: Bo 20, Cia 15, Dan 10.
        assert [(r.chromosome, r.start, r.end) for r in totals.regions] == [("5", 2 * MB, 3 * MB)]
        assert totals.shared_cm == 10.0
        assert totals.segment_count == 1
        assert totals.largest_segment_cm == 10.0
        assert totals.person_count == 3

    def test_the_lowest_estimate_is_used(self) -> None:
        totals = compute_triangulation_totals({
            "A": [seg("1", 0, 10 * MB, 100.0)],
            "B": [seg("1", 0, 10 * MB, 60.0)],
        })
        assert totals.shared_cm == 60.0

    def test_identical_segments_give_their_own_cm(self) -> None:
        totals = compute_triangulation_totals({
            "A": [seg("5", 1 * MB, 3 * MB, 25.5)],
            "B": [seg("5", 1 * MB, 3 * MB, 25.5)],
            "C": [seg("5", 1 * MB, 3 * MB, 25.5)],
        })
        assert (totals.shared_cm, totals.segment_count, totals.largest_segment_cm) == (25.5, 1, 25.5)

    def test_several_regions_are_counted_and_summed(self) -> None:
        totals = compute_triangulation_totals({
            "A": [seg("5", 0, 10 * MB, 20.0), seg("9", 0, 10 * MB, 10.0)],
            "B": [seg("5", 0, 10 * MB, 20.0), seg("9", 0, 10 * MB, 10.0)],
        })
        assert [r.chromosome for r in totals.regions] == ["5", "9"]
        assert totals.shared_cm == 30.0
        assert totals.segment_count == 2
        assert totals.largest_segment_cm == 20.0

    def test_two_separate_overlaps_on_one_chromosome_are_two_regions(self) -> None:
        totals = compute_triangulation_totals({
            "A": [seg("5", 0, 10 * MB, 20.0)],
            "B": [seg("5", 0, 2 * MB, 4.0), seg("5", 6 * MB, 10 * MB, 8.0)],
        })
        assert [(r.start, r.end) for r in totals.regions] == [(0, 2 * MB), (6 * MB, 10 * MB)]
        assert totals.segment_count == 2
        assert totals.shared_cm == 4.0 + 8.0  # A: 4 and 8 cM, B: 4 and 8 cM

    def test_a_chromosome_only_some_persons_have_is_left_out(self) -> None:
        totals = compute_triangulation_totals({
            "A": [seg("5", 0, MB, 5.0), seg("7", 0, MB, 5.0)],
            "B": [seg("5", 0, MB, 5.0)],
        })
        assert [r.chromosome for r in totals.regions] == ["5"]

    def test_segments_that_only_touch_share_nothing(self) -> None:
        totals = compute_triangulation_totals({
            "A": [seg("5", 0, 2 * MB, 10.0)],
            "B": [seg("5", 2 * MB, 4 * MB, 10.0)],
        })
        assert totals.regions == ()
        assert (totals.shared_cm, totals.segment_count, totals.largest_segment_cm) == (0.0, 0, 0.0)

    def test_nothing_shared_between_persons_gives_zeroes(self) -> None:
        totals = compute_triangulation_totals({
            "A": [seg("5", 0, MB, 5.0)],
            "B": [seg("6", 0, MB, 5.0)],
        })
        assert totals.regions == () and totals.person_count == 2

    def test_one_person_gives_that_persons_segments(self) -> None:
        totals = compute_triangulation_totals({
            "A": [seg("5", 0, 2 * MB, 12.0), seg("9", 0, MB, 6.0)],
        })
        assert (totals.shared_cm, totals.segment_count, totals.largest_segment_cm) == (18.0, 2, 12.0)
        assert totals.person_count == 1

    def test_no_data_gives_zeroes(self) -> None:
        assert compute_triangulation_totals({}).regions == ()
        assert compute_triangulation_totals({"A": []}).person_count == 0

    def test_a_segment_without_length_is_ignored(self) -> None:
        totals = compute_triangulation_totals({
            "A": [seg("5", 3 * MB, 3 * MB, 9.0), seg("5", 0, MB, 5.0)],
            "B": [seg("5", 0, MB, 5.0)],
        })
        assert totals.segment_count == 1 and totals.shared_cm == 5.0

    def test_chromosomes_are_ordered_naturally(self) -> None:
        both = lambda c: [seg(c, 0, MB, 1.0)]  # noqa: E731
        chromosomes = ["10", "2", "X", "1", "22"]
        totals = compute_triangulation_totals({
            "A": [s for c in chromosomes for s in both(c)],
            "B": [s for c in chromosomes for s in both(c)],
        })
        assert [r.chromosome for r in totals.regions] == ["1", "2", "10", "22", "X"]

    def test_the_input_is_left_unchanged(self) -> None:
        a = [seg("5", 0, 2 * MB, 10.0)]
        data = {"A": a, "B": [seg("5", MB, 3 * MB, 10.0)]}
        before = {k: list(v) for k, v in data.items()}
        compute_triangulation_totals(data)
        assert {k: list(v) for k, v in data.items()} == before


# ---------------------------------------------------------------------------
# The button
# ---------------------------------------------------------------------------

HEADER = "Name,Match Name,Chromosome,Start Location,End Location,Start RSID,End RSID,Centimorgans,SNPs"



def _rows(*rows: tuple[str, str, int, int, float]) -> str:
    """CSV text: (match name, chromosome, start, end, cm) per row."""
    lines = [HEADER]
    for match, chromosome, start, end, cm in rows:
        lines.append(f"Kit Owner,{match},{chromosome},{start},{end},rs1,rs2,{cm},100")
    return "\n".join(lines)


@pytest.fixture
def dialog(qtbot) -> DnaTriangulationDialog:
    project = ProjectData(
        project=ProjectMetadata(title="T"),
        persons=[Person(id="p0", sex="U", names=[Name(type="birth", given="Erik", surname="S")])],
        dna_companies=[DnaCompany(id="c1", name="MyHeritage")],
        dna_profiles=[DnaProfile(id="pr0", person_id="p0", company_id="c1", test_type="autosomal")],
        dna_matches=[],
    )
    dlg = DnaTriangulationDialog(project, "p0")
    qtbot.addWidget(dlg)
    return dlg


GOOD = _rows(
    ("Bo", 5, 1 * MB, 3 * MB, 40.0),
    ("Cia", 5, 2 * MB, 4 * MB, 30.0),
    ("Dan", 5, 1_500_000, 3_500_000, 20.0),
)


class TestFillInCmButton:
    def test_the_button_is_called_fyll_i_cm_and_starts_disabled(self, dialog) -> None:
        assert dialog._btn_fill_cm.text() == "Fyll i cM"
        assert not dialog._btn_fill_cm.isEnabled()

    def test_the_button_sits_to_the_right_of_tolka_data(self, qtbot, dialog) -> None:
        dialog.show()
        qtbot.wait(50)
        assert dialog._btn_fill_cm.geometry().left() >= dialog._btn_parse.geometry().right()
        assert dialog._btn_fill_cm.y() == dialog._btn_parse.y()

    def test_it_is_enabled_after_tolka_data(self, dialog) -> None:
        dialog._paste_text.setPlainText(GOOD)
        dialog._on_parse_paste()
        assert dialog._btn_fill_cm.isEnabled()

    def test_it_is_disabled_again_by_an_unreadable_paste(self, dialog) -> None:
        dialog._paste_text.setPlainText(GOOD)
        dialog._on_parse_paste()
        dialog._paste_text.setPlainText("detta är inte csv")
        dialog._on_parse_paste()
        assert not dialog._btn_fill_cm.isEnabled()

    def test_it_is_disabled_again_by_an_empty_paste(self, dialog) -> None:
        dialog._paste_text.setPlainText(GOOD)
        dialog._on_parse_paste()
        dialog._paste_text.clear()
        dialog._on_parse_paste()
        assert not dialog._btn_fill_cm.isEnabled()

    def test_clicking_it_fills_the_three_fields(self, dialog) -> None:
        dialog._paste_text.setPlainText(GOOD)
        dialog._on_parse_paste()
        dialog._btn_fill_cm.click()
        assert dialog._spin_shared_cm.value() == pytest.approx(10.0)
        assert dialog._spin_segment_count.value() == 1
        assert dialog._spin_largest_segment.value() == pytest.approx(10.0)
        assert "3 personer" in dialog._label_parse_status.text()

    def test_it_overwrites_values_already_entered(self, dialog) -> None:
        dialog._spin_shared_cm.setValue(99.0)
        dialog._spin_segment_count.setValue(7)
        dialog._spin_largest_segment.setValue(50.0)
        dialog._paste_text.setPlainText(GOOD)
        dialog._on_parse_paste()
        dialog._btn_fill_cm.click()
        assert dialog._spin_shared_cm.value() == pytest.approx(10.0)
        assert dialog._spin_segment_count.value() == 1

    def test_nothing_shared_leaves_the_fields_and_says_so(self, dialog) -> None:
        dialog._spin_shared_cm.setValue(12.0)
        dialog._paste_text.setPlainText(_rows(
            ("Bo", 5, 0, MB, 10.0),
            ("Cia", 6, 0, MB, 10.0),
        ))
        dialog._on_parse_paste()
        dialog._btn_fill_cm.click()
        assert dialog._spin_shared_cm.value() == pytest.approx(12.0)
        assert dialog._spin_segment_count.value() == 0
        assert "inget gemensamt" in dialog._label_parse_status.text()

    def test_the_filled_values_make_the_form_valid(self, dialog) -> None:
        dialog._paste_text.setPlainText(GOOD)
        dialog._on_parse_paste()
        assert "Delad cM måste anges." in dialog._validate()
        dialog._btn_fill_cm.click()
        assert "Delad cM måste anges." not in dialog._validate()