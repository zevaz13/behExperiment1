# Driving the Teensy from the command line - Custom mode

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

Custom plays a table of stimuli you define. Each row sets all five LEDs
(Red, Yellow, Green, Blue, Cyan) and flickers against the reference for one
trial. Rows play in table order, each repeated `stimReps` times back to back.
Optional baselines run before and after. The run ends on its own with `DONE`.

Use it when you know in advance which colour mixes to present. To choose each
stimulus as you go, use One command mode instead
(`serial-control-onecommand.md`).

Every line below can be typed into the Arduino IDE Serial Monitor (38400 baud,
line ending **Newline**) or sent by any program that opens the serial port.
Connection details: `serial-control-onecommand.md`, section 1. Full command and
frame reference: `firmware.md`.

---

## 1. How Custom mode works

1. **Setup.** `MODE CUSTOM` selects the mode and resets every parameter,
   including the table (empty). Then `SET` the number of rows (`nStims`), each
   row (`stim1`, `stim2`, ...), `stimReps`, timing, reference, baselines and hue.
2. **Run.** `START` plays the whole table immediately. You send nothing while
   it runs; the Teensy streams a frame every 100 ms.
3. **End.** After the last trial (and its ISI) the Teensy prints `DONE` and
   returns to idle with no mode selected. `STOP` aborts at any point (no
   `DONE`).

```
      SETUP                        RUN (automatic)                                  END
+--------------------+          +--------------------------------------------------+
| MODE CUSTOM        |  START   | start baselines -> row 1 x stimReps ->           |  DONE
| SET nStims 3       | -------> | row 2 x stimReps -> ... -> row nStims x stimReps | ------> idle
| SET stim1 ... stim3|          | -> end baselines; each trial followed by the ISI |
+--------------------+          +--------------------------------------------------+
                                  STOP at any point -> idle, no DONE
```

### Inside a trial

```
stimulus phase:  all five LEDs at the row's values (R Y G B C)
reference phase: ref1 + ref2 + ref3
```

Phases alternate every half period (50 ms at 10 Hz). Trigger HIGH during each
trial and baseline, LOW during the ISI. Baselines: baseline LEDs steady for
`trialLength`, no flicker. There are no LEDA/LEDB or background LEDs in Custom:
each row sets every LED.

### The table

A row is one parameter whose value is five integers in the order
**R Y G B C**, 0-4095 each:

```
SET stim1 1100 2000 600 0 1200
          R    Y    G   B C
```

| Row | Red | Yellow | Green | Blue | Cyan |
|---|---|---|---|---|---|
| `stim1` | 1100 | 2000 | 600 | 0 | 1200 |
| `stim2` | 1700 | 0 | 800 | 1000 | 1200 |
| `stim3` | 0 | 2300 | 0 | 780 | 0 |

`nStims` says how many rows play (rows above it are ignored). With
`stimReps 2` the trials are:

```
TrialNumber   1      2      3      4      5      6
Row           stim1  stim1  stim2  stim2  stim3  stim3
```

Row of a trial = (TrialNumber - 1) / stimReps + 1 (integer division).

### Example session, step by step

| # | Host sends | Teensy replies | What happens on the Teensy |
|---|---|---|---|
| 1 | `STOP` | `OK STOP` | Ends anything left running; LEDs off, mode cleared |
| 2 | `MODE CUSTOM` | `OK MODE CUSTOM` | Selects Custom; every parameter back to its default, table empty |
| 3 | `SET freq 10, trialLength 2000, interTrialWait 1000` | one `OK SET` per pair | 10 Hz flicker, 2000 ms trials, 1000 ms ISI |
| 4 | `SET ref1Led BLUE, ref1Int 780, ref2Led YELLOW, ref2Int 2300` | one `OK SET` per pair | Reference phase: Blue 780 + Yellow 2300 |
| 5 | `SET nStims 3, stimReps 2` | `OK SET nStims`, `OK SET stimReps` | Three rows, each played twice |
| 6 | `SET stim1 1100 2000 600 0 1200` | `OK SET stim1` | Row 1 stored |
| 7 | `SET stim2 1700 0 800 1000 1200` | `OK SET stim2` | Row 2 stored |
| 8 | `SET stim3 0 2300 0 780 0` | `OK SET stim3` | Row 3 stored |
| 9 | `GET` | all parameters, then `nStims=3`, `stimReps=2`, `stim1=1100 2000 600 0 1200`, ..., `mode=CUSTOM` | Check the table before starting |
| 10 | `START` | `OK START` | Run begins: 6 trials, each 2000 ms flicker + 1000 ms ISI |
| 11 | (nothing) | `DONE` | 18 s after `START`: run finished, back to idle |

