#!/usr/bin/env python3
"""Offscreen verification for the configurableFirmware GUI (M7-M9).

Run (from project root, WSL/Linux):
    cd prototype3/GUI/configurableFirmware
    UV_PROJECT_ENVIRONMENT=.venv-linux uv run python test_offscreen.py

No hardware, no real serial port — FakeSerialLink replaces SerialLink.
"""

import json
import os
import sys
import tempfile
import traceback
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

_app = QApplication.instance() or QApplication(sys.argv)

# Import after QApplication exists.
import behavioral_view  # noqa: E402
import custom_view  # noqa: E402
import grid_view  # noqa: E402
import linear_view  # noqa: E402
import onecmd_view  # noqa: E402
import solid_view  # noqa: E402
from config_io import load_config, save_config  # noqa: E402
from main_window import START_DELAY_S, MainWindow  # noqa: E402
from param_form import ParamForm  # noqa: E402
from protocol import FRAME_FIELDS, build_mode_command, build_set_command, parse_frame, parse_get_response  # noqa: E402


# ---------------------------------------------------------------------------
# Fake serial link — no real port opened
# ---------------------------------------------------------------------------

class FakeSerialLink(QObject):
    line_received = Signal(str)
    connection_lost = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[str] = []

    def send(self, cmd: str) -> None:
        self.sent.append(cmd)

    def inject(self, line: str) -> None:
        self.line_received.emit(line)

    def start(self) -> None:
        pass

    def close(self) -> None:
        pass


def _frame(
    trial=1, red=0, yellow=0, green=0, blue=0, cyan=0,
    hue_r=-99, hue_g=-99, hue_b=-99, hue_ct=-99, hue_l=-99,
    leda="NONE", ledb="NONE", press=0, trigger=0,
    knob1="NONE", knob2="NONE",
) -> str:
    fields = (
        trial, red, yellow, green, blue, cyan, hue_r, hue_g, hue_b, hue_ct, hue_l,
        leda, ledb, press, trigger, knob1, knob2,
    )
    return "FRAME@" + "@".join(str(f) for f in fields)


def _make_window() -> MainWindow:
    w = MainWindow()
    w._connect_page._timer.stop()
    return w


_LINEAR_DEFAULTS = {
    "freq": "10", "trialLength": "3000", "interTrialWait": "750", "steps": "10",
    "nBaselinesStart": "0", "nBaselinesEnd": "0",
    "LEDA": "NONE", "maxA": "3200", "minA": "0",
    "bgStim1Led": "NONE", "bgStim1Int": "0", "bgStim2Led": "NONE", "bgStim2Int": "0",
    "ref1Led": "NONE", "ref1Int": "0", "ref2Led": "NONE", "ref2Int": "0",
    "ref3Led": "NONE", "ref3Int": "0",
    "baselineLed1": "NONE", "baselineLed1Val": "0",
    "baselineLed2": "NONE", "baselineLed2Val": "0",
    "baselineLed3": "NONE", "baselineLed3Val": "0",
    "hue": "0",
}

_GRID_DEFAULTS = {
    **_LINEAR_DEFAULTS,
    "order": "1", "LEDB": "NONE", "maxB": "2000", "minB": "0",
}

_BEHAVIORAL_DEFAULTS = {
    "freq": "10", "interTrialWait": "750",
    "LEDA": "NONE", "maxA": "3200", "minA": "0",
    "LEDB": "NONE", "maxB": "2000", "minB": "0",
    "bgStim1Led": "NONE", "bgStim1Int": "0", "bgStim2Led": "NONE", "bgStim2Int": "0",
    "ref1Led": "NONE", "ref1Int": "0", "ref2Led": "NONE", "ref2Int": "0",
    "ref3Led": "NONE", "ref3Int": "0",
    "knobShuffle": "0",
}

_CUSTOM_DEFAULTS = {
    "freq": "10", "trialLength": "3000", "interTrialWait": "750",
    "nBaselinesStart": "0", "nBaselinesEnd": "0",
    "ref1Led": "NONE", "ref1Int": "0", "ref2Led": "NONE", "ref2Int": "0",
    "ref3Led": "NONE", "ref3Int": "0",
    "baselineLed1": "NONE", "baselineLed1Val": "0",
    "baselineLed2": "NONE", "baselineLed2Val": "0",
    "baselineLed3": "NONE", "baselineLed3Val": "0",
    "hue": "0", "nStims": "0", "stimReps": "1",
}

_ONECMD_DEFAULTS = {
    "freq": "10", "trialLength": "3000", "interTrialWait": "750",
    "ref1Led": "NONE", "ref1Int": "0", "ref2Led": "NONE", "ref2Int": "0",
    "ref3Led": "NONE", "ref3Int": "0", "hue": "0",
}

_DEFAULTS_BY_MODE = {
    "LINEAR": _LINEAR_DEFAULTS, "GRID": _GRID_DEFAULTS,
    "BEHAVIORAL": _BEHAVIORAL_DEFAULTS, "CUSTOM": _CUSTOM_DEFAULTS,
    "ONECMD": _ONECMD_DEFAULTS,
}


def _inject_get(fake: FakeSerialLink, mode: str, overrides: dict | None = None) -> None:
    base = dict(_DEFAULTS_BY_MODE[mode])
    base.update(overrides or {})
    for key, value in base.items():
        fake.inject(f"{key}={value}")
    fake.inject(f"mode={mode}")


def _navigate_to_config(mode: str, overrides: dict | None = None) -> tuple[MainWindow, FakeSerialLink]:
    """Connects, chooses `mode`, and answers the GET so the config page is shown."""
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit(mode, False)
    _inject_get(fake, mode, overrides)
    return w, fake


def _connect(w: MainWindow) -> FakeSerialLink:
    fake = FakeSerialLink()
    w._on_connected(fake)
    return fake


# ---------------------------------------------------------------------------
# Protocol tests
# ---------------------------------------------------------------------------

def test_parse_frame_valid():
    line = _frame(
        trial=3, red=500, yellow=0, green=0, blue=0, cyan=0, leda="RED", ledb="NONE", press=1, trigger=1,
        knob1="LEDA", knob2="LEDB",
    )
    frame = parse_frame(line)
    assert frame is not None, "Valid frame failed to parse"
    assert frame["TrialNumber"] == 3
    assert frame["Red"] == 500
    assert frame["LEDA"] == "RED"
    assert frame["LEDB"] == "NONE"
    assert frame["Press"] == 1
    assert frame["Trigger"] == 1
    assert frame["Knob1"] == "LEDA"
    assert frame["Knob2"] == "LEDB"
    print("  [OK] parse_frame parses a well-formed 17-field FRAME@ line, incl. Knob1/Knob2")


def test_parse_frame_rejects_non_frame():
    assert parse_frame("OK MODE SOLID") is None
    assert parse_frame("ERR unknown param: LEDB RED") is None
    assert parse_frame("FRAME@1@2@3") is None  # wrong token count
    print("  [OK] parse_frame rejects non-frame and malformed lines")


def test_parse_get_response():
    lines = ["freq=10", "trialLength=3000", "LEDA=NONE", "mode=SOLID"]
    settings = parse_get_response(lines)
    assert settings is not None
    assert settings["freq"] == "10"
    assert settings["mode"] == "SOLID"
    assert parse_get_response(["freq=10"]) is None, "Incomplete GET (no mode=) should be None"
    print("  [OK] parse_get_response parses key=value lines and requires 'mode'")


def test_build_commands():
    assert build_mode_command("SOLID") == "MODE SOLID"
    cmd = build_set_command({"LEDA": "RED", "maxA": 3000})
    assert cmd == "SET LEDA RED, maxA 3000", f"Unexpected: {cmd}"
    print("  [OK] build_mode_command / build_set_command produce correct strings")


# ---------------------------------------------------------------------------
# Navigation tests (M8)
# ---------------------------------------------------------------------------

def test_connect_goes_to_mode_select():
    w = _make_window()
    _connect(w)
    assert w._stack.currentWidget() is w._mode_select_page
    print("  [OK] Connecting moves to ModeSelectPage")


