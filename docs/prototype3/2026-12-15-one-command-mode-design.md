# One command mode design (prototype3)

Status: implemented (P3-M3), tested on bare Teensy and rig 2026-12-15. The
saving changes after that test are marked inline below. Reference
documentation: `prototype3/docs/firmware.md`, `gui.md`, `serial-control-onecommand.md`.

## Intent

Add a sixth mode, **One command** (`ONECMD`), to the configurableFirmware and its GUI.
The researcher loads the session settings once (frequency, trial length, ISI,
reference LEDs, hue), then sends single stimuli one at a time. Each stimulus is a
mixture of the five LEDs (R/Y/G/B/C, 0-4095) that flickers against the reference
for one trial, followed by the ISI. There is no countdown and no baselines.

Why: fast prototyping of ideas by hand today, and a protocol simple enough for an
external program (the planned online / closed-loop system) to drive later:
"send STIM, wait for DONE".

## Goals

- Settings sent once per session; each command carries only the five LED values.
- A command plays immediately: no countdown, no baselines.
- `DONE` after every trial (trial + ISI) tells the sender it may send the next one.
- Every sent command is saved to a command log file.
- STOP ends the session at any point, including mid-trial or mid-ISI.

## Non-goals / anti-goals

- No baselines, no stimulus table, no queueing of commands.
- No changing settings while a session is armed (Stop first, then Apply settings again).
- No hue plots in this first version (hue values are still in the saved frames).
- No change to the FRAME format or to the other modes.
- Expected to change after the user tries it; keep it small.

## Approaches considered

- **A. New mode that stays armed (chosen).** `MODE ONECMD` + SET + `START` arm the
  session; each `STIM R Y G B C` plays one trial + ISI and prints `DONE`; the session
  stays open until `STOP`. One line per stimulus, nothing reconfigured.
- B. Reuse Custom with a one-row table: each stimulus = `SET stim1 ...` + `START`.
  Less firmware, but every stimulus repeats the start sequence; clumsy for an
  external program.
- C. Continuous flicker with live LED updates (like Solid): drops trial length and
  ISI, which the user wants. Rejected.

## Protocol (decided)

- `MODE ONECMD`: selects the mode, `applyDefaults()` as usual. GET reports `mode=ONECMD`.
- Settings use existing SET params: `freq`, `trialLength`, `interTrialWait`,
  `ref1Led`/`ref1Int` ... `ref3Led`/`ref3Int`, `hue`. No new params.
- `START`: arms the session (`fwState = RUNNING`, frames stream, LEDs off, `trCnt = 0`).
  Existing hue-sensor guard applies.
- `STIM R Y G B C` (new command): five ints, each constrained 0-4095.
  - Accepted only when `activeMode == ONECMD` and running, and no trial is in progress.
  - Reply `OK STIM`, then the trial starts.
  - In progress -> `ERR busy`. Not armed / other mode -> `ERR STIM only valid in ONECMD mode while running`.
    Not exactly five ints -> `ERR bad stim`.
- Each STIM: `trCnt++`, LED values set, trigger high, flicker against ref1-3 for
  `trialLength`, trigger low, LEDs off, wait `interTrialWait`, print `DONE`.
- `DONE` in this mode means "trial finished, ready for the next STIM". The session
  never ends on its own, so there is no end-of-run `DONE`.
- `STOP`: ends the session (mode back to NONE, as for all modes). Honored during the
  trial and during the ISI; no `DONE` is printed for an interrupted trial.
- FRAME unchanged: TrialNumber = command count (0 while waiting before the first
  command), LED fields = last sent values during the trial, 0 otherwise (`ledVal[]`
  cleared after each trial), trigger field 1 during the trial, LEDA/LEDB/Knob `NONE`.

## Firmware (decided)

- `globals`: `MODE_ONECMD`; `volatile bool stimPending`, `volatile bool stimBusy`,
  `int pendingStim[5]`. Reset in START.
- `serialParser`: `MODE ONECMD`, `modeName()`, `STIM` command handler (sets
  `pendingStim`, `stimBusy = stimPending = true`).
- New `oneCmdMode.cpp/.h`: `runOneCmd()` loops while `started`: wait for
  `stimPending`, run one trial (reusing the Custom flicker ISR, exposed from
  `customMode.h`), ISI with a STOP-aware wait (not `delay()`), then
  `stimBusy = false` and print `DONE` if still started.
- `configurableFirmware.ino`: dispatch `MODE_ONECMD`. `runOneCmd()` only returns on
  STOP, so the thread's end-of-run `DONE` never fires for this mode.
- `tests/test_p3m3_instructions.md`: bare-Teensy serial-monitor checks.

## GUI (decided)

- Mode select gets a "One command" button.
- New `onecmd_view.py`, one screen with two clearly separated parts:
  1. **Settings** group: `ParamForm` with freq, trialLength, interTrialWait,
     ref1-3 LED + intensity, hue; Load config / Save config (prefix
     `onecmdParamConfig`); button **Apply settings**.
     Apply settings sends `MODE ONECMD`, a full SET of all settings (the firmware
     reset its defaults on MODE, so no diff), then `START` immediately. The
     settings group is then locked.
  2. **Command** group: five LED spinboxes (0-4095, LED-colored labels), button
     **Send command**, status line ("Apply settings first" / "Ready" /
     "Trial N running..."), list of sent commands (trial number + R Y G B C).
     Send command is enabled only when the session is armed and the last `DONE`
     has arrived.
- Saving section at the bottom of the screen, below the sent list (changed after
  hardware testing, 2026-12-15); locked with the settings while armed.
- **Stop** ends the session (`STOP`), closes the log files, unlocks the settings.
  **Back** behaves like the other screens (STOP, return to mode select).
- `ERR ...` lines are shown in the status line; an `ERR busy` / `ERR bad stim`
  re-enables Send command.
- Saving (when the Save checkbox is on; for this mode it is available without hue):
  - Command log `.txt`, header `trial sent_at RED YELLOW GREEN BLUE CYAN`, one line
    per command when `OK STIM` arrives (`sent_at` = ISO time). Flushed per line.
  - Frame log `.txt` (all frames, same columns as Linear), only when hue is on
    (changed after hardware testing, 2026-12-15) + `.json` metadata sidecar
    (settings, mode `onecmd`, experiment name), sharing a filename stem with the
    command log (`..._frames.txt`, `..._commands.txt`, `.json`).
  - "Save results..." next to Stop (added after hardware testing, 2026-12-15):
    saves the stopped session even if saving was not ticked; commands and (hue
    on) frames are kept in memory until the next Apply settings.
- `main_window.py`: page wiring; no countdown for this mode.
- `test_offscreen.py`: Apply settings sends MODE/SET/START, Send disabled until
  `DONE`, command log lines written, Stop unlocks settings.

## Left to the builder

- Exact layout and styling within the dark theme and palette.
- Whether the Saving section is reused with a flag or a small variant.
- Where the default save location points (G2 still open for other modes).
