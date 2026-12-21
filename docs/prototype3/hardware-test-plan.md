# Prototype 3 - complete hardware test

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

One pass over every mode on the rig (PCB, five LEDs, button, knobs, hue
sensor), driven from the GUI on native Windows. Bare-Teensy protocol checks
are in `prototype3/configurableFirmware/tests/`; this list is about the
whole system. Tick items, note anything odd next to them, then copy failures
into `PLAN.md`.

Run on the rig 2026-12-21 (user): everything passed, including the
external-control example clients. Only the hue sensor items are still pending.

## 0. Setup

- [x] Flash `prototype3/configurableFirmware/configurableFirmware.ino` (Teensy 4.0)
- [x] Close the Arduino Serial Monitor; start the GUI: `cd prototype3\GUI\configurableFirmware`, `uv run python main.py`
- [x] Connect page finds the Teensy on its own and reaches Mode select
- [ ] Hue sensor connected (needed for the hue items below) -- pending
- [x] Trigger output (pin 6) on a scope or the EEG amplifier, if available
- [x] Pick a save folder (default is the folder the GUI was started from, G2)

## 1. Solid

- [x] Each slider changes its LED live; all five colours correct
- [ ] Hue ticked on Mode select: hue bars move with the LEDs -- pending (hue sensor)
- [x] Physical button: press counter and table update
- [x] "Save press data..." and "Save figure..." write files that open

## 2. Linear

- [x] Short run (e.g. 5 steps, 1 baseline each end, hue off): LEDA steps up, flickers against the reference, background LEDs on in the stimulus phase
- [x] Baselines: solid baseline LEDs, no flicker, before and after
- [x] Trigger HIGH during each trial and baseline only
- [x] Run ends with "Experiment complete" and the green dot
- [ ] Hue on + saving: cumulative and mean plots fill; `.txt` + `.json` written -- pending (hue sensor)
- [x] Stop mid-run: LEDs off, no green dot

## 3. Grid

- [x] Short run (3 x 3): visited-point map follows the zig-zag; one other `order` flips the expected axis
- [x] Ends with the green dot
- [ ] Hue on + saving: heatmaps fill; `.txt` + `.json` written -- pending (hue sensor)

## 4. Behavioral

- [x] Knobs drive LEDA/LEDB live; marker follows
- [x] Button press ends a trial, LEDs off for the ISI, next target jumps
- [x] "Randomize knob-LED mapping" on: mapping changes between trials and is shown in the press table
- [x] "Save press data..." writes the JSON
- [x] Power-cycle, repeat a few presses: jump sequence differs (F1)

## 5. Custom

- [x] Table of 3 rows, 2 repetitions, 1 baseline each end: rows play top to bottom, each twice back to back (1 1 2 2 3 3)
- [x] All five LEDs show each row's mix, flickering against the reference
- [x] Progress total = baselines + rows x repetitions; ends with the green dot
- [x] Save config, restart the GUI, Load config: form and table restored
- [ ] Hue on: plots fill, hue values in the saved `.txt` -- pending (hue sensor)
- [x] Hue off: run works and nothing asks for the sensor

## 6. One command

- [x] Apply settings: settings lock, status "Ready", no countdown
- [x] Send command: LEDs flicker the sent mix for the trial length, then off for the ISI; Send re-enabled on `DONE`; list shows trial number + values
- [x] Send is disabled during trial + ISI
- [x] Stop mid-trial: LEDs off at once, settings unlock
- [x] Layout: Saving section sits below the sent-commands list
- [x] "Save results to file" ticked before Apply: `_commands.txt` and `.json` written live; with hue on also `_frames.txt` (hue part pending)
- [x] Saving not ticked, then Stop, then "Save results...": same files written
- [x] Apply again after Stop: trial count back to 1, new files

## 7. External control

- [x] Close the GUI; `uv run --with pyserial python prototype3/docs/examples/onecmd_client.py` (add `COMx` if not auto-detected): arms, plays its stimuli, stops cleanly
- [x] Same for each per-mode client in `prototype3/docs/examples/` (`solid`, `linear`, `grid`, `behavioral`, `custom`), and each example session in `serial-control-<mode>.md` walked through in the Serial Monitor

## 8. General

- [x] Back from every screen returns to Mode select and the LEDs go off
- [x] Unplug USB during a run: GUI returns to Connect; replug and continue
- [x] Values on a config screen are kept when coming back to it in the same GUI session
