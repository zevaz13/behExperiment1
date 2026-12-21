# configurableFirmware (prototype3) - Firmware reference

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

Firmware for the Teensy 4.0 stimulator PCB with five LED channels (Red, Yellow,
Green, Blue, Cyan). Every experiment is configured at runtime over USB serial;
nothing needs reflashing between experiments.

Sketch: `prototype3/configurableFirmware/configurableFirmware.ino`
Build: Arduino IDE + Teensyduino, board Teensy 4.0.
Libraries: `TeensyThreads`, `Bounce`, `Entropy`, `Adafruit_TCS34725` (`IntervalTimer` is part of the Teensy core).

Related documents: `state-machine.md` (states, inputs, outputs and transitions in detail),
`gui.md` (the PC application), `serial-control-<mode>.md`
(one per mode: driving the Teensy from the command line or your own program).

---

## 1. Hardware

| Signal | Pin | Notes |
|---|---|---|
| Yellow LED | 0 | PWM, 12-bit (0-4095) |
| Red LED | 1 | PWM |
| Blue LED | 2 | PWM |
| Green LED | 3 | PWM |
| Cyan LED | 4 | PWM |
| Trigger out | 6 | HIGH while a stimulus (or baseline) trial is on; for EEG time-locking |
| Button in | 12 | Participant response (Solid, Behavioral) |
| Knob A / B | 20 / 21 | Analog in, Behavioral only |
| Hue sensor | I2C | Optional TCS34725 colour sensor |

All LED intensities everywhere in the protocol are 0-4095 (12-bit PWM).

---

## 2. Architecture

| File | Responsibility |
|---|---|
| `configurableFirmware.ino` | `setup()`, `loop()`, experiment thread (dispatch to the active mode) |
| `pinDefs.h` | Pin numbers |
| `globals.h/.cpp` | State machine, every parameter, `ledVal[]`, defaults (`applyDefaults()`) |
| `serialParser.h/.cpp` | Reads and executes commands (`MODE`, `SET`, `GET`, `START`, `STOP`, `PRESS`, `STIM`) |
| `dataFrame.h/.cpp` | Builds and prints the `FRAME@...` line |
| `timerManager.h/.cpp` | Flicker timer and the 100 ms frame timer |
| `ledControl.h/.cpp` | LED pin setup, `allLedsOff()` |
| `hueSensor.h/.cpp` | TCS34725 init and reading |
| `baselineRunner.h/.cpp` | Baseline trials (shared by Linear, Grid, Custom) |
| `solidMode`, `linearMode`, `gridMode`, `behavioralMode`, `customMode`, `oneCmdMode` | One file pair per experiment mode |

Three things run concurrently:

1. **`loop()`** (main thread): reads the hue sensor when enabled, then reads and
   executes one serial command. All `OK`/`ERR` replies come from here.
2. **Experiment thread** (TeensyThreads): idles until `START`, then runs the
   active mode's function (`runLinear()` etc.). When it returns it turns
   everything off, resets the state to IDLE, and prints `DONE` if the run ended
   on its own (not via `STOP`).
3. **Hardware timers** (`IntervalTimer`):
   - Frame timer, every 100 ms: prints one `FRAME@` line while running.
   - Flicker timer, every half period (`1 000 000 / (2 * freq)` us): alternates
     the LEDs between the stimulus phase and the reference phase.

At power-up `setup()` seeds the random generator from the hardware TRNG, so
Behavioral's random walk differs on every power-up. It prints `Ready.` once the
host opens the port.

---

## 3. State machine

```
            MODE X                 START
  IDLE  ------------>  CONFIGURED  ------->  RUNNING
   ^                    |   ^                  |
   |                    | MODE Y (switch)      | run ends on its own -> DONE
   +----- STOP ---------+---+------------------+ STOP (from any state)
```

