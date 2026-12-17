"""Minimal client for the configurableFirmware One command (ONECMD) mode.

Usage (close the GUI / Serial Monitor first, only one program can own the port):
    uv run --with pyserial python onecmd_client.py            # auto-detect the Teensy
    uv run --with pyserial python onecmd_client.py COM5       # or name the port

See prototype3/docs/serial-control-onecommand.md for the protocol.
"""

from __future__ import annotations

import sys
import time

import serial
from serial.tools import list_ports

TEENSY_VID = 0x16C0
BAUD = 38400


def find_teensy() -> str:
    for port in list_ports.comports():
        if port.vid == TEENSY_VID:
            return port.device
    raise RuntimeError("No Teensy found")


class TeensyError(RuntimeError):
    pass


class OneCmd:
    """Arms a One command session and presents single stimuli."""

    def __init__(self, port: str, on_frame=None) -> None:
        self._ser = serial.Serial(port, BAUD, timeout=0.05)
        self._on_frame = on_frame or (lambda fields: None)
        self._trial_s = 0.0  # trialLength + interTrialWait, for the DONE timeout

    def close(self) -> None:
        self._ser.close()

    # --- low level -------------------------------------------------------

    def _send(self, line: str) -> None:
        self._ser.write((line + "\n").encode("ascii"))

    def _wait_for(self, wanted: str, timeout_s: float) -> None:
        """Read lines until `wanted` arrives. Frames go to on_frame, ERR raises."""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            line = self._ser.readline().decode("ascii", errors="ignore").strip()
            if not line:
                continue
            if line.startswith("FRAME@"):
                fields = line.split("@")
                if len(fields) == 18:
                    self._on_frame(fields[1:])
            elif line == wanted:
                return
            elif line.startswith("ERR "):
                raise TeensyError(line)
        raise TimeoutError(f"no {wanted!r} within {timeout_s} s")

    # --- session ---------------------------------------------------------

    def arm(self, settings: dict) -> None:
        """STOP anything running, select ONECMD, send the settings, START."""
        self._send("STOP")
        self._wait_for("OK STOP", 2)
        self._send("MODE ONECMD")
        self._wait_for("OK MODE ONECMD", 2)
        for key, value in settings.items():  # one SET per param: each reply is checked
            self._send(f"SET {key} {value}")
            self._wait_for(f"OK SET {key}", 2)
        self._send("START")
        self._wait_for("OK START", 2)
        trial_ms = int(settings.get("trialLength", 3000))
        isi_ms = int(settings.get("interTrialWait", 750))
        self._trial_s = (trial_ms + isi_ms) / 1000

    def stim(self, red: int, yellow: int, green: int, blue: int, cyan: int) -> None:
        """Present one stimulus and block until the Teensy reports DONE."""
        self._send(f"STIM {red} {yellow} {green} {blue} {cyan}")
        self._wait_for("OK STIM", 2)
        self._wait_for("DONE", self._trial_s + 2)

    def stop(self) -> None:
        self._send("STOP")
        self._wait_for("OK STOP", 2)


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else find_teensy()
    frames = []
    dev = OneCmd(port, on_frame=frames.append)
    try:
        dev.arm({
            "freq": 10, "trialLength": 2000, "interTrialWait": 1000,
            "ref1Led": "BLUE", "ref1Int": 780, "ref2Led": "YELLOW", "ref2Int": 2300,
            "hue": 0,
        })
        for values in [(1100, 2000, 600, 0, 1200), (1700, 0, 800, 1000, 1200)]:
            dev.stim(*values)
            print("done", values)
        dev.stop()
    finally:
        dev.close()
    print(f"{len(frames)} frames received")


if __name__ == "__main__":
    main()
