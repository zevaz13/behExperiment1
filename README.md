# behExperiment1

Visual stimulation platform for behavioral and EEG (SSVEP) experiments on
metamers. A Teensy 4.0 drives five LEDs (Red, Yellow, Green, Blue, Cyan) that
flicker between a stimulus and a reference mix; a PC GUI configures each
experiment, runs it and saves the data. In the classic "knobs test" a
participant turns knobs until the flicker disappears (the metamer).

## Which version

| Version | Status | Firmware | GUI |
|---|---|---|---|
| **Prototype 3** | Current, under active development | `prototype3/configurableFirmware/` | `prototype3/GUI/configurableFirmware/` |
| Prototype 2 | Previous, frozen, kept for reference | `prototype2/Firmware/configurableFirmware/`, `prototype2/Firmware/subjectExperiment/` | `prototype2/GUI/configurableFirmware/`, `prototype2/GUIsubjectExp/` |
| Prototype 1 | First PCB, frozen, reference only | `prototype/firmware/` | `prototype/*gui*/` |

Prototype 2 and prototype 3 both have a firmware and a GUI called
**configurableFirmware**. Prototype 3 started as a copy of prototype 2 and adds
to it, but they are separate code. In this repository:

- "configurableFirmware" with no version, and every document under
  `prototype3/docs/` and `docs/prototype3/`, means **prototype 3**:
  `prototype3/configurableFirmware/` and `prototype3/GUI/configurableFirmware/`.
- Prototype 2 code is always named with its path (`prototype2/...`), and the
  documents under `docs/prototype2/` describe only prototype 2.
- Flash the firmware and run the GUI from the **same** version; the prototype 2
  GUI does not know the prototype 3 modes.

---

## Prototype 3 (current)

A runtime-configurable firmware and its GUI, meant for prototyping experiments
without reflashing: every stimulus, reference, timing and baseline is set over
USB serial.

| Mode | What it does | Ends |
|---|---|---|
| Solid | Steady LEDs, changed live | `STOP` |
| Linear | One LED swept in steps, flickering against the reference | `DONE` |
| Grid | Two LEDs over a steps x steps grid | `DONE` |
| Behavioral | Participant knobs + button find the metamer | `STOP` |
| Custom | A table of up to 50 five-LED stimuli, in order, with repetitions | `DONE` |
| One command | Settings once, then one stimulus per `STIM` command; for manual use and external/closed-loop programs | `STOP` |

Optional hue sensor (TCS34725), trigger output for EEG time-locking, baseline
trials, data saved as `.txt` frame logs + `.json` metadata.

### Firmware

`prototype3/configurableFirmware/configurableFirmware.ino`. Arduino IDE +
Teensyduino, board Teensy 4.0. Libraries: `TeensyThreads`, `Bounce`,
`Adafruit_TCS34725` (Library Manager); `Entropy`, `IntervalTimer` come with
Teensyduino. Manual serial-monitor tests: `prototype3/configurableFirmware/tests/`.

### GUI

Python (PySide6 + pyqtgraph + pyserial), managed with `uv`. Run on native
Windows: the Teensy is a COM port that WSL2 cannot see.

```
cd prototype3\GUI\configurableFirmware
uv run python main.py
```

From WSL/Linux (development, offscreen tests) use a separate environment so it
does not collide with the Windows one:
`UV_PROJECT_ENVIRONMENT=.venv-linux uv run python ...`.

### Documentation

Start at [docs/prototype3/README.md](docs/prototype3/README.md). Main references:

- [prototype3/docs/firmware.md](prototype3/docs/firmware.md): commands, parameters, data frame, modes
- [prototype3/docs/gui.md](prototype3/docs/gui.md): using and developing the GUI
- `prototype3/docs/serial-control-<mode>.md` + `prototype3/docs/examples/`: driving each mode from the Serial Monitor or your own program
- [docs/prototype3/hardware-test-plan.md](docs/prototype3/hardware-test-plan.md): full test on the rig

---

## Prototype 2 (previous, reference)

Everything in this section is prototype 2 code under `prototype2/`. It is not
developed further; its configurableFirmware is superseded by prototype 3.

- **subjectExperiment** firmware (`prototype2/Firmware/subjectExperiment/`)
  and GUI (`prototype2/GUIsubjectExp/`): fixed behavioral and grid experiments
  (Red-Green or Blue-Green pairs) with text commands such as `beh-rg-default`,
  `grid-bg`, `freq=10`, `stop`. Commands and tests:
  `prototype2/Firmware/subjectExperiment/testingM1.md`; GUI guide:
  `docs/prototype2/subjectExperiment-gui-guide.md`.
- **configurableFirmware**, prototype 2 version
  (`prototype2/Firmware/configurableFirmware/`, GUI
  `prototype2/GUI/configurableFirmware/`): the first runtime-configurable
  firmware, four modes (Solid, Linear, Grid, Behavioral). Reference:
  `docs/prototype2/statusREP.md`; plan: `docs/prototype2/PLAN-prototype2.md`.

Both are hardware-verified. To run a prototype 2 GUI, `uv run python main.py`
in its folder (the environment is created on first run).

## Prototype 1 (reference)

First PCB generation, in `prototype/`; docs in `docs/prototype1/`. Read-only.

---

## Repo layout

```
prototype3/
  configurableFirmware/          prototype 3 firmware (Teensy 4.0)        <- current
  GUI/configurableFirmware/      prototype 3 GUI (Python, uv)             <- current
  docs/                          prototype 3 reference docs and example clients
prototype2/
  Firmware/configurableFirmware/ prototype 2 configurable firmware (reference)
  GUI/configurableFirmware/      prototype 2 configurable GUI (reference)
  Firmware/subjectExperiment/    prototype 2 subjectExperiment firmware (reference)
  GUIsubjectExp/                 prototype 2 subjectExperiment GUI (reference)
prototype/                       prototype 1 firmware and GUIs (reference)
docs/prototype3/                 prototype 3 index, design records, hardware test plan
docs/prototype2/                 prototype 2 requirements, plan, status
docs/prototype1/                 prototype 1 docs
PLAN.md                          current milestones and checklists (prototype 3)
summary2.md                      prototype 2 session log
CLAUDE.md                        project goals and coding standards
```

## Status

| Deliverable | Status |
|---|---|
| Prototype 3 configurableFirmware + GUI | Six modes working on the rig; complete hardware test pending (see `PLAN.md`) |
| Prototype 2 configurableFirmware + GUI | Complete, hardware-verified; frozen |
| Prototype 2 subjectExperiment firmware + GUI | Complete, hardware-verified; frozen |
| Prototype 1 | Complete; reference |
