"""Filter dialog shell: five tabs, Sidebar, splitter and OK/Apply/Cancel buttons.

The tabs and the Sidebar are bound to ``FilterStatePair.edited``. Tab counts
are read from the model each time the titles are refreshed (no cached copies).
"""

from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from slaktbusken.model.filtering.filter_model import (
    TAB_DNA_CLUSTERS,
    TAB_EVENTS_PLACES,
    TAB_GENERAL,
    TAB_RELATIONSHIPS,
    TAB_RESEARCH,
    TABS,
    FilterModel,
)
from slaktbusken.model.filtering.filter_state import FilterStatePair
from slaktbusken.model.filtering.splitter_state import (
    DEFAULT_SPLITTER_SIZES,
    MIN_SIDEBAR_WIDTH,
    MIN_TAB_PANE_WIDTH,
)
from slaktbusken.ui.dialogs.filter_dialog.dna_clusters_tab import DnaClustersTab
from slaktbusken.ui.dialogs.filter_dialog.events_places_tab import EventsPlacesTab
from slaktbusken.ui.dialogs.filter_dialog.general_tab import GeneralTab
from slaktbusken.ui.dialogs.filter_dialog.relationships_tab import RelationshipsTab
from slaktbusken.ui.dialogs.filter_dialog.research_cases_tab import ResearchCasesTab
from slaktbusken.ui.dialogs.filter_dialog.sidebar import Sidebar
from slaktbusken.ui.swedish_locale import (
    FILTER_BUTTON_APPLY,
    FILTER_BUTTON_CANCEL,
    FILTER_BUTTON_OK,
    FILTER_ERROR_APPLY_FAILED,
    FILTER_TAB_DNA_CLUSTERS,
    FILTER_TAB_EVENTS_PLACES,
    FILTER_TAB_GENERAL,
    FILTER_TAB_RELATIONSHIPS,
    FILTER_TAB_RESEARCH,
    FILTER_TAB_WITH_COUNT,
)

MINIMUM_DIALOG_SIZE = (640, 480)
FILTER_DIALOG_TITLE = "Filter"

_TAB_LABELS: dict[str, str] = {
    TAB_GENERAL: FILTER_TAB_GENERAL,
    TAB_EVENTS_PLACES: FILTER_TAB_EVENTS_PLACES,
    TAB_RELATIONSHIPS: FILTER_TAB_RELATIONSHIPS,
    TAB_DNA_CLUSTERS: FILTER_TAB_DNA_CLUSTERS,
    TAB_RESEARCH: FILTER_TAB_RESEARCH,
}


