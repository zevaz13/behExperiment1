# Plan

## Prototype 3

Prototype 3 starts as a copy of prototype2's configurableFirmware (firmware + GUI).
The prototype2 plan (M1-M17) is archived in `docs/prototype2/PLAN-prototype2.md`.

Output paths:
- Firmware: `prototype3/configurableFirmware/`
- GUI: `prototype3/GUI/configurableFirmware/`
- Docs: `docs/prototype3/` (index, design records, test plan); reference docs in `prototype3/docs/`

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

### P3-M3: One command mode (ONECMD)

Design: `docs/prototype3/2026-12-15-one-command-mode-design.md` (approved 2026-12-15).
Settings applied once (freq, trialLength, ISI, ref1-3, hue), then single stimuli
`STIM R Y G B C`: one trial + ISI each, `DONE` after each. No countdown, no baselines.

#### Firmware (`prototype3/configurableFirmware/`)
- [x] `globals`: `MODE_ONECMD`, `stimPending`, `stimBusy`, `pendingStim[5]`
- [x] `customMode.h`: expose `customFlickerISR()` + `seedFlickerPhase()` for reuse
- [x] New `oneCmdMode.cpp/.h`: `runOneCmd()` waits for STIM, trial, STOP-aware ISI, `DONE`
- [x] `serialParser`: `MODE ONECMD`, `STIM` command (`OK STIM` / `ERR busy` / `ERR bad stim` / not-armed error), reset flags in START
- [x] `configurableFirmware.ino`: dispatch `MODE_ONECMD`
- [x] `tests/test_p3m3_instructions.md`: bare-Teensy serial-monitor checks

#### GUI (`prototype3/GUI/configurableFirmware/`)
- [x] New `onecmd_view.py`: `OneCmdPage` (Settings group + Apply settings; Command group + Send command, status, sent list; Saving at the bottom; Stop/Back)
- [x] Saving: `..._commands.txt`, `..._frames.txt`, `.json` metadata (Save checkbox, available without hue)
- [x] `main_window.py`: "One command" button, page wiring (MODE + GET -> page, no countdown)
- [x] `protocol.py`: docstring (ONECMD, STIM, per-trial DONE)
- [x] `test_offscreen.py`: apply sends MODE/SET/START, Send gated by DONE, errors re-enable Send, command log written, Stop unlocks settings

#### Verification
- [x] Offscreen GUI tests: 9 One command tests pass; existing navigation/saving/Custom/DONE tests pass
      except the known grid figure failure (G3)
- [x] Firmware compiles (arduino-cli bundled with the IDE, teensy40)
- [x] Bare Teensy: `tests/test_p3m3_instructions.md` (user, 2026-12-15)
- [x] GUI against Teensy / rig: apply, send several commands, stop; check saved files (user, 2026-12-15)

#### Follow-up (user feedback 2026-12-15)
- [x] Saving section moved to the bottom of the screen, below the sent-commands list (still locked while armed)
- [x] "Save results..." next to Stop: saves the stopped session (commands, frames, metadata) without pre-ticked saving; session kept in memory until the next Apply
- [x] `_frames.txt` only saved when hue is on (both save paths); checkbox renamed "Save results to file"
- [ ] Check the new layout and Save results in the GUI (user)

### P3-D1: Documentation (2026-12-15)
- [x] `prototype3/docs/firmware.md`: architecture, state machine, commands, parameters, FRAME from the Teensy's side, modes
- [x] `prototype3/docs/gui.md`: flow, what the GUI sends per mode, screens and configurations, files
- [x] `prototype3/docs/serial-control.md`: driving ONECMD from another program; `docs/examples/onecmd_client.py` (tested against a simulated Teensy)
- [ ] Run `onecmd_client.py` against the real Teensy (user)

### P3-D2: Documentation review (2026-12-17)
- [x] `docs/prototype3/README.md`: index of all prototype3 docs + status
- [x] `docs/prototype3/hardware-test-plan.md`: complete rig test, all modes, new items marked
- [x] Design records: status + differences from the design
- [x] `firmware.md`: case rule, SET/GET replies, duplicate-LED reply, list of test files
- [x] Root `README.md`: prototype3 section
- [ ] Run `hardware-test-plan.md` (user); move failures here

### P3-D3: Serial control per mode (2026-12-17)
- [x] `serial-control.md` renamed `serial-control-onecommand.md`; section 2 rewritten (behavior, phase and timing diagrams, step table)
- [x] `serial-control-solid/linear/grid/behavioral/custom.md`: behavior, diagrams, example session table, settings, frames, notes
- [x] `examples/solid|linear|grid|behavioral|custom_client.py` + shared `teensy_link.py` (tested against a simulated Teensy)
- [ ] Walk through each example session in the Serial Monitor on the rig (user)
- [ ] Run each example client against the real Teensy (user)
