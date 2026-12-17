# Driving the Teensy from the command line - Behavioral mode

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

Behavioral is the participant-driven mode. Two knobs set the intensities of
LEDA and LEDB live while they flicker against the reference; the participant
turns them until the flicker disappears (the metamer) and presses the button.
The press ends the trial and records the two values. After the ISI the next
trial starts from a new target point. It runs until `STOP`.

Every line below can be typed into the Arduino IDE Serial Monitor (38400 baud,
line ending **Newline**) or sent by any program that opens the serial port.
Connection details: `serial-control-onecommand.md`, section 1. Full command and
frame reference: `firmware.md`.

---

## 1. How Behavioral mode works

1. **Setup.** `MODE BEHAVIORAL` selects the mode and resets every parameter.
   Then `SET` the two LEDs and their ranges, frequency, ISI, reference,
   optional background LEDs and `knobShuffle`.
2. **Run.** `START` begins trial 1. Each trial:
   - LEDA and LEDB start at a target point, whatever the physical knob
     positions (the knobs are re-anchored, so the participant never has to
     turn them back);
   - the knobs then move LEDA/LEDB live, flickering against the reference;
   - a button press (or the `PRESS` command) ends the trial: the pressed values
     are reported in a frame with `Press=1`, LEDs go off for the ISI;
   - the next target is the pressed point moved by a third of the range, with a
     random direction per axis, kept away from the range edges.
3. **End.** Never ends on its own, no `DONE`. `STOP` ends the session.

```
      SETUP                    RUN (one trial after another)                       END
+--------------------+          +---------------------------------------------+
| MODE BEHAVIORAL    |  START   |  anchor knobs to target -> flicker, knobs   |   STOP
| SET LEDA/LEDB ...  | -------> |  move LEDA/LEDB live -> PRESS -> ISI ->     | --------> idle
| SET knobShuffle 1  |          |  new target -> next trial                   |
+--------------------+          +---------------------------------------------+
                                  runs until STOP, no DONE
```

There is no trial length: a trial lasts until the press.

### One trial in time

```
                 |<--- trial n (until the press) ---->|<----- ISI ----->|<- trial n+1 ...
Trigger     LOW  |================ HIGH ================| LOW             |====== HIGH ...
LEDs        off  | LEDA/LEDB follow the knobs, flicker | all off         | from the new target
TrialNumber n-1  | n                                   | n               | n+1
                                                       ^
                                       press: extra frame with Press=1
```

### Targets

- First target: one fifth of each range above its minimum
  (`minA + (maxA - minA)/5`, same for B).
- Next target: pressed value +/- (max - min)/3, sign random per axis, then
  limited to [min + range/5, max - range/5].
- With `knobShuffle 1`, after each press the two knobs swap roles with 50%
  probability; the frame's `Knob1`/`Knob2` fields say which knob drives which LED.

### Example session, step by step

| # | Host sends | Teensy replies | What happens on the Teensy |
|---|---|---|---|
| 1 | `STOP` | `OK STOP` | Ends anything left running; LEDs off, mode cleared |
| 2 | `MODE BEHAVIORAL` | `OK MODE BEHAVIORAL` | Selects Behavioral; every parameter back to its default |
| 3 | `SET freq 10, interTrialWait 1000` | one `OK SET` per pair | 10 Hz flicker, 1000 ms off after each press |
| 4 | `SET LEDA RED, minA 0, maxA 3200` | one `OK SET` per pair | Knob A drives Red over 0-3200 |
| 5 | `SET LEDB GREEN, minB 0, maxB 2000` | one `OK SET` per pair | Knob B drives Green over 0-2000 |
| 6 | `SET ref1Led YELLOW, ref1Int 2400` | one `OK SET` per pair | Yellow 2400 in the reference phase |
| 7 | `SET knobShuffle 1` | `OK SET knobShuffle` | Knob-to-LED mapping may swap after each press |
| 8 | `START` | `OK START` | Trial 1: Red 640 / Green 400 (first target), flickering against Yellow; knobs take over from there |
| 9 | `PRESS` (or the button) | `OK PRESS` (button: no reply) | Trial 1 ends; a frame with `Press=1` and the pressed values; ISI; trial 2 starts at the new target |
| 10 | ... | | Repeat: one press per trial |
| 11 | `STOP` | `OK STOP` | Session over: LEDs off, frames stop, mode cleared |

---

## 2. Settings

| Parameter | Default | Meaning |
|---|---|---|
| `freq` | 10 | Flicker frequency, 1-500 Hz |
| `interTrialWait` | 750 | LEDs off after each press, ms |
| `LEDA`, `LEDB` | NONE | LEDs driven by knob A and knob B |
| `minA`, `maxA` | 0, 3200 | LEDA range, 0-4095 |
| `minB`, `maxB` | 0, 2000 | LEDB range, 0-4095 |
| `bgStim1Led`/`bgStim1Int`, `bgStim2Led`/`bgStim2Int` | NONE, 0 | Background LEDs, fixed level during the stimulus phase |
| `ref1Led`/`ref1Int` ... `ref3Led`/`ref3Int` | NONE, 0 | Reference LEDs |
| `knobShuffle` | 0 | 1 = random knob swap after each press |

Not used: `trialLength`, `steps`, baselines. `hue` is refused
(`ERR unknown param: hue 1`).

## 3. Frames

| Field | Value in Behavioral |
|---|---|
| `TrialNumber` | current trial, 1 from the start |
| `Red`..`Cyan` | LEDA and LEDB live values in their columns during a trial; 0 during the ISI |
| `LEDA`, `LEDB` | the two LEDs' names |
| `Press` | 1 only in the press frame |
| `Trigger` | 1 during a trial, 0 from the press until the next trial |
| `Knob1`, `Knob2` | role of physical knob 1 / knob 2: `LEDA LEDB`, or `LEDB LEDA` when swapped |
| `HUE_*` | -99 |

At a press the Teensy prints an extra frame immediately, carrying the pressed
values and `Press=1`, before turning the LEDs off. That frame is the trial's
result:

```
FRAME@3@1820@0@950@0@0@-99@-99@-99@-99@-99@RED@GREEN@1@0@LEDA@LEDB
       trial 3 answered at Red 1820, Green 950, knobs not swapped
```

To log responses from a program, keep only frames with `Press=1`.

## 4. Notes

- Send `PRESS` only during a trial (`Trigger=1`). A `PRESS` sent during the ISI
  is remembered and ends the next trial as soon as it starts.
- The random targets and shuffles differ on every power-up (seeded from the
  hardware random generator).

## 5. Example client

`examples/behavioral_client.py` runs the example session above, prints each response (press frame) and stops after 5. With `--auto` it sends `PRESS` 2 s into every trial, so the mode can be tried on a bare Teensy without knobs or button. It uses `examples/teensy_link.py`, a small
pyserial helper shared by the examples (`configure()` = `STOP` + `MODE` + one
`SET` per line with each reply checked; `start()`, `stop()`, `press()`,
`wait_for()`, frames parsed into dicts). Close the GUI and the Serial Monitor
first, then:

```
cd prototype3/docs/examples
uv run --with pyserial python behavioral_client.py              # auto-detect; participant uses the button
uv run --with pyserial python behavioral_client.py COM5 --auto  # explicit port; the script presses
```