Rows can also go on one line with the other settings:
`SET nStims 2, stim1 1100 2000 600 0 1200, stim2 1700 0 800 1000 1200`.

Run time = (nBaselinesStart + nStims x stimReps + nBaselinesEnd) x (trialLength + interTrialWait).

---

## 2. Settings

| Parameter | Default | Meaning |
|---|---|---|
| `freq` | 10 | Flicker frequency, 1-500 Hz |
| `trialLength` | 3000 | Trial and baseline duration, ms (keep > 0; not range-checked) |
| `interTrialWait` | 750 | ISI after every trial and baseline, ms (not range-checked) |
| `nStims` | 0 | Rows played, 0-50. `START` with 0 gives `ERR no stimuli` |
| `stim1` ... `stim50` | 0 0 0 0 0 | Row values `R Y G B C`, 0-4095 each. Not exactly five integers -> `ERR unknown param` |
| `stimReps` | 1 | Repetitions of each row, back to back, 1-20 |
| `ref1Led`/`ref1Int` ... `ref3Led`/`ref3Int` | NONE, 0 | Reference LEDs |
| `nBaselinesStart`, `nBaselinesEnd` | 0 | Baseline trials before / after the table |
| `baselineLed1`/`baselineLed1Val` ... `3` | NONE, 0 | LEDs on (steady) during baselines |
| `hue` | 0 | 1 = read the hue sensor into the frames; `START` fails with `ERR hue sensor not connected` if missing |

There is no shuffling: the order is always the table order. To present a
different order, rewrite the rows.

## 3. Frames

| Field | Value in Custom |
|---|---|
| `TrialNumber` | 1..nStims x stimReps; 1001, 1002... for baselines |
| `Red`..`Cyan` | the current row's five values during a trial; baseline LED values during a baseline; 0 during the ISI |
| `Trigger` | 1 during trials and baselines, 0 during the ISI |
| `HUE_*` | sensor readings, or -99 with `hue 0` |
| `LEDA`, `LEDB`, `Knob1`, `Knob2` | `NONE`; `Press` 0 |

Example, trial 3 (row 2): `FRAME@3@1700@0@800@1000@1200@-99@-99@-99@-99@-99@NONE@NONE@0@1@NONE@NONE`

## 4. Notes

- `GET stim2` returns a single row: `stim2=1700 0 800 1000 1200`.
- After `STOP` during an ISI, wait at least `interTrialWait` before the next
  `MODE`/`START` (known issue F3).
- After `DONE` or `STOP` the mode is cleared, and the next `MODE` empties the
  table: every run needs `MODE` and all its `SET`s, including the rows, again.

## 5. Example client

`examples/custom_client.py` runs the example session above (the table goes in as `stim<N>` parameters), waits for `DONE`, and prints which row each trial showed. It uses `examples/teensy_link.py`, a small
pyserial helper shared by the examples (`configure()` = `STOP` + `MODE` + one
`SET` per line with each reply checked; `start()`, `stop()`, `press()`,
`wait_for()`, frames parsed into dicts). Close the GUI and the Serial Monitor
first, then:

```
cd prototype3/docs/examples
uv run --with pyserial python custom_client.py          # auto-detect the Teensy
uv run --with pyserial python custom_client.py COM5     # explicit port
```