def test_solid_auto_starts_without_hue():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)

    assert fake.sent == ["MODE SOLID", "START"], f"Unexpected sequence: {fake.sent}"
    assert w._stack.currentWidget() is w._solid_view
    assert w._solid_view._hue_enabled is False
    print("  [OK] Choosing Solid (no hue) sends MODE SOLID, START and shows SolidView")


def test_solid_auto_starts_with_hue():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", True)

    assert fake.sent == ["MODE SOLID", "SET hue 1", "START"], f"Unexpected sequence: {fake.sent}"
    assert w._solid_view._hue_enabled is True
    assert not w._solid_view._hue_plot.isHidden()
    print("  [OK] Choosing Solid with hue sends MODE SOLID, SET hue 1, START; hue panel shown")


def test_back_from_solid_sends_stop():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)
    fake.sent.clear()

    w._solid_view.back_requested.emit()

    assert fake.sent == ["STOP"], f"Unexpected: {fake.sent}"
    assert w._stack.currentWidget() is w._mode_select_page
    assert w._solid_view._link is None, "SolidView still attached after Back"
    print("  [OK] Back from Solid sends STOP, detaches, returns to ModeSelectPage")


def test_connection_lost_returns_to_connect():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)

    fake.connection_lost.emit("device unplugged")

    assert w._stack.currentWidget() is w._connect_page
    assert w._link is None
    assert w._solid_view._link is None, "SolidView still attached after connection loss"
    print("  [OK] Connection loss tears down the session and returns to Connect page")


# ---------------------------------------------------------------------------
# SolidView tests (M9)
# ---------------------------------------------------------------------------

def test_slider_emits_set_command():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)
    fake.sent.clear()

    w._solid_view._columns["RED"]._spin.setValue(2048)
    QTest.qWait(150)  # M9.2: SET is debounced ~100ms after the last change

    assert fake.sent == ["SET REDLED 2048"], f"Unexpected: {fake.sent}"
    print("  [OK] Moving a slider/spinbox sends the matching SET <COLOR>LED command")


def test_slider_debounce_collapses_rapid_changes():
    """M9.2: a fast drag (many valueChanged events) must send only one SET,
    for the final value, instead of flooding the serial link per tick."""
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)
    fake.sent.clear()

    col = w._solid_view._columns["BLUE"]
    for value in (100, 500, 1200, 2400, 3000):
        col._spin.setValue(value)  # no wait between — simulates a continuous drag
    assert fake.sent == [], "SET sent before the debounce window elapsed"

    QTest.qWait(150)
    assert fake.sent == ["SET BLUELED 3000"], \
        f"Expected exactly one SET with the final value, got {fake.sent}"
    print("  [OK] Rapid slider changes collapse into a single debounced SET")


def test_slider_and_spinbox_stay_synced():
    w = _make_window()
    _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)
    col = w._solid_view._columns["CYAN"]

    col._slider.setValue(1500)
    assert col._spin.value() == 1500, "Spinbox did not follow slider"

    col._spin.setValue(2500)
    assert col._slider.value() == 2500, "Slider did not follow spinbox"
    print("  [OK] Slider and spinbox stay synced in both directions")


def test_hue_panel_hidden_without_hue():
    w = _make_window()
    _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)
    assert w._solid_view._hue_plot.isHidden(), "Hue panel shown when hue not enabled"
    print("  [OK] Hue panel hidden when hue not enabled")


def test_frame_updates_sliders_without_resend():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)
    fake.sent.clear()

    fake.inject(_frame(red=777, yellow=111))

    assert w._solid_view._columns["RED"].value() == 777
    assert w._solid_view._columns["YELLOW"].value() == 111
    assert fake.sent == [], f"Frame-driven slider update should not re-send SET: {fake.sent}"
    print("  [OK] Incoming FRAME updates sliders without re-sending SET (no feedback loop)")


def test_hue_bars_update_from_frame():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", True)

    fake.inject(_frame(hue_r=100, hue_g=200, hue_b=300))
    QTest.qWait(350)  # M9.2: bars are flushed on a throttled ~300ms cadence, not per-frame

    assert w._solid_view._hue_bars.opts["height"] == [100, 200, 300]
    print("  [OK] Hue bar plot updates from FRAME HUE_R/G/B fields")


def test_hue_plot_throttled_not_per_frame():
    """M9.2: redrawing the bar plot on every 100ms frame adds GUI-thread work that
    competes with serial processing; it should only flush on the slower timer."""
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", True)

    fake.inject(_frame(hue_r=10, hue_g=20, hue_b=30))
    fake.inject(_frame(hue_r=40, hue_g=50, hue_b=60))
    assert w._solid_view._hue_bars.opts["height"] == [0, 0, 0], \
        "Bars redrawn immediately instead of waiting for the throttle timer"

    QTest.qWait(350)
    assert w._solid_view._hue_bars.opts["height"] == [40, 50, 60], \
        "Bars should reflect the latest cached reading once the timer fires"
    print("  [OK] Hue plot only redraws on the throttled timer, using the latest cached reading")


def test_hue_plot_range_fixed_not_auto():
    """M9.1: the hue plot must not auto-range (that's what caused bars to visibly
    keep settling/moving long after the underlying value stopped changing)."""
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", True)

    vb = w._solid_view._hue_plot.getViewBox()
    assert vb.autoRangeEnabled() == [False, False], \
        f"Hue plot should have auto-range disabled on both axes, got {vb.autoRangeEnabled()}"
    assert vb.viewRange()[1] == [0.0, 5000.0], \
        f"Default hue Y-range should be [0, 5000], got {vb.viewRange()[1]}"

    fake.inject(_frame(hue_r=50000, hue_g=1, hue_b=1))
    assert vb.viewRange()[1] == [0.0, 5000.0], \
        "A large hue value must not change the (now fixed) view range"
    print("  [OK] Hue plot range is fixed, not auto-scaling, and unaffected by frame values")


def test_hue_scale_spinbox_changes_range():
    w = _make_window()
    _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", True)

    w._solid_view._hue_scale_spin.setValue(2000)

    vb = w._solid_view._hue_plot.getViewBox()
    assert vb.viewRange()[1] == [0.0, 2000.0], f"Expected Y-range [0, 2000], got {vb.viewRange()[1]}"
    print("  [OK] Hue scale spinbox updates the plot's fixed Y-range")


def test_hue_controls_visible_only_with_hue():
    w = _make_window()
    _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)
    assert w._solid_view._hue_controls.isHidden(), "Hue scale controls shown when hue not enabled"

    w2 = _make_window()
    _connect(w2)
    w2._mode_select_page.mode_chosen.emit("SOLID", True)
    assert not w2._solid_view._hue_controls.isHidden(), "Hue scale controls hidden when hue enabled"
    print("  [OK] Hue scale controls visibility matches the hue plot's")


def test_press_log_only_when_hue_enabled():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)
    fake.inject(_frame(press=1))
    assert w._solid_view._press_log == [], "Press logged even though hue is disabled"

    w2 = _make_window()
    fake2 = _connect(w2)
    w2._mode_select_page.mode_chosen.emit("SOLID", True)
    fake2.inject(_frame(press=1, red=1234))
    assert len(w2._solid_view._press_log) == 1
    assert w2._solid_view._press_log[0]["Red"] == 1234
    print("  [OK] Press rows only accumulate while hue is enabled")


# ---------------------------------------------------------------------------
# param_form / config_io tests (M10/M11 shared infra)
# ---------------------------------------------------------------------------

def test_param_form_round_trip():
    form = ParamForm(["freq", "LEDA", "hue"])
    form.set_values({"freq": "20", "LEDA": "RED", "hue": "1"})
    values = form.values()
    assert values == {"freq": 20, "LEDA": "RED", "hue": 1}, f"Unexpected: {values}"
    print("  [OK] ParamForm round-trips int/led/bool fields")


def test_param_form_changed_values():
    form = ParamForm(["freq", "maxA", "LEDA"])
    baseline = {"freq": "10", "maxA": "3200", "LEDA": "NONE"}
    form.set_values(baseline)
    form._widgets["maxA"].setValue(3000)
    changed = form.changed_values(baseline)
    assert changed == {"maxA": 3000}, f"Expected only maxA changed, got {changed}"
    print("  [OK] ParamForm.changed_values() returns only the fields that differ from baseline")


