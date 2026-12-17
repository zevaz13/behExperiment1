"""Behavioral mode example: knobs drive Red and Green against Yellow 2400.
Collects N_PRESSES participant responses (physical button), prints each, then stops.

With --auto the script presses for the participant 2 s into every trial
(PRESS command), to try the mode on a bare Teensy without knobs or button.

Usage (close the GUI / Serial Monitor first, only one program can own the port):
    uv run --with pyserial python behavioral_client.py [COM5] [--auto]

See prototype3/docs/serial-control-behavioral.md.
"""

import sys
import time

from teensy_link import Teensy

N_PRESSES = 5
SETTINGS = {
    "freq": 10, "interTrialWait": 1000,
    "LEDA": "RED", "minA": 0, "maxA": 3200,
    "LEDB": "GREEN", "minB": 0, "maxB": 2000,
    "ref1Led": "YELLOW", "ref1Int": 2400,
    "knobShuffle": 1,
}


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--auto"]
    auto = "--auto" in sys.argv
    responses = []  # the press frames: one per trial
    trial_started_at = {}  # TrialNumber -> time its first Trigger=1 frame arrived

    def on_frame(f):
        if f["Press"] == 1:
            responses.append(f)
            print(f"trial {f['TrialNumber']}: {f['LEDA']}={f[f['LEDA'].capitalize()]} "
                  f"{f['LEDB']}={f[f['LEDB'].capitalize()]}  knobs {f['Knob1']}/{f['Knob2']}")
        elif f["Trigger"] == 1:
            trial_started_at.setdefault(f["TrialNumber"], time.monotonic())

    dev = Teensy(args[0] if args else None, on_frame)
    try:
        dev.configure("BEHAVIORAL", SETTINGS)
        dev.start()
        pressed = set()
        while len(responses) < N_PRESSES:
            dev.listen(0.1)
            if auto:
                # press only during a trial (a PRESS in the ISI would end the next trial at once)
                for n, t0 in list(trial_started_at.items()):
                    if n not in pressed and time.monotonic() - t0 > 2:
                        pressed.add(n)
                        dev.press()
        dev.stop()                        # Behavioral never ends on its own
    finally:
        dev.close()


if __name__ == "__main__":
    main()
