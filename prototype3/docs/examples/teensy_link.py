"""Shared serial helper for the per-mode example clients.

Every mode uses the same sequence: STOP, MODE, SET (one per line), START,
then frames and replies until DONE (Linear, Grid, Custom) or STOP.
See prototype3/docs/serial-control-<mode>.md for each mode.
"""

from __future__ import annotations

import time

import serial
from serial.tools import list_ports

TEENSY_VID = 0x16C0
BAUD = 38400

FRAME_FIELDS = [
    "TrialNumber", "Red", "Yellow", "Green", "Blue", "Cyan",
    "HUE_R", "HUE_G", "HUE_B", "HUE_CT", "HUE_L",
    "LEDA", "LEDB", "Press", "Trigger", "Knob1", "Knob2",
]
_TEXT_FIELDS = {"LEDA", "LEDB", "Knob1", "Knob2"}


def find_teensy() -> str:
    for port in list_ports.comports():
        if port.vid == TEENSY_VID:
            return port.device
    raise RuntimeError("No Teensy found")


def parse_frame(line: str) -> dict | None:
    """FRAME@... line -> {field: value}, or None if the line is cut/garbled."""
    items = line.split("@")
    if len(items) != 18 or items[0] != "FRAME":
        return None
    try:
        return {k: (v if k in _TEXT_FIELDS else int(v)) for k, v in zip(FRAME_FIELDS, items[1:])}
    except ValueError:
        return None


class TeensyError(RuntimeError):
    pass


class Teensy:
    """One serial connection. Frames go to on_frame(dict); ERR replies raise."""

    def __init__(self, port: str | None = None, on_frame=None) -> None:
        self._ser = serial.Serial(port or find_teensy(), BAUD, timeout=0.05)
        self._on_frame = on_frame or (lambda frame: None)

    def close(self) -> None:
        self._ser.close()

    def send(self, line: str) -> None:
        self._ser.write((line + "\n").encode("ascii"))

    def _read_line(self) -> str:
        """One line; a frame is dispatched to on_frame and returned as ''."""
        line = self._ser.readline().decode("ascii", errors="ignore").strip()
        if line.startswith("FRAME@"):
            frame = parse_frame(line)
            if frame:
                self._on_frame(frame)
            return ""
        if line.startswith("ERR "):
            raise TeensyError(line)
        return line

    def wait_for(self, wanted: str, timeout_s: float) -> None:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self._read_line() == wanted:
                return
        raise TimeoutError(f"no {wanted!r} within {timeout_s} s")

    def listen(self, seconds: float) -> None:
        """Keep reading (frames to on_frame) for a while; for modes without DONE."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self._read_line()

    def set(self, key: str, value) -> None:
        self.send(f"SET {key} {value}")
        self.wait_for(f"OK SET {key}", 2)

    def configure(self, mode: str, settings: dict) -> None:
        """STOP anything running, select the mode (resets defaults), send the settings."""
        self.send("STOP")
        self.wait_for("OK STOP", 2)
        self.send(f"MODE {mode}")
        self.wait_for(f"OK MODE {mode}", 2)
        for key, value in settings.items():  # one SET per line: each reply is checked
            self.set(key, value)

    def start(self) -> None:
        self.send("START")
        self.wait_for("OK START", 2)

    def stop(self) -> None:
        self.send("STOP")
        self.wait_for("OK STOP", 2)

    def press(self) -> None:
        self.send("PRESS")
        self.wait_for("OK PRESS", 2)


def run_time_s(settings: dict, n_trials: int) -> float:
    """Length of an automatic run: every trial and baseline is trialLength + ISI."""
    per_trial = int(settings.get("trialLength", 3000)) + int(settings.get("interTrialWait", 750))
    total = n_trials + int(settings.get("nBaselinesStart", 0)) + int(settings.get("nBaselinesEnd", 0))
    return total * per_trial / 1000
