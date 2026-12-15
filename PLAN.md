# Plan

## Prototype 3

Prototype 3 starts as a copy of prototype2's configurableFirmware (firmware + GUI).
The prototype2 plan (M1-M17) is archived in `docs/prototype2/PLAN-prototype2.md`.

Output paths:
- Firmware: `prototype3/configurableFirmware/`
- GUI: `prototype3/GUI/configurableFirmware/`
- Docs: `docs/prototype3/` (to be created when needed)

### Testing convention
- Firmware: manual test instruction files (`tests/test_mN_instructions.md`) run via Arduino IDE serial monitor
- GUI: offscreen tests (`test_offscreen.py`) + mock serial link

---

## Baseline review (2026-12-14)

State of the copied code, for reference when planning changes.

### Firmware
- Modules: `globals` (all params + helpers), `serialParser` (MODE/SET/GET/START/STOP/PRESS),
  `dataFrame` (17-field FRAME@ every 100 ms), `timerManager`, `ledControl`, `hueSensor`,
  `baselineRunner`, and one file per mode (`solidMode`, `linearMode`, `gridMode`, `behavioralMode`).
- One TeensyThreads experiment thread dispatches on `activeMode`; `loop()` handles serial + hue.
- Stim/ref flicker ISR is duplicated across linear/grid/behavioral (only LEDB differs).

### GUI
- Pages: Connect -> ModeSelect -> per-mode config page -> session page.
- `ParamForm` builds stage-grouped forms from `PARAM_SPEC` + `_ROW_ORDER`; config pages
  send only changed params (diff vs GET baseline) before a 2 s START countdown.
- Saving: Solid/Behavioral -> single JSON (metadata + press frames); Linear/Grid -> `.txt`
  frame log + `.json` metadata sidecar.

### Issues found (not scheduled; decide whether to fold into upcoming work)
- [x] F1 `randomSeed()` is never called: Behavioral walk jumps and knob shuffle repeat the
      same sequence on every power-up. Fixed: `setup()` seeds from the TRNG (`Entropy` library).
      Check: power-cycle twice, start Behavioral, compare the first few press-to-target jumps / knob
      swaps -- they should differ between power-ups (user, hardware).
- [ ] F2 Serial output from three contexts (stream ISR, experiment thread forced press frame,
      `loop()` OK/ERR replies) can interleave mid-line while running.
- [ ] F3 STOP is not seen during `delay(interTrialWait)`; a new MODE+START arriving inside that
      window is picked up by the old run loop, and its cleanup then stops the new run.
- [ ] F4 `trialLength`/`interTrialWait` are not range-checked in firmware (negative -> huge unsigned).
- [ ] G1 Behavioral GUI still carries the "0/0 press frame" workaround, made redundant by the
      firmware's forced press frame; it also misreports a genuine press at 0/0.
- [ ] G2 Default hue log path is relative (lands in the process's working directory).
- [ ] G3 Known: full `test_offscreen.py` run segfaults at Qt teardown; one grid figure test fails.
- [ ] G5 Offscreen tests are timing-sensitive when run together (windows are never closed).
- [ ] G4 Strings still say "prototype 2" (pyproject description, protocol docstring).

---

## Milestones

### P3-M1: Custom mode (table of stimuli)

Design: `docs/prototype3/2026-12-14-custom-mode-design.md` (approved 2026-12-14).
A table of up to 50 stimuli (R/Y/G/B/C intensities), each flickering against the
reference, presented in table order, each repeated `stimReps` times (blocked).

#### Firmware (`prototype3/configurableFirmware/`)
- [x] `globals`: `MAX_CUSTOM_STIMS` (grid already uses `MAX_STIMS`), `nStims`, `stimReps`, `stimTable[50][5]`, `MODE_CUSTOM`; reset in `applyDefaults()`
- [x] `serialParser`: `MODE CUSTOM`, SET `nStims`/`stimReps`/`stim<N>`, GET lines (Custom only), START guard `ERR no stimuli`
- [x] New `customMode.cpp/.h`: baselines, rows x reps loop, own flicker ISR (5 LEDs vs ref1-3)
- [x] `configurableFirmware.ino`: dispatch `MODE_CUSTOM`
- [x] `tests/test_p3m1_instructions.md`: bare-Teensy serial-monitor checks

#### GUI (`prototype3/GUI/configurableFirmware/`)
- [x] `param_form.py`: `stimReps` in `PARAM_SPEC` / `_ROW_ORDER`
- [x] New `custom_view.py`: `StimTable`, `CustomConfigPage`, `CustomSessionPage`
- [x] `main_window.py`: Custom button + page wiring
- [x] `protocol.py`: docstring (CUSTOM, stim params)
- [x] `test_offscreen.py`: table, load, changed values, progress total

#### Verification
- [x] Offscreen GUI tests: 7 new Custom tests pass. `linear_view.LinearSessionPage` now has
      `_MODE`/`_experimental_trials()`/`_summary()` hooks reused by `CustomSessionPage`; Linear tests pass.
      Known flake (G5 below): `test_linear_start_sends_only_changed_params` can fail when many
      earlier tests run in the same process (countdown timer ticks late); reproduced without any
      Custom test, passes alone.
- [x] Firmware compiles (Arduino IDE, user)
- [x] Bare Teensy: `tests/test_p3m1_instructions.md` via serial monitor (user)
- [x] GUI against bare Teensy: Custom run progresses, frames show row values (user)
- [x] Full rig check with LEDs (user, 2026-12-15); hue check pending (see below)

### P3-M2: DONE at end of run (Linear / Grid / Custom)

When a run finishes its last trial on its own, the Teensy prints `DONE`; the session
screen shows "Experiment complete" with a green dot. STOP never produces `DONE`;
Solid/Behavioral never end on their own, so they never send it.

#### Firmware
- [x] `configurableFirmware.ino`: `completed = started` after the mode returns; clear
      `started` (no FRAME can interleave), then print `DONE` if completed
- [x] `tests/test_p3m2_instructions.md`; `test_p3m1_instructions.md` expects `DONE`

#### GUI
- [x] `param_form.py`: `done_icon()` (green #b1ff01 dot, hidden by default)
- [x] `linear_view.py`, `grid_view.py` (Custom inherits Linear): status row with the dot;
      `DONE` -> progress full, "Experiment complete", dot shown; `start_session()` hides it
- [x] `protocol.py`: docstring documents `DONE`
- [x] `test_offscreen.py`: `test_done_marks_experiment_complete` (all three modes),
      `test_stop_does_not_show_done_icon` -- pass

#### Verification
- [x] Bare Teensy: `tests/test_p3m2_instructions.md` (user)
- [x] GUI against bare Teensy: short Linear/Grid/Custom run ends with the green dot (user)

### Real-hardware checks (user, 2026-12-15) -- all passed
- [x] Solid, Linear, Grid, Behavioral, Custom run on the rig; existing functions intact
- [x] P3-M1 Custom: five LEDs flicker against the reference
- [x] P3-M2 DONE: confirmed on the rig
- [x] F1: Behavioral sequence differs across power-ups

### Pending hardware checks (user, when the hue sensor is available)
- [ ] P3-M1 Custom: run with hue on and off; hue values logged in frames
