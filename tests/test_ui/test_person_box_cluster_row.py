"""The cluster row of the person card.

Clusters are shown after a cluster icon, comma separated and wrapping to more
rows when needed. At most five are named; more give "+N fler", and every
cluster is listed in a tooltip.

Text widths come from the platform fonts (the offscreen test platform has none
and measures differently from Windows), so the layout tests check what holds
for any font: order, separators, row breaks and that everything fits.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtCore import QEvent, QPointF
from PySide6.QtGui import QColor, QFont, QFontMetrics
from PySide6.QtWidgets import QApplication, QGraphicsSceneHoverEvent

from slaktbusken.model.dna import DnaCluster
from slaktbusken.model.person import Name, Person
from slaktbusken.model.project import ProjectData, ProjectMetadata
from slaktbusken.persistence.settings_io import PersonBoxConfig
from slaktbusken.ui.icons.icon_registry import icon_registry
from slaktbusken.ui.views.ancestry_view import _build_display_data as ancestry_data
from slaktbusken.ui.views.descendants_view import _build_display_data as descendants_data
from slaktbusken.ui.views.family_view import _build_display_data as family_data
from slaktbusken.ui.widgets.person_box import (
    _BOX_WIDTH,
    _LABEL_COLOR,
    _LINE_HEIGHT,
    _PADDING,
    PersonBoxItem,
)

SEPARATORS = {", ", ","}


@pytest.fixture(scope="module", autouse=True)
def qapp():
    return QApplication.instance() or QApplication([])


def _card(names: list[str], colors: dict[str, str] | None = None, *, show: bool = True) -> PersonBoxItem:
    colors = colors or {}
    data = {
        "name": "Inga Kristina Dahlström",
        "clusters": [{"name": n, "color": colors.get(n)} for n in names],
    }
    return PersonBoxItem("p1", data, PersonBoxConfig(name=True, clusters=show))


def _rows(card: PersonBoxItem) -> list[list[str]]:
    return [[text for _x, text, _c in row] for row in card._cluster_layout()]


def _names(card: PersonBoxItem) -> list[str]:
    """The cluster names as painted (possibly elided), without separators or "+N fler"."""
    return [
        t for row in _rows(card) for t in row
        if t not in SEPARATORS and not t.endswith(" fler")
    ]


def _matches(painted: str, name: str) -> bool:
    """A painted name is the name itself or an elided start of it."""
    return painted == name or (painted.endswith("…") and name.startswith(painted[:-1]))


FIVE = ["Snell", "Edlund", "Sjö", "Karlsson", "Edman"]
FIVE_SORTED = ["Edlund", "Edman", "Karlsson", "Sjö", "Snell"]


def _assert_well_formed(card: PersonBoxItem) -> None:
    """Separators sit between names, ", " inside a row and "," at a row end."""
    rows = _rows(card)
    for index, row in enumerate(rows):
        assert row and row[0] not in SEPARATORS
        for a, b in zip(row, row[1:]):
            assert (a in SEPARATORS) != (b in SEPARATORS) or b.endswith(" fler")
        if index < len(rows) - 1 and not rows[index + 1][0].endswith(" fler"):
            assert row[-1] == ","
        for piece in row[1:-1]:
            if piece in SEPARATORS:
                assert piece == ", "


def _assert_fits(card: PersonBoxItem) -> None:
    fm = QFontMetrics(QFont("Segoe UI", 9))
    right_edge = _BOX_WIDTH - _PADDING
    for row in card._cluster_layout():
        for x, text, _c in row:
            assert card._cluster_text_x() + x + fm.horizontalAdvance(text) <= right_edge + 0.5, text


class TestLayout:
    def test_names_are_comma_separated_in_swedish_order(self) -> None:
        card = _card(FIVE)
        assert _names(card) == FIVE_SORTED
        _assert_well_formed(card)
        _assert_fits(card)

    def test_short_names_share_one_row(self) -> None:
        card = _card(["E", "D", "C", "B", "A"])
        assert _rows(card) == [["A", ", ", "B", ", ", "C", ", ", "D", ", ", "E"]]

    def test_the_card_gets_one_line_per_row(self) -> None:
        """The card's line count (which sets its height) grows by the row count,
        not by one line per cluster as before."""
        base = len(_card([])._lines)
        for names in (["A"], ["E", "D", "C", "B", "A"], FIVE, FIVE + ["Öberg", "Andersson"]):
            card = _card(names)
            assert len(card._lines) - base == len(card._cluster_layout())
        assert len(_card(["E", "D", "C", "B", "A"])._lines) - base == 1

    def test_a_tall_card_is_one_line_taller_for_the_row(self) -> None:
        """With enough other lines the card is above its minimum height."""
        def tall(names: list[str]) -> PersonBoxItem:
            data = {
                "name": "Inga Kristina Dahlström",
                "birth_date": "1801-11-14", "birth_place": "Söderhamn",
                "death_date": "1880-01-02", "death_place": "Ljusdal",
                "clusters": [{"name": n, "color": None} for n in names],
            }
            return PersonBoxItem("p1", data, PersonBoxConfig(
                name=True, birth_date=True, birth_place=True,
                death_date=True, death_place=True, clusters=True,
            ))
        grown = tall(["E", "D", "C", "B", "A"]).boundingRect().height() - tall([]).boundingRect().height()
        assert grown == pytest.approx(_LINE_HEIGHT)

    def test_more_than_five_give_plus_n_fler(self) -> None:
        card = _card(FIVE + ["Öberg", "Andersson"])
        assert _rows(card)[-1][-1] == "+2 fler"
        assert _names(card) == ["Andersson", "Edlund", "Edman", "Karlsson", "Sjö"]
        _assert_well_formed(card)
        _assert_fits(card)

    def test_exactly_five_have_no_overflow_text(self) -> None:
        assert not any(t.endswith(" fler") for row in _rows(_card(FIVE)) for t in row)

    def test_names_that_do_not_fit_wrap_and_keep_the_comma(self) -> None:
        names = ["Ett ganska långt kluster", "Ännu ett långt kluster", "Kort"]
        card = _card(names)
        assert len(card._cluster_layout()) >= 2
        expected = ["Ett ganska långt kluster", "Kort", "Ännu ett långt kluster"]
        painted = _names(card)
        assert len(painted) == 3
        assert all(_matches(p, n) for p, n in zip(painted, expected))
        _assert_well_formed(card)
        _assert_fits(card)

    def test_a_name_longer_than_the_row_is_elided(self) -> None:
        long_name = "Ett mycket långt klusternamn som inte får plats på kortet"
        card = _card(["Edlund", long_name])
        painted = _names(card)[-1]
        assert painted != long_name and _matches(painted, long_name)
        _assert_fits(card)

    def test_many_long_names_still_fit(self) -> None:
        card = _card([f"Kluster med ett långt namn {i}" for i in range(9)])
        _assert_well_formed(card)
        _assert_fits(card)
        assert _rows(card)[-1][-1] == "+4 fler"

    def test_names_keep_their_colour_and_separators_use_the_label_colour(self) -> None:
        card = _card(["Edman", "Sjö"], {"Edman": "#C0392B"})
        pieces = [p for row in card._cluster_layout() for p in row]
        for _x, text, colour in pieces:
            if text == "Edman":
                assert colour == QColor("#C0392B")
            else:
                assert colour == _LABEL_COLOR

    def test_swedish_order_ignores_case(self) -> None:
        assert _names(_card(["öst", "Alfa", "beta", "Åker"])) == ["Alfa", "beta", "Åker", "öst"]

    def test_hidden_when_the_cluster_setting_is_off(self) -> None:
        card = _card(FIVE, show=False)
        assert card._cluster_layout() == []
        assert card.cluster_tooltip_text() == ""
        assert card._cluster_area() is None


class TestTooltip:
    def test_the_tooltip_lists_every_cluster(self) -> None:
        card = _card(FIVE + ["Öberg", "Andersson"])
        assert card.cluster_tooltip_text() == (
            "Kluster (7):\nAndersson\nEdlund\nEdman\nKarlsson\nSjö\nSnell\nÖberg"
        )

    @staticmethod
    def _hover(pos: QPointF) -> QGraphicsSceneHoverEvent:
        event = QGraphicsSceneHoverEvent(QEvent.Type.GraphicsSceneHoverMove)
        event.setPos(pos)
        return event

    def test_hovering_the_cluster_row_shows_the_tooltip(self) -> None:
        card = _card(FIVE + ["Öberg", "Andersson"])
        area = card._cluster_area()
        assert area is not None
        with patch("slaktbusken.ui.widgets.person_box.QToolTip") as tooltip:
            card.hoverMoveEvent(self._hover(area.center()))
        tooltip.showText.assert_called_once()
        assert tooltip.showText.call_args.args[1] == card.cluster_tooltip_text()

    def test_hovering_elsewhere_shows_no_cluster_tooltip(self) -> None:
        card = _card(FIVE)
        with patch("slaktbusken.ui.widgets.person_box.QToolTip") as tooltip:
            card.hoverMoveEvent(self._hover(QPointF(200.0, 2.0)))
        for call in tooltip.showText.call_args_list:
            assert call.args[1] != card.cluster_tooltip_text()


class TestIcon:
    def test_the_cluster_icon_exists(self) -> None:
        icon = icon_registry.get_cluster_icon(12)
        assert not icon.isNull()
        assert (icon.width(), icon.height()) == (12, 12)

    def test_the_icon_is_painted_once_in_front_of_the_row(self) -> None:
        card = _card(FIVE + ["Öberg", "Andersson"])
        painter = MagicMock()
        with patch("slaktbusken.ui.widgets.person_box.icon_registry") as registry:
            pixmap = MagicMock()
            pixmap.isNull.return_value = False
            registry.get_cluster_icon.return_value = pixmap
            registry.get_gender_icon.return_value = MagicMock(isNull=lambda: True)
            registry.get_multiple_names_icon.return_value = MagicMock(isNull=lambda: True)
            card.paint(painter, MagicMock(), None)
        drawn = [c for c in painter.method_calls if c[0] == "drawPixmap" and c[1][1] is pixmap]
        assert len(drawn) == 1


@pytest.mark.parametrize("build", [family_data, ancestry_data, descendants_data],
                         ids=["family", "ancestry", "descendants"])
def test_every_view_passes_every_cluster_to_the_card(build) -> None:
    person = Person(id="p1", sex="F", names=[Name(type="birth", given="Inga", surname="D")])
    project = ProjectData(
        project=ProjectMetadata(title="T"),
        persons=[person],
        dna_clusters=[
            DnaCluster(id=f"c{i}", name=f"Kluster {i}", person_ids=["p1"]) for i in range(7)
        ],
    )
    assert len(build(person, project)["clusters"]) == 7