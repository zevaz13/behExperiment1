"""Grid mode example: Red 0-2000 x Green 0-1000, 3 x 3 points, against Blue 780.
Waits for DONE and prints the visiting order (TrialNumber -> Red, Green).

Usage (close the GUI / Serial Monitor first, only one program can own the port):
    uv run --with pyserial python grid_client.py            # auto-detect the Teensy
    uv run --with pyserial python grid_client.py COM5       # or name the port

See prototype3/docs/serial-control-grid.md.
"""

import sys

from teensy_link import Teensy, run_time_s

SETTINGS = {
    "freq": 10, "trialLength": 2000, "interTrialWait": 1000,
    "LEDA": "RED", "minA": 0, "maxA": 2000,
    "LEDB": "GREEN", "minB": 0, "maxB": 1000,
    "steps": 3, "order": 1,
    "ref1Led": "BLUE", "ref1Int": 780,
    "hue": 0,
}


def main() -> None:
    points = {}  # TrialNumber -> (LEDA value, LEDB value)

    def on_frame(f):
        if f["Trigger"] == 1 and f["TrialNumber"] < 1001:
            points.setdefault(f["TrialNumber"], (f["Red"], f["Green"]))

    dev = Teensy(sys.argv[1] if len(sys.argv) > 1 else None, on_frame)
    try:
        dev.configure("GRID", SETTINGS)
        dev.start()
        dev.wait_for("DONE", run_time_s(SETTINGS, SETTINGS["steps"] ** 2) + 5)
    finally:
        dev.close()

    print("trial  Red  Green")
    for n in sorted(points):
        print(n, *points[n])


if __name__ == "__main__":
    main()
