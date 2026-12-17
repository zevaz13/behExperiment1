# Driving the Teensy from the command line - Solid mode

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

Solid holds the five LEDs at steady (non-flickering) levels that you can change
while it runs. It is the simplest mode: useful to check the LEDs, to calibrate
with the hue sensor, or to let a participant report (button) on a steady light.

Every line below can be typed into the Arduino IDE Serial Monitor (38400 baud,
line ending **Newline**) or sent by any program that opens the serial port.
Connection details: `serial-control-onecommand.md`, section 1. Full command and
frame reference: `firmware.md`.

---

## 1. How Solid mode works

1. **Setup.** `MODE SOLID` selects the mode and resets every parameter. You
   may set the starting LED levels (`SET REDLED 2000`, ...) and `hue`. The
   LEDs do not light yet.
2. **Run.** `START` turns the LEDs on at the levels set (0 if not set) and
   starts the 100 ms data frames. From here, every `SET <COLOR>LED <value>`
   changes that LED immediately. The physical button, or the `PRESS` command,
   counts a press.
3. **End.** Solid never ends on its own and never sends `DONE`. `STOP` turns
   everything off.

```
      SETUP                  RUN                                           END
+------------------+          +--------------------------------------+
| MODE SOLID       |  START   |  LEDs steady at <COLOR>LED values    |   STOP
| SET REDLED ...   | -------> |  SET <COLOR>LED v  -> changes now    | --------> idle, LEDs off
| SET hue 1        |          |  button / PRESS    -> press counted  |
+------------------+          +--------------------------------------+
  LEDs still off                runs until STOP, no DONE
```

### Example session, step by step

| # | Host sends | Teensy replies | What happens on the Teensy |
|---|---|---|---|
| 1 | `STOP` | `OK STOP` | Ends anything left running; LEDs off, mode cleared |
| 2 | `MODE SOLID` | `OK MODE SOLID` | Selects Solid; every parameter back to its default |
| 3 | `SET REDLED 2000, BLUELED 800` | `OK SET REDLED`, `OK SET BLUELED` | Stores the starting levels; LEDs still off |
| 4 | `START` | `OK START` | Red 2000 and Blue 800 light, steady; frames every 100 ms |
| 5 | `SET GREENLED 1500` | `OK SET GREENLED` | Green lights at 1500 immediately; Red and Blue unchanged |
| 6 | `SET REDLED 0` | `OK SET REDLED` | Red goes off |
| 7 | `PRESS` (or the button) | `OK PRESS` (button: no reply) | TrialNumber +1; the next frame has `Press=1` |
| 8 | `STOP` | `OK STOP` | All LEDs off, frames stop, mode cleared |

---

## 2. Settings

| Parameter | Default | When | Meaning |
|---|---|---|---|
| `REDLED`, `YELLOWLED`, `GREENLED`, `BLUELED`, `CYANLED` | 0 | before or after `START` | LED level, 0-4095 (larger values clamped). Before `START`: starting level. After: applied immediately |
| `hue` | 0 | before `START` | 1 = read the hue sensor into the frames; `START` fails with `ERR hue sensor not connected` if it is missing |

Solid is the only mode that accepts `SET` while running. Flicker, timing and
reference parameters are ignored in Solid.

## 3. Frames

| Field | Value in Solid |
|---|---|
| `TrialNumber` | number of presses so far (0 at start) |
| `Red`..`Cyan` | current level of each LED |
| `HUE_*` | sensor readings, or -99 with `hue 0` |
| `Press` | 1 on the first frame after a press, then 0 |
| `Trigger` | always 0 |
| `LEDA`, `LEDB`, `Knob1`, `Knob2` | `NONE` |

Example after step 7: `FRAME@1@0@0@1500@800@0@-99@-99@-99@-99@-99@NONE@NONE@1@0@NONE@NONE`

## 4. Notes

- The hue sensor integrates for ~101 ms; after changing a level, wait two or
  three frames before trusting the hue values.
- When sweeping levels from a program, there is no reply to wait for other
  than `OK SET`; pace the changes yourself.

## 5. Example client

`examples/solid_client.py` lights Red and Blue, steps Green 0 -> 3000 live (1 s per level), sends one `PRESS`, stops, and prints the press frame. It uses `examples/teensy_link.py`, a small
pyserial helper shared by the examples (`configure()` = `STOP` + `MODE` + one
`SET` per line with each reply checked; `start()`, `stop()`, `press()`,
`wait_for()`, frames parsed into dicts). Close the GUI and the Serial Monitor
first, then:

```
cd prototype3/docs/examples
uv run --with pyserial python solid_client.py          # auto-detect the Teensy
uv run --with pyserial python solid_client.py COM5     # explicit port
```
