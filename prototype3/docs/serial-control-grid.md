# Driving the Teensy from the command line - Grid mode

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

Grid covers a two-dimensional space: LEDA and LEDB each take `steps` equal
values, and every combination (`steps x steps` points) is one trial in which
LEDA + LEDB flicker together against the reference. Points are visited in a
diagonal zig-zag so consecutive trials are neighbours. Optional baselines run
before and after. The run ends on its own with `DONE`.

Every line below can be typed into the Arduino IDE Serial Monitor (38400 baud,
line ending **Newline**) or sent by any program that opens the serial port.
Connection details: `serial-control-onecommand.md`, section 1. Full command and
frame reference: `firmware.md`. Grid works like Linear with a second LED;
`serial-control-linear.md` explains the shared parts (baselines, trial timing)
in more detail.

---

## 1. How Grid mode works

1. **Setup.** `MODE GRID` selects the mode and resets every parameter. Then
   `SET` the two axes (LEDA, LEDB, ranges), `steps`, `order`, timing,
   reference, optional background LEDs, baselines and hue.
2. **Run.** `START` begins the whole sequence immediately. You send nothing
   while it runs; the Teensy streams a frame every 100 ms.
3. **End.** After the last point (and its ISI) the Teensy prints `DONE` and
   returns to idle with no mode selected. `STOP` aborts at any point (no
   `DONE`).

```
      SETUP                       RUN (automatic)                                   END
+-------------------+          +--------------------------------------------------+
| MODE GRID         |  START   | start baselines -> point 1 -> point 2 -> ... ->  |  DONE
| SET LEDA/LEDB ... | -------> | point steps^2 -> end baselines                   | ------> idle
| SET steps, order  |          | each trial followed by the ISI                   |
+-------------------+          +--------------------------------------------------+
                                 STOP at any point -> idle, no DONE
```

### Inside a trial

```
stimulus phase:  LEDA + LEDB at this point's values + bgStim1 + bgStim2
reference phase: ref1 + ref2 + ref3
```

Phases alternate every half period (50 ms at 10 Hz). Trigger HIGH during each
trial and baseline, LOW during the ISI. Baselines: baseline LEDs steady for
`trialLength`, no flicker.

### Axis values and visiting order

Each axis: `value(i) = min + i * (max - min) / (steps - 1)`, i = 0 .. steps-1.

`LEDA RED 0-2000`, `LEDB GREEN 0-1000`, `steps 3`, `order 1`; the numbers are
the trial numbers:

```
LEDB (Green)
  1000 |   6     7     9
   500 |   2     5     8
     0 |   1     3     4
       +------------------
           0   1000  2000    LEDA (Red)
```

Trial 1 = (Red 0, Green 0), trial 2 = (0, 500), trial 3 = (1000, 0), ...,
trial 9 = (2000, 1000). `order` mirrors the same path:

| `order` | Starts at | Effect |
|---|---|---|
| 1 (or 0) | minA, minB | as drawn |
| 2 | minA, maxB | LEDB axis flipped (picture upside down) |
| 3 | maxA, minB | LEDA axis flipped (picture left-right) |
| 4 | maxA, maxB | both flipped |

### Example session, step by step

| # | Host sends | Teensy replies | What happens on the Teensy |
|---|---|---|---|
| 1 | `STOP` | `OK STOP` | Ends anything left running; LEDs off, mode cleared |
| 2 | `MODE GRID` | `OK MODE GRID` | Selects Grid; every parameter back to its default |
| 3 | `SET freq 10, trialLength 2000, interTrialWait 1000` | one `OK SET` per pair | 10 Hz flicker, 2000 ms trials, 1000 ms ISI |
| 4 | `SET LEDA RED, minA 0, maxA 2000` | one `OK SET` per pair | Red is the horizontal axis: 0, 1000, 2000 |
| 5 | `SET LEDB GREEN, minB 0, maxB 1000` | one `OK SET` per pair | Green is the vertical axis: 0, 500, 1000 |
| 6 | `SET steps 3, order 1` | `OK SET steps`, `OK SET order` | 3 x 3 = 9 points, path as drawn above |
| 7 | `SET ref1Led BLUE, ref1Int 780` | one `OK SET` per pair | Blue 780 in the reference phase |
| 8 | `START` | `OK START` | Run begins: 9 trials, each 2000 ms flicker + 1000 ms ISI |
| 9 | (nothing) | `DONE` | 27 s after `START`: run finished, back to idle |

Run time = (nBaselinesStart + steps^2 + nBaselinesEnd) x (trialLength + interTrialWait).
Mind the square: `steps 10` is 100 trials.

---

## 2. Settings

All of Linear's settings (`serial-control-linear.md`, section 2), plus:

| Parameter | Default | Meaning |
|---|---|---|
| `LEDB` | NONE | Second axis LED; must differ from LEDA, bgStim1, bgStim2 |
| `minB`, `maxB` | 0, 2000 | LEDB range, 0-4095 |
| `steps` | 10 | Values per axis, 2-50 (trials = steps^2) |
| `order` | 1 | Visiting path, 0-4 (table above) |

## 3. Frames

| Field | Value in Grid |
|---|---|
| `TrialNumber` | 1..steps^2 for grid points; 1001, 1002... for baselines |
| `Red`..`Cyan` | LEDA and LEDB values in their columns during a trial; baseline LED values during a baseline; 0 during the ISI |
| `LEDA`, `LEDB` | the two axis LEDs' names |
| `Trigger` | 1 during trials and baselines, 0 during the ISI |
| `HUE_*` | sensor readings, or -99 with `hue 0` |
| `Knob1`, `Knob2` | `NONE`; `Press` 0 |

Example, trial 5 above: `FRAME@5@1000@0@500@0@0@-99@-99@-99@-99@-99@RED@GREEN@0@1@NONE@NONE`

## 4. Notes

- The frames give each trial's (LEDA, LEDB) point directly; you do not need to
  recompute the path.
- After `STOP` during an ISI, wait at least `interTrialWait` before the next
  `MODE`/`START` (known issue F3).
- After `DONE` or `STOP` the mode is cleared: the next run needs `MODE` and all
  its `SET`s again.

## 5. Example client

`examples/grid_client.py` runs the example session above, waits for `DONE`, and prints the visiting order (trial -> Red, Green), which matches the picture in section 1. It uses `examples/teensy_link.py`, a small
pyserial helper shared by the examples (`configure()` = `STOP` + `MODE` + one
`SET` per line with each reply checked; `start()`, `stop()`, `press()`,
`wait_for()`, frames parsed into dicts). Close the GUI and the Serial Monitor
first, then:

```
cd prototype3/docs/examples
uv run --with pyserial python grid_client.py          # auto-detect the Teensy
uv run --with pyserial python grid_client.py COM5     # explicit port
```