def test_config_json_round_trip():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "linearParamConfig_test.json"
        params = {"freq": 15, "LEDA": "CYAN", "hue": 1}
        save_config(path, params)
        loaded = load_config(path)
        assert loaded == params, f"Round-trip mismatch: {loaded}"
    print("  [OK] config_io save_config/load_config round-trips a params dict")


# ---------------------------------------------------------------------------
# Linear view tests (M10)
# ---------------------------------------------------------------------------

def test_linear_mode_select_sends_mode_and_get():
    w, fake = _navigate_to_config("LINEAR")
    assert fake.sent == ["MODE LINEAR", "GET"], f"Unexpected: {fake.sent}"
    assert w._stack.currentWidget() is w._linear_config_page
    print("  [OK] Choosing Linear sends MODE LINEAR + GET, shows the config page once GET completes")


def test_linear_config_prefilled_from_get():
    w, _fake = _navigate_to_config("LINEAR", {"freq": "25", "LEDA": "GREEN"})
    values = w._linear_config_page._form.values()
    assert values["freq"] == 25 and values["LEDA"] == "GREEN", f"Config not pre-filled: {values}"
    print("  [OK] Linear config form is pre-filled from the GET response")


def test_linear_start_sends_only_changed_params():
    w, fake = _navigate_to_config("LINEAR")
    fake.sent.clear()
    w._linear_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._linear_config_page._form._widgets["steps"].setValue(5)
    w._linear_config_page.start_requested.emit()

    # M13: START is held back by a countdown; only the SET batch goes out immediately.
    assert len(fake.sent) == 1, f"Expected only SET before the start countdown, got {fake.sent}"
    assert fake.sent[0] == "SET LEDA RED, steps 5" or fake.sent[0] == "SET steps 5, LEDA RED", \
        f"Unexpected SET batch: {fake.sent[0]}"
    assert w._stack.currentWidget() is w._linear_session_page
    assert w._linear_session_page._status_label.text() == f"Starting in {START_DELAY_S}..."
    assert w._linear_session_page._total_trials == 5  # 0 + 5 steps + 0 baselines

    QTest.qWait(START_DELAY_S * 1000 + 200)
    assert fake.sent[-1] == "START"
    assert w._linear_session_page._status_label.text() == "Running..."
    print("  [OK] Linear Start sends only the changed params, counts down, then sends START")


def test_linear_progress_robust_to_repeated_and_skipped_trials():
    """Progress must count each distinct TrialNumber once, whether it repeats
    across several 100ms frames or a trial's frames are never seen at all."""
    w, fake = _navigate_to_config("LINEAR", {"steps": "3"})
    w._linear_config_page.start_requested.emit()
    session = w._linear_session_page

    fake.inject(_frame(trial=1))
    fake.inject(_frame(trial=1))  # repeated — must not double-count
    assert session._progress.value() == 1

    fake.inject(_frame(trial=3))  # trial 2's frames never arrived — still counts what we saw
    assert session._progress.value() == 2
    assert session._rep_label.text() == "Trial 2 / 3"
    print("  [OK] Linear progress counts distinct trial numbers seen, robust to repeats/gaps")


def test_linear_hue_plots_and_mean_per_step():
    w, fake = _navigate_to_config("LINEAR", {"steps": "2", "hue": "1"})
    w._linear_config_page.start_requested.emit()
    session = w._linear_session_page
    assert not session._hue_widget.isHidden()

    fake.inject(_frame(trial=1, hue_r=100, hue_g=200, hue_b=300))
    fake.inject(_frame(trial=1, hue_r=200, hue_g=300, hue_b=400))
    assert session._cum["Red"] == [100, 200], "Cumulative plot should append every frame's reading"
    # The mean point is drawn live and updated in place as samples arrive — no
    # next trial or Stop is needed for the current trial's point to appear.
    assert session._mean_x == [1]
    assert session._mean["Red"] == [150.0], f"Expected running mean 150, got {session._mean['Red']}"

    fake.inject(_frame(trial=2, hue_r=10, hue_g=10, hue_b=10))  # a new trial opens its own point
    assert session._mean_x == [1, 2]
    assert session._mean["Red"] == [150.0, 10.0], session._mean["Red"]
    print("  [OK] Linear hue mean-per-step: point drawn live per trial, no Stop needed")


def test_linear_hue_log_file_written():
    w, fake = _navigate_to_config("LINEAR", {"steps": "2", "hue": "1"})
    with tempfile.TemporaryDirectory() as tmp:
        log_path = Path(tmp) / "linearhue_exp_test.txt"
        saving = w._linear_config_page._saving
        saving._save_checkbox.setChecked(True)
        saving._explicit_path = log_path
        w._linear_config_page.start_requested.emit()

        fake.inject(_frame(trial=1, hue_r=100, hue_g=200, hue_b=300))
        w._linear_session_page.detach()  # closes the file

        lines = log_path.read_text().splitlines()
        assert lines[0].split()[0] == "TrialNumber"
        assert lines[1].split()[0] == "1"

        # Sidecar metadata JSON (same stem) links the .txt data to its config.
        meta = json.loads(log_path.with_suffix(".json").read_text())
        assert meta["mode"] == "linear"
        assert str(meta["steps"]) == "2" and str(meta["hue"]) == "1"
    print("  [OK] Linear hue log: .txt data + sidecar .json metadata written")


def test_linear_back_sends_stop():
    w, fake = _navigate_to_config("LINEAR")
    w._linear_config_page.start_requested.emit()
    fake.sent.clear()

    w._linear_session_page.back_requested.emit()

    assert fake.sent == ["STOP"], f"Unexpected: {fake.sent}"
    assert w._stack.currentWidget() is w._mode_select_page
    print("  [OK] Back from Linear session sends STOP and returns to ModeSelectPage")


# ---------------------------------------------------------------------------
# Grid view tests (M11)
# ---------------------------------------------------------------------------

def test_grid_mode_select_sends_mode_and_get():
    w, fake = _navigate_to_config("GRID")
    assert fake.sent == ["MODE GRID", "GET"], f"Unexpected: {fake.sent}"
    assert w._stack.currentWidget() is w._grid_config_page
    print("  [OK] Choosing Grid sends MODE GRID + GET, shows the config page once GET completes")


def test_grid_start_total_trials_and_axes():
    w, fake = _navigate_to_config("GRID", {"steps": "2", "minA": "500", "maxA": "3000", "minB": "1000", "maxB": "2000"})
    w._grid_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._grid_config_page._form._widgets["LEDB"].setCurrentText("GREEN")
    w._grid_config_page.start_requested.emit()

    session = w._grid_session_page
    assert session._total_trials == 4  # 2x2 grid, no baselines
    assert session._a_levels == [500, 3000]
    assert session._b_levels == [1000, 2000]
    print("  [OK] Grid Start computes total trials and axis levels from steps/min/max")


def test_grid_visited_cells_stay_marked_through_iti():
    """ITI frames (Trigger=0, LEDs zeroed) must not move the marker to (0,0);
    presented cells stay marked as new trials arrive."""
    w, fake = _navigate_to_config("GRID", {"steps": "2", "minA": "500", "maxA": "3000", "minB": "1000", "maxB": "2000"})
    w._grid_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._grid_config_page._form._widgets["LEDB"].setCurrentText("GREEN")
    w._grid_config_page.start_requested.emit()
    session = w._grid_session_page

    fake.inject(_frame(trial=1, red=500, green=1000, leda="RED", ledb="GREEN", trigger=1))
    assert session._current == (0, 0)
    assert (0, 0) in session._visited

    fake.inject(_frame(trial=1, red=0, green=0, leda="RED", ledb="GREEN", trigger=0))  # ITI
    assert session._current == (0, 0), "Marker jumped to origin during ITI"
    assert (0, 0) in session._visited

    fake.inject(_frame(trial=2, red=3000, green=2000, leda="RED", ledb="GREEN", trigger=1))
    assert session._current == (1, 1)
    assert (0, 0) in session._visited and (1, 1) in session._visited
    print("  [OK] Grid visited cells stay marked; ITI frames don't move the marker")


