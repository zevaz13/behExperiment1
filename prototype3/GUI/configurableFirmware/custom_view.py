"""Custom mode views: config screen with a stimulus table + session screen.

Each table row is one stimulus: an intensity (0-4095) for every LED. The rows
flicker against the reference in table order, each repeated `stimReps` times
back-to-back. Rows travel to the firmware as ordinary SET params:
`nStims <n>` plus `stim<N> "R Y G B C"`, so the changed-values diff, config
JSON and run metadata treat them like any other param.

The session screen is Linear's, with the trial total and summary adapted.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config_io import load_config, save_config
from linear_view import LinearSessionPage
from param_form import LED_COLORS, ParamForm, SavingSection, format_led_assignments

CUSTOM_PARAM_KEYS = [
    "freq", "trialLength", "interTrialWait", "stimReps",
    "nBaselinesStart", "nBaselinesEnd",
    "ref1Led", "ref1Int", "ref2Led", "ref2Int", "ref3Led", "ref3Int",
    "baselineLed1", "baselineLed1Val", "baselineLed2", "baselineLed2Val",
    "baselineLed3", "baselineLed3Val",
    "hue",
]

# Column order matches the firmware's stim<N> value order and LedId enum.
STIM_LEDS = ("RED", "YELLOW", "GREEN", "BLUE", "CYAN")
MAX_STIMS = 50

_CONFIG_PREFIX = "customParamConfig"


# ---------------------------------------------------------------------------
# StimTable
# ---------------------------------------------------------------------------

class StimTable(QWidget):
    """Editable stimulus table: one row per stimulus, one spinbox per LED."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._table = QTableWidget(0, len(STIM_LEDS))
        for col, led in enumerate(STIM_LEDS):
            item = QTableWidgetItem(led)
            item.setForeground(QColor(LED_COLORS[led]))
            self._table.setHorizontalHeaderItem(col, item)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        self._add_btn = QPushButton("Add row")
        self._add_btn.clicked.connect(lambda: self.add_row())
        self._remove_btn = QPushButton("Remove last row")
        self._remove_btn.clicked.connect(self.remove_row)
        btn_row = QHBoxLayout()
        btn_row.addWidget(self._add_btn)
        btn_row.addWidget(self._remove_btn)
        btn_row.addStretch()

        box = QGroupBox(f"Stimuli (max {MAX_STIMS}, presented top to bottom)")
        box_col = QVBoxLayout(box)
        box_col.addWidget(self._table)
        box_col.addLayout(btn_row)
        layout = QVBoxLayout(self)
        layout.addWidget(box)
        self._update_buttons()

    def row_count(self) -> int:
        return self._table.rowCount()

    def add_row(self, values: list[int] | None = None) -> None:
        if self.row_count() >= MAX_STIMS:
            return
        row = self.row_count()
        self._table.insertRow(row)
        for col in range(len(STIM_LEDS)):
            spin = QSpinBox()
            spin.setRange(0, 4095)
            if values is not None:
                spin.setValue(values[col])
            self._table.setCellWidget(row, col, spin)
        self._update_buttons()

    def remove_row(self) -> None:
        if self.row_count() > 0:
            self._table.removeRow(self.row_count() - 1)
        self._update_buttons()

    def _update_buttons(self) -> None:
        self._add_btn.setEnabled(self.row_count() < MAX_STIMS)
        self._remove_btn.setEnabled(self.row_count() > 0)

    def rows(self) -> list[list[int]]:
        return [
            [self._table.cellWidget(r, c).value() for c in range(len(STIM_LEDS))]
            for r in range(self.row_count())
        ]

    def values(self) -> dict[str, int | str]:
        """`nStims` plus one `stim<N>` "R Y G B C" string per row (firmware format)."""
        result: dict[str, int | str] = {"nStims": self.row_count()}
        for i, row in enumerate(self.rows(), start=1):
            result[f"stim{i}"] = " ".join(str(v) for v in row)
        return result

    def set_values(self, values: dict[str, str]) -> None:
        """Rebuilds the table from a GET-response or config-file style dict."""
        self._table.setRowCount(0)
        for i in range(1, int(values.get("nStims", 0)) + 1):
            self.add_row([int(v) for v in str(values[f"stim{i}"]).split()])
        self._update_buttons()


# ---------------------------------------------------------------------------
# CustomConfigPage
# ---------------------------------------------------------------------------

