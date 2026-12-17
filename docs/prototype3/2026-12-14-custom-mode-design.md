# Custom mode design (prototype3)

Status: implemented (P3-M1), hardware-verified on the rig 2026-12-15 except the
hue run. Reference documentation: `prototype3/docs/firmware.md`, `gui.md`.
Differences from this design:
- The row limit is `MAX_CUSTOM_STIMS` (Grid already used `MAX_STIMS`).
- `CustomSessionPage` subclasses `LinearSessionPage` through small hooks
  (`_MODE`, `_experimental_trials()`, `_summary()`).
- Runs that finish on their own end with `DONE` (added in P3-M2).

## Intent

Add a fifth experiment mode, **Custom**, to the configurableFirmware (Teensy 4.0)
and its GUI. It presents a researcher-defined list of stimuli. Each stimulus is a
mixture of all five LEDs (Red, Yellow, Green, Blue, Cyan, 0-4095 each) that
flickers against the reference, the same two-phase flicker used by Linear/Grid.

Why: to test SSVEP responses to specific color combinations, including zooming in
on points already covered by Linear and Grid runs. Example: stim 1 = R1100 Y2000
G600 B0 C1200, stim 2 = R1700 Y0 G800 B1000 C1200, both against reference
B780 + Y2300.

The users are researchers who should be able to tell what order was presented
without keeping extra records, so the order is the table order, never shuffled.

## Goals

- New Custom config screen: timing params, a stimulus table (up to 50 rows,
  columns R/Y/G/B/C), reference LEDs, baselines, hue, saving.
- Load/Save config files that restore every setting including the table.
- Rows presented in table order, each repeated `stimReps` times back-to-back
  (blocked: 1 1 1 2 2 2).
- Session screen like Linear's, with progress counting every repetition.

## Non-goals / anti-goals

- No interleaved or randomized order (users repeat the run instead).
- No per-row reference, timing, or frequency.
- No background LEDs (bgStim1/2) and no LEDA/LEDB in Custom: each row sets all
  five LEDs.
- No editing the table while running.
- No change to the FRAME format or to the other modes.

## Constraints

- Max 50 rows (expected use: up to ~20).
- Firmware stays modular: one new mode file, same pattern as `linearMode.cpp`.
- GUI: PySide6 + pyqtgraph, `uv`; must run on native Windows.
- Today only a bare Teensy is available (no PCB/LEDs/hue sensor): firmware
  verification this round is flash + serial-monitor checks of commands, GET and
  FRAME values; full optical check later on the rig.

## Approaches considered

- **A. Rows as SET params (chosen).** `SET nStims 2, stim1 1100 2000 600 0 1200, ...`.
  Each row is one param whose value is five space-separated ints in R Y G B C order.
  Fits the existing SET/GET, changed-values diff, config JSON and run metadata
  with no special cases.
- B. Dedicated `STIM <i> ...` / `CLEARSTIMS` commands: keeps the table separate
  but needs a new command path, a new read-back, and special handling in the GUI diff.
- C. One param per cell (`stim1Red`...): 250 params, rejected.

## Protocol (decided)

- `MODE CUSTOM` selects the mode; `applyDefaults()` resets `nStims=0`,
  `stimReps=1`, table all zeros. GET reports `mode=CUSTOM`.
- New SET params:
  - `nStims` int, constrained 0-50.
  - `stimReps` int, constrained 1-20 (builder call: 50 rows x 20 reps = 1000 trials,
    so trial numbers never reach the 1001+ baseline range).
  - `stim<N>` for N in 1-50: value is exactly five ints `R Y G B C`, each
    constrained 0-4095. Anything else (wrong N, wrong count) -> `ERR unknown param`.
- GET prints, only when `mode=CUSTOM` (builder call: keeps other modes' GET and
  saved metadata unchanged), `nStims=`, `stimReps=`, then `stim1=R Y G B C` ... up to `stim<nStims>`,
  all before the final `mode=` line (the GUI treats `mode=` as end of response).
- The whole table goes in the single SET batch the GUI already sends before the
  START countdown (~1.3 KB at 50 rows; one line is fine for the parser).
- `START` in Custom with `nStims == 0` -> `ERR no stimuli`.
- SET is refused while running (existing rule).
- FRAME unchanged. In Custom, LEDA/LEDB fields are `NONE`, Knob fields `NONE`.
  Trial numbers run 1..nStims*stimReps (row = `(trial-1)/stimReps + 1`);
  baselines keep 1001+ numbering as in Linear/Grid.

## Firmware (decided)

- `globals`: `#define MAX_STIMS 50`, `int nStims`, `int stimReps`,
  `int stimTable[MAX_STIMS][5]` indexed by `LedId` (RED, YELLOW, GREEN, BLUE, CYAN
  matches the R Y G B C column order). Reset in `applyDefaults()`.
- `serialParser`: parse the new params; `MODE CUSTOM`; the START guard; GET lines.
- New `customMode.cpp/.h`: `runCustom()`:
  start baselines -> for each row, for each repetition: copy the row into
  `ledVal[]`, trigger high, start flicker, wait `trialLength`, stop, trigger low,
  all off, `interTrialWait` -> end baselines. Own flicker ISR following the
  current per-mode pattern: stim phase writes all five LEDs from `ledVal[]`,
  reference phase writes ref1-3.
- `configurableFirmware.ino`: dispatch `MODE_CUSTOM`.
- New `tests/test_p3m1_instructions.md`: serial-monitor checks runnable on a bare Teensy.

## GUI (decided)

- Mode select gets a "Custom" button.
- New `custom_view.py` with `CustomConfigPage` and `CustomSessionPage`.
- Config screen:
  - `ParamForm` with: freq, trialLength, interTrialWait, stimReps,
    nBaselinesStart/End, ref1-3 LED+intensity, baseline LED+value 1-3, hue.
    `stimReps` added to `PARAM_SPEC` ("Stim repetitions").
  - Stimulus table: 5 columns with LED-colored headers, spinbox cells 0-4095,
    Add row / Remove row, max 50 rows.
  - `SavingSection("custom")`, Load/Save config, Start, Back.
  - Config file prefix `customParamConfig`. The JSON stays flat like the other
    modes: form values plus `nStims` and `stim1`...`stimN` as the same
    "R Y G B C" strings sent over serial. Loading fills the form and the table.
  - Session memory (M17 behavior) applies to the table too.
  - Changed-values diff covers the table (`nStims`, each `stim<N>` string vs GET).
- Session screen: same as Linear (params summary, status, progress bar, trial
  counter, hue cumulative + mean-per-trial plots when hue is on, `.txt` hue log
  with `.json` metadata sidecar). Total trials = nBaselinesStart +
  nStims*stimReps + nBaselinesEnd. Summary shows row count, repetitions, and the
  reference LEDs.
- `test_offscreen.py`: table add/remove/limit, load fills table, changed-values
  includes rows, progress total, GET parsing of stim lines.

## Left to the builder

- Whether `CustomSessionPage` reuses `LinearSessionPage` (subclass or a small
  parameter) or is a copy; prefer reuse if it stays simple.
- Mean-plot x-axis labelling for trials (e.g. row number per point).
- Exact table widget styling within the existing dark theme and palette.