def test_grid_baseline_trials_excluded_from_grid_position():
    w, fake = _navigate_to_config(
        "GRID", {"steps": "2", "minA": "500", "maxA": "3000", "minB": "1000", "maxB": "2000", "nBaselinesStart": "1"}
    )
    w._grid_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._grid_config_page._form._widgets["LEDB"].setCurrentText("GREEN")
    w._grid_config_page.start_requested.emit()
    session = w._grid_session_page

    fake.inject(_frame(trial=1001, red=0, green=0, leda="RED", ledb="GREEN", trigger=1))
    assert session._current is None, "Baseline trial should not be plotted as a grid cell"
    assert session._progress.value() == 1  # still counts toward progress
    print("  [OK] Baseline trials count toward progress but are excluded from the grid plot")


def test_grid_back_sends_stop():
    w, fake = _navigate_to_config("GRID")
    w._grid_config_page.start_requested.emit()
    fake.sent.clear()

    w._grid_session_page.back_requested.emit()

    assert fake.sent == ["STOP"], f"Unexpected: {fake.sent}"
    assert w._stack.currentWidget() is w._mode_select_page
    print("  [OK] Back from Grid session sends STOP and returns to ModeSelectPage")


# ---------------------------------------------------------------------------
# M11.1 fixes: opt-in hue-data saving + LED-phase-assignment summary
# ---------------------------------------------------------------------------

def test_format_led_assignments():
    from param_form import format_led_assignments

    settings = {**_LINEAR_DEFAULTS, "bgStim1Led": "GREEN", "bgStim1Int": "1000", "ref1Led": "YELLOW", "ref1Int": "2000"}
    text = format_led_assignments(settings)
    assert "bgStim1: GREEN=1000" in text
    assert "ref1: YELLOW=2000" in text
    assert format_led_assignments(_LINEAR_DEFAULTS) == "no background/reference/baseline LEDs set"
    print("  [OK] format_led_assignments lists every non-NONE phase LED with its value")


def test_linear_summary_includes_led_phase_assignments():
    w, fake = _navigate_to_config("LINEAR", {"ref1Led": "YELLOW", "ref1Int": "2000"})
    w._linear_config_page.start_requested.emit()
    assert "ref1: YELLOW=2000" in w._linear_session_page._params_label.text()
    print("  [OK] Linear session summary lists non-LEDA LED phase assignments")


def test_grid_summary_includes_led_phase_assignments():
    w, fake = _navigate_to_config("GRID", {"baselineLed1": "CYAN", "baselineLed1Val": "500"})
    w._grid_config_page.start_requested.emit()
    assert "baseline1: CYAN=500" in w._grid_session_page._params_label.text()
    print("  [OK] Grid session summary lists non-LEDA/LEDB LED phase assignments")


def test_linear_hue_save_checkbox_disabled_without_hue():
    w, fake = _navigate_to_config("LINEAR")
    assert not w._linear_config_page._saving._save_checkbox.isEnabled()
    w._linear_config_page._form._widgets["hue"].setChecked(True)
    assert w._linear_config_page._saving._save_checkbox.isEnabled()
    print("  [OK] Linear 'Save hue data to file' checkbox only enabled when hue is on")


def test_linear_hue_on_without_save_checkbox_does_not_log():
    """M11.1: hue can be enabled just to watch the live plots, without forcing a file save."""
    w, fake = _navigate_to_config("LINEAR", {"hue": "1"})
    assert not w._linear_config_page._saving._save_checkbox.isChecked()  # opt-in, defaults off
    w._linear_config_page.start_requested.emit()
    assert w._linear_config_page.hue_log_path() is None
    assert w._linear_session_page._log_file is None
    print("  [OK] Hue enabled without checking 'Save to file' does not open a log file")


def test_grid_hue_save_checkbox_disabled_without_hue():
    w, fake = _navigate_to_config("GRID")
    assert not w._grid_config_page._saving._save_checkbox.isEnabled()
    w._grid_config_page._form._widgets["hue"].setChecked(True)
    assert w._grid_config_page._saving._save_checkbox.isEnabled()
    print("  [OK] Grid 'Save hue data to file' checkbox only enabled when hue is on")


# ---------------------------------------------------------------------------
# Behavioral view tests (M12)
# ---------------------------------------------------------------------------

def test_behavioral_mode_select_sends_mode_and_get():
    w, fake = _navigate_to_config("BEHAVIORAL")
    assert fake.sent == ["MODE BEHAVIORAL", "GET"], f"Unexpected: {fake.sent}"
    assert w._stack.currentWidget() is w._behavioral_config_page
    print("  [OK] Choosing Behavioral sends MODE BEHAVIORAL + GET, shows the config page")


def test_behavioral_start_sends_only_changed_params():
    w, fake = _navigate_to_config("BEHAVIORAL")
    fake.sent.clear()
    w._behavioral_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._behavioral_config_page._form._widgets["LEDB"].setCurrentText("GREEN")
    w._behavioral_config_page.start_requested.emit()

    # M13: START is held back by a countdown; only the SET batch goes out immediately.
    assert fake.sent == ["SET LEDA RED, LEDB GREEN"] or fake.sent == ["SET LEDB GREEN, LEDA RED"], \
        f"Unexpected: {fake.sent}"
    assert w._stack.currentWidget() is w._behavioral_session_page

    QTest.qWait(START_DELAY_S * 1000 + 200)
    assert fake.sent[-1] == "START"
    print("  [OK] Behavioral Start sends only the changed params, counts down, then sends START")


def test_behavioral_live_marker_and_press_table():
    w, fake = _navigate_to_config("BEHAVIORAL")
    w._behavioral_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._behavioral_config_page._form._widgets["LEDB"].setCurrentText("GREEN")
    w._behavioral_config_page.start_requested.emit()
    session = w._behavioral_session_page

    fake.inject(_frame(red=1500, green=1000, leda="RED", ledb="GREEN"))
    x, y = session._current_marker.getData()
    assert list(x) == [1500] and list(y) == [1000], f"Live marker wrong: {x}, {y}"
    assert session._table.rowCount() == 0, "Press table should be empty before any press"

    fake.inject(_frame(red=1600, green=1100, leda="RED", ledb="GREEN", press=1))
    assert session._table.rowCount() == 1
    assert session._median_label.text() == "Median  RED: 1600  GREEN: 1100"
    print("  [OK] Behavioral live marker tracks frames; press appends a table row and updates the median")


def test_behavioral_press_button_sends_press():
    w, fake = _navigate_to_config("BEHAVIORAL")
    w._behavioral_config_page.start_requested.emit()
    fake.sent.clear()

    w._behavioral_session_page._press()

    assert fake.sent == ["PRESS"], f"Unexpected: {fake.sent}"
    print("  [OK] Behavioral Press button sends the PRESS command directly")


def test_behavioral_back_sends_stop():
    w, fake = _navigate_to_config("BEHAVIORAL")
    w._behavioral_config_page.start_requested.emit()
    fake.sent.clear()

    w._behavioral_session_page.back_requested.emit()

    assert fake.sent == ["STOP"], f"Unexpected: {fake.sent}"
    assert w._stack.currentWidget() is w._mode_select_page
    print("  [OK] Back from Behavioral session sends STOP and returns to ModeSelectPage")


def test_behavioral_config_save_load_round_trip():
    """M12.1: Behavioral config supports save/load like Linear/Grid, using
    beh_configparams_ naming."""
    w, fake = _navigate_to_config("BEHAVIORAL")
    w._behavioral_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._behavioral_config_page._form._widgets["freq"].setValue(25)

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "beh_configparams_test.json"
        save_config(path, w._behavioral_config_page._form.values())

        w2, _fake2 = _navigate_to_config("BEHAVIORAL")
        w2._behavioral_config_page._form.set_values({k: str(v) for k, v in load_config(path).items()})
        values = w2._behavioral_config_page._form.values()
        assert values["LEDA"] == "RED" and values["freq"] == 25, f"Round-trip mismatch: {values}"
    print("  [OK] Behavioral config save/load round-trips form values")


