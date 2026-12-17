"""Linear mode example: sweep Red 0 -> 3000 in 3 steps against Green 1500,
one Yellow baseline at each end. Waits for DONE and prints what each trial showed.

Usage (close the GUI / Serial Monitor first, only one program can own the port):
    uv run --with pyserial python linear_client.py            # auto-detect the Teensy
    uv run --with pyserial python linear_client.py COM5       # or name the port

See prototype3/docs/serial-control-linear.md.
"""

import sys

from teensy_link import Teensy, run_time_s

SETTINGS = {
    "freq": 10, "trialLength": 2000, "interTrialWait": 1000,
    "LEDA": "RED", "minA": 0, "maxA": 3000, "steps": 3,
    "ref1Led": "GREEN", "ref1Int": 1500,
    "nBaselinesStart": 1, "nBaselinesEnd": 1, "baselineLed1": "YELLOW", "baselineLed1Val": 1000,
    "hue": 0,
}


def main() -> None:
    trials = {}  # TrialNumber -> first frame with Trigger=1 (what was shown)

    def on_frame(f):
        if f["Trigger"] == 1:
            trials.setdefault(f["TrialNumber"], f)

    dev = Teensy(sys.argv[1] if len(sys.argv) > 1 else None, on_frame)
    try:
        dev.configure("LINEAR", SETTINGS)
        dev.start()
        dev.wait_for("DONE", run_time_s(SETTINGS, SETTINGS["steps"]) + 5)
    finally:
        dev.close()

    print("trial  R  Y  G  B  C")  # in the order they ran: baselines 1001+ around the sweep
    for n, f in trials.items():
        print(n, f["Red"], f["Yellow"], f["Green"], f["Blue"], f["Cyan"])


if __name__ == "__main__":
    main()
