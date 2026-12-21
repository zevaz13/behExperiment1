# configurableFirmware GUI (prototype3) - User and developer guide

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

PC application that configures and runs experiments on the Teensy running
the prototype 3 firmware, `prototype3/configurableFirmware/` (see `firmware.md`). Python, PySide6 + pyqtgraph +
pyserial, managed with `uv`.

Location: `prototype3/GUI/configurableFirmware/`

---

## 1. Running it

Native Windows (the Teensy is a COM port; WSL2 cannot see it without USB passthrough):

```
cd prototype3\GUI\configurableFirmware
uv run python main.py
```

`uv` creates the environment on first run. The window always opens maximized.
Only one program can hold the COM port: close the Arduino Serial Monitor (or
any other program using the port) first.

Developing from WSL/Linux: `UV_PROJECT_ENVIRONMENT=.venv-linux uv run ...` so
the Linux environment does not collide with the Windows one.

---

## 2. Flow

```
Connect -> Mode select -> Config screen -> Session screen
               ^                                  |
               +------------- Back (sends STOP) --+

One command: Connect -> Mode select -> One command screen (settings + commands on one page)
Solid:       Connect -> Mode select -> Solid screen (no config screen)
```

**Connect** - Looks for a USB device with the Teensy vendor ID every 0.5 s.
After 6 failed tries it shows a port list for manual choice. Once open it sends
`GET` and waits for the `mode=` line to confirm the firmware answers.

**Mode select** - One button per mode: Solid, Linear (Steps), Grid,
Behavioral, Custom, One command. The "Enable hue sensor" checkbox next to Solid
applies to Solid only (other modes have hue on their own screen).

**Back** (any screen) sends `STOP` and returns to Mode select. If the USB
connection drops, the GUI closes the session and returns to Connect.

---

## 3. How the GUI talks to the Teensy

All traffic is plain text lines (`firmware.md`, section 4). `serial_link.py`
reads lines on a background thread and emits each one to the active screen;
`protocol.py` builds commands and parses `FRAME@` lines and `GET` responses.

### Linear, Grid, Behavioral, Custom

```
GUI                                   Teensy
MODE LINEAR                  ->       (defaults restored)    <- OK MODE LINEAR
GET                          ->                              <- freq=10 ... mode=LINEAR
  [config screen pre-filled from the GET response; you edit it]
Start pressed:
SET <only the changed params> ->                             <- OK SET ... (one per param)
  [session screen, "Starting in 2..." countdown]
START                        ->                              <- OK START
                                                             <- FRAME@... every 100 ms
                                                             <- DONE (Linear/Grid/Custom, end of run)
Stop / Back:
STOP                         ->                              <- OK STOP
```

Only parameters that differ from the firmware's `GET` values are sent, in one
`SET` line. The 2 s countdown gives the researcher a moment after clicking
Start. Behavioral never ends on its own; Linear/Grid/Custom finish with `DONE`,
shown as "Experiment complete" with a green dot.

### Solid

`MODE SOLID`, `SET hue 1` (if ticked), `START` are sent immediately. Each
slider sends `SET <COLOR>LED <value>` while running (debounced to 50 ms while
dragging). Presses come from the physical button.

### One command

```
Mode chosen:      MODE ONECMD, GET             (form pre-filled)
Apply settings:   MODE ONECMD
                  SET freq .., trialLength .., interTrialWait .., ref1Led .., ref1Int .., ..., hue ..
                  START                        (no countdown; Send enabled on OK START)
Send command:     STIM R Y G B C               <- OK STIM ... (trial + ISI) ... <- DONE
Stop:             STOP
```

Apply sends the full settings, not only the changed ones, because `MODE`
resets the firmware's defaults. Send command is disabled from the moment a
`STIM` is sent until its `DONE` arrives.

---

## 4. Screens and configurations

Parameter ranges in the GUI: frequency 1-500 Hz, stimulus duration 200-30000 ms,
ISI 50-30000 ms, intensities 0-4095, steps 2-50, baselines 0-50, repetitions 1-20.
Within one phase group (stimulus / reference / baseline) an LED already used is
greyed out in the other dropdowns. Values you set stay on the config screen
when you come back to it within the same GUI session.

Config screens group their fields by stage: Timing, Stimulus, Reference,
Baseline, Hue. A live phase diagram (Linear/Grid/Behavioral) shows which LEDs
are on in the stimulus and reference phases.

### Solid
Five sliders + number boxes (Red, Yellow, Green, Blue, Cyan) that set the LEDs
live. With hue on: a hue bar plot (adjustable scale), a counter and table of
physical button presses, "Save press data..." and "Save figure...".

### Linear (Steps)
| Group | Fields |
|---|---|
| Timing | frequency, stimulus duration, ISI |
| Stimulus | LEDA + min/max, number of steps, background LEDs 1-2 + intensity |
| Reference | reference LEDs 1-3 + intensity |
| Baseline | baseline trials at start/end, baseline LEDs 1-3 + intensity |
| Hue | enable hue sensor |

Session: summary, progress bar and trial counter, status with the completion
dot. With hue on: cumulative per-frame R/G/B plot and mean-per-step plot
(baselines shown as B1, B2... on either side), "Save figure...".

### Grid
Linear's fields plus LEDB + min/max and the traversal order (Standard, Flip
LEDB axis, Flip LEDA axis, Flip both axes). Steps gives a steps x steps grid.
Session: visited-point map (x = LEDA, y = LEDB), progress, and with hue the
cumulative/mean plots and three per-cell R/G/B heatmaps with an adjustable
colour maximum.