def test_behavioral_knob_shuffle_checkbox_round_trips():
    """M16: knobShuffle checkbox round-trips through ParamForm and Save/Load JSON."""
    w, fake = _navigate_to_config("BEHAVIORAL")
    assert w._behavioral_config_page._form.values()["knobShuffle"] == 0, "knobShuffle should default off"

    w._behavioral_config_page._form._widgets["knobShuffle"].setChecked(True)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "beh_configparams_test.json"
        save_config(path, w._behavioral_config_page._form.values())

        w2, _fake2 = _navigate_to_config("BEHAVIORAL")
        w2._behavioral_config_page._form.set_values({k: str(v) for k, v in load_config(path).items()})
        assert w2._behavioral_config_page._form.values()["knobShuffle"] == 1, "knobShuffle did not round-trip"
    print("  [OK] Behavioral knobShuffle checkbox round-trips through ParamForm/config save-load")


def test_behavioral_table_has_knob_columns():
    """M16: the press table gained Knob1/Knob2 columns, populated from the frame."""
    w, fake = _navigate_to_config("BEHAVIORAL")
    w._behavioral_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._behavioral_config_page._form._widgets["LEDB"].setCurrentText("GREEN")
    w._behavioral_config_page.start_requested.emit()
    session = w._behavioral_session_page

    assert session._table.columnCount() == 5
    headers = [session._table.horizontalHeaderItem(c).text() for c in range(5)]
    assert headers == ["Press #", "RED", "GREEN", "Knob1", "Knob2"], f"Unexpected headers: {headers}"

    fake.inject(_frame(red=1500, green=1000, leda="RED", ledb="GREEN", press=1, knob1="LEDB", knob2="LEDA"))
    row = [session._table.item(0, c).text() for c in range(5)]
    assert row == ["1", "1500", "1000", "LEDB", "LEDA"], f"Unexpected row: {row}"
    print("  [OK] Behavioral press table has Knob1/Knob2 columns and populates them from the frame")


def test_behavioral_press_falls_back_to_last_live_value_when_zeroed():
    """M12.2: on real hardware the firmware's allLedsOff() sometimes races the
    press-event frame, so it arrives reporting (0, 0) instead of the pressed
    intensities. The press table/median must fall back to the last live
    (pre-press) reading in that case rather than recording (0, 0)."""
    w, fake = _navigate_to_config("BEHAVIORAL")
    w._behavioral_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._behavioral_config_page._form._widgets["LEDB"].setCurrentText("GREEN")
    w._behavioral_config_page.start_requested.emit()
    session = w._behavioral_session_page

    fake.inject(_frame(red=1500, green=1000, leda="RED", ledb="GREEN"))
    fake.inject(_frame(red=0, green=0, leda="RED", ledb="GREEN", press=1))  # zeroed race

    assert session._table.rowCount() == 1
    row = [session._table.item(0, c).text() for c in range(3)]
    assert row == ["1", "1500", "1000"], f"Expected last live value (1500, 1000), got {row}"
    assert session._median_label.text() == "Median  RED: 1500  GREEN: 1000"
    print("  [OK] Behavioral press falls back to the last live reading when the press frame is zeroed")


def test_behavioral_press_uses_fresh_values_when_not_zeroed():
    """A press frame carrying real (non-zero) values is trusted directly, since it
    may be fresher than the last periodic (up to 100ms old) live sample."""
    w, fake = _navigate_to_config("BEHAVIORAL")
    w._behavioral_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._behavioral_config_page._form._widgets["LEDB"].setCurrentText("GREEN")
    w._behavioral_config_page.start_requested.emit()
    session = w._behavioral_session_page

    fake.inject(_frame(red=1500, green=1000, leda="RED", ledb="GREEN"))
    fake.inject(_frame(red=1650, green=1120, leda="RED", ledb="GREEN", press=1))

    row = [session._table.item(0, c).text() for c in range(3)]
    assert row == ["1", "1650", "1120"], f"Expected the press frame's own fresh values, got {row}"
    print("  [OK] Behavioral press trusts non-zero press-frame values directly")


# ---------------------------------------------------------------------------
# M13 refinement tests
# ---------------------------------------------------------------------------

def test_solid_hue_press_table_and_counter():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", True)
    session = w._solid_view
    assert not session._press_panel.isHidden(), "Press panel hidden even though hue is enabled"
    assert session._press_count_label.text() == "Presses: 0"

    fake.inject(_frame(press=1, hue_r=10, hue_g=20, hue_b=30))
    assert session._press_table.rowCount() == 1
    row = [session._press_table.item(0, c).text() for c in range(4)]
    assert row == ["1", "10", "20", "30"], f"Unexpected press row: {row}"
    assert session._press_count_label.text() == "Presses: 1"

    fake.inject(_frame(press=1, hue_r=40, hue_g=50, hue_b=60))
    assert session._press_table.rowCount() == 2
    assert session._press_count_label.text() == "Presses: 2"
    print("  [OK] Solid-hue press panel shows a running counter and per-press hue table")


def test_solid_press_panel_hidden_without_hue():
    w = _make_window()
    _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", False)
    assert w._solid_view._press_panel.isHidden(), "Press panel shown even though hue is disabled"
    print("  [OK] Solid press panel hidden when hue is disabled")


def test_config_load_rejects_wrong_mode_prefix():
    """M13: each mode's Load button only accepts its own filename prefix
    (linearParamConfig/gridParamConfig/beh_configparams), so a config saved
    from a different mode can't be loaded by mistake."""
    cases = [
        ("LINEAR", linear_view, "linearParamConfig_test.json"),
        ("GRID", grid_view, "gridParamConfig_test.json"),
        ("BEHAVIORAL", behavioral_view, "beh_configparams_test.json"),
        ("CUSTOM", custom_view, "customParamConfig_test.json"),
    ]
    for mode, module, correct_name in cases:
        w, _fake = _navigate_to_config(mode)
        config_page = w._config_pages[mode]

        with tempfile.TemporaryDirectory() as tmp:
            wrong_path = Path(tmp) / "wrongPrefix_test.json"
            save_config(wrong_path, {"freq": "99"})
            right_path = Path(tmp) / correct_name
            save_config(right_path, {"freq": "99"})

            baseline_freq = config_page._form.values()["freq"]
            with patch.object(module.QFileDialog, "getOpenFileName", return_value=(str(wrong_path), "")), \
                 patch.object(module.QMessageBox, "warning") as warn:
                config_page._on_load()
            assert warn.called, f"{mode}: expected a warning for a wrong-prefix file"
            assert config_page._form.values()["freq"] == baseline_freq, \
                f"{mode}: form should be unchanged after a rejected load"

            with patch.object(module.QFileDialog, "getOpenFileName", return_value=(str(right_path), "")):
                config_page._on_load()
            assert config_page._form.values()["freq"] == 99, f"{mode}: correct-prefix file should load"
    print("  [OK] Config load rejects files that don't match the mode's filename prefix")


# ---------------------------------------------------------------------------
# Custom mode (P3-M1)
# ---------------------------------------------------------------------------

def test_custom_mode_select_sends_mode_and_get():
    w, fake = _navigate_to_config("CUSTOM")
    assert fake.sent == ["MODE CUSTOM", "GET"], f"Unexpected: {fake.sent}"
    assert w._stack.currentWidget() is w._custom_config_page
    assert w._custom_config_page._table.row_count() == 0
    w.close()
    print("  [OK] Choosing Custom sends MODE CUSTOM + GET, shows an empty stimulus table")


def test_custom_table_prefilled_from_get():
    w, _fake = _navigate_to_config(
        "CUSTOM", {"nStims": "2", "stim1": "1100 2000 600 0 1200", "stim2": "1700 0 800 1000 1200", "stimReps": "3"}
    )
    page = w._custom_config_page
    assert page._table.rows() == [[1100, 2000, 600, 0, 1200], [1700, 0, 800, 1000, 1200]], page._table.rows()
    assert page._form.values()["stimReps"] == 3
    assert page.changed_values() == {}, f"Nothing edited, nothing to send: {page.changed_values()}"
    w.close()
    print("  [OK] Custom table and repetitions are pre-filled from the GET response")


