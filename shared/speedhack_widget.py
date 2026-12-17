"""Speed multiplier dropdown shown next to each tool's Toggle Speedhack button."""
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QHBoxLayout, QSizePolicy

from speedhack_setting import PRESETS, get_multiplier, set_multiplier
from teleport_mode_widget import ArrowComboBox


def _label(name: str, value: int) -> str:
    return f"{name} ({value})"


class SpeedhackMultiplierCombo(ArrowComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(110)
        self.setToolTip(
            "Speedhack multiplier. The number in brackets is the value written to the game\n"
            "(400 = 5x). Applies within a second, even while speedhack is on."
        )
        for name, value in PRESETS:
            self.addItem(_label(name, value), value)
        self.activated.connect(self._on_picked)
        self._sync(force=True)

        # Pick up changes made in another tool.
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._sync)
        self._timer.start(1000)

    def _on_picked(self, index: int):
        value = self.itemData(index)
        if value is not None:
            set_multiplier(value)
            print(f"[Speedhack] multiplier {_label(dict((v, n) for n, v in PRESETS)[value], value)}.")

    def _sync(self, force: bool = False):
        if not force and self.view().isVisible():
            return  # don't change it while the list is open
        index = self.findData(get_multiplier())
        if index >= 0 and index != self.currentIndex():
            self.blockSignals(True)
            self.setCurrentIndex(index)
            self.blockSignals(False)


def make_speedhack_row(button) -> QHBoxLayout:
    row = QHBoxLayout()
    row.addWidget(button, 1)
    row.addWidget(SpeedhackMultiplierCombo())
    return row
