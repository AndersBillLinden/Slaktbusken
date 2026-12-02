"""A combo box that filters its entries while the user types.

Used where a long list of people or profiles has to be searched, for example
the profile choices of a DNA match.
"""

from __future__ import annotations

from typing import Callable, Iterable, Optional, TypeVar

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFocusEvent, QKeyEvent
from PySide6.QtWidgets import QComboBox, QCompleter, QWidget

from slaktbusken.services.residence_query import swedish_sort_key

T = TypeVar("T")


def sort_by_display_text(
    items: Iterable[T],
    text_of: Callable[[T], str],
    id_of: Callable[[T], str],
) -> list[T]:
    """Items in Swedish order of their display text, id as tiebreak.

    Returns a new list; the input is not modified.
    """
    return sorted(items, key=lambda i: (swedish_sort_key(text_of(i)), id_of(i)))


class SearchComboBox(QComboBox):
    """An editable combo box that shows only the entries containing the typed text.

    The match is case-insensitive and looks anywhere in the entry, so typing
    ``charlott`` finds both ``Ann-Charlotte`` and ``Charlotte``, and ``anders``
    finds both ``Per-Anders`` and ``Andersson``. What the user types never
    becomes a new entry. When the field is left, the text is resolved to an
    existing entry (an exact match, or the only entry that contains it) and
    otherwise reset to the current choice, so ``currentData()`` always agrees
    with what is displayed.

    The text is selected whenever the field gets the keyboard focus (by tab, by
    click or when a dialog opens on it), so the user can start typing a search
    at once instead of first deleting the current choice, such as the
    placeholder "— Välj profil —". Enter confirms the choice and stays in the
    field; it does not press the dialog's OK button.

    The caller decides the order of the entries and fills the box with
    ``addItem`` as for any ``QComboBox``.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)

        completer = QCompleter(self.model(), self)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        completer.setMaxVisibleItems(15)
        self.setCompleter(completer)

        line_edit = self.lineEdit()
        if line_edit is not None:
            line_edit.editingFinished.connect(self._resolve_typed_text)

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Select all the text when the box gets the keyboard focus.

        The combo box owns the focus and forwards it to its line edit, so the
        focus event arrives here rather than at the line edit.
        """
        super().focusInEvent(event)
        # The completer popup hands the focus back after a pick; the text chosen
        # there must not be selected.
        if event.reason() != Qt.FocusReason.PopupFocusReason:
            # After the click or key that gave the focus has been handled, or
            # that handling would put the cursor back and undo the selection.
            # The box is the timer's context, so the call is dropped if the box
            # is destroyed first (a dialog closed at once).
            QTimer.singleShot(0, self, self._select_all_text)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter confirms the typed choice and does not reach the dialog.

        A QComboBox passes Enter on, so in a dialog it would press the default
        button (OK) and save the form while the user is only picking an entry.
        """
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._resolve_typed_text()
            self._select_all_text()
            event.accept()
            return
        super().keyPressEvent(event)

    def _select_all_text(self) -> None:
        line_edit = self.lineEdit()
        if line_edit is not None and line_edit.hasFocus():
            line_edit.selectAll()

    def matching_indexes(self, text: str) -> list[int]:
        """Indexes of the entries whose text contains *text* (case-insensitive)."""
        needle = text.strip().casefold()
        if not needle:
            return []
        return [
            index
            for index in range(self.count())
            if needle in self.itemText(index).casefold()
        ]

    def _resolve_typed_text(self) -> None:
        """Make the typed text agree with an existing entry."""
        text = self.currentText()
        exact = self.findText(text, Qt.MatchFlag.MatchFixedString)
        if exact >= 0:
            if exact != self.currentIndex():
                self.setCurrentIndex(exact)
            return
        matches = self.matching_indexes(text)
        if len(matches) == 1:
            self.setCurrentIndex(matches[0])
            return
        self.setEditText(self.itemText(self.currentIndex()))