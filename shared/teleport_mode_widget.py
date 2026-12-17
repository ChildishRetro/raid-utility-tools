"""Teleport Mode group for each tool's Utility tab. Settings live in teleport_mode.json."""
import re

from PyQt6.QtCore import QPointF, Qt, QTimer
from PyQt6.QtGui import QPainter, QPalette, QPolygonF
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QGroupBox, QHBoxLayout, QLabel, QSizePolicy, QSpinBox, QVBoxLayout,
)

from teleport_mode import PRESETS, load_settings, save_settings


class ArrowComboBox(QComboBox):
    """QComboBox that paints its own arrow when the theme hides it."""

    _HIDDEN_ARROW = re.compile(r"QComboBox::drop-down\s*\{[^}]*border\s*:\s*none", re.I)

    def _needs_arrow(self) -> bool:
        sheet = self.window().styleSheet()
        return bool(self._HIDDEN_ARROW.search(sheet)) and "down-arrow" not in sheet

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._needs_arrow():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.palette().color(QPalette.ColorRole.Text))
        cx, cy = self.width() - 14, self.height() / 2
        painter.drawPolygon(QPolygonF([
            QPointF(cx - 5, cy - 2.5), QPointF(cx + 5, cy - 2.5), QPointF(cx, cy + 3.5),
        ]))
        painter.end()


def _label(name: str, distance: int) -> str:
    return f"{name} (one hop)" if distance == 0 else f"{name} ({distance})"


class TeleportModeGroup(QGroupBox):
    def __init__(self, parent=None):
        super().__init__("Teleport Mode", parent)
        layout = QVBoxLayout(self)

        step_row = QHBoxLayout()
        step_row.addWidget(QLabel("Step:"))

        self.combo = ArrowComboBox()
        self.combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.combo.setToolTip(
            "Pick a step distance.\n"
            "0 = one direct hop. Smaller steps = fewer rubberbands, slower.\n"
            "Teleports under ~2000 units are always one hop."
        )
        for name, distance in PRESETS.items():
            self.combo.addItem(_label(name, distance), (name, distance))
        self.combo.activated.connect(self._on_picked)
        step_row.addWidget(self.combo)
        layout.addLayout(step_row)

        timeout_row = QHBoxLayout()
        timeout_row.addWidget(QLabel("Give up after:"))
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(3, 120)
        self.timeout_spin.setSuffix(" s")
        self.timeout_spin.setToolTip("Abandon a teleport that keeps snapping back after this long.")
        self.timeout_spin.valueChanged.connect(self._on_timeout)
        timeout_row.addWidget(self.timeout_spin)
        timeout_row.addStretch()
        layout.addLayout(timeout_row)

        self.retry_check = QCheckBox("Retry failed teleports")
        font = self.retry_check.font()
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() + 2)
        self.retry_check.setFont(font)
        self.retry_check.setMinimumHeight(34)
        self.retry_check.setToolTip(
            "Off: a teleport that gets snapped back is dropped, and nothing moves you again\n"
            "until you press a teleport yourself. On: it keeps retrying (smaller hops)\n"
            "until it lands or the give-up time passes."
        )
        self.retry_check.toggled.connect(self._on_retry)
        layout.addWidget(self.retry_check)

        self.retry_state = QLabel()
        state_font = self.retry_state.font()
        state_font.setBold(True)
        self.retry_state.setFont(state_font)
        layout.addWidget(self.retry_state)

        self.status = QLabel()
        layout.addWidget(self.status)

        self._shown = None
        self._sync_from_file(force=True)

        # Pick up changes made in another tool or the panel.
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._sync_from_file)
        self._timer.start(1000)

    def _apply(self, name: str, distance: int):
        s = load_settings()
        s.update(mode=name, distance=int(distance))
        save_settings(s)
        self._sync_from_file(force=True)
        print(f"[Teleport Mode] {name} (step {distance}).")

    def _on_picked(self, index: int):
        data = self.combo.itemData(index)
        if data:
            self._apply(*data)

    def _on_timeout(self, value: int):
        s = load_settings()
        if int(s["timeout_seconds"]) != value:
            s["timeout_seconds"] = value
            save_settings(s)

    def _show_retry_state(self, on: bool):
        if on:
            self.retry_state.setText("Retry is ON: failed teleports keep trying")
            self.retry_state.setStyleSheet("color: #ffb347;")
        else:
            self.retry_state.setText("Retry is OFF: a failed teleport is dropped")
            self.retry_state.setStyleSheet("color: #5fd38d;")

    def _on_retry(self, checked: bool):
        self._show_retry_state(checked)
        s = load_settings()
        if s["retry"] != checked:
            s["retry"] = checked
            save_settings(s)
            print(f"[Teleport Mode] Retry failed teleports: {'on' if checked else 'off'}.")

    def _sync_from_file(self, force: bool = False):
        # Don't overwrite what the user is in the middle of picking.
        if not force and self.combo.view().isVisible():
            return

        s = load_settings()
        key = (s["mode"], s["distance"], int(s["timeout_seconds"]), s["retry"])
        if key == self._shown and not force:
            return
        self._shown = key

        self.combo.blockSignals(True)
        index = next((i for i in range(self.combo.count())
                      if self.combo.itemData(i) == (s["mode"], s["distance"])), -1)
        self.combo.setCurrentIndex(index)
        self.combo.blockSignals(False)

        self.timeout_spin.blockSignals(True)
        self.timeout_spin.setValue(int(s["timeout_seconds"]))
        self.timeout_spin.blockSignals(False)

        self.retry_check.blockSignals(True)
        self.retry_check.setChecked(s["retry"])
        self.retry_check.blockSignals(False)
        self._show_retry_state(s["retry"])

        hop = "one direct hop" if s["distance"] == 0 else f"hops of up to {s['distance']}"
        self.status.setText(f"Current: {hop}")
