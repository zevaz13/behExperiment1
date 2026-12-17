# Prototype 3 - complete hardware test

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

One pass over every mode on the rig (PCB, five LEDs, button, knobs, hue
sensor), driven from the GUI on native Windows. Bare-Teensy protocol checks
are in `prototype3/configurableFirmware/tests/`; this list is about the
whole system. Tick items, note anything odd next to them, then copy failures
into `PLAN.md`.

Items marked **(new)** have not passed on the rig yet.

## 0. Setup

- [ ] Flash `prototype3/configurableFirmware/configurableFirmware.ino` (Teensy 4.0)
- [ ] Close the Arduino Serial Monitor; start the GUI: `cd prototype3\GUI\configurableFirmware`, `uv run python main.py`
- [ ] Connect page finds the Teensy on its own and reaches Mode select
- [ ] Hue sensor connected (needed for the hue items below)
- [ ] Trigger output (pin 6) on a scope or the EEG amplifier, if available
- [ ] Pick a save folder (default is the folder the GUI was started from, G2)

## 1. Solid

- [ ] Each slider changes its LED live; all five colours correct
- [ ] Hue ticked on Mode select: hue bars move with the LEDs
- [ ] Physical button: press counter and table update
- [ ] "Save press data..." and "Save figure..." write files that open

## 2. Linear

- [ ] Short run (e.g. 5 steps, 1 baseline each end, hue off): LEDA steps up, flickers against the reference, background LEDs on in the stimulus phase
- [ ] Baselines: solid baseline LEDs, no flicker, before and after
- [ ] Trigger HIGH during each trial and baseline only
- [ ] Run ends with "Experiment complete" and the green dot
- [ ] Hue on + saving: cumulative and mean plots fill; `.txt` + `.json` written
- [ ] Stop mid-run: LEDs off, no green dot

## 3. Grid

- [ ] Short run (3 x 3): visited-point map follows the zig-zag; one other `order` flips the expected axis
- [ ] Ends with the green dot
- [ ] Hue on + saving: heatmaps fill; `.txt` + `.json` written

## 4. Behavioral

- [ ] Knobs drive LEDA/LEDB live; marker follows
- [ ] Button press ends a trial, LEDs off for the ISI, next target jumps
- [ ] "Randomize knob-LED mapping" on: mapping changes between trials and is shown in the press table
- [ ] "Save press data..." writes the JSON
- [ ] Power-cycle, repeat a few presses: jump sequence differs (F1)

## 5. Custom

- [ ] Table of 3 rows, 2 repetitions, 1 baseline each end: rows play top to bottom, each twice back to back (1 1 2 2 3 3)
- [ ] All five LEDs show each row's mix, flickering against the reference
- [ ] Progress total = baselines + rows x repetitions; ends with the green dot
- [ ] Save config, restart the GUI, Load config: form and table restored
- [ ] **(new)** Hue on: plots fill, hue values in the saved `.txt`
- [ ] **(new)** Hue off: run works and nothing asks for the sensor

## 6. One command

- [ ] Apply settings: settings lock, status "Ready", no countdown
- [ ] Send command: LEDs flicker the sent mix for the trial length, then off for the ISI; Send re-enabled on `DONE`; list shows trial number + values
- [ ] Send is disabled during trial + ISI
- [ ] Stop mid-trial: LEDs off at once, settings unlock
- [ ] **(new)** Layout: Saving section sits below the sent-commands list
- [ ] **(new)** "Save results to file" ticked before Apply: `_commands.txt` and `.json` written live; with hue on also `_frames.txt`
- [ ] **(new)** Saving not ticked, then Stop, then "Save results...": same files written
- [ ] **(new)** Apply again after Stop: trial count back to 1, new files

## 7. External control

- [ ] **(new)** Close the GUI; `uv run --with pyserial python prototype3/docs/examples/onecmd_client.py` (add `COMx` if not auto-detected): arms, plays its stimuli, stops cleanly

## 8. General

- [ ] Back from every screen returns to Mode select and the LEDs go off
- [ ] Unplug USB during a run: GUI returns to Connect; replug and continue
- [ ] Values on a config screen are kept when coming back to it in the same GUI session
