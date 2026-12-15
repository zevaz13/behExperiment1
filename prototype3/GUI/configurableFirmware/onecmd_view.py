"""One command mode: apply the session settings once, then send single stimuli.

Apply settings sends MODE ONECMD, a full SET of the settings and START at once
(no countdown, no baselines). Each Send command sends `STIM R Y G B C`; the
firmware plays one trial + ISI and replies DONE, which re-enables Send.
Settings stay locked while the session is armed; Stop unlocks them.

Saving: `<stem>_commands.txt` (one line per accepted STIM), `<stem>.json`
(settings metadata) and, only with hue on, `<stem>_frames.txt` (every frame).
Either ticked before Apply (written live, survives a crash) or via Save
results... after Stop (the session is kept in memory until the next Apply).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config_io import load_config, save_config
from param_form import LED_COLORS, ParamForm, SavingSection
from protocol import FRAME_FIELDS, build_mode_command, build_set_command, parse_frame
from run_export import build_metadata, save_metadata
from serial_link import SerialLink

ONECMD_PARAM_KEYS = [
    "freq", "trialLength", "interTrialWait",
    "ref1Led", "ref1Int", "ref2Led", "ref2Int", "ref3Led", "ref3Int",
    "hue",
]

# Order matches the firmware's STIM value order and LedId enum.
STIM_LEDS = ("RED", "YELLOW", "GREEN", "BLUE", "CYAN")

_CONFIG_PREFIX = "onecmdParamConfig"
_COMMAND_HEADER = "trial sent_at " + " ".join(STIM_LEDS)


class OneCmdPage(QWidget):
    """Settings group (Apply settings) above a Command group (Send command)."""

    apply_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._configured = False
        self._link: SerialLink | None = None
        self._armed = False
        self._pending: list[int] | None = None  # values of the STIM awaiting OK
        self._trial = 0
        self._commands_file = None
        self._frames_file = None
        # Current session, kept in memory for Save results...
        self._session_settings: dict[str, str] = {}
        self._command_rows: list[str] = []
        self._frame_rows: list[str] = []  # only with hue on
        self._hue = False

        # --- Settings ---
        self._form = ParamForm(ONECMD_PARAM_KEYS)
        self._saving = SavingSection("onecmd", checkbox_label="Save results to file")
        self._saving.set_hue_enabled(True)
        load_btn = QPushButton("Load config...")
        load_btn.clicked.connect(self._on_load)
        save_btn = QPushButton("Save config...")
        save_btn.clicked.connect(self._on_save)
        self._apply_btn = QPushButton("Apply settings")
        self._apply_btn.clicked.connect(self.apply_requested)
        settings_btns = QHBoxLayout()
        settings_btns.addWidget(load_btn)
        settings_btns.addWidget(save_btn)
        settings_btns.addStretch()
        settings_btns.addWidget(self._apply_btn)

        self._settings_box = QGroupBox("1. Settings (sent once per session)")
        settings_col = QVBoxLayout(self._settings_box)
        settings_col.addWidget(self._form)
        settings_col.addLayout(settings_btns)

        # --- Command ---
        self._led_spins: dict[str, QSpinBox] = {}
        led_row = QHBoxLayout()
        for led in STIM_LEDS:
            label = QLabel(led)
            label.setStyleSheet(f"color: {LED_COLORS[led]};")
            spin = QSpinBox()
            spin.setRange(0, 4095)
            self._led_spins[led] = spin
            led_row.addWidget(label)
            led_row.addWidget(spin)
        self._send_btn = QPushButton("Send command")
        self._send_btn.clicked.connect(self._on_send)
        led_row.addWidget(self._send_btn)

        self._status_label = QLabel("Apply settings first")
        self._sent_list = QListWidget()

        command_box = QGroupBox("2. Command (one stimulus per send)")
        command_col = QVBoxLayout(command_box)
        command_col.addLayout(led_row)
        command_col.addWidget(self._status_label)
        command_col.addWidget(QLabel("Sent:"))
        command_col.addWidget(self._sent_list, stretch=1)

        self._stop_btn = QPushButton("Stop")
        self._stop_btn.clicked.connect(self._on_stop)
        self._save_results_btn = QPushButton("Save results...")
        self._save_results_btn.clicked.connect(self._on_save_results)
        self._save_results_btn.setEnabled(False)
        back_btn = QPushButton("Back to mode selection")
        back_btn.clicked.connect(self.back_requested)
        btn_row = QHBoxLayout()
        btn_row.addWidget(self._stop_btn)
        btn_row.addWidget(self._save_results_btn)
        btn_row.addWidget(back_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("One command mode"))
        layout.addWidget(self._settings_box)
        layout.addWidget(command_box, stretch=1)
        layout.addWidget(self._saving)
        layout.addLayout(btn_row)

        self.detach()

    # --- Config-page interface (MainWindow) ----------------------------------

    def forget_session(self) -> None:
        """Next setup() repopulates the form from the firmware defaults."""
        self._configured = False

    def setup(self, settings: dict[str, str]) -> None:
        self._saving.reset()
        if not self._configured:
            self._form.set_values(settings)
            self._configured = True
        self._status_label.setText("Apply settings first")
        self.detach()

    def apply(self, link: SerialLink) -> None:
        """Sends MODE + full SET + START and opens the log files."""
        self.detach()
        self._link = link
        self._link.line_received.connect(self._on_line)
        settings = {k: str(v) for k, v in self._form.values().items()}
        self._session_settings = settings
        self._hue = settings["hue"] == "1"
        self._command_rows = []
        self._frame_rows = []
        self._save_results_btn.setEnabled(False)
        self._open_logs(settings)
        self._trial = 0
        self._pending = None
        self._sent_list.clear()
        self._settings_box.setEnabled(False)
        self._saving.setEnabled(False)
        self._stop_btn.setEnabled(True)
        self._status_label.setText("Applying settings...")
        link.send(build_mode_command("ONECMD"))
        link.send(build_set_command(settings))
        link.send("START")

    def detach(self) -> None:
        """Disconnect from the link, close the logs, unlock the settings."""
        if self._link is not None:
            try:
                self._link.line_received.disconnect(self._on_line)
            except (RuntimeError, TypeError):
                pass
            self._link = None
        for f in (self._commands_file, self._frames_file):
            if f is not None:
                f.close()
        self._commands_file = None
        self._frames_file = None
        self._set_armed(False)
        self._settings_box.setEnabled(True)
        self._saving.setEnabled(True)
        self._stop_btn.setEnabled(False)
        self._save_results_btn.setEnabled(bool(self._command_rows or self._frame_rows))

    # --- Internals -------------------------------------------------------------

    def _set_armed(self, armed: bool) -> None:
        self._armed = armed
        self._send_btn.setEnabled(armed)

    def _open_logs(self, settings: dict[str, str]) -> None:
        path = self._saving.hue_log_path()
        if path is None:
            return
        self._commands_file, self._frames_file = self._start_files(path.with_suffix(""), settings)

    def _start_files(self, stem: Path, settings: dict[str, str]):
        """Writes the metadata JSON and opens the command log (and the frame log
        when hue is on, the only place hue readings are kept) with headers."""
        commands = Path(f"{stem}_commands.txt").open("w")
        commands.write(_COMMAND_HEADER + "\n")
        frames = None
        if self._hue:
            frames = Path(f"{stem}_frames.txt").open("w")
            frames.write(" ".join(FRAME_FIELDS) + "\n")
        save_metadata(stem.with_suffix(".json"), build_metadata("onecmd", settings, self._saving.experiment_name()))
        return commands, frames

    def _on_save_results(self) -> None:
        name = self._saving.experiment_name()
        suffix = f"_{name}" if name else ""
        default_name = f"onecmd_exp{suffix}_{datetime.now():%Y%m%d_%H%M%S}.txt"
        path, _ = QFileDialog.getSaveFileName(self, "Save One command results", default_name, "Text files (*.txt)")
        if not path:
            return
        commands, frames = self._start_files(Path(path).with_suffix(""), self._session_settings)
        with commands:
            commands.writelines(row + "\n" for row in self._command_rows)
        if frames is not None:
            with frames:
                frames.writelines(row + "\n" for row in self._frame_rows)

    def _on_send(self) -> None:
        if self._link is None:
            return
        self._pending = [self._led_spins[led].value() for led in STIM_LEDS]
        self._send_btn.setEnabled(False)
        self._link.send("STIM " + " ".join(str(v) for v in self._pending))

    def _on_stop(self) -> None:
        if self._link is not None:
            self._link.send("STOP")
        self.detach()
        self._status_label.setText("Stopped. Apply settings to start a new session")

    def _on_line(self, line: str) -> None:
        if line == "OK START":
            self._set_armed(True)
            self._status_label.setText("Ready")
        elif line == "OK STIM" and self._pending is not None:
            self._trial += 1
            values = " ".join(str(v) for v in self._pending)
            self._pending = None
            self._sent_list.addItem(f"{self._trial}  {values}")
            self._sent_list.scrollToBottom()
            self._status_label.setText(f"Trial {self._trial} running...")
            row = f"{self._trial} {datetime.now().isoformat(timespec='milliseconds')} {values}"
            self._command_rows.append(row)
            if self._commands_file is not None:
                self._commands_file.write(row + "\n")
                self._commands_file.flush()
        elif line == "DONE" and self._armed:
            self._send_btn.setEnabled(True)
            self._status_label.setText("Ready")
        elif line.startswith("ERR "):
            self._status_label.setText(line)
            if self._pending is not None:
                self._pending = None
                self._send_btn.setEnabled(self._armed)
        elif self._hue:
            frame = parse_frame(line)
            if frame is None:
                return
            row = " ".join(str(frame[f]) for f in FRAME_FIELDS)
            self._frame_rows.append(row)
            if self._frames_file is not None:
                self._frames_file.write(row + "\n")
                self._frames_file.flush()

    def _on_load(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Load One command config", "", f"One command config ({_CONFIG_PREFIX}*.json)"
        )
        if not path:
            return
        if not Path(path).name.startswith(_CONFIG_PREFIX):
            QMessageBox.warning(self, "Wrong config file", f"Please select a {_CONFIG_PREFIX}*.json file.")
            return
        self._form.set_values({k: str(v) for k, v in load_config(Path(path)).items()})

    def _on_save(self) -> None:
        default_name = f"{_CONFIG_PREFIX}_{datetime.now():%Y%m%d_%H%M%S}.json"
        path, _ = QFileDialog.getSaveFileName(self, "Save One command config", default_name, "JSON files (*.json)")
        if path:
            save_config(Path(path), self._form.values())