- `MODE X` selects a mode **and resets every parameter to its default**.
- `SET` is accepted only in CONFIGURED (exception: Solid's `<COLOR>LED` while running).
- `START` moves to RUNNING. Frames stream only while RUNNING.
- `STOP` always returns to IDLE and clears the mode. The next run needs
  `MODE` again (and therefore all its `SET`s again).
- A run that finishes by itself also returns to IDLE with no mode.

Full description, including each mode's run-level states: `state-machine.md`.

---

## 4. Commands (host -> Teensy)

One command per line, terminated by `\n`. 38400 baud (USB serial; the baud
value is nominal). Command words are accepted in all upper or all lower case
(`START`, `start`; not `Start`); parameter names are case-sensitive
(`trialLength`, not `triallength`).

| Command | Valid when | Reply |
|---|---|---|
| `MODE <SOLID\|LINEAR\|GRID\|BEHAVIORAL\|CUSTOM\|ONECMD>` | not running | `OK MODE X` / `ERR unknown mode: X` / `ERR busy` |
| `SET p v[, p v ...]` | CONFIGURED (Solid: also RUNNING) | one `OK SET p` or `ERR unknown param: p v` per pair; `ERR no mode selected` in IDLE, `ERR busy` while running |
| `GET` | always | every parameter as `key=value`, last line `mode=X`. In Custom also `nStims`, `stimReps`, `stim1`..`stim<nStims>` before `mode=` |
| `GET p` | always | `p=value` |
| `START` | CONFIGURED | `OK START` / `ERR no mode selected` / `ERR busy` / `ERR no stimuli` (Custom) / `ERR hue sensor not connected` |
| `STOP` | always | `OK STOP` |
| `PRESS` | running Solid or Behavioral | `OK PRESS` / `ERR PRESS only valid ...` |
| `STIM R Y G B C` | running ONECMD, no trial in progress | `OK STIM` / `ERR busy` / `ERR bad stim` / `ERR STIM only valid in ONECMD mode while running` |

Unknown lines: `ERR unknown command: <line>`.

`SET` takes several pairs on one line, separated by comma + space:
`SET freq 20, trialLength 2000, ref1Led BLUE, ref1Int 780`.

### Teensy -> host messages

| Line | Meaning |
|---|---|
| `Ready.` | Boot finished |
| `OK ...` / `ERR ...` | Reply to a command |
| `key=value` | `GET` response lines |
| `FRAME@...` | Data frame, every 100 ms while running (section 6) |
| `DONE` | Linear/Grid/Custom: the whole run finished on its own. ONECMD: one stimulus (trial + ISI) finished, ready for the next `STIM`. Never after `STOP`. |

---

## 5. Parameters

Numeric values out of range are clamped where a range is given. Values that do
not parse as numbers become 0 (no error). LED names: `RED`, `YELLOW`, `GREEN`,
`BLUE`, `CYAN`, `NONE` (any case).

| Parameter | Default | Range | Used by |
|---|---|---|---|
| `freq` | 10 | 1-500 Hz | all flickering modes |
| `trialLength` | 3000 | ms (not range-checked, keep > 0) | Linear, Grid, Custom, ONECMD, baselines |
| `interTrialWait` | 750 | ms (not range-checked) | all except Solid |
| `steps` | 10 | 2-50 | Linear (steps), Grid (steps x steps) |
| `order` | 1 | 0-4 | Grid traversal: 1 standard, 2 flip LEDB axis, 3 flip LEDA axis, 4 flip both (0 = 1) |
| `nBaselinesStart`, `nBaselinesEnd` | 0 | count | Linear, Grid, Custom |
| `LEDA`, `LEDB` | NONE | LED name | Linear (A), Grid, Behavioral |
| `minA`, `maxA` | 0, 3200 | 0-4095 | Linear, Grid, Behavioral |
| `minB`, `maxB` | 0, 2000 | 0-4095 | Grid, Behavioral |
| `bgStim1Led`/`bgStim1Int`, `bgStim2Led`/`bgStim2Int` | NONE, 0 | LED, 0-4095 | Linear, Grid, Behavioral (on during the stimulus phase) |
| `ref1Led`/`ref1Int` ... `ref3Led`/`ref3Int` | NONE, 0 | LED, 0-4095 | every flickering mode (reference phase) |
| `baselineLed1`/`baselineLed1Val` ... `3` | NONE, 0 | LED, 0-4095 | baseline trials (solid, no flicker) |
| `hue` | 0 | 0/1 | all except Behavioral (rejected there) |
| `knobShuffle` | 0 | 0/1 | Behavioral: random knob-to-LED swap per trial |
| `REDLED` ... `CYANLED` | 0 | 0-4095 | Solid: LED levels, applied live while running |
| `nStims` | 0 | 0-50 | Custom: rows in the stimulus table |
| `stimReps` | 1 | 1-20 | Custom: repetitions per row (blocked) |
| `stim<N>` | 0 0 0 0 0 | five ints 0-4095, `R Y G B C` | Custom: row N (1-50) |

LED-role rule: within one phase group (stimulus: LEDA/LEDB/bgStim1/bgStim2;
reference: ref1-3; baseline: baselineLed1-3) the same LED cannot be assigned
twice; such a `SET` gets `ERR unknown param: <p v>` and the old value stays.
The same LED may appear in different groups.

---

## 6. The data frame

### What it is

While RUNNING, the frame timer prints one line every 100 ms:

```
FRAME@TrialNumber@Red@Yellow@Green@Blue@Cyan@HUE_R@HUE_G@HUE_B@HUE_CT@HUE_L@LEDA@LEDB@Press@Trigger@Knob1@Knob2
```

17 fields after `FRAME`, separated by `@`. Nothing is printed while IDLE or
CONFIGURED. The frame has no timestamp: it is a periodic snapshot of the
Teensy's state, so the receiver timestamps on arrival (or counts frames x 100 ms).

### Field by field (Teensy's point of view)

| Field | Source on the Teensy | Meaning |
|---|---|---|
| `TrialNumber` | `trCnt` | Current trial. Stimulus trials 1, 2, 3...; baseline trials 1001, 1002... (start baselines first, end baselines continue the numbering). Solid: number of presses. ONECMD: number of `STIM`s played (0 before the first). |
| `Red`..`Cyan` | `ledVal[]` | The **stimulus-phase** intensity of each LED for the current trial, not the instantaneous PWM: while flickering, the LEDs alternate between these values and the reference LEDs every half period, and the frame always reports the stimulus side. During a baseline trial: the baseline LED values. Between trials (ISI): 0. Reference and background (`bgStim`) intensities are not in the frame; they are fixed by the configuration. |
| `HUE_R`, `HUE_G`, `HUE_B` | TCS34725 raw counts | Latest reading, or -99 when hue is off. The sensor integrates for ~101 ms and is read in `loop()`, so consecutive frames can repeat a value. |
| `HUE_CT`, `HUE_L` | computed from the raw counts | Colour temperature (K) and lux, or -99. |
| `LEDA`, `LEDB` | `ledA`, `ledB` | Name of the LED assigned to the role, or `NONE`. The intensity is in the matching colour column. Always `NONE` in Custom and ONECMD. |
| `Press` | `pressFlag` | 1 on the first frame after a button press or `PRESS` (Solid, Behavioral), then 0. |
| `Trigger` | `trigFlag` | 1 while the trigger pin is HIGH (a trial is on), 0 otherwise. |
| `Knob1`, `Knob2` | `knobsSwapped` | Behavioral: which role (`LEDA`/`LEDB`) each physical knob drives. `NONE` otherwise. |

### Per mode

| Mode | TrialNumber | LED columns | Trigger |
|---|---|---|---|
| Solid | press count | the five `<COLOR>LED` levels | 0 |
| Linear | 1..steps, baselines 1001+ | LEDA's step value | 1 during each trial |
| Grid | 1..steps^2, baselines 1001+ | LEDA and LEDB at the current grid point | 1 during each trial |
| Behavioral | trial count | LEDA/LEDB from the knobs, live | 1 until the press |
| Custom | 1..nStims*stimReps, baselines 1001+ | all five from the current table row (row = (trial-1)/stimReps + 1) | 1 during each trial |
| ONECMD | STIM count | the five values of the last `STIM` during its trial, 0 otherwise | 1 during the trial |

Behavioral press: the firmware prints an extra frame immediately at the press,
carrying `Press=1` and the pressed intensities, before turning the LEDs off.

### Reading it

- Split on `@`; the first item must be `FRAME` and there must be 18 items.
- Fields 1-11 and 14-15 are integers; 12, 13, 16, 17 are strings.
- Discard lines that do not match: frames and replies come from different
  contexts on the Teensy and can, rarely, be cut into each other mid-line
  (known issue F2, section 8).

---

## 7. Modes

All flickering modes use the same two-phase flicker at `freq`: stimulus phase
(mode-specific LEDs) alternating with the reference phase (`ref1-3` at their
intensities). The trigger pin is HIGH for the duration of each trial.

**Solid** - The five LEDs are held at `REDLED`..`CYANLED`, changeable live with
`SET` while running. The button (or `PRESS`) increments the trial counter and
flags `Press=1`. Runs until `STOP`.

**Linear** - LEDA sweeps from `minA` to `maxA` in `steps` equal steps, one
trial per step, against the reference. Background LEDs are on in the stimulus
phase. Baselines (solid baseline LEDs, no flicker) before and after. Ends with `DONE`.

**Grid** - LEDA and LEDB together cover a `steps x steps` grid, visited in a
diagonal zig-zag so consecutive points are neighbours; `order` flips axes.
Baselines as Linear. Ends with `DONE`.

**Behavioral** - LEDA and LEDB follow the two knobs live. Each trial starts at
a target point (the knobs are re-anchored so the participant does not have to
return them). A press ends the trial and records the values; after the ISI the
next target is a random jump of a third of the range from the pressed point.
`knobShuffle` randomly swaps which knob drives which LED per trial. No
baselines, no hue, no trial length. Runs until `STOP`.

**Custom** - A table of up to 50 stimuli, each an intensity for all five LEDs,
presented in table order, each repeated `stimReps` times back to back, against
the reference. Baselines as Linear. Ends with `DONE`.

**ONECMD (One command)** - Settings (`freq`, `trialLength`, `interTrialWait`,
`ref1-3`, `hue`) are sent once, then `START` arms the session: frames stream,
LEDs stay off, nothing is presented. Each `STIM R Y G B C`:

1. Reply `OK STIM`; trial counter +1; the five values become the stimulus.
2. Trigger HIGH, flicker (five LEDs vs reference) for `trialLength`.
3. Trigger LOW, LEDs off, wait `interTrialWait`.
4. Print `DONE`; the next `STIM` is accepted.

A `STIM` during steps 1-3 gets `ERR busy` and is discarded. `STOP` ends the
session at any point (mid-trial or mid-ISI) without `DONE`. No baselines, no
countdown, never ends on its own. Built for interactive use and for external
programs; see `serial-control-onecommand.md`.

---

## 8. Known limitations

- F2: frame lines and replies can rarely interleave mid-line.
- F4: `trialLength`/`interTrialWait` are not range-checked; a negative value
  becomes a very long wait.

## 9. Testing

Manual checklists in `configurableFirmware/tests/`, run from the Arduino IDE
Serial Monitor (38400 baud, Newline line ending). They are numbered to be run in
order: each one builds on the previous, from the bare protocol to the modes that
need extra hardware.

| File | Covers | Needs |
|---|---|---|
| `01_basics_commands_states_frames.md` | MODE/SET/GET/START/STOP, the three states, the FRAME line | bare Teensy |
| `02_solid_static_leds_and_press.md` | Solid: static LEDs, `SET` while running, `PRESS` | bare Teensy (button optional) |
| `03_linear_one_led_sweep_baselines.md` | Linear: sweep, flicker, background, baselines, LED rules | bare Teensy |
| `04_grid_two_led_sweep.md` | Grid: two-LED sweep, `order` | bare Teensy |
| `05_custom_stimulus_table.md` | Custom: stimulus table, repetitions | bare Teensy |
| `06_run_end_done_vs_stop.md` | `DONE` at the end of a run vs `STOP` | bare Teensy |
| `07_onecmd_one_stimulus_per_command.md` | ONECMD: arm, `STIM`, per-trial `DONE` | bare Teensy |
| `08_behavioral_knobs_and_button.md` | Behavioral: knobs, button, press frame | knobs, button |
| `09_behavioral_knob_shuffle.md` | Behavioral knob shuffle | knobs, button |
| `10_hue_sensor.md` | Hue sensor in every mode that supports it | hue sensor |

The full-rig checklist across all modes is `docs/prototype3/hardware-test-plan.md`.
