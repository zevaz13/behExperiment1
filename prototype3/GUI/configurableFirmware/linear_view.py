"""Sub-mode B (Linear) views: config screen + experiment (session) screen.

Config screen: a ParamForm pre-filled from the firmware's GET response, with
Load/Save JSON buttons (edit the form directly = "configure"; Load = "load
experimental setup") and a Start button. Session screen: progress bar,
trial/total label, config summary, and (only if hue was enabled) a growing
cumulative R/G/B time-series plot plus a mean-per-step plot, with all frames
logged to a .txt file while hue is active.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Signal
from pyqtgraph import PlotWidget, mkPen

from config_io import load_config, save_config
from figure_export import save_plot_widgets
from param_form import ParamForm, PhaseDiagram, SavingSection, done_icon, format_led_assignments
from protocol import FRAME_FIELDS, parse_frame
from run_export import build_metadata, save_metadata
from serial_link import SerialLink

LINEAR_PARAM_KEYS = [
    "freq", "trialLength", "interTrialWait", "steps",
    "nBaselinesStart", "nBaselinesEnd",
    "LEDA", "maxA", "minA",
    "bgStim1Led", "bgStim1Int", "bgStim2Led", "bgStim2Int",
    "ref1Led", "ref1Int", "ref2Led", "ref2Int", "ref3Led", "ref3Int",
    "baselineLed1", "baselineLed1Val", "baselineLed2", "baselineLed2Val",
    "baselineLed3", "baselineLed3Val",
    "hue",
]

_RGB_PENS = {"Red": mkPen("#f70404"), "Green": mkPen("#b1ff01"), "Blue": mkPen("#0493ff")}

_CONFIG_PREFIX = "linearParamConfig"


def _is_baseline_trial(trial: int) -> bool:
    return trial >= 1001


# ---------------------------------------------------------------------------
# LinearConfigPage
# ---------------------------------------------------------------------------

class LinearConfigPage(QWidget):
    """Load-or-configure screen for Linear mode."""

    start_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._configured = False
        self._baseline: dict[str, str] = {}

        self._form = ParamForm(LINEAR_PARAM_KEYS)
        self._diagram = PhaseDiagram(self._form)

        # Data saving is opt-in: hue can be on just to watch the live plots
        # without necessarily wanting a file written every session.
        self._saving = SavingSection("linear")
        self._form._widgets["hue"].toggled.connect(self._saving.set_hue_enabled)

        load_btn = QPushButton("Load config...")
        load_btn.clicked.connect(self._on_load)
        save_btn = QPushButton("Save config...")
        save_btn.clicked.connect(self._on_save)
        start_btn = QPushButton("Start")
        start_btn.clicked.connect(self.start_requested)
        back_btn = QPushButton("Back to mode selection")
        back_btn.clicked.connect(self.back_requested)

        btn_row = QHBoxLayout()
        btn_row.addWidget(load_btn)
        btn_row.addWidget(save_btn)
        btn_row.addWidget(start_btn)
        btn_row.addWidget(back_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Linear mode configuration"))
        layout.addWidget(self._form)
        layout.addWidget(self._diagram)
        layout.addWidget(self._saving)
        layout.addLayout(btn_row)

    def forget_session(self) -> None:
        """Next setup() repopulates the form from the firmware defaults."""
        self._configured = False

    def setup(self, settings: dict[str, str]) -> None:
        self._baseline = settings
        self._saving.reset()
        if not self._configured:
            self._form.set_values(settings)
            self._configured = True
        self._saving.set_hue_enabled(bool(self._form.values().get("hue")))

    def _on_load(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Linear config", "", f"Linear config ({_CONFIG_PREFIX}*.json)"
        )
        if not path:
            return
        if not Path(path).name.startswith(_CONFIG_PREFIX):
            QMessageBox.warning(self, "Wrong config file", f"Please select a {_CONFIG_PREFIX}*.json file.")
            return
        self._form.set_values({k: str(v) for k, v in load_config(Path(path)).items()})

    def _on_save(self) -> None:
        default_name = f"{_CONFIG_PREFIX}_{datetime.now():%Y%m%d_%H%M%S}.json"
        path, _ = QFileDialog.getSaveFileName(self, "Save Linear config", default_name, "JSON files (*.json)")
        if path:
            save_config(Path(path), self._form.values())

    def changed_values(self) -> dict[str, int | str]:
        return self._form.changed_values(self._baseline)

    def full_settings(self) -> dict[str, str]:
        changed = {k: str(v) for k, v in self.changed_values().items()}
        return {**self._baseline, **changed}

    def hue_log_path(self) -> Path | None:
        return self._saving.hue_log_path()

    def experiment_name(self) -> str:
        return self._saving.experiment_name()

    def detach(self) -> None:
        pass  # nothing attached to a link — config screen only reads GET once at setup()


# ---------------------------------------------------------------------------
# LinearSessionPage
# ---------------------------------------------------------------------------

class LinearSessionPage(QWidget):
    """Progress bar, config summary, and conditional hue plots for a Linear run.

    Custom mode reuses this page by overriding `_MODE`, `_experimental_trials()`
    and `_summary()`.
    """

    back_requested = Signal()
    _MODE = "linear"

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._link: SerialLink | None = None
        self._settings: dict[str, str] = {}
        self._hue_enabled = False
        self._log_file = None

        self._total_trials = 0
        self._n_start = 0
        self._n_end = 0
        self._n_exp = 0
        self._seen_trials: set[int] = set()
        self._last_trial: int | None = None
        self._trial_hue_samples: list[tuple[int, int, int]] = []
        self._mean_point_open = False

        self._cum_x: list[int] = []
        self._cum: dict[str, list[int]] = {"Red": [], "Green": [], "Blue": []}
        self._mean_x: list[int] = []
        self._mean: dict[str, list[float]] = {"Red": [], "Green": [], "Blue": []}

        self._params_label = QLabel("")
        self._params_label.setWordWrap(True)
        self._status_label = QLabel("Not started")
        self._done_icon = done_icon()
        self._rep_label = QLabel("Trial 0 / 0")
        self._progress = QProgressBar()

        stop_btn = QPushButton("Stop")
        stop_btn.clicked.connect(self._stop)
        self._save_figure_btn = QPushButton("Save figure...")
        self._save_figure_btn.clicked.connect(self._on_save_figure)
        self._save_figure_btn.setVisible(False)
        back_btn = QPushButton("Back to mode selection")
        back_btn.clicked.connect(self.back_requested)
        btn_row = QHBoxLayout()
        btn_row.addWidget(stop_btn)
        btn_row.addWidget(self._save_figure_btn)
        btn_row.addWidget(back_btn)

        self._cum_plot = PlotWidget()
        self._cum_plot.setBackground("k")
        self._cum_plot.setTitle("Hue — cumulative (per frame)")
        self._cum_curves = {c: self._cum_plot.plot([], [], pen=_RGB_PENS[c]) for c in ("Red", "Green", "Blue")}

        self._mean_plot = PlotWidget()
        self._mean_plot.setBackground("k")
        self._mean_plot.setTitle("Hue — mean per step")
        self._mean_curves = {
            c: self._mean_plot.plot([], [], pen=_RGB_PENS[c], symbol="o") for c in ("Red", "Green", "Blue")
        }

        self._hue_widget = QWidget()
        hue_row = QHBoxLayout(self._hue_widget)
        hue_row.addWidget(self._cum_plot)
        hue_row.addWidget(self._mean_plot)
        self._hue_widget.setVisible(False)

        layout = QVBoxLayout(self)
        layout.addWidget(self._params_label)
        layout.addLayout(btn_row)
        status_row = QHBoxLayout()
        status_row.addWidget(self._done_icon)
        status_row.addWidget(self._status_label, stretch=1)
        layout.addLayout(status_row)
        layout.addWidget(self._rep_label)
        layout.addWidget(self._progress)
        layout.addWidget(self._hue_widget, stretch=1)

    def start_session(
        self, link: SerialLink, settings: dict[str, str], hue_log_path: Path | None, experiment_name: str = ""
    ) -> None:
        self.detach()
        self._link = link
        self._link.line_received.connect(self._on_line)
        self._settings = settings
        self._hue_enabled = str(settings.get("hue", "0")) in ("1", "True", "true")

        self._log_file = None
        if hue_log_path is not None:
            self._log_file = hue_log_path.open("w")
            self._log_file.write(" ".join(FRAME_FIELDS) + "\n")
            # Sidecar metadata (same filename stem) links the .txt data to its config.
            save_metadata(hue_log_path.with_suffix(".json"), build_metadata(self._MODE, settings, experiment_name))

        n_start = int(settings.get("nBaselinesStart", 0))
        n_end = int(settings.get("nBaselinesEnd", 0))
        n_exp = self._experimental_trials(settings)
        self._n_start = n_start
        self._n_end = n_end
        self._n_exp = n_exp
        self._total_trials = n_start + n_exp + n_end
        self._seen_trials = set()
        self._last_trial = None
        self._trial_hue_samples = []
        self._mean_point_open = False
        self._cum_x = []
        self._cum = {"Red": [], "Green": [], "Blue": []}
        self._mean_x = []
        self._mean = {"Red": [], "Green": [], "Blue": []}
        for curve in {**self._cum_curves, **self._mean_curves}.values():
            curve.setData([], [])
        self._apply_mean_axis()

        self._progress.setRange(0, self._total_trials)
        self._progress.setValue(0)
        self._rep_label.setText(f"Trial 0 / {self._total_trials}")
        self._status_label.setText("Running...")
        self._done_icon.setVisible(False)

        self._params_label.setText(self._summary(settings))
        self._hue_widget.setVisible(self._hue_enabled)
        self._save_figure_btn.setVisible(self._hue_enabled)

    def _experimental_trials(self, settings: dict[str, str]) -> int:
        return int(settings.get("steps", 10))

    def _summary(self, settings: dict[str, str]) -> str:
        led_a = settings.get("LEDA", "NONE")
        return (
            f"LINEAR | freq={settings.get('freq', '?')}Hz | "
            f"LEDA ({led_a}) [{settings.get('minA', '?')}-{settings.get('maxA', '?')}] | "
            f"steps={self._n_exp} | baselines {self._n_start}/{self._n_end} | "
            f"hue={'on' if self._hue_enabled else 'off'} | "
            f"{format_led_assignments(settings)}"
        )

    def detach(self) -> None:
        """Disconnect from the link and close the hue log so a hidden page is inert."""
        if self._link is not None:
            try:
                self._link.line_received.disconnect(self._on_line)
            except (RuntimeError, TypeError):
                pass
            self._link = None
        if self._log_file is not None:
            self._log_file.close()
            self._log_file = None

    def set_status(self, text: str) -> None:
        self._status_label.setText(text)

    def _stop(self) -> None:
        if self._link is not None:
            self._link.send("STOP")
        self._status_label.setText("Stopped")

    def _on_save_figure(self) -> None:
        default_name = f"{self._MODE}_figure_{datetime.now():%Y%m%d_%H%M%S}.png"
        save_plot_widgets(self, {"hue_cumulative": self._cum_plot, "hue_mean": self._mean_plot}, default_name)

    def _mean_x_for(self, trial: int) -> int:
        """Map a trial number to its x-slot on the mean-per-step plot.

        Experimental steps keep their number (1..N). Baselines get their own
        slots outside that range: start baselines sit at -n_start..-1 (left of
        step 1), end baselines at N+1..N+n_end (right of step N).
        """
        if not _is_baseline_trial(trial):
            return trial
        idx = trial - 1001  # 0-based order across start-then-end baselines
        if idx < self._n_start:
            return idx - self._n_start
        return self._n_exp + 1 + (idx - self._n_start)

    def _apply_mean_axis(self) -> None:
        """Label baseline slots B1, B2, ... (globally, start then end) and the
        experimental steps with their numbers (a capped subset when many)."""
        ticks = [(i - self._n_start, f"B{i + 1}") for i in range(self._n_start)]
        n = self._n_exp
        stride = max(1, n // 12)
        ticks += [(i, str(i)) for i in range(1, n + 1, stride)]
        ticks += [(n + 1 + e, f"B{self._n_start + e + 1}") for e in range(self._n_end)]
        self._mean_plot.getAxis("bottom").setTicks([ticks])

    def _update_mean_point(self) -> None:
        """Draw/refresh the current trial's mean point live, so the last trial
        (including an end baseline) is plotted without waiting for a next trial
        or a Stop. Opens the point on the trial's first hue sample and updates
        it in place as more samples arrive."""
        n = len(self._trial_hue_samples)
        if n == 0 or self._last_trial is None:
            return
        rs, gs, bs = (sum(v) / n for v in zip(*self._trial_hue_samples))
        if not self._mean_point_open:
            self._mean_x.append(self._mean_x_for(self._last_trial))
            for name, val in (("Red", rs), ("Green", gs), ("Blue", bs)):
                self._mean[name].append(val)
            self._mean_point_open = True
        else:
            for name, val in (("Red", rs), ("Green", gs), ("Blue", bs)):
                self._mean[name][-1] = val
        for name in ("Red", "Green", "Blue"):
            self._mean_curves[name].setData(self._mean_x, self._mean[name])

    def _on_line(self, line: str) -> None:
        if line.startswith("ERR "):
            self._status_label.setText(line)
            return
        if line == "DONE":
            self._progress.setValue(self._total_trials)
            self._rep_label.setText(f"Trial {self._total_trials} / {self._total_trials}")
            self._status_label.setText("Experiment complete")
            self._done_icon.setVisible(True)
            return
        frame = parse_frame(line)
        if frame is None:
            return

        trial = frame["TrialNumber"]
        if trial != self._last_trial:
            self._last_trial = trial
            self._trial_hue_samples = []
            self._mean_point_open = False
        self._seen_trials.add(trial)
        completed = min(len(self._seen_trials), self._total_trials)
        self._progress.setValue(completed)
        self._rep_label.setText(f"Trial {completed} / {self._total_trials}")

        if not self._hue_enabled:
            return

        if frame["HUE_R"] != -99:
            idx = len(self._cum_x)
            self._cum_x.append(idx)
            for name in ("Red", "Green", "Blue"):
                self._cum[name].append(frame[f"HUE_{name[0]}"])
                self._cum_curves[name].setData(self._cum_x, self._cum[name])
            self._trial_hue_samples.append((frame["HUE_R"], frame["HUE_G"], frame["HUE_B"]))
            self._update_mean_point()

        if self._log_file is not None:
            self._log_file.write(" ".join(str(frame[f]) for f in FRAME_FIELDS) + "\n")
            self._log_file.flush()