def test_custom_start_sends_rows_and_counts_reps():
    w, fake = _navigate_to_config("CUSTOM", {"nBaselinesStart": "1"})
    page = w._custom_config_page
    fake.sent.clear()
    page._table.add_row([1100, 2000, 600, 0, 1200])
    page._table.add_row([1700, 0, 800, 1000, 1200])
    page._form._widgets["stimReps"].setValue(3)
    page._form._widgets["ref1Led"].setCurrentText("BLUE")
    page._form._widgets["ref1Int"].setValue(780)
    page._on_start()

    assert len(fake.sent) == 1, f"Expected only SET before the countdown, got {fake.sent}"
    sent = fake.sent[0]
    for part in ("nStims 2", "stim1 1100 2000 600 0 1200", "stim2 1700 0 800 1000 1200",
                 "stimReps 3", "ref1Led BLUE", "ref1Int 780"):
        assert part in sent, f"{part!r} missing from {sent!r}"
    session = w._custom_session_page
    assert w._stack.currentWidget() is session
    assert session._total_trials == 1 + 2 * 3, session._total_trials
    assert "2 stimuli x 3 reps" in session._params_label.text()
    w.close()
    print("  [OK] Custom Start sends the table as SET params; progress counts rows x reps + baselines")


def test_custom_start_blocked_without_rows():
    w, fake = _navigate_to_config("CUSTOM")
    fake.sent.clear()
    with patch.object(custom_view.QMessageBox, "warning") as warn:
        w._custom_config_page._on_start()
    assert warn.called and fake.sent == [], fake.sent
    assert w._stack.currentWidget() is w._custom_config_page
    w.close()
    print("  [OK] Custom Start with an empty table warns and sends nothing")


def test_custom_table_row_limit():
    table = custom_view.StimTable()
    for _ in range(custom_view.MAX_STIMS + 5):
        table.add_row()
    assert table.row_count() == custom_view.MAX_STIMS
    assert not table._add_btn.isEnabled()
    table.remove_row()
    assert table.row_count() == custom_view.MAX_STIMS - 1 and table._add_btn.isEnabled()
    print("  [OK] Stimulus table stops at 50 rows")


def test_custom_config_save_load_round_trip():
    w, _fake = _navigate_to_config("CUSTOM")
    page = w._custom_config_page
    page._table.add_row([1, 2, 3, 4, 5])
    page._table.add_row([4095, 0, 0, 0, 4095])
    page._form._widgets["stimReps"].setValue(4)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "customParamConfig_rt.json"
        with patch.object(custom_view.QFileDialog, "getSaveFileName", return_value=(str(path), "")):
            page._on_save()
        saved = json.loads(path.read_text())
        assert saved["nStims"] == 2 and saved["stim2"] == "4095 0 0 0 4095", saved

        w2, _fake2 = _navigate_to_config("CUSTOM")
        page2 = w2._custom_config_page
        with patch.object(custom_view.QFileDialog, "getOpenFileName", return_value=(str(path), "")):
            page2._on_load()
    assert page2._table.rows() == [[1, 2, 3, 4, 5], [4095, 0, 0, 0, 4095]]
    assert page2._form.values()["stimReps"] == 4
    w.close()
    w2.close()
    print("  [OK] Custom config save/load restores the table and every setting")


def test_custom_full_settings_drops_stale_rows():
    w, _fake = _navigate_to_config("CUSTOM", {"nStims": "2", "stim1": "1 1 1 1 1", "stim2": "2 2 2 2 2"})
    page = w._custom_config_page
    page._table.remove_row()
    settings = page.full_settings()
    assert settings["nStims"] == "1" and "stim2" not in settings, settings
    assert page.changed_values() == {"nStims": 1}, page.changed_values()
    w.close()
    print("  [OK] Removing a row drops it from the run metadata; only nStims is re-sent")


# ---------------------------------------------------------------------------
# DONE at end of run (P3-M2)
# ---------------------------------------------------------------------------

def test_done_marks_experiment_complete():
    """Linear, Grid and Custom: DONE fills the progress bar and shows the green icon."""
    for mode, session_attr, overrides in (
        ("LINEAR", "_linear_session_page", {"steps": "4"}),
        ("GRID", "_grid_session_page", {"steps": "2"}),
        ("CUSTOM", "_custom_session_page", {"nStims": "1", "stim1": "1 2 3 4 5", "stimReps": "3"}),
    ):
        w, fake = _navigate_to_config(mode, overrides)
        w._config_pages[mode].start_requested.emit()
        w._cancel_countdown()
        session = getattr(w, session_attr)
        assert session._done_icon.isHidden()
        fake.inject(_frame(trial=1))
        fake.inject("DONE")
        assert session._status_label.text() == "Experiment complete", f"{mode}: {session._status_label.text()}"
        assert not session._done_icon.isHidden(), f"{mode}: green icon not shown"
        assert session._progress.value() == session._total_trials > 0, mode

        session._stop()
        session.start_session(fake, w._config_pages[mode].full_settings(), None)
        assert session._done_icon.isHidden() and session._status_label.text() == "Running...", mode
        w.close()
    print("  [OK] DONE shows 'Experiment complete' + green icon; a new run resets it")


def test_stop_does_not_show_done_icon():
    w, fake = _navigate_to_config("LINEAR")
    w._linear_config_page.start_requested.emit()
    w._cancel_countdown()
    w._linear_session_page._stop()
    assert w._linear_session_page._status_label.text() == "Stopped"
    assert w._linear_session_page._done_icon.isHidden()
    w.close()
    print("  [OK] Stop shows 'Stopped' without the green icon")


def test_all_pages_are_maximized():
    """M13.3: every page shows maximized (compact-window sizing was removed)."""
    calls: list[str] = []
    with patch.object(MainWindow, "showMaximized", lambda self: calls.append("max")):
        w = _make_window()
        _connect(w)
        assert calls[-1] == "max", "ModeSelect should be maximized"

        w._mode_select_page.mode_chosen.emit("SOLID", True)
        assert calls[-1] == "max", "Solid should be maximized"

        w2, _fake2 = _navigate_to_config("LINEAR", {"hue": "1"})
        assert calls[-1] == "max", "Linear config screen should be maximized"
        w2._linear_config_page.start_requested.emit()
        assert calls[-1] == "max", "Linear session screen should be maximized"
    print("  [OK] All pages are shown maximized")


def test_solid_save_figure_exports_hue_plot():
    w = _make_window()
    _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", True)
    session = w._solid_view
    with patch("solid_view.save_plot_widgets") as save_fig:
        session._on_save_figure()
        args, _ = save_fig.call_args
        assert args[1] == {"hue": session._hue_plot}
    print("  [OK] Solid-hue Save figure exports the hue plot")


def test_solid_save_press_log_writes_full_frame():
    w = _make_window()
    fake = _connect(w)
    w._mode_select_page.mode_chosen.emit("SOLID", True)
    session = w._solid_view
    fake.inject(_frame(trial=1, red=10, press=1, hue_r=20, hue_g=30, hue_b=40))

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "presses.json"
        with patch.object(solid_view.QFileDialog, "getSaveFileName", return_value=(str(path), "")):
            session._on_save_press_log()
        d = json.loads(path.read_text())
        assert d["columns"] == list(FRAME_FIELDS)
        assert d["metadata"]["mode"] == "solid"
        row = d["data"][0]
        assert row[0] == 1 and 10 in row, f"Expected trial/LED values in row, got {row}"
    print("  [OK] Solid-hue Save press data writes combined JSON (metadata + full frames)")


def test_linear_save_figure_visibility_and_contents():
    w, _fake = _navigate_to_config("LINEAR", {"hue": "1"})
    w._linear_config_page.start_requested.emit()
    session = w._linear_session_page
    assert not session._save_figure_btn.isHidden(), "Save figure should be visible when hue is on"
    with patch("linear_view.save_plot_widgets") as save_fig:
        session._on_save_figure()
        args, _ = save_fig.call_args
        assert set(args[1].keys()) == {"hue_cumulative", "hue_mean"}

    w2, _fake2 = _navigate_to_config("LINEAR", {"hue": "0"})
    w2._linear_config_page.start_requested.emit()
    assert w2._linear_session_page._save_figure_btn.isHidden(), "Save figure should be hidden without hue"
    print("  [OK] Linear Save figure: visible+exports hue plots only when hue is enabled")


