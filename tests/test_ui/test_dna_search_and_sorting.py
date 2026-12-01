"""Searchable profile choices, the triangulation person filter and sorted clusters.

* The profile choices of a DNA match are sorted alphabetically and typing
  narrows them to the entries whose person name or kit name contains the text.
* A triangulation added from a person selects that person and lists only the
  profiles of persons who match them.
* Clusters are listed alphabetically.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QListWidget

from slaktbusken.model.dna import (
    DnaCluster,
    DnaCompany,
    DnaMatch,
    DnaProfile,
    DnaTriangulation,
)
from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData, ProjectMetadata
from slaktbusken.ui.dialogs.dna_match_dialog import DnaMatchDialog
from slaktbusken.ui.dialogs.dna_triangulation_dialog import (
    DnaTriangulationDialog,
    get_matching_person_ids,
    has_dna_match,
)
from slaktbusken.ui.editors.dna_editor import DnaEditor
from slaktbusken.ui.editors.person_editor import PersonEditor
from slaktbusken.ui.widgets.search_combo_box import SearchComboBox


def _person(pid: str, given: str, surname: str) -> Person:
    return Person(id=pid, sex="U", names=[Name(type="birth", given=given, surname=surname)])


def _completions(combo: SearchComboBox, typed: str) -> list[str]:
    """The entries the popup would show after the user typed *typed*."""
    completer = combo.completer()
    completer.setCompletionPrefix(typed)
    model = completer.completionModel()
    return [model.index(row, 0).data() for row in range(completer.completionCount())]


# ---------------------------------------------------------------------------
# SearchComboBox
# ---------------------------------------------------------------------------


@pytest.fixture
def combo(qtbot) -> SearchComboBox:
    box = SearchComboBox()
    qtbot.addWidget(box)
    box.addItem("— Välj —", "")
    for text, data in [
        ("Ann-Charlotte Berg", "a"),
        ("Charlotte Ek", "b"),
        ("Per-Anders Ek", "c"),
        ("Karl Andersson", "d"),
        ("Eva Nord", "e"),
    ]:
        box.addItem(text, data)
    return box


class TestSearchComboBox:
    def test_typing_shows_every_entry_that_contains_the_text(self, combo) -> None:
        assert _completions(combo, "charlott") == ["Ann-Charlotte Berg", "Charlotte Ek"]
        assert _completions(combo, "anders") == ["Per-Anders Ek", "Karl Andersson"]

    def test_matching_ignores_case(self, combo) -> None:
        assert _completions(combo, "CHARLOTT") == ["Ann-Charlotte Berg", "Charlotte Ek"]

    def test_text_that_matches_nothing_shows_nothing(self, combo) -> None:
        assert _completions(combo, "zzz") == []

    def test_leaving_the_field_with_one_hit_selects_it(self, combo) -> None:
        combo.setEditText("andersson")
        combo.lineEdit().editingFinished.emit()
        assert combo.currentData() == "d"
        assert combo.currentText() == "Karl Andersson"

    def test_exact_text_of_another_case_selects_that_entry(self, combo) -> None:
        combo.setEditText("eva nord")
        combo.lineEdit().editingFinished.emit()
        assert combo.currentData() == "e"

    def test_ambiguous_text_is_reset_to_the_current_choice(self, combo) -> None:
        combo.setCurrentIndex(5)
        combo.setEditText("charlott")
        combo.lineEdit().editingFinished.emit()
        assert combo.currentData() == "e"
        assert combo.currentText() == "Eva Nord"

    def test_unknown_text_is_reset_and_never_added_as_an_entry(self, combo) -> None:
        count = combo.count()
        combo.setEditText("ingen sådan")
        combo.lineEdit().editingFinished.emit()
        assert combo.count() == count
        assert combo.currentText() == combo.itemText(combo.currentIndex())


# ---------------------------------------------------------------------------
# DNA match dialog
# ---------------------------------------------------------------------------


@pytest.fixture
def match_project() -> ProjectData:
    company = DnaCompany(id="co", name="MyHeritage")
    people = [
        ("p0", "Erik", "Aktiv"),
        ("p1", "Åsa", "Berg"),
        ("p2", "Zoe", "Lind"),
        ("p3", "Ärlig", "Dahl"),
        ("p4", "Anna", "Ek"),
        ("p5", "Örjan", "Holm"),
        ("p6", "Ann-Charlotte", "Strand"),
        ("p7", "Charlotte", "Nord"),
        ("p8", "Per-Anders", "Ek"),
        ("p9", "Karl", "Andersson"),
    ]
    kits = {"p4": "Mormors-kit"}
    return ProjectData(
        project=ProjectMetadata(title="T"),
        persons=[_person(pid, given, surname) for pid, given, surname in people],
        dna_companies=[company],
        dna_profiles=[
            DnaProfile(
                id=f"prof_{pid}", person_id=pid, company_id="co",
                test_type="autosomal", kit_name=kits.get(pid, ""),
            )
            for pid, _g, _s in people
        ],
    )


def _profile2_texts(dialog: DnaMatchDialog) -> list[str]:
    combo = dialog._combo_profile2
    return [combo.itemText(i) for i in range(1, combo.count())]


class TestMatchDialogProfileChoice:
    def test_profile_2_is_in_swedish_alphabetical_order(self, qtbot, match_project) -> None:
        dialog = DnaMatchDialog(match_project, "p0")
        qtbot.addWidget(dialog)
        names = [text.split(" — ")[0] for text in _profile2_texts(dialog)]
        assert names == [
            "Ann-Charlotte Strand",
            "Anna Ek",
            "Charlotte Nord",
            "Karl Andersson",
            "Per-Anders Ek",
            "Zoe Lind",
            "Åsa Berg",
            "Ärlig Dahl",
            "Örjan Holm",
        ]

    def test_the_placeholder_stays_first(self, qtbot, match_project) -> None:
        dialog = DnaMatchDialog(match_project, "p0")
        qtbot.addWidget(dialog)
        assert dialog._combo_profile2.itemData(0) == ""
        assert dialog._combo_profile2.currentData() == ""

    def test_each_entry_holds_the_person_name_and_the_kit_name(self, qtbot, match_project) -> None:
        dialog = DnaMatchDialog(match_project, "p0")
        qtbot.addWidget(dialog)
        label = next(t for t in _profile2_texts(dialog) if t.startswith("Anna Ek"))
        assert "Mormors-kit" in label

    def test_typing_part_of_a_name_narrows_the_list(self, qtbot, match_project) -> None:
        dialog = DnaMatchDialog(match_project, "p0")
        qtbot.addWidget(dialog)
        combo = dialog._combo_profile2
        found = [t.split(" — ")[0] for t in _completions(combo, "charlott")]
        assert found == ["Ann-Charlotte Strand", "Charlotte Nord"]
        found = [t.split(" — ")[0] for t in _completions(combo, "anders")]
        assert found == ["Karl Andersson", "Per-Anders Ek"]

    def test_typing_part_of_a_kit_name_finds_the_profile(self, qtbot, match_project) -> None:
        dialog = DnaMatchDialog(match_project, "p0")
        qtbot.addWidget(dialog)
        found = _completions(dialog._combo_profile2, "mormor")
        assert len(found) == 1 and found[0].startswith("Anna Ek")

    def test_choosing_a_filtered_entry_selects_that_profile(self, qtbot, match_project) -> None:
        dialog = DnaMatchDialog(match_project, "p0")
        qtbot.addWidget(dialog)
        combo = dialog._combo_profile2
        combo.setEditText("mormor")
        combo.lineEdit().editingFinished.emit()
        assert combo.currentData() == "prof_p4"


class TestMatchDialogTypingDirectly:
    """Profil 2 can be searched without first deleting "— Välj profil —"."""

    @staticmethod
    def _open(qtbot, project) -> DnaMatchDialog:
        dialog = DnaMatchDialog(project, "p0")
        qtbot.addWidget(dialog)
        dialog.show()
        dialog.activateWindow()
        qtbot.waitUntil(lambda: dialog._combo_profile2.hasFocus(), timeout=2000)
        return dialog

    def test_the_placeholder_is_selected_when_the_dialog_opens(self, qtbot, match_project) -> None:
        dialog = self._open(qtbot, match_project)
        line = dialog._combo_profile2.lineEdit()
        qtbot.waitUntil(lambda: line.selectedText() == line.text(), timeout=2000)
        assert line.text() == "— Välj profil —"

    def test_typing_at_once_replaces_the_placeholder(self, qtbot, match_project) -> None:
        dialog = self._open(qtbot, match_project)
        line = dialog._combo_profile2.lineEdit()
        qtbot.waitUntil(lambda: line.selectedText() == line.text(), timeout=2000)
        qtbot.keyClicks(line, "charlott")
        assert line.text() == "charlott"
        found = [t.split(" — ")[0] for t in _completions(dialog._combo_profile2, line.text())]
        assert found == ["Ann-Charlotte Strand", "Charlotte Nord"]

    def test_the_text_is_selected_again_when_the_field_gets_focus(self, qtbot, match_project) -> None:
        dialog = self._open(qtbot, match_project)
        combo = dialog._combo_profile2
        combo.setCurrentIndex(combo.findData("prof_p9"))
        dialog._spin_shared_cm.setFocus()
        qtbot.waitUntil(lambda: not combo.hasFocus(), timeout=2000)
        combo.setFocus(Qt.FocusReason.TabFocusReason)
        line = combo.lineEdit()
        qtbot.waitUntil(lambda: line.selectedText() == line.text(), timeout=2000)
        assert line.text().startswith("Karl Andersson")

    def test_enter_confirms_the_name_and_keeps_the_dialog_open(self, qtbot, match_project) -> None:
        dialog = self._open(qtbot, match_project)
        line = dialog._combo_profile2.lineEdit()
        qtbot.keyClicks(line, "andersson")
        qtbot.keyClick(line, Qt.Key.Key_Return)
        assert dialog._combo_profile2.currentData() == "prof_p9"
        assert dialog.isVisible()
        assert dialog.result() == 0
        assert dialog.created_match is None

# ---------------------------------------------------------------------------
# Triangulation dialog
# ---------------------------------------------------------------------------


@pytest.fixture
def tri_project() -> ProjectData:
    """p0 is the active person. p1 and p2 match p0, p3 only matches p1."""
    people = [
        ("p0", "Aktiv", "Person"),
        ("p1", "Bo", "Match"),
        ("p2", "Cia", "Match"),
        ("p3", "Dan", "Utanför"),
    ]
    return ProjectData(
        project=ProjectMetadata(title="T"),
        persons=[_person(pid, g, s) for pid, g, s in people],
        dna_companies=[
            DnaCompany(id="c1", name="MyHeritage"),
            DnaCompany(id="c2", name="FTDNA"),
        ],
        dna_profiles=[
            DnaProfile(id=f"prof_{pid}", person_id=pid, company_id="c1", test_type="autosomal")
            for pid, _g, _s in people
        ],
        dna_matches=[
            DnaMatch(id="m1", profile1_id="prof_p0", profile2_id="prof_p1", shared_cm=50),
            DnaMatch(id="m2", profile1_id="prof_p2", profile2_id="prof_p0", shared_cm=40),
            DnaMatch(id="m3", profile1_id="prof_p3", profile2_id="prof_p1", shared_cm=30),
        ],
    )


def _listed(dialog: DnaTriangulationDialog) -> dict[str, bool]:
    """profile id -> selected, for every entry of the profile list."""
    lw = dialog._list_profiles
    return {
        lw.item(i).data(Qt.ItemDataRole.UserRole): lw.item(i).isSelected()
        for i in range(lw.count())
    }


class TestTriangulationFromAPerson:
    def test_matching_person_ids_are_found_in_both_directions(self, tri_project) -> None:
        assert get_matching_person_ids("p0", tri_project) == {"p1", "p2"}
        assert get_matching_person_ids("p1", tri_project) == {"p0", "p3"}
        assert get_matching_person_ids("p3", tri_project) == {"p1"}
        assert get_matching_person_ids("nobody", tri_project) == set()

    def test_matching_person_ids_agree_with_has_dna_match(self, tri_project) -> None:
        for a in ("p0", "p1", "p2", "p3"):
            expected = {
                b for b in ("p0", "p1", "p2", "p3")
                if b != a and has_dna_match(a, b, tri_project)
            }
            assert get_matching_person_ids(a, tri_project) == expected

    def test_the_company_is_chosen_when_the_person_has_one(self, qtbot, tri_project) -> None:
        dialog = DnaTriangulationDialog(tri_project, "p0")
        qtbot.addWidget(dialog)
        assert dialog._combo_company.currentData() == "c1"

    def test_the_person_is_marked_above_the_list_and_only_matches_are_listed(
        self, qtbot, tri_project
    ) -> None:
        dialog = DnaTriangulationDialog(tri_project, "p0")
        qtbot.addWidget(dialog)
        # The person is marked above the list, not in it ...
        assert not dialog._label_fixed.isHidden()
        assert "Aktiv Person" in dialog._label_fixed.text()
        assert [p.id for p in dialog._fixed_profiles()] == ["prof_p0"]
        # ... and the list holds the persons who match them (prof_p3 matches
        # only p1, so it is not listed).
        assert _listed(dialog) == {"prof_p1": False, "prof_p2": False}

    def test_the_marked_person_cannot_be_deselected(self, qtbot, tri_project) -> None:
        dialog = DnaTriangulationDialog(tri_project, "p0")
        qtbot.addWidget(dialog)
        dialog._list_profiles.clearSelection()
        assert dialog._get_selected_profile_ids() == ["prof_p0"]
        dialog._list_profiles.selectAll()
        assert dialog._get_selected_profile_ids() == ["prof_p0", "prof_p1", "prof_p2"]
        dialog._list_profiles.clearSelection()
        assert dialog._get_selected_profile_ids() == ["prof_p0"]

    def test_the_marked_person_counts_towards_the_three_profiles(
        self, qtbot, tri_project
    ) -> None:
        dialog = DnaTriangulationDialog(tri_project, "p0")
        qtbot.addWidget(dialog)
        dialog._spin_shared_cm.setValue(10.0)
        too_few = "Minst tre profiler måste väljas."
        assert too_few in dialog._validate()  # only the marked person
        dialog._list_profiles.item(0).setSelected(True)
        assert too_few in dialog._validate()  # two profiles
        dialog._list_profiles.item(1).setSelected(True)
        assert dialog._validate() == []  # the marked person and two more

    def test_the_created_triangulation_holds_the_marked_person_first(
        self, qtbot, tri_project
    ) -> None:
        dialog = DnaTriangulationDialog(tri_project, "p0")
        qtbot.addWidget(dialog)
        dialog._spin_shared_cm.setValue(10.0)
        dialog._list_profiles.selectAll()
        dialog._on_accept()
        created = dialog.created_triangulation
        assert created is not None
        assert created.profile_ids == ["prof_p0", "prof_p1", "prof_p2"]
        assert created.company_id == "c1"

    def test_two_companies_leave_the_company_to_the_user(self, qtbot, tri_project) -> None:
        tri_project.dna_profiles.append(
            DnaProfile(id="prof_p0_b", person_id="p0", company_id="c2", test_type="autosomal")
        )
        dialog = DnaTriangulationDialog(tri_project, "p0")
        qtbot.addWidget(dialog)
        assert dialog._combo_company.currentData() == ""
        assert dialog._list_profiles.count() == 0
        assert dialog._label_fixed.isHidden()
        assert dialog._get_selected_profile_ids() == []
        dialog._combo_company.setCurrentIndex(dialog._combo_company.findData("c1"))
        assert [p.id for p in dialog._fixed_profiles()] == ["prof_p0"]
        assert _listed(dialog) == {"prof_p1": False, "prof_p2": False}

    def test_the_marked_person_follows_the_company(self, qtbot, tri_project) -> None:
        tri_project.dna_profiles.append(
            DnaProfile(id="prof_p0_b", person_id="p0", company_id="c2", test_type="autosomal")
        )
        dialog = DnaTriangulationDialog(tri_project, "p0")
        qtbot.addWidget(dialog)
        dialog._combo_company.setCurrentIndex(dialog._combo_company.findData("c2"))
        assert [p.id for p in dialog._fixed_profiles()] == ["prof_p0_b"]
        assert _listed(dialog) == {}  # nobody matches p0 at that company
        dialog._combo_company.setCurrentIndex(dialog._combo_company.findData("c1"))
        assert [p.id for p in dialog._fixed_profiles()] == ["prof_p0"]
        assert "MyHeritage" in dialog._label_fixed.text()

    def test_a_person_without_a_profile_at_the_company_is_told_so(
        self, qtbot, tri_project
    ) -> None:
        tri_project.dna_profiles.append(
            DnaProfile(id="prof_p0_b", person_id="p0", company_id="c2", test_type="autosomal")
        )
        dialog = DnaTriangulationDialog(tri_project, "p1")
        qtbot.addWidget(dialog)
        dialog._combo_company.setCurrentIndex(dialog._combo_company.findData("c2"))
        assert dialog._fixed_profiles() == []
        assert not dialog._label_fixed.isHidden()
        assert "ingen profil" in dialog._label_fixed.text()

    def test_without_a_person_every_profile_of_the_company_is_listed(
        self, qtbot, tri_project
    ) -> None:
        dialog = DnaTriangulationDialog(tri_project, "")
        qtbot.addWidget(dialog)
        assert dialog._combo_company.currentData() == ""
        dialog._combo_company.setCurrentIndex(dialog._combo_company.findData("c1"))
        assert dialog._label_fixed.isHidden()
        assert _listed(dialog) == {
            "prof_p0": False, "prof_p1": False, "prof_p2": False, "prof_p3": False,
        }

    def test_editing_keeps_the_whole_company_list_and_the_saved_selection(
        self, qtbot, tri_project
    ) -> None:
        existing = DnaTriangulation(
            id="t1", company_id="c1",
            profile_ids=["prof_p0", "prof_p1", "prof_p3"], shared_cm=20.0,
        )
        dialog = DnaTriangulationDialog(tri_project, "p0", existing_triangulation=existing)
        qtbot.addWidget(dialog)
        assert dialog._label_fixed.isHidden()
        assert dialog._fixed_profiles() == []
        assert _listed(dialog) == {
            "prof_p0": True, "prof_p1": True, "prof_p2": False, "prof_p3": True,
        }

    def test_too_few_matching_profiles_explains_the_filter(self, qtbot, tri_project) -> None:
        tri_project.dna_matches = tri_project.dna_matches[:1]  # only p0 - p1
        dialog = DnaTriangulationDialog(tri_project, "p0")
        qtbot.addWidget(dialog)
        assert _listed(dialog) == {"prof_p1": False}
        assert not dialog._label_info.isHidden()
        assert "matchar personen" in dialog._label_info.text()

# ---------------------------------------------------------------------------
# Clusters
# ---------------------------------------------------------------------------


def _clusters() -> list[DnaCluster]:
    return [
        DnaCluster(id="c1", name="Zeta", person_ids=["p1"]),
        DnaCluster(id="c2", name="Ärlan", person_ids=["p1"]),
        DnaCluster(id="c3", name="alfa", person_ids=["p1"]),
        DnaCluster(id="c4", name="Beta", person_ids=["p1"]),
    ]


_SORTED = ["alfa", "Beta", "Zeta", "Ärlan"]


class TestClustersAreAlphabetical:
    def test_the_cluster_tab_of_the_dna_editor(self, qtbot) -> None:
        project = ProjectData(
            project=ProjectMetadata(title="T"),
            persons=[_person("p1", "Erik", "Svensson")],
            dna_clusters=_clusters(),
        )
        editor = DnaEditor(project_data=project, project_path=None)
        qtbot.addWidget(editor)
        widget = editor._cluster_list_widget
        assert [widget.item(i).text() for i in range(widget.count())] == _SORTED

    def test_a_new_cluster_lands_in_its_alphabetical_place(self, qtbot) -> None:
        project = ProjectData(
            project=ProjectMetadata(title="T"),
            persons=[_person("p1", "Erik", "Svensson")],
            dna_clusters=_clusters(),
        )
        editor = DnaEditor(project_data=project, project_path=None)
        qtbot.addWidget(editor)
        project.dna_clusters.append(DnaCluster(id="c5", name="Gamma"))
        editor._refresh_clusters_list()
        widget = editor._cluster_list_widget
        assert [widget.item(i).text() for i in range(widget.count())] == [
            "alfa", "Beta", "Gamma", "Zeta", "Ärlan",
        ]

    def test_the_add_cluster_window(self, qtbot, monkeypatch) -> None:
        project = ProjectData(
            project=ProjectMetadata(title="T"),
            persons=[_person("p1", "Erik", "Svensson")],
            dna_clusters=_clusters(),
        )
        editor = PersonEditor(project, person=project.persons[0])
        qtbot.addWidget(editor)
        shown: list[str] = []

        def fake_exec(self) -> int:
            widget = self.findChild(QListWidget)
            shown.extend(widget.item(i).text() for i in range(widget.count()))
            return QDialog.DialogCode.Rejected

        monkeypatch.setattr(QDialog, "exec", fake_exec)
        editor._select_clusters_dialog(project.dna_clusters)
        assert shown == _SORTED

    def test_the_persons_own_cluster_list(self, qtbot) -> None:
        project = ProjectData(
            project=ProjectMetadata(title="T"),
            persons=[_person("p1", "Erik", "Svensson")],
            dna_clusters=_clusters(),
        )
        editor = PersonEditor(project, person=project.persons[0])
        qtbot.addWidget(editor)
        widget = editor._ui.dna_clusters_list
        assert [widget.item(i).text() for i in range(widget.count())] == _SORTED