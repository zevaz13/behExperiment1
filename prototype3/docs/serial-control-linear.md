# Driving the Teensy from the command line - Linear mode

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

Linear sweeps one LED (LEDA) from `minA` to `maxA` in equal steps. Each step
is one trial in which LEDA flickers against the reference, followed by the
ISI. Optional baseline trials (steady light, no flicker) run before and after
the sweep. The run ends on its own with `DONE`.

Every line below can be typed into the Arduino IDE Serial Monitor (38400 baud,
line ending **Newline**) or sent by any program that opens the serial port.
Connection details: `serial-control-onecommand.md`, section 1. Full command and
frame reference: `firmware.md`.

---

## 1. How Linear mode works

1. **Setup.** `MODE LINEAR` selects the mode and resets every parameter. Then
   `SET` the sweep (LEDA, range, steps), timing, reference, optional
   background LEDs, baselines and hue.
2. **Run.** `START` begins the whole sequence immediately. You send nothing
   while it runs; the Teensy streams a frame every 100 ms.
3. **End.** After the last trial (and its ISI) the Teensy prints `DONE` and
   returns to idle with no mode selected. `STOP` aborts at any point (no
   `DONE`).

```
      SETUP                       RUN (automatic)                                   END
+-------------------+          +--------------------------------------------------+
| MODE LINEAR       |  START   | start baselines -> step 1 -> step 2 -> ... ->    |  DONE
| SET LEDA ...      | -------> | step N -> end baselines                          | ------> idle
| SET steps ...     |          | each trial followed by the ISI                   |
+-------------------+          +--------------------------------------------------+
                                 STOP at any point -> idle, no DONE
```

### Inside a trial

The stimulus and reference phases alternate every half period
(`1 / (2 * freq)`, 50 ms at 10 Hz):

```
stimulus phase:  LEDA at this step's value  + bgStim1 + bgStim2
reference phase: ref1 + ref2 + ref3
```

A baseline trial is different: the baseline LEDs are on, steady, for
`trialLength`; nothing flickers. Trigger is HIGH during every trial and every
baseline, LOW during the ISI.

### Step values

```
value(i) = minA + i * (maxA - minA) / (steps - 1),   i = 0 .. steps-1
```

`minA 0, maxA 3000, steps 3` gives 0, 1500, 3000.

### Example session, step by step

Sweep Red 0 -> 3000 in 3 steps against Green 1500, one Yellow baseline at each end:

| # | Host sends | Teensy replies | What happens on the Teensy |
|---|---|---|---|
| 1 | `STOP` | `OK STOP` | Ends anything left running; LEDs off, mode cleared |
| 2 | `MODE LINEAR` | `OK MODE LINEAR` | Selects Linear; every parameter back to its default |
| 3 | `SET freq 10, trialLength 2000, interTrialWait 1000` | one `OK SET` per pair | 10 Hz flicker, 2000 ms trials, 1000 ms ISI |
| 4 | `SET LEDA RED, minA 0, maxA 3000, steps 3` | one `OK SET` per pair | Red is swept: 0, 1500, 3000 |
| 5 | `SET ref1Led GREEN, ref1Int 1500` | one `OK SET` per pair | Green 1500 in the reference phase |
| 6 | `SET nBaselinesStart 1, nBaselinesEnd 1, baselineLed1 YELLOW, baselineLed1Val 1000` | one `OK SET` per pair | One steady Yellow 1000 baseline before and after the sweep |
| 7 | `START` | `OK START` | Run begins (timeline below) |
| 8 | (nothing) | `DONE` | 15 s after `START`: run finished, back to idle |

Timeline after `START` (5 trials x (2000 + 1000) ms = 15 s):

