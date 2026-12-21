# Example clients

Small Python scripts that drive the Teensy over USB serial without the GUI:
one per mode. Each runs the example session from its
`prototype3/docs/serial-control-<mode>.md`, then prints what the Teensy
reported. Use them to check the rig from a script, or as a starting point for
your own program (MATLAB, Python, a closed-loop BCI, ...).

## Before you run one

1. Flash `prototype3/configurableFirmware/configurableFirmware.ino`.
2. Close the GUI and the Arduino Serial Monitor: only one program can own the port.
3. Run on native Windows (WSL does not see the Teensy's COM port). Only `uv` is
   needed; `--with pyserial` fetches the one dependency on the fly.

```
cd prototype3\docs\examples
uv run --with pyserial python linear_client.py          # finds the Teensy by its USB vendor ID
uv run --with pyserial python linear_client.py COM5     # or name the port
```

Each script starts with `STOP`, so whatever the Teensy was doing is cancelled
first.

## The examples

Suggested order: Solid first (simplest), then the automatic runs, then the two
interactive modes.

| Script | Mode | What it does | Needs | Takes | Prints |
|---|---|---|---|---|---|
| `solid_client.py` | Solid | Red 2000 + Blue 800 steady; steps Green 0 -> 3000 live (1 s each); one `PRESS`; `STOP` | bare Teensy | ~5 s | the press frame (trial, five LED values) |
| `linear_client.py` | Linear | Red 0 -> 3000 in 3 steps vs Green 1500 reference; one Yellow baseline at each end; waits for `DONE` | bare Teensy | ~15 s | LED values of every trial and baseline |
| `grid_client.py` | Grid | Red 0-2000 x Green 0-1000, 3 x 3 points vs Blue 780; waits for `DONE` | bare Teensy | ~27 s | visiting order: trial -> Red, Green |
| `custom_client.py` | Custom | a 3-row table, each row twice, vs Blue 780 + Yellow 2300; waits for `DONE` | bare Teensy | ~18 s | trial -> row -> five LED values |
| `onecmd_client.py` | ONECMD | arms a session, sends two `STIM`s one after the other (each waits for its `DONE`), `STOP` | bare Teensy | ~6 s | one line per finished stimulus, frame count |
| `behavioral_client.py` | Behavioral | knobs drive Red and Green vs Yellow 2400, knob shuffle on; stops after 5 responses | knobs + button, or `--auto` | until 5 presses | one line per press: values and knob mapping |

`behavioral_client.py --auto` sends `PRESS` 2 s into every trial, so the mode
can be tried on a bare Teensy:

```
uv run --with pyserial python behavioral_client.py COM5 --auto
```

Times are `(trials + baselines) x (trialLength + interTrialWait)`.

## How they work

`teensy_link.py` is the shared helper (all scripts except `onecmd_client.py`,
which is self-contained so it can be copied on its own):

| Call | Sends | Waits for |
|---|---|---|
| `Teensy(port, on_frame)` | opens the port at 38400 baud (auto-detects if `port` is `None`) | - |
| `configure(mode, settings)` | `STOP`, `MODE <mode>`, then one `SET key value` per setting | `OK STOP`, `OK MODE`, each `OK SET key` |
| `start()` / `stop()` / `press()` | `START` / `STOP` / `PRESS` | the matching `OK` |
| `set(key, value)` | one `SET` (Solid accepts it while running) | `OK SET key` |
| `wait_for(line, timeout_s)` | - | that exact line, e.g. `DONE` |
| `listen(seconds)` | - | nothing; keeps reading (Solid, Behavioral have no `DONE`) |
| `run_time_s(settings, n_trials)` | - | helper: expected run length, for the `DONE` timeout |

While it waits, every `FRAME@...` line is parsed into a dict
(`TrialNumber`, `Red` ... `Cyan`, `HUE_*`, `LEDA`, `LEDB`, `Press`, `Trigger`,
`Knob1`, `Knob2`) and passed to `on_frame`; cut or garbled frames are dropped.
Any `ERR ...` reply raises `TeensyError` with the Teensy's message, so a wrong
setting stops the script at once instead of running the wrong experiment.

Settings are sent one `SET` per line so each reply can be checked. A full list
of parameters and their ranges is in `prototype3/docs/firmware.md` section 5.

## Making your own

Copy the closest script and edit its `SETTINGS` dict (and `TABLE` for Custom).
Keys are firmware parameter names, sent exactly as written; values are numbers
or LED names (`RED`, `YELLOW`, `GREEN`, `BLUE`, `CYAN`, `NONE`). Then change
`on_frame` to keep what you need. For a closed loop, ONECMD is the mode to use:
see `prototype3/docs/serial-control-onecommand.md` section 4.

## Troubleshooting

| Symptom | Cause |
|---|---|
| `RuntimeError: No Teensy found` | Not plugged in, running in WSL, or the port is not a Teensy; pass the port name |
| `could not open port` / access denied | The GUI or Serial Monitor still has the port open |
| `TeensyError: ERR unknown param: ...` | Misspelt key, bad LED name, or the same LED twice in one phase |
| `TeensyError: ERR hue sensor not connected` | `hue` is 1 but no sensor is on I2C |
| `TimeoutError: no 'DONE' ...` | Run longer than expected (settings changed), or the Teensy was reset mid-run |
