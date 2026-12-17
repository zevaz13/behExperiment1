"""Solid mode example: light Red and Blue, then step Green up live,
send one PRESS, and stop. Prints the frames that carry a press.

Usage (close the GUI / Serial Monitor first, only one program can own the port):
    uv run --with pyserial python solid_client.py            # auto-detect the Teensy
    uv run --with pyserial python solid_client.py COM5       # or name the port

See prototype3/docs/serial-control-solid.md.
"""

import sys

from teensy_link import Teensy

SETTINGS = {"REDLED": 2000, "BLUELED": 800, "hue": 0}  # starting levels


def main() -> None:
    presses = []

    def on_frame(f):
        if f["Press"] == 1:
            presses.append(f)

    dev = Teensy(sys.argv[1] if len(sys.argv) > 1 else None, on_frame)
    try:
        dev.configure("SOLID", SETTINGS)
        dev.start()                       # Red 2000 + Blue 800, steady
        for level in (0, 1000, 2000, 3000):
            dev.set("GREENLED", level)    # applied immediately while running
            dev.listen(1.0)               # hold each level 1 s, frames keep arriving
        dev.press()                       # same as the physical button
        dev.listen(0.5)
        dev.stop()                        # Solid never ends on its own
    finally:
        dev.close()

    for f in presses:
        print("press", f["TrialNumber"], "R Y G B C =", f["Red"], f["Yellow"], f["Green"], f["Blue"], f["Cyan"])


if __name__ == "__main__":
    main()