```
TrialNumber  What is on                              Trigger  Duration
1001         Yellow 1000 steady (start baseline)     HIGH     2000 ms
  -          all off (ISI)                           LOW      1000 ms
1            Red 0     | Green 1500  flicker         HIGH     2000 ms
  -          all off                                 LOW      1000 ms
2            Red 1500  | Green 1500  flicker         HIGH     2000 ms
  -          all off                                 LOW      1000 ms
3            Red 3000  | Green 1500  flicker         HIGH     2000 ms
  -          all off                                 LOW      1000 ms
1002         Yellow 1000 steady (end baseline)       HIGH     2000 ms
  -          all off                                 LOW      1000 ms
DONE
```

Run time = (nBaselinesStart + steps + nBaselinesEnd) x (trialLength + interTrialWait).

---

## 2. Settings

| Parameter | Default | Meaning |
|---|---|---|
| `freq` | 10 | Flicker frequency, 1-500 Hz |
| `trialLength` | 3000 | Trial and baseline duration, ms (keep > 0; not range-checked) |
| `interTrialWait` | 750 | ISI after every trial and baseline, ms (not range-checked) |
| `LEDA` | NONE | Swept LED: `RED`, `YELLOW`, `GREEN`, `BLUE`, `CYAN`. Must be set, or the stimulus phase shows only the background |
| `minA`, `maxA` | 0, 3200 | Sweep range, 0-4095 |
| `steps` | 10 | Number of trials in the sweep, 2-50 |
| `bgStim1Led`/`bgStim1Int`, `bgStim2Led`/`bgStim2Int` | NONE, 0 | Background LEDs, on at a fixed level during the stimulus phase |
| `ref1Led`/`ref1Int` ... `ref3Led`/`ref3Int` | NONE, 0 | Reference LEDs, on during the reference phase |
| `nBaselinesStart`, `nBaselinesEnd` | 0 | Baseline trials before / after the sweep |
| `baselineLed1`/`baselineLed1Val` ... `3` | NONE, 0 | LEDs on (steady) during baseline trials |
| `hue` | 0 | 1 = read the hue sensor into the frames; `START` fails with `ERR hue sensor not connected` if missing |

The same LED cannot be used twice within the stimulus group (LEDA, bgStim1,
bgStim2), the reference group, or the baseline group; such a `SET` gets
`ERR unknown param`. `GET` shows every current value.

## 3. Frames

| Field | Value in Linear |
|---|---|
| `TrialNumber` | 1..steps for the sweep; 1001, 1002... for baselines (end baselines continue the numbering) |
| `Red`..`Cyan` | LEDA's value in its column during a trial; baseline LED values during a baseline; 0 during the ISI |
| `HUE_*` | sensor readings, or -99 with `hue 0` |
| `LEDA` | the swept LED's name |
| `Trigger` | 1 during trials and baselines, 0 during the ISI |
| `LEDB`, `Knob1`, `Knob2` | `NONE`; `Press` 0 |

Background and reference levels are not in the frame; they are fixed by the settings.

Example, trial 2: `FRAME@2@1500@0@0@0@0@-99@-99@-99@-99@-99@RED@NONE@0@1@NONE@NONE`

## 4. Notes

- To know where the run is, follow `TrialNumber` and `Trigger` in the frames;
  wait for `DONE` for the end.
- After `STOP` during an ISI, wait at least `interTrialWait` before the next
  `MODE`/`START`: the old run only notices the stop when its ISI ends (known
  issue F3).
- After `DONE` or `STOP` the mode is cleared: the next run needs `MODE` and all
  its `SET`s again.

## 5. Example client

`examples/linear_client.py` runs the example session above, waits for `DONE`, and prints the LED values of every trial and baseline. It uses `examples/teensy_link.py`, a small
pyserial helper shared by the examples (`configure()` = `STOP` + `MODE` + one
`SET` per line with each reply checked; `start()`, `stop()`, `press()`,
`wait_for()`, frames parsed into dicts). Close the GUI and the Serial Monitor
first, then:

```
cd prototype3/docs/examples
uv run --with pyserial python linear_client.py          # auto-detect the Teensy
uv run --with pyserial python linear_client.py COM5     # explicit port
```