class CustomConfigPage(QWidget):
    """Load-or-configure screen for Custom mode."""

    start_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._configured = False
        self._baseline: dict[str, str] = {}

        self._form = ParamForm(CUSTOM_PARAM_KEYS)
        self._table = StimTable()

        self._saving = SavingSection("custom")
        self._form._widgets["hue"].toggled.connect(self._saving.set_hue_enabled)

        load_btn = QPushButton("Load config...")
        load_btn.clicked.connect(self._on_load)
        save_btn = QPushButton("Save config...")
        save_btn.clicked.connect(self._on_save)
        start_btn = QPushButton("Start")
        start_btn.clicked.connect(self._on_start)
        back_btn = QPushButton("Back to mode selection")
        back_btn.clicked.connect(self.back_requested)

        btn_row = QHBoxLayout()
        btn_row.addWidget(load_btn)
        btn_row.addWidget(save_btn)
        btn_row.addWidget(start_btn)
        btn_row.addWidget(back_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Custom mode configuration"))
        layout.addWidget(self._form)
        layout.addWidget(self._table, stretch=1)
        layout.addWidget(self._saving)
        layout.addLayout(btn_row)

    def forget_session(self) -> None:
        """Next setup() repopulates the form and table from the firmware defaults."""
        self._configured = False

    def setup(self, settings: dict[str, str]) -> None:
        self._baseline = settings
        self._saving.reset()
        if not self._configured:
            self._set_values(settings)
            self._configured = True
        self._saving.set_hue_enabled(bool(self._form.values().get("hue")))

    def _set_values(self, values: dict[str, str]) -> None:
        self._form.set_values(values)
        self._table.set_values(values)

    def _values(self) -> dict[str, int | str]:
        return {**self._form.values(), **self._table.values()}

    def _on_start(self) -> None:
        if self._table.row_count() == 0:
            QMessageBox.warning(self, "No stimuli", "Add at least one stimulus row before starting.")
            return
        self.start_requested.emit()

    def _on_load(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Custom config", "", f"Custom config ({_CONFIG_PREFIX}*.json)"
        )
        if not path:
            return
        if not Path(path).name.startswith(_CONFIG_PREFIX):
            QMessageBox.warning(self, "Wrong config file", f"Please select a {_CONFIG_PREFIX}*.json file.")
            return
        self._set_values({k: str(v) for k, v in load_config(Path(path)).items()})

    def _on_save(self) -> None:
        default_name = f"{_CONFIG_PREFIX}_{datetime.now():%Y%m%d_%H%M%S}.json"
        path, _ = QFileDialog.getSaveFileName(self, "Save Custom config", default_name, "JSON files (*.json)")
        if path:
            save_config(Path(path), self._values())

    def changed_values(self) -> dict[str, int | str]:
        return {k: v for k, v in self._values().items() if str(v) != str(self._baseline.get(k, ""))}

    def full_settings(self) -> dict[str, str]:
        """Baseline GET plus the current values. Table params are replaced as a
        whole, so rows the firmware still holds past the new nStims don't linger."""
        base = {k: v for k, v in self._baseline.items() if not k.startswith("stim")}
        return {**base, **{k: str(v) for k, v in self._values().items()}}

    def hue_log_path(self) -> Path | None:
        return self._saving.hue_log_path()

    def experiment_name(self) -> str:
        return self._saving.experiment_name()

    def detach(self) -> None:
        pass  # nothing attached to a link — config screen only reads GET once at setup()


# ---------------------------------------------------------------------------
# CustomSessionPage
# ---------------------------------------------------------------------------

class CustomSessionPage(LinearSessionPage):
    """Linear's session screen; trials = rows x repetitions."""

    _MODE = "custom"

    def _experimental_trials(self, settings: dict[str, str]) -> int:
        return int(settings.get("nStims", 0)) * int(settings.get("stimReps", 1))

    def _summary(self, settings: dict[str, str]) -> str:
        return (
            f"CUSTOM | freq={settings.get('freq', '?')}Hz | "
            f"{settings.get('nStims', '?')} stimuli x {settings.get('stimReps', '?')} reps | "
            f"baselines {self._n_start}/{self._n_end} | "
            f"hue={'on' if self._hue_enabled else 'off'} | "
            f"{format_led_assignments(settings)}"
        )