### Behavioral
Frequency, ISI, LEDA/LEDB + min/max, background LEDs, reference LEDs,
"Randomize knob-LED mapping". No hue, baselines or trial length.
Session: live LEDA/LEDB marker, press marks with a running-median star, press
table (with the knob mapping), Press button (same as the physical button),
"Save press data...", "Save figure...".

### Custom
Timing (with stimulus repetitions), reference, baseline, hue, plus a stimulus
table of up to 50 rows with one 0-4095 cell per LED (Add row / Remove last
row). Rows are presented top to bottom, each repeated back to back.
Session: Linear's session screen; total trials = baselines + rows x repetitions.

### One command
One page, three areas:

1. **Settings** - frequency, stimulus duration, ISI, reference LEDs 1-3 +
   intensity, hue; Load config / Save config; **Apply settings**. Locked while
   the session is armed.
2. **Command** - five LED number boxes and **Send command**; status line
   ("Apply settings first", "Ready", "Trial N running...", or the Teensy's `ERR`
   text); list of every accepted command (trial number + values).
3. **Saving** - "Save results to file", experiment name, destination.
   Ticked before Apply, the files are written live during the session (safe
   if the GUI crashes). Locked while armed.

**Stop** ends the session and unlocks settings and saving; Apply again to
start a new session (new files, trial count back to 1).

**Save results...** (next to Stop, active after Stop) saves the session that
just ended, even if saving was not ticked beforehand: it asks for a file name
and writes the same files. The session stays in memory until the next
Apply settings.

Either way, the files are `<stem>_commands.txt` (every accepted command) and
`<stem>.json` (the settings). `<stem>_frames.txt` (every 100 ms frame) is added
only when hue is on, because the frames are then the only record of the hue
readings; with hue off they would only repeat what the command log says.

---

## 5. Files

### Config files (all modes except Solid)

"Save config..." writes the form as flat JSON; "Load config..." fills the form
from one. Each mode only accepts its own prefix:

| Mode | Prefix |
|---|---|
| Linear | `linearParamConfig_*.json` |
| Grid | `gridParamConfig_*.json` |
| Behavioral | `beh_configparams_*.json` |
| Custom | `customParamConfig_*.json` (rows stored as `nStims`, `stim1` = `"R Y G B C"`, ...) |
| One command | `onecmdParamConfig_*.json` |

### Run data

| Mode | Enabled by | Files |
|---|---|---|
| Solid (hue) | "Save press data..." | one JSON: `{"metadata", "columns", "data"}`, one row per press (full frame) |
| Behavioral | "Save press data..." | same combined JSON, one row per press |
| Linear, Grid, Custom | Hue on + "Save hue data to file" | `<name>.txt` (space-separated frames, header = frame field names) + `<name>.json` (metadata) |
| One command | "Save results to file" before Apply (written live), or "Save results..." after Stop (hue not required) | `<stem>_commands.txt`, `<stem>.json`, and `<stem>_frames.txt` only when hue is on (it holds the hue readings) |

Metadata JSON: every setting used for the run plus `mode`, `experiment_name`, `saved_at`.

One command command log, one line per accepted `STIM`:

```
trial sent_at RED YELLOW GREEN BLUE CYAN
1 2026-12-15T14:03:21.512 1100 2000 600 0 1200
2 2026-12-15T14:03:26.840 1700 0 800 1000 1200
```

`sent_at` is the PC time when `OK STIM` arrived. With hue on, join it with the
frame log on the trial number (`TrialNumber` column) to get the hue readings
per command.

Reading a combined JSON in Python:

```python
import json, pandas as pd
d = json.load(open(path))
meta = d["metadata"]
df = pd.DataFrame(d["data"], columns=d["columns"])
```

The default save location is the folder the GUI was started from (known issue G2).

---

## 6. Code map

| File | Contents |
|---|---|
| `main.py` | Entry point |
| `main_window.py` | Connect page, Mode select page, `MainWindow` (navigation, start countdown) |
| `serial_link.py` | `SerialLink`: port detection, background line reader, `send()` |
| `protocol.py` | `FRAME_FIELDS`, `parse_frame`, `parse_get_response`, `build_mode_command`, `build_set_command` |
| `param_form.py` | `PARAM_SPEC` (every parameter's widget, range, label, group), `ParamForm`, `PhaseDiagram`, `SavingSection` |
| `solid_view.py`, `linear_view.py`, `grid_view.py`, `behavioral_view.py`, `custom_view.py`, `onecmd_view.py` | One file per mode |
| `config_io.py`, `run_export.py`, `figure_export.py` | Config JSON, run data/metadata, PNG export |
| `test_offscreen.py` | Offscreen tests with a fake serial link |

Tests (WSL/Linux), run a subset in one process; the full suite is slow:

```
cd prototype3/GUI/configurableFirmware
UV_PROJECT_ENVIRONMENT=.venv-linux uv run python -u -c "import os, test_offscreen as t; [f() for f in t.ONECMD_TESTS]; os._exit(0)"
```

## 7. Known limitations

- G1: Behavioral still carries the "0/0 press frame" workaround (redundant since the
  firmware forces a press frame); a genuine press at 0/0 is misreported.
- G2: the default save location is relative (the folder the GUI was started from).
- G3: a full `test_offscreen.py` run segfaults at Qt teardown; one grid figure test fails.
- G4: some strings still say "prototype 2" (pyproject description, protocol docstring).
- G5: offscreen tests are timing-sensitive when run together (windows are never closed).
