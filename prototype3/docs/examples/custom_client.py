"""Custom mode example: a 3-row table, each row played twice, against
Blue 780 + Yellow 2300. Waits for DONE and prints which row each trial showed.

Usage (close the GUI / Serial Monitor first, only one program can own the port):
    uv run --with pyserial python custom_client.py            # auto-detect the Teensy
    uv run --with pyserial python custom_client.py COM5       # or name the port

See prototype3/docs/serial-control-custom.md.
"""

import sys

from teensy_link import Teensy, run_time_s

TABLE = [  # R Y G B C
    (1100, 2000, 600, 0, 1200),
    (1700, 0, 800, 1000, 1200),
    (0, 2300, 0, 780, 0),
]
STIM_REPS = 2

SETTINGS = {
    "freq": 10, "trialLength": 2000, "interTrialWait": 1000,
    "ref1Led": "BLUE", "ref1Int": 780, "ref2Led": "YELLOW", "ref2Int": 2300,
    "hue": 0,
    "nStims": len(TABLE), "stimReps": STIM_REPS,
    # rows go in as stim1 "R Y G B C", stim2 ..., like any other parameter
    **{f"stim{i}": " ".join(map(str, row)) for i, row in enumerate(TABLE, start=1)},
}


def main() -> None:
    trials = {}  # TrialNumber -> the five values shown

    def on_frame(f):
        if f["Trigger"] == 1 and f["TrialNumber"] < 1001:
            trials.setdefault(f["TrialNumber"], (f["Red"], f["Yellow"], f["Green"], f["Blue"], f["Cyan"]))

    dev = Teensy(sys.argv[1] if len(sys.argv) > 1 else None, on_frame)
    try:
        dev.configure("CUSTOM", SETTINGS)
        dev.start()
        dev.wait_for("DONE", run_time_s(SETTINGS, len(TABLE) * STIM_REPS) + 5)
    finally:
        dev.close()

    print("trial  row  R Y G B C")
    for n in sorted(trials):
        row = (n - 1) // STIM_REPS + 1
        print(n, row, *trials[n])


if __name__ == "__main__":
    main()