class FilterDialog(QDialog):
    """Tabbed filter dialog with a Sidebar of active conditions."""

    filter_applied = Signal(object)  # FilterModel clone of the applied state

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        pair: Optional[FilterStatePair] = None,
    ) -> None:
        super().__init__(parent)
        self.setMinimumSize(*MINIMUM_DIALOG_SIZE)
        self._pair = pair if pair is not None else FilterStatePair()
        edited = self._pair.edited

        self._tabs: dict[str, QWidget] = {
            TAB_GENERAL: GeneralTab(edited.general),
            TAB_EVENTS_PLACES: EventsPlacesTab(edited.events_places),
            TAB_RELATIONSHIPS: RelationshipsTab(edited.relationships),
            TAB_DNA_CLUSTERS: DnaClustersTab(edited.dna_clusters),
            TAB_RESEARCH: ResearchCasesTab(edited.research),
        }

        self._tab_widget = QTabWidget()
        for tab_id in TABS:
            tab = self._tabs[tab_id]
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidget(tab)
            self._tab_widget.addTab(scroll, _TAB_LABELS[tab_id])
            tab.changed.connect(self._on_tab_changed)  # type: ignore[attr-defined]

        self._sidebar = Sidebar(edited)
        self._sidebar.condition_selected.connect(self._on_condition_selected)
        self._sidebar.condition_removed.connect(self._reload_from_model)
        self._sidebar.cleared_all.connect(self._reload_from_model)

        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.addWidget(self._tab_widget)
        self._splitter.addWidget(self._sidebar)
        self._tab_widget.setMinimumWidth(MIN_TAB_PANE_WIDTH)
        self._sidebar.setMinimumWidth(MIN_SIDEBAR_WIDTH)
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setStretchFactor(0, 1)
        self._splitter.setStretchFactor(1, 0)
        self._splitter.setSizes(list(DEFAULT_SPLITTER_SIZES))

        self._cancel_button = QPushButton(FILTER_BUTTON_CANCEL)
        self._apply_button = QPushButton(FILTER_BUTTON_APPLY)
        self._ok_button = QPushButton(FILTER_BUTTON_OK)
        self._ok_button.setDefault(True)
        self._cancel_button.clicked.connect(self._on_cancel)
        self._apply_button.clicked.connect(self._on_apply)
        self._ok_button.clicked.connect(self._on_ok)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self._cancel_button)
        buttons.addWidget(self._apply_button)
        buttons.addWidget(self._ok_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self._splitter, 1)
        layout.addLayout(buttons)

        self._tab_widget.setCurrentIndex(0)
        self._update_tab_titles()

    # -- model binding ------------------------------------------------------

    def _bind_edited(self) -> None:
        """Show ``pair.edited`` in all tabs and the Sidebar."""
        edited: FilterModel = self._pair.edited
        self._tabs[TAB_GENERAL].load_from(edited.general)  # type: ignore[attr-defined]
        self._tabs[TAB_EVENTS_PLACES].load_from(edited.events_places)  # type: ignore[attr-defined]
        self._tabs[TAB_RELATIONSHIPS].load_from(edited.relationships)  # type: ignore[attr-defined]
        self._tabs[TAB_DNA_CLUSTERS].load_from(edited.dna_clusters)  # type: ignore[attr-defined]
        self._tabs[TAB_RESEARCH].load_from(edited.research)  # type: ignore[attr-defined]
        self._sidebar.set_model(edited)
        self._update_tab_titles()

    def _update_tab_titles(self) -> None:
        edited = self._pair.edited
        for index, tab_id in enumerate(TABS):
            count = edited.tab_count(tab_id)
            label = _TAB_LABELS[tab_id]
            if count > 0:
                label = FILTER_TAB_WITH_COUNT.format(label=label, count=count)
            self._tab_widget.setTabText(index, label)

    # -- slots --------------------------------------------------------------

    def _on_tab_changed(self) -> None:
        self._sidebar.refresh()
        self._update_tab_titles()

    def _reload_from_model(self) -> None:
        self._bind_edited()

    def _on_condition_selected(self, tab: str, hint: str) -> None:
        if tab not in self._tabs:
            return
        self._tab_widget.setCurrentIndex(TABS.index(tab))
        self._tabs[tab].focus_field(hint)  # type: ignore[attr-defined]

    # -- applied state ------------------------------------------------------

    def applied_model(self) -> FilterModel:
        """Clone of the Applied_State."""
        return self._pair.applied.clone()

    def set_applied_model(self, model: FilterModel) -> None:
        """Start from ``model`` as Applied and Edited state and rebind the UI."""
        self._pair = FilterStatePair(model)
        self._bind_edited()

    # -- OK / Apply / Cancel ------------------------------------------------

    def _validate(self) -> bool:
        """Check all Event_Condition date ranges; warn and switch tab on error."""
        message = self._tabs[TAB_EVENTS_PLACES].validate()  # type: ignore[attr-defined]
        if message is None:
            return True
        self._tab_widget.setCurrentIndex(TABS.index(TAB_EVENTS_PLACES))
        QMessageBox.warning(self, FILTER_DIALOG_TITLE, message)
        return False

    def _apply_and_emit(self, close: bool) -> bool:
        """Apply the edited state and notify listeners; roll back on failure."""
        if not self._validate():
            return False
        previous = self._pair.applied
        failure: list[BaseException] = []
        previous_hook = sys.excepthook

        def _capture(exc_type, exc, tb) -> None:  # noqa: ANN001
            failure.append(exc)

        try:
            if close:
                self._pair.ok()
            else:
                self._pair.apply()
            # PySide reports slot exceptions through sys.excepthook instead
            # of raising them out of emit(), so capture them there.
            sys.excepthook = _capture
            try:
                self.filter_applied.emit(self._pair.applied.clone())
            finally:
                sys.excepthook = previous_hook
        except Exception as exc:  # noqa: BLE001
            failure.append(exc)
        if failure:
            self._pair.applied = previous
            QMessageBox.warning(self, FILTER_DIALOG_TITLE, FILTER_ERROR_APPLY_FAILED)
            return False
        return True

    def _on_ok(self) -> None:
        if self._apply_and_emit(close=True):
            self.accept()

    def _on_apply(self) -> None:
        self._apply_and_emit(close=False)

    def _on_cancel(self) -> None:
        self.reject()

    def reject(self) -> None:  # also used by Esc and closeEvent
        self._pair.cancel()
        self._bind_edited()
        super().reject()
