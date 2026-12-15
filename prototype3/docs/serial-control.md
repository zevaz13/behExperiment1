# Driving the Teensy from another program (One command mode)

The GUI is one client of a plain-text serial protocol. Any program that can
open a serial port (Python, MATLAB, LabVIEW, C#, an online/closed-loop BCI
pipeline) can drive the stimulator the same way. This document focuses on the
**One command (ONECMD)** mode, designed for this: settings are sent once, then
each stimulus is a single line, and the Teensy reports when it is ready for
the next one.

Full command and frame reference: `firmware.md`.
Working Python client: `examples/onecmd_client.py`.

---

## 1. Connection

| Setting | Value |
|---|---|
| Port | The Teensy's USB serial port (Windows `COMx`, Linux `/dev/ttyACM0`, macOS `/dev/cu.usbmodem...`). USB vendor ID `0x16C0` identifies it. |
| Baud | 38400 (nominal for USB serial; set it anyway) |
| Format | ASCII text, one message per line, `\n` terminated. Accept `\r\n` on input. |
| Exclusive | Only one program can hold the port. Close the GUI and the Arduino Serial Monitor first. |

The Teensy does not reset when the port is opened. It may print `Ready.` on the
first connection after power-up; ignore it. Because a previous program may have
left a session running, start every session with `STOP`.

---

## 2. The ONECMD session

```
Host                                              Teensy
STOP                                       ->     <- OK STOP
MODE ONECMD                                ->     <- OK MODE ONECMD      (all params reset to defaults)
SET freq 10                                ->     <- OK SET freq
SET trialLength 2000                       ->     <- OK SET trialLength
SET interTrialWait 1000                    ->     <- OK SET interTrialWait
SET ref1Led BLUE                           ->     <- OK SET ref1Led
SET ref1Int 780                            ->     <- OK SET ref1Int
START                                      ->     <- OK START            (armed; frames start, LEDs off)
                                                  <- FRAME@0@0@0@0@0@0@...   every 100 ms from here on
STIM 1100 2000 600 0 1200                  ->     <- OK STIM
                                                  <- FRAME@1@1100@2000@600@0@1200@...@1@...   (Trigger=1, 2000 ms)
                                                  <- FRAME@1@0@0@0@0@0@...@0@...              (ISI, 1000 ms)
                                                  <- DONE                (ready for the next STIM)
STIM 1700 0 800 1000 1200                  ->     <- OK STIM
...                                               <- DONE
STOP                                       ->     <- OK STOP             (session over; frames stop)
```

### Settings

Send these after `MODE ONECMD` and before `START`. `MODE` resets everything to
the defaults, so send every value you depend on.

| Parameter | Default | Meaning |
|---|---|---|
| `freq` | 10 | Flicker frequency, 1-500 Hz |
| `trialLength` | 3000 | Stimulus duration, ms (keep > 0; not range-checked) |
| `interTrialWait` | 750 | ISI after each stimulus, ms (not range-checked) |
| `ref1Led`, `ref2Led`, `ref3Led` | NONE | Reference LEDs: `RED`, `YELLOW`, `GREEN`, `BLUE`, `CYAN`, `NONE`; no LED twice |
| `ref1Int`, `ref2Int`, `ref3Int` | 0 | Reference intensities, 0-4095 |
| `hue` | 0 | 1 = read the hue sensor into the frames; `START` then fails with `ERR hue sensor not connected` if it is missing |

Several settings can share one line (`SET freq 10, trialLength 2000`), but the
Teensy then sends one `OK SET`/`ERR` per pair; sending one per line keeps reply
checking simple. Settings cannot change while armed (`ERR busy`): `STOP`, then
`MODE ONECMD`, `SET`, `START` again.

### STIM

```
STIM <RED> <YELLOW> <GREEN> <BLUE> <CYAN>
```

Five integers, 0-4095 each (larger values are clamped to 4095), always in this
order. Each one plays a stimulus:

1. `OK STIM` is sent; the trial counter increases by 1.
2. Trigger pin HIGH; the five LEDs flicker at `freq` against the reference
   LEDs for `trialLength` ms.
3. Trigger LOW, LEDs off, wait `interTrialWait` ms.
4. `DONE` is sent.

| Reply | Cause | Effect |
|---|---|---|
| `OK STIM` | accepted | stimulus starts immediately |
| `ERR busy` | previous stimulus (trial or ISI) not finished | this STIM is discarded; the running one continues |
| `ERR bad stim` | not exactly five integers | discarded |
| `ERR STIM only valid in ONECMD mode while running` | not armed (no START, or after STOP) | discarded |

**Rule: send one STIM, wait for `DONE`, then send the next.** There is no
queue. The minimum time between stimuli is `trialLength + interTrialWait`.