def test_grid_save_figure_contents_depend_on_hue():
    w, _fake = _navigate_to_config("GRID", {"hue": "1"})
    w._grid_config_page.start_requested.emit()
    with patch("grid_view.save_plot_widgets") as save_fig:
        w._grid_session_page._on_save_figure()
        args, _ = save_fig.call_args
        assert set(args[1].keys()) == {"grid", "hue_cumulative", "hue_mean"}

    w2, _fake2 = _navigate_to_config("GRID", {"hue": "0"})
    w2._grid_config_page.start_requested.emit()
    with patch("grid_view.save_plot_widgets") as save_fig:
        w2._grid_session_page._on_save_figure()
        args, _ = save_fig.call_args
        assert set(args[1].keys()) == {"grid"}
    print("  [OK] Grid Save figure always exports the grid plot, plus hue plots only when hue is enabled")


def test_behavioral_save_figure_exports_scatter_plot():
    w, _fake = _navigate_to_config("BEHAVIORAL")
    w._behavioral_config_page.start_requested.emit()
    with patch("behavioral_view.save_plot_widgets") as save_fig:
        w._behavioral_session_page._on_save_figure()
        args, _ = save_fig.call_args
        assert set(args[1].keys()) == {"scatter"}
    print("  [OK] Behavioral Save figure exports the scatter plot")


def test_behavioral_save_press_log_writes_combined_json():
    w, fake = _navigate_to_config("BEHAVIORAL")
    w._behavioral_config_page._form._widgets["LEDA"].setCurrentText("RED")
    w._behavioral_config_page._form._widgets["LEDB"].setCurrentText("GREEN")
    w._behavioral_config_page.start_requested.emit()
    session = w._behavioral_session_page

    # A live frame carries the real intensities: background cyan 2300, LEDA (red)
    # 578, LEDB (green) 976. The firmware then zeroes all LEDs at press time, so
    # the Press=1 frame arrives all-zero.
    fake.inject(_frame(trial=1, red=578, green=976, cyan=2300, leda="RED", ledb="GREEN", press=0))
    fake.inject(_frame(trial=1, red=0, green=0, cyan=0, leda="RED", ledb="GREEN", press=1))
    assert len(session._press_log) == 1

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "beh_presses.json"
        with patch.object(behavioral_view.QInputDialog, "getText", return_value=("myexp", True)), \
             patch.object(behavioral_view.QFileDialog, "getSaveFileName", return_value=(str(path), "")):
            session._on_save_press_log()
        d = json.loads(path.read_text())
        assert d["columns"] == list(FRAME_FIELDS)
        assert d["metadata"]["mode"] == "behavioral"
        assert d["metadata"]["experiment_name"] == "myexp"
        # The saved row holds the real pre-press intensities, not the zeroed press frame.
        row = dict(zip(d["columns"], d["data"][0]))
        assert row["Red"] == 578 and row["Green"] == 976 and row["Cyan"] == 2300, row
        assert row["LEDA"] == "RED" and row["LEDB"] == "GREEN"
        assert row["Press"] == 1
    print("  [OK] Behavioral Save press data: saved frame keeps real LED intensities, not zeroed press frame")


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# One command mode
# ---------------------------------------------------------------------------

def _onecmd_armed(save_dir: Path | None = None, hue: bool = False) -> tuple[MainWindow, FakeSerialLink, "onecmd_view.OneCmdPage"]:
    """Navigates to One command, applies settings and acknowledges START."""
    w, fake = _navigate_to_config("ONECMD")
    page = w._onecmd_page
    page._form._widgets["hue"].setChecked(hue)
    if save_dir is not None:
        page._saving._save_checkbox.setChecked(True)
        page._saving._explicit_path = save_dir / "run.txt"
    page._form._widgets["ref1Led"].setCurrentText("BLUE")
    page._form._widgets["ref1Int"].setValue(780)
    fake.sent.clear()
    page._apply_btn.click()
    fake.inject("OK START")
    return w, fake, page


def test_onecmd_mode_select_shows_page_without_countdown():
    w, fake = _navigate_to_config("ONECMD")
    assert fake.sent == ["MODE ONECMD", "GET"], fake.sent
    page = w._onecmd_page
    assert w._stack.currentWidget() is page
    assert not page._send_btn.isEnabled(), "Send must wait for Apply settings"
    w.close()
    print("  [OK] One command: MODE ONECMD + GET, Send disabled until settings are applied")


def test_onecmd_apply_sends_mode_full_set_and_start():
    w, fake, page = _onecmd_armed()
    assert fake.sent[0] == "MODE ONECMD", fake.sent
    assert fake.sent[1].startswith("SET "), fake.sent
    for part in ("freq 10", "trialLength 3000", "interTrialWait 750", "ref1Led BLUE", "ref1Int 780",
                 "ref2Led NONE", "hue 0"):
        assert part in fake.sent[1], f"{part!r} missing from {fake.sent[1]!r}"
    assert fake.sent[2] == "START" and len(fake.sent) == 3, fake.sent
    assert w._countdown_timer is None, "One command has no countdown"
    assert not page._settings_box.isEnabled(), "Settings lock while armed"
    assert not page._saving.isEnabled(), "Saving locks while armed"
    assert page._send_btn.isEnabled()
    w.close()
    print("  [OK] One command: Apply settings sends MODE, full SET, START at once and locks settings")


def test_onecmd_send_gated_by_done():
    w, fake, page = _onecmd_armed()
    for led, val in zip(onecmd_view.STIM_LEDS, (1100, 2000, 600, 0, 1200)):
        page._led_spins[led].setValue(val)
    fake.sent.clear()
    page._send_btn.click()
    assert fake.sent == ["STIM 1100 2000 600 0 1200"], fake.sent
    assert not page._send_btn.isEnabled()
    fake.inject("OK STIM")
    assert page._sent_list.count() == 1 and "1100" in page._sent_list.item(0).text()
    assert "Trial 1" in page._status_label.text(), page._status_label.text()
    assert not page._send_btn.isEnabled()
    fake.inject("DONE")
    assert page._send_btn.isEnabled() and page._status_label.text() == "Ready"
    w.close()
    print("  [OK] One command: Send disabled from STIM until DONE; sent list grows on OK STIM")


def test_onecmd_error_reenables_send():
    w, fake, page = _onecmd_armed()
    page._send_btn.click()
    fake.inject("ERR busy")
    assert page._send_btn.isEnabled() and page._status_label.text() == "ERR busy"
    assert page._sent_list.count() == 0
    w.close()
    print("  [OK] One command: an ERR reply to STIM re-enables Send and is shown")


def test_onecmd_start_error_keeps_send_disabled():
    w, fake = _navigate_to_config("ONECMD")
    page = w._onecmd_page
    page._apply_btn.click()
    fake.inject("ERR hue sensor not connected")
    assert not page._send_btn.isEnabled()
    assert page._status_label.text() == "ERR hue sensor not connected"
    w.close()
    print("  [OK] One command: a refused START leaves Send disabled")


def test_onecmd_saves_command_and_frame_logs():
    with tempfile.TemporaryDirectory() as tmp:
        w, fake, page = _onecmd_armed(Path(tmp))
        fake.inject(_frame(trial=0))
        page._led_spins["RED"].setValue(4095)
        page._send_btn.click()
        fake.inject("OK STIM")
        fake.inject(_frame(trial=1, red=4095, trigger=1))
        fake.inject("DONE")
        page._stop_btn.click()

        commands = (Path(tmp) / "run_commands.txt").read_text().splitlines()
        meta = json.loads((Path(tmp) / "run.json").read_text())
        assert not (Path(tmp) / "run_frames.txt").exists(), "No frame log with hue off"
    assert commands[0] == "trial sent_at RED YELLOW GREEN BLUE CYAN", commands
    parts = commands[1].split()
    assert parts[0] == "1" and parts[2:] == ["4095", "0", "0", "0", "0"], commands
    assert meta["mode"] == "onecmd" and meta["ref1Led"] == "BLUE", meta
    w.close()
    print("  [OK] One command: command log and JSON metadata saved; no frame log with hue off")


def test_onecmd_stop_unlocks_settings():
    w, fake, page = _onecmd_armed()
    fake.sent.clear()
    page._stop_btn.click()
    assert fake.sent == ["STOP"], fake.sent
    assert page._settings_box.isEnabled() and page._saving.isEnabled() and not page._send_btn.isEnabled()
    fake.inject("DONE")  # late line after STOP must not re-enable Send
    assert not page._send_btn.isEnabled()
    w.close()
    print("  [OK] One command: Stop sends STOP, unlocks settings, disables Send")


