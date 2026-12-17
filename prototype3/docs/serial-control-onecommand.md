# Driving the Teensy from another program (One command mode)

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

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

## 2. How One command mode works

A One command session has three phases:

1. **Setup (once).** Select the mode with `MODE ONECMD`, then send the session
   settings with `SET`: flicker frequency, stimulus duration, ISI, reference
   LEDs, hue. `MODE` resets every parameter to its default, so always send the
   settings after it.
2. **Arm.** `START` opens the session. Nothing is shown yet: the LEDs stay off,
   and the Teensy starts streaming a data frame every 100 ms and waits.
3. **Stimulus loop.** Each `STIM R Y G B C` plays one stimulus (one trial
   followed by the ISI) and ends with `DONE`. After `DONE` you send the next
   `STIM`. Repeat as many times as you like; the session never ends on its own.

`STOP` ends the session at any point. To change settings, `STOP` and go
through setup again.

```
      SETUP                 ARM                   STIMULUS LOOP                   END
+-------------------+              +----------------------------------------+
| MODE ONECMD       |    START     |  waiting --STIM--> trial --> ISI --+   |   STOP
| SET freq ...      | -----------> |     ^                              |   | --------> idle
| SET trialLength...|              |     +------------- DONE <----------+   |
| SET ref1Led ...   |              |                                        |
+-------------------+              +----------------------------------------+
   settings can change                 settings locked (SET -> ERR busy)
```

### One stimulus in time

`STIM 1100 2000 600 0 1200` with `freq 10`, `trialLength 2000`,
`interTrialWait 1000`, reference Blue 780:

```
Host sends    STIM 1100 2000 600 0 1200
Teensy says   OK STIM                                             DONE
              |                                         |           |
              |<------- trialLength (2000 ms) --------->|<- ISI --->|
              |                                         | (1000 ms) |
LEDs   off    |stim|ref |stim|ref | ... |stim|ref |     |  all off  |  off, waiting
              |<-->|<-->|  each phase 50 ms (freq 10)   |           |
Trigger LOW   |================ HIGH ===================| LOW       |  LOW
TrialNumber 0 | 1                                                   | 1 until next STIM
Next STIM     |<------------- rejected: ERR busy ------------------>| accepted
```

- **stim** phase: the five LEDs at the `STIM` values (R 1100, Y 2000, G 600, B 0, C 1200).
- **ref** phase: only the reference LEDs (Blue 780).
- A `STIM` sent before `DONE` is rejected with `ERR busy`; the running
  stimulus is not affected.

### Example session, step by step

| # | Host sends | Teensy replies | What happens on the Teensy |
|---|---|---|---|
| 1 | `STOP` | `OK STOP` | Ends anything a previous program left running; LEDs off, mode cleared |
| 2 | `MODE ONECMD` | `OK MODE ONECMD` | Selects One command; every parameter back to its default |
| 3 | `SET freq 10` | `OK SET freq` | Flicker at 10 Hz: stimulus and reference phases alternate every 50 ms |
| 4 | `SET trialLength 2000` | `OK SET trialLength` | Each stimulus flickers for 2000 ms |
| 5 | `SET interTrialWait 1000` | `OK SET interTrialWait` | After each stimulus: 1000 ms with LEDs off before `DONE` |
| 6 | `SET ref1Led BLUE` | `OK SET ref1Led` | Blue is lit during the reference phase |
| 7 | `SET ref1Int 780` | `OK SET ref1Int` | at intensity 780 |
| 8 | `START` | `OK START` | Session armed: frames every 100 ms (TrialNumber 0), LEDs off, waiting for `STIM` |
| 9 | `STIM 1100 2000 600 0 1200` | `OK STIM` | Trial 1: trigger HIGH, the five LEDs flicker against Blue 780 for 2000 ms |
| 10 | (nothing) | `DONE` | Trigger LOW, LEDs off for 1000 ms, then `DONE`: ready for the next `STIM` |
| 11 | `STIM 1700 0 800 1000 1200` | `OK STIM` | Trial 2, same sequence |
| 12 | (nothing) | `DONE` | Ready again; repeat 9-10 as needed |
| 13 | `STOP` | `OK STOP` | Session over: LEDs off, trigger LOW, frames stop, mode cleared |

Frames (`FRAME@...`) arrive every 100 ms from step 8 to step 13, mixed in
with the replies; section 3 describes them.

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

All modes use the same `MODE` / `SET` / `START` / `STOP` sequence. Each has its
own document in the same format:

| Mode | Document | In short |
|---|---|---|
| Solid | `serial-control-solid.md` | Steady LEDs, changed live with `SET`; until `STOP` |
| Linear | `serial-control-linear.md` | One LED swept in steps; ends with `DONE` |
| Grid | `serial-control-grid.md` | Two LEDs over a steps x steps grid; ends with `DONE` |
| Behavioral | `serial-control-behavioral.md` | Participant knobs + button (or `PRESS`); until `STOP` |
| Custom | `serial-control-custom.md` | A table of five-LED stimuli; ends with `DONE` |

Only ONECMD lets the program choose each stimulus as it goes.
