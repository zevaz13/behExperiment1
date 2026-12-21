# Prototype 3 documentation

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

Prototype 3 = the configurableFirmware (Teensy 4.0, five LEDs: Red, Yellow,
Green, Blue, Cyan) and its PC GUI, extended from prototype2 into a platform for
prototyping experiments. Six modes: Solid, Linear, Grid, Behavioral, Custom,
One command (ONECMD).

## Where things are

| Document | What it is for |
|---|---|
| `prototype3/docs/firmware.md` | Firmware reference: hardware pins, architecture, state machine, every command, reply and parameter, the FRAME format, each mode, known limitations, test files |
| `prototype3/docs/gui.md` | GUI user and developer guide: running it, screen flow, what is sent to the Teensy per mode, each screen's fields, config and data files, code map, tests |
| `prototype3/docs/serial-control-onecommand.md` | Driving the Teensy from another program (MATLAB, Python, closed-loop BCI), focused on ONECMD; timing and robustness notes |
| `prototype3/docs/serial-control-solid.md`, `-linear.md`, `-grid.md`, `-behavioral.md`, `-custom.md` | The same for each other mode: how it behaves, then a command-by-command example session, settings and frames |
| `prototype3/docs/examples/onecmd_client.py` | Minimal Python ONECMD client used by `serial-control-onecommand.md` |
| `prototype3/docs/examples/<mode>_client.py`, `teensy_link.py` | One example client per other mode, built on a shared serial helper |
| `docs/prototype3/2026-12-14-custom-mode-design.md` | Design record for Custom mode (P3-M1): why and what was decided |
| `docs/prototype3/2026-12-15-one-command-mode-design.md` | Design record for ONECMD (P3-M3) |
| `docs/prototype3/hardware-test-plan.md` | Checklist for a complete test on the rig, all modes; passed 2026-12-21 except the hue items |
| `prototype3/configurableFirmware/tests/` | Per-milestone serial-monitor checks (bare Teensy) |
| `PLAN.md` | Milestones, checklists, open issues (F2-F4, G1-G5) |

Reference docs (`prototype3/docs/`) describe the code as it is and are kept up
to date. Design records (`docs/prototype3/`) describe a decision at a date and
are only annotated afterwards.

## Status (2026-12-21)

| Item | State |
|---|---|
| Solid, Linear, Grid, Behavioral (from prototype2) | Working on the rig; hue runs pending |
| P3-M1 Custom (table of up to 50 five-LED stimuli) | Working on the rig; hue run pending |
| P3-M2 `DONE` at the end of Linear/Grid/Custom | Working on the rig |
| P3-M3 One command (`STIM R Y G B C`, `DONE` per trial) | Working on the rig, including the revised save layout |
| Example clients (`onecmd_client.py`, `<mode>_client.py`) | Working against the real Teensy |
| Open issues | F2 frame/reply interleaving, F3 STOP not seen during ISI, F4 no range check on timings, G1-G5 GUI items (see `PLAN.md`) |