def test_onecmd_back_sends_stop():
    w, fake, page = _onecmd_armed()
    fake.sent.clear()
    page.back_requested.emit()
    assert fake.sent == ["STOP"], fake.sent
    assert w._stack.currentWidget() is w._mode_select_page
    w.close()
    print("  [OK] One command: Back sends STOP and returns to mode selection")


def test_onecmd_config_save_load_round_trip():
    w, _fake = _navigate_to_config("ONECMD")
    page = w._onecmd_page
    page._form._widgets["trialLength"].setValue(1500)
    page._form._widgets["ref2Led"].setCurrentText("YELLOW")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "onecmdParamConfig_rt.json"
        with patch.object(onecmd_view.QFileDialog, "getSaveFileName", return_value=(str(path), "")):
            page._on_save()
        w2, _fake2 = _navigate_to_config("ONECMD")
        page2 = w2._onecmd_page
        with patch.object(onecmd_view.QFileDialog, "getOpenFileName", return_value=(str(path), "")):
            page2._on_load()
    values = page2._form.values()
    assert values["trialLength"] == 1500 and values["ref2Led"] == "YELLOW", values
    w.close()
    w2.close()
    print("  [OK] One command: config save/load restores the settings")


def test_onecmd_save_results_after_stop():
    w, fake, page = _onecmd_armed(hue=True)  # saving NOT ticked beforehand
    assert not page._save_results_btn.isEnabled()
    fake.inject(_frame(trial=0))
    page._led_spins["CYAN"].setValue(1200)
    page._send_btn.click()
    fake.inject("OK STIM")
    fake.inject(_frame(trial=1, cyan=1200, trigger=1))
    fake.inject("DONE")
    assert not page._save_results_btn.isEnabled(), "Save results only after Stop"
    page._stop_btn.click()
    assert page._save_results_btn.isEnabled()

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "after.txt"
        with patch.object(onecmd_view.QFileDialog, "getSaveFileName", return_value=(str(target), "")):
            page._save_results_btn.click()
        commands = (Path(tmp) / "after_commands.txt").read_text().splitlines()
        frames = (Path(tmp) / "after_frames.txt").read_text().splitlines()
        meta = json.loads((Path(tmp) / "after.json").read_text())
    assert commands[0] == "trial sent_at RED YELLOW GREEN BLUE CYAN" and len(commands) == 2, commands
    assert commands[1].split()[2:] == ["0", "0", "0", "0", "1200"], commands
    assert frames[0] == " ".join(FRAME_FIELDS) and len(frames) == 3, frames
    assert meta["mode"] == "onecmd" and meta["ref1Led"] == "BLUE", meta

    fake.sent.clear()
    page._apply_btn.click()  # a new session starts empty
    assert not page._save_results_btn.isEnabled()
    w.close()
    print("  [OK] One command: Save results after Stop writes commands, frames (hue on) and metadata")


def test_onecmd_save_results_hue_off_has_no_frames():
    w, fake, page = _onecmd_armed()
    fake.inject(_frame(trial=0))
    page._send_btn.click()
    fake.inject("OK STIM")
    fake.inject("DONE")
    page._stop_btn.click()
    with tempfile.TemporaryDirectory() as tmp:
        with patch.object(onecmd_view.QFileDialog, "getSaveFileName", return_value=(str(Path(tmp) / "x.txt"), "")):
            page._save_results_btn.click()
        names = sorted(p.name for p in Path(tmp).iterdir())
    assert names == ["x.json", "x_commands.txt"], names
    w.close()
    print("  [OK] One command: Save results with hue off writes only commands + metadata")


ONECMD_TESTS = [
    test_onecmd_save_results_after_stop,
    test_onecmd_save_results_hue_off_has_no_frames,
    test_onecmd_mode_select_shows_page_without_countdown,
    test_onecmd_apply_sends_mode_full_set_and_start,
    test_onecmd_send_gated_by_done,
    test_onecmd_error_reenables_send,
    test_onecmd_start_error_keeps_send_disabled,
    test_onecmd_saves_command_and_frame_logs,
    test_onecmd_stop_unlocks_settings,
    test_onecmd_back_sends_stop,
    test_onecmd_config_save_load_round_trip,
]


TESTS = [
    test_parse_frame_valid,
    test_parse_frame_rejects_non_frame,
    test_parse_get_response,
    test_build_commands,
    test_connect_goes_to_mode_select,
    test_solid_auto_starts_without_hue,
    test_solid_auto_starts_with_hue,
    test_back_from_solid_sends_stop,
    test_connection_lost_returns_to_connect,
    test_slider_emits_set_command,
    test_slider_debounce_collapses_rapid_changes,
    test_slider_and_spinbox_stay_synced,
    test_hue_panel_hidden_without_hue,
    test_frame_updates_sliders_without_resend,
    test_hue_bars_update_from_frame,
    test_hue_plot_throttled_not_per_frame,
    test_hue_plot_range_fixed_not_auto,
    test_hue_scale_spinbox_changes_range,
    test_hue_controls_visible_only_with_hue,
    test_press_log_only_when_hue_enabled,
    test_param_form_round_trip,
    test_param_form_changed_values,
    test_config_json_round_trip,
    test_linear_mode_select_sends_mode_and_get,
    test_linear_config_prefilled_from_get,
    test_linear_start_sends_only_changed_params,
    test_linear_progress_robust_to_repeated_and_skipped_trials,
    test_linear_hue_plots_and_mean_per_step,
    test_linear_hue_log_file_written,
    test_linear_back_sends_stop,
    test_grid_mode_select_sends_mode_and_get,
    test_grid_start_total_trials_and_axes,
    test_grid_visited_cells_stay_marked_through_iti,
    test_grid_baseline_trials_excluded_from_grid_position,
    test_grid_back_sends_stop,
    test_format_led_assignments,
    test_linear_summary_includes_led_phase_assignments,
    test_grid_summary_includes_led_phase_assignments,
    test_linear_hue_save_checkbox_disabled_without_hue,
    test_linear_hue_on_without_save_checkbox_does_not_log,
    test_grid_hue_save_checkbox_disabled_without_hue,
    test_behavioral_mode_select_sends_mode_and_get,
    test_behavioral_start_sends_only_changed_params,
    test_behavioral_live_marker_and_press_table,
    test_behavioral_press_button_sends_press,
    test_behavioral_back_sends_stop,
    test_behavioral_config_save_load_round_trip,
    test_behavioral_knob_shuffle_checkbox_round_trips,
    test_behavioral_table_has_knob_columns,
    test_behavioral_press_falls_back_to_last_live_value_when_zeroed,
    test_behavioral_press_uses_fresh_values_when_not_zeroed,
    test_solid_hue_press_table_and_counter,
    test_solid_press_panel_hidden_without_hue,
    test_config_load_rejects_wrong_mode_prefix,
    test_all_pages_are_maximized,
    test_solid_save_figure_exports_hue_plot,
    test_solid_save_press_log_writes_full_frame,
    test_behavioral_save_press_log_writes_combined_json,
    test_linear_save_figure_visibility_and_contents,
    test_grid_save_figure_contents_depend_on_hue,
    test_behavioral_save_figure_exports_scatter_plot,
    test_custom_mode_select_sends_mode_and_get,
    test_custom_table_prefilled_from_get,
    test_custom_start_sends_rows_and_counts_reps,
    test_custom_start_blocked_without_rows,
    test_custom_table_row_limit,
    test_custom_config_save_load_round_trip,
    test_custom_full_settings_drops_stale_rows,
    test_done_marks_experiment_complete,
    test_stop_does_not_show_done_icon,
    *ONECMD_TESTS,
]


def main() -> int:
    passed = failed = 0
    print(f"Running {len(TESTS)} offscreen tests...\n")
    for test_fn in TESTS:
        try:
            test_fn()
            passed += 1
        except Exception as exc:
            print(f"  [FAIL] {test_fn.__name__}: {exc}")
            traceback.print_exc()
            failed += 1
    print(f"\n{'=' * 40}")
    print(f"  {passed} passed  |  {failed} failed")
    print(f"{'=' * 40}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