### STOP

`STOP` ends the session at any moment, including mid-trial or mid-ISI: LEDs
off, trigger LOW, frames stop, reply `OK STOP`, and no `DONE` for the cut
trial. The mode is cleared; re-arm with `MODE ONECMD` + settings + `START`.

---

## 3. Frames during a session

From `START` until `STOP` the Teensy sends a frame every 100 ms:

```
FRAME@TrialNumber@Red@Yellow@Green@Blue@Cyan@HUE_R@HUE_G@HUE_B@HUE_CT@HUE_L@LEDA@LEDB@Press@Trigger@Knob1@Knob2
```

In ONECMD:

| Field | Value |
|---|---|
| `TrialNumber` | number of STIMs played so far (0 before the first) |
| `Red`..`Cyan` | the current STIM's values during its trial, 0 during the ISI and while waiting |
| `HUE_*` | sensor readings, or -99 with `hue 0` |
| `Trigger` | 1 during the trial, 0 otherwise |
| `LEDA`, `LEDB`, `Knob1`, `Knob2` | `NONE` |
| `Press` | 0 |

The frames are interleaved with the replies on the same stream, so your reader
must handle both: treat lines starting with `FRAME@` as data and everything
else as replies. Frames carry no timestamp; stamp them on arrival if you log
them. Discard a frame that does not split into exactly 18 `@`-separated
items (rarely, a frame and a reply can cut into each other, known issue F2).

---

## 4. Writing a client

`examples/onecmd_client.py` is a complete client in about 100 lines
(pyserial). Run it with:

```
uv run --with pyserial python prototype3/docs/examples/onecmd_client.py          # auto-detect
uv run --with pyserial python prototype3/docs/examples/onecmd_client.py COM5     # explicit port
```

Its core is one helper that reads lines until an expected reply arrives,
passing frames to a callback and raising on `ERR`:

```python
def _wait_for(self, wanted, timeout_s):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        line = self._ser.readline().decode("ascii", errors="ignore").strip()
        if not line:
            continue
        if line.startswith("FRAME@"):
            fields = line.split("@")
            if len(fields) == 18:
                self._on_frame(fields[1:])
        elif line == wanted:
            return
        elif line.startswith("ERR "):
            raise TeensyError(line)
    raise TimeoutError(f"no {wanted!r} within {timeout_s} s")
```

Everything else is built on it:

```python
dev = OneCmd("COM5", on_frame=my_logger)
dev.arm({"freq": 10, "trialLength": 2000, "interTrialWait": 1000,
         "ref1Led": "BLUE", "ref1Int": 780, "hue": 0})
dev.stim(1100, 2000, 600, 0, 1200)     # blocks until DONE
dev.stim(1700, 0, 800, 1000, 1200)
dev.stop()
```

### Closed loop

For an online experiment, decide each stimulus from the response to the
previous one:

```python
values = (1100, 2000, 600, 0, 1200)
for _ in range(n_trials):
    dev.stim(*values)                    # trial + ISI; returns on DONE
    response = read_response()           # e.g. EEG feature over the trial window
    values = choose_next(values, response)
```

Timing notes:

- `stim()` returns after the ISI, so time spent in `choose_next` is added on
  top of the ISI. To hide it, compute during the ISI instead: read frames in a
  separate thread and start when `Trigger` drops to 0 (end of the trial), then
  send the next `STIM` as soon as `DONE` arrives.
- For EEG time-locking use the hardware trigger output (pin 6), not the serial
  timing: it goes HIGH exactly when the stimulus starts.
- The delay from sending `STIM` to stimulus onset is USB latency plus the
  Teensy's command handling, expected to be a few milliseconds (not measured).

### Robustness

- Use timeouts. Wait for `OK STIM` for ~2 s and for `DONE` for
  `trialLength + interTrialWait` plus a margin. If `DONE` never arrives (for
  example, a corrupted line), send `STOP` and re-arm.
- After any error or reconnection, start again from `STOP`.
- Do not send `GET` while armed unless you parse its `key=value` lines too.

---

## 5. Other modes from a program

All modes use the same `MODE` / `SET` / `START` / `STOP` sequence (see
`firmware.md` for their parameters):

- **Linear, Grid, Custom**: send the settings, `START`, collect frames, wait
  for `DONE` (whole run finished). Custom's stimulus table goes in as
  `SET nStims 2, stim1 1100 2000 600 0 1200, stim2 1700 0 800 1000 1200`.
- **Solid**: `START`, then `SET REDLED 2000` etc. at any time to change the
  LEDs live; `STOP` to end.
- **Behavioral**: `START`; `PRESS` acts like the participant's button.

Only ONECMD lets the program choose each stimulus as it goes.
