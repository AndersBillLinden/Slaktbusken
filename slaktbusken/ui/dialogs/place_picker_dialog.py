"""Dialog for setting place coordinates by map click or geocoding.

Given one or more places tied to a person (typically birth and death
locations), this dialog lets the user assign coordinates to each by either
clicking on an interactive Leaflet map or searching for the place by name via
OpenStreetMap's Nominatim geocoder. It reuses the QWebChannel bridge pattern
from :mod:`slaktbusken.ui.dialogs.map_dialog` and the paste-friendly
:class:`CoordinateSpinBox` from the place editor.

All UI text is in Swedish.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from slaktbusken.services.geocoding_service import GeocodingError, geocode
from slaktbusken.services.map_data_service import PlaceTarget
from slaktbusken.ui.widgets.coordinate_spin_box import CoordinateSpinBox

logger = logging.getLogger(__name__)

_TEMPLATE_PATH = (
    Path(__file__).resolve().parent.parent / "static" / "map_picker_template.html"
)


@dataclass
class _WorkingCoord:
    """Mutable per-target coordinate state edited within the dialog."""

    label: str
    place_id: str
    place_name: str
    latitude: Optional[float]
    longitude: Optional[float]


class PickerBridge(QObject):
    """Bridge exposed to the map JavaScript for reporting clicked points."""

    point_picked = Signal(float, float)

    @Slot(float, float)
    def pointPicked(self, lat: float, lng: float) -> None:
        """Called from JavaScript when the user clicks the map."""
        self.point_picked.emit(lat, lng)


class PlacePickerDialog(QDialog):
    """Modal dialog to set coordinates for a set of places.

    Args:
        targets: The places to edit, each with a descriptive label.
        title: Window title.
        parent: Optional parent widget.
    """

    def __init__(
        self,
        targets: list[PlaceTarget],
        title: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(1000, 700)
        self.setModal(True)

        # Build mutable working copies so edits are only committed on Spara.
        self._working: list[_WorkingCoord] = [
            _WorkingCoord(
                label=t.label,
                place_id=t.place.id,
                place_name=t.place.name,
                latitude=t.place.latitude,
                longitude=t.place.longitude,
            )
            for t in targets
        ]
        self._targets = targets
        self._active_index = 0
        self._map_ready = False
        self._updating = False  # guards against spinbox<->state feedback loops
        self._geocode_results: list = []

        self._build_ui()
        self._connect_signals()

        # Load the active target into the form and start the map.
        self._load_active_into_form()
        self._load_active_search_query()
        self._load_map()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)

        # --- Left control panel ---
        left = QVBoxLayout()
        left_panel = QWidget()
        left_panel.setLayout(left)
        left_panel.setFixedWidth(340)

        # Target selector
        left.addWidget(QLabel("Ort att placera:"))
        self._target_combo = QComboBox()
        for wc in self._working:
            self._target_combo.addItem(f"{wc.label}: {wc.place_name}")
        left.addWidget(self._target_combo)

        # Geocoding search
        search_group = QGroupBox("Sök plats (OpenStreetMap)")
        search_layout = QVBoxLayout(search_group)
        search_row = QHBoxLayout()
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("T.ex. Ljusdal socken")
        self._search_button = QPushButton("Sök")
        search_row.addWidget(self._search_input)
        search_row.addWidget(self._search_button)
        search_layout.addLayout(search_row)
        self._results_list = QListWidget()
        self._results_list.setMaximumHeight(160)
        search_layout.addWidget(self._results_list)
        self._search_status = QLabel("")
        self._search_status.setWordWrap(True)
        self._search_status.setStyleSheet("color: #666;")
        search_layout.addWidget(self._search_status)
        left.addWidget(search_group)

        # Manual coordinate entry
        coord_group = QGroupBox("Koordinater")
        coord_layout = QVBoxLayout(coord_group)
        self._coords_check = QCheckBox("Ange koordinater")
        coord_layout.addWidget(self._coords_check)
        form = QFormLayout()
        self._lat_spin = CoordinateSpinBox()
        self._lat_spin.setMinimum(-90.0)
        self._lat_spin.setMaximum(90.0)
        self._lat_spin.setDecimals(6)
        self._lng_spin = CoordinateSpinBox()
        self._lng_spin.setMinimum(-180.0)
        self._lng_spin.setMaximum(180.0)
        self._lng_spin.setDecimals(6)
        form.addRow("Latitud:", self._lat_spin)
        form.addRow("Longitud:", self._lng_spin)
        coord_layout.addLayout(form)
        left.addWidget(coord_group)

        left.addStretch()

        # Buttons
        self._button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self._button_box.button(QDialogButtonBox.StandardButton.Save).setText("Spara")
        self._button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("Avbryt")
        left.addWidget(self._button_box)

        root.addWidget(left_panel)

        # --- Right: interactive map ---
        self._web_view = QWebEngineView(self)
        root.addWidget(self._web_view, stretch=1)

        # Bridge / channel
        self._bridge = PickerBridge(self)
        channel = QWebChannel(self._web_view.page())
        channel.registerObject("bridge", self._bridge)
        self._web_view.page().setWebChannel(channel)

    def _connect_signals(self) -> None:
        self._target_combo.currentIndexChanged.connect(self._on_target_changed)
        self._search_button.clicked.connect(self._on_search)
        self._search_input.returnPressed.connect(self._on_search)
        self._results_list.itemDoubleClicked.connect(self._on_result_activated)
        self._results_list.itemClicked.connect(self._on_result_activated)
        self._coords_check.toggled.connect(self._on_coords_toggled)
        self._lat_spin.valueChanged.connect(self._on_spin_changed)
        self._lng_spin.valueChanged.connect(self._on_spin_changed)
        self._bridge.point_picked.connect(self._on_map_point_picked)
        self._button_box.accepted.connect(self._on_save)
        self._button_box.rejected.connect(self.reject)
        self._web_view.loadFinished.connect(self._on_map_loaded)

    # ------------------------------------------------------------------
    # Map loading and JS interaction
    # ------------------------------------------------------------------

    def _load_map(self) -> None:
        html = _TEMPLATE_PATH.read_text(encoding="utf-8")
        place_data = [
            {
                "label": f"{wc.label}: {wc.place_name}",
                "latitude": wc.latitude,
                "longitude": wc.longitude,
            }
            for wc in self._working
        ]
        html = html.replace("$$PLACE_DATA$$", json.dumps(place_data, ensure_ascii=False))
        self._web_view.setHtml(html, QUrl("qrc:/"))

    def _on_map_loaded(self, ok: bool) -> None:
        self._map_ready = bool(ok)
        if self._map_ready:
            self._run_js(f"window.setActiveIndex({self._active_index});")

    def _run_js(self, script: str) -> None:
        if self._map_ready:
            self._web_view.page().runJavaScript(script)

    def _push_active_coord_to_map(self) -> None:
        wc = self._working[self._active_index]
        if wc.latitude is not None and wc.longitude is not None:
            self._run_js(
                f"window.setPlaceCoord({self._active_index}, "
                f"{wc.latitude!r}, {wc.longitude!r});"
            )

    # ------------------------------------------------------------------
    # Form <-> working state
    # ------------------------------------------------------------------

    def _load_active_into_form(self) -> None:
        """Populate the coordinate widgets from the active working target."""
        wc = self._working[self._active_index]
        self._updating = True
        try:
            has_coords = wc.latitude is not None and wc.longitude is not None
            self._coords_check.setChecked(has_coords)
            self._lat_spin.setEnabled(has_coords)
            self._lng_spin.setEnabled(has_coords)
            self._lat_spin.setValue(wc.latitude if has_coords else 0.0)
            self._lng_spin.setValue(wc.longitude if has_coords else 0.0)
        finally:
            self._updating = False

    def _load_active_search_query(self) -> None:
        """Pre-fill the search box with the active place's name.

        This lets the user simply press "Sök" to geocode the place without
        having to type its name first.
        """
        wc = self._working[self._active_index]
        self._search_input.setText(wc.place_name)

    def _on_target_changed(self, index: int) -> None:
        if index < 0 or index >= len(self._working):
            return
        self._active_index = index
        self._results_list.clear()
        self._geocode_results = []
        self._search_status.clear()
        self._load_active_into_form()
        self._load_active_search_query()
        self._run_js(f"window.setActiveIndex({index});")

    def _on_coords_toggled(self, checked: bool) -> None:
        self._lat_spin.setEnabled(checked)
        self._lng_spin.setEnabled(checked)
        if self._updating:
            return
        wc = self._working[self._active_index]
        if checked:
            wc.latitude = self._lat_spin.value()
            wc.longitude = self._lng_spin.value()
            self._push_active_coord_to_map()
        else:
            wc.latitude = None
            wc.longitude = None

    def _on_spin_changed(self, _value: float) -> None:
        if self._updating or not self._coords_check.isChecked():
            return
        wc = self._working[self._active_index]
        wc.latitude = self._lat_spin.value()
        wc.longitude = self._lng_spin.value()
        self._push_active_coord_to_map()

    def _apply_coord_to_active(self, lat: float, lng: float) -> None:
        """Set the active target's coordinates from an external source."""
        wc = self._working[self._active_index]
        wc.latitude = lat
        wc.longitude = lng
        self._updating = True
        try:
            self._coords_check.setChecked(True)
            self._lat_spin.setEnabled(True)
            self._lng_spin.setEnabled(True)
            self._lat_spin.setValue(lat)
            self._lng_spin.setValue(lng)
        finally:
            self._updating = False
        self._push_active_coord_to_map()

    # ------------------------------------------------------------------
    # Map click
    # ------------------------------------------------------------------

    def _on_map_point_picked(self, lat: float, lng: float) -> None:
        self._apply_coord_to_active(round(lat, 6), round(lng, 6))

    # ------------------------------------------------------------------
    # Geocoding
    # ------------------------------------------------------------------

    def _on_search(self) -> None:
        query = self._search_input.text().strip()
        if not query:
            return
        self._results_list.clear()
        self._geocode_results = []
        self._search_status.setText("Söker…")
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            results = geocode(query)
        except GeocodingError as exc:
            self._search_status.setText(str(exc))
            return
        finally:
            QGuiApplication.restoreOverrideCursor()

        self._geocode_results = results
        if not results:
            self._search_status.setText("Inga träffar.")
            return
        self._search_status.setText(f"{len(results)} träff(ar). Välj en för att placera.")
        for result in results:
            item = QListWidgetItem(result.display_name)
            self._results_list.addItem(item)

    def _on_result_activated(self, item: QListWidgetItem) -> None:
        row = self._results_list.row(item)
        if row < 0 or row >= len(self._geocode_results):
            return
        result = self._geocode_results[row]
        self._apply_coord_to_active(round(result.latitude, 6), round(result.longitude, 6))

    # ------------------------------------------------------------------
    # Save
    # ------------------------------------------------------------------

    def _on_save(self) -> None:
        """Commit working coordinates back to the underlying Place objects."""
        for target, wc in zip(self._targets, self._working):
            target.place.latitude = wc.latitude
            target.place.longitude = wc.longitude
            logger.info(
                "Koordinater satta för plats %s (%s): %s, %s",
                target.place.id,
                target.place.name,
                wc.latitude,
                wc.longitude,
            )
        self.accept()
