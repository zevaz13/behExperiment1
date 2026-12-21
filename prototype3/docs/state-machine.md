# configurableFirmware (prototype3) - State machine

> Applies to **prototype 3**: firmware `prototype3/configurableFirmware/`, GUI `prototype3/GUI/configurableFirmware/`. Not the prototype 2 configurableFirmware.

How the firmware decides what to do: its states, the inputs that move it
between them, and the outputs it produces in each. Written from the code
(`configurableFirmware.ino`, `serialParser.cpp`, the `*Mode.cpp` files).
Command syntax and parameter ranges are in `firmware.md`.

The machine has two levels:

1. **Session level** - `IDLE`, `CONFIGURED`, `RUNNING`. Driven by serial
   commands. The host sees this level through the replies.
2. **Run level** - what happens inside `RUNNING`. Each mode has its own small
   machine (baselines, trials, inter-trial waits, flicker phases), run by the
   experiment thread.

---

## 1. Execution contexts

Four pieces of code run concurrently. The state machine is spread over them,
and they communicate only through shared variables.

| Context | Started by | Runs | Role in the state machine |
|---|---|---|---|
| `loop()` | Arduino core | continuously | Reads one serial line per pass and handles it (`handleSerial()`); this is where every session-level transition happens. Also polls the hue sensor when `hue=1`. |
| Experiment thread (`experimentThread()`, TeensyThreads) | `setup()` | continuously | Waits for `started`; then runs the active mode's run-level machine; on return, performs the end-of-run transition back to `IDLE` and prints `DONE` if the run completed. |
| Flicker ISR (`timerFlicker`) | each mode at trial start (`startFlicker()`) | every half period, during flickering trials only | Toggles between the stimulus phase and the reference phase. |
| Frame ISR (`timerSerial`) | `setup()` (`startStream()`) | every 100 ms, always | Prints a `FRAME@...` line if `started` is true; otherwise does nothing. |

---

## 2. State variables

| Variable | Type | Written by | Meaning |
|---|---|---|---|
| `fwState` | `IDLE` / `CONFIGURED` / `RUNNING` | parser; experiment thread at end of run | Session-level state. Decides which commands are accepted. |
| `activeMode` | `NONE`, `SOLID`, `LINEAR`, `GRID`, `BEHAVIORAL`, `CUSTOM`, `ONECMD` | parser (`MODE`, `STOP`); experiment thread at end of run | Which run-level machine `START` will launch. `NONE` whenever `fwState` is `IDLE`. |
| `started` | bool | parser (`START` sets, `STOP` clears); experiment thread at end of run | The run flag. Every run-level loop checks it; clearing it is how `STOP` stops a run. Frames are printed only while it is true. |
| `trCnt` | int | mode code; parser (`START` resets, Solid `PRESS` increments) | Trial number reported in every frame. |
| `trigFlag` + pin 6 | 0/1 | mode code; `STOP`; end of run | Trigger output, HIGH during each trial and baseline. |
| `ledVal[5]` | ints 0-4095 | mode code, flicker ISR, Solid `SET` | Intensity per LED, reported in frames. |
| `pressFlag` | bool | button / `PRESS`; cleared by the frame writer | `Press` field of the next frame. |
| `guiPressRequest` | bool | parser (`PRESS` in Behavioral) | Serial press handed to the Behavioral loop. |
| `stimPending`, `stimBusy`, `pendingStim[5]` | bool, bool, ints | parser (`STIM`); `runOneCmd()` | ONECMD hand-off: a stimulus waiting to start, and "a trial or its ISI is in progress". |
| `flickerPhase` | bool (one per flickering mode) | flicker ISR; mode code seeds it | Stimulus phase (false) or reference phase (true). |
| `knobsSwapped` | bool | `runBehavioral()` | Which knob drives which LED in the current Behavioral trial. |

Initial values at power-up: `IDLE`, `NONE`, `started=false`, all LEDs off,
trigger LOW, every parameter at its default. `setup()` prints `Ready.`.

---

## 3. Inputs and outputs

### Inputs

| Input | Source | Read by | Effect |
|---|---|---|---|
| `MODE <name>` | serial | parser | Selects a mode, resets all parameters to defaults. |
| `SET <param> <value>[, ...]` | serial | parser | Changes parameters. |
| `GET [param]` | serial | parser | Reports parameters. No state change. |
| `START` | serial | parser | Starts the run. |
| `STOP` | serial | parser | Ends everything, from any state. |
| `PRESS` | serial | parser | Simulated button press (Solid, Behavioral). |
| `STIM R Y G B C` | serial | parser | One stimulus (ONECMD). |
| Button, pin 12 | hardware, debounced 25 ms (`Bounce`) | Solid and Behavioral loops | Press. Ignored in every other mode and outside `RUNNING`. |
| Knobs, pins 20/21 | hardware ADC, 12 bit | Behavioral loop | Live LEDA/LEDB intensity. |
| Hue sensor (TCS34725, I2C) | hardware | `loop()` when `hue=1` | Hue fields of the frames; `START` checks it is present. |
| Elapsed time (`millis()`, via `waitWhileStarted()`) | Teensy clock | mode code | Ends trials (`trialLength`) and inter-trial waits (`interTrialWait`). Every wait also ends early on `STOP`. |
| End of sequence | mode code | experiment thread | Last trial (and its baselines) done: the run completes. |

### Outputs

| Output | Produced | Notes |
|---|---|---|
| Replies `OK ...` / `ERR ...` | by the parser, one per command (one per pair for a multi-`SET`) | Listed per transition in section 4. |
| `GET` lines `name=value` | by the parser | Full `GET` always ends with `mode=...`. |
| `FRAME@...` | every 100 ms while `started`; plus one forced frame per Behavioral press | Format in `firmware.md` section 6. |
| `DONE` | experiment thread, when a Linear/Grid/Custom run completes; `runOneCmd()`, after every ONECMD trial's ISI | Never after `STOP`. Never from Solid or Behavioral. |
| `Ready.` | once, at boot | |
| LED PWM, pins 0-4 | mode code and flicker ISR | All off in `IDLE` and `CONFIGURED`. |
| Trigger, pin 6 | mode code | HIGH during trials and baselines, LOW otherwise. Never HIGH in Solid. |

---

## 4. Session level

### Diagram

```
                      power-up
                         |  prints "Ready."
                         v
                  +-------------+
          +------>|    IDLE     |<-------------------------------------+
          |       | mode = NONE |                                      |
          |       +-------------+                                      |
          |              |                                             |
          |              | MODE X  (defaults loaded, "OK MODE X")      |
          |              v                                             |
          |       +-------------+                                      |
          |       | CONFIGURED  |---+  MODE Y: switch mode,            |
   STOP   |       |  mode = X   |<--+  defaults loaded again           |
 "OK STOP"|       +-------------+      SET: change parameters          |
          |              |                                             |
          |              | START  [guards pass]  "OK START"            |
          |              v                                             |
          |       +-------------+                                      |
          +-------|   RUNNING   |--------------------------------------+
                  |  mode = X   |   run completes on its own
                  +-------------+   (Linear, Grid, Custom): "DONE"
```

`STOP` is accepted in every state, including `IDLE`, and always lands in
`IDLE` with no mode. There is no transition from `RUNNING` back to
`CONFIGURED`: to run again, send `MODE` (and all `SET`s) again.

### States

| State | `activeMode` | `started` | LEDs | Trigger | Frames | What it waits for |
|---|---|---|---|---|---|---|
| `IDLE` | `NONE` | false | off | LOW | none | `MODE` |
| `CONFIGURED` | chosen mode | false | off | LOW | none | `SET`, `MODE`, `START` |
| `RUNNING` | chosen mode | true | per mode (section 5) | per mode | every 100 ms | `STOP`, end of sequence, and the mode's own inputs |

### Transition table

Guards are checked in the order listed; the first one that fails produces its
reply and the state does not change.

| From | Input | Guard | To | Actions | Reply |
|---|---|---|---|---|---|
| any | `STOP` | - | `IDLE` | `started=false`, mode `NONE`, all LEDs off, trigger LOW. The experiment thread then leaves the mode loop (section 6). | `OK STOP` |
| `IDLE`, `CONFIGURED` | `MODE X` | X is a known mode | `CONFIGURED` | mode = X, every parameter back to its default (`applyDefaults()`) | `OK MODE X` |
| `IDLE`, `CONFIGURED` | `MODE X` | X unknown | unchanged | - | `ERR unknown mode: X` |
| `RUNNING` | `MODE X` | - | unchanged | - | `ERR busy` |
| `IDLE` | `SET ...` | - | `IDLE` | - | `ERR no mode selected` |
| `CONFIGURED` | `SET p v` | p known and v valid | `CONFIGURED` | parameter updated | `OK SET p` |
| `CONFIGURED` | `SET p v` | unknown p, bad LED name, LED already used in that phase, `hue` in Behavioral, malformed stim row | `CONFIGURED` | - | `ERR unknown param: p v` |
| `RUNNING` (Solid) | `SET <COLOR>LED v` | - | `RUNNING` | `ledVal` updated and written to the pin at once | `OK SET <COLOR>LED` |
| `RUNNING` (Solid) | other `SET` | - | `RUNNING` | parameter updated (no effect on the running Solid loop) | `OK SET p` |
| `RUNNING` (other modes) | `SET ...` | - | unchanged | - | `ERR busy` |
| `IDLE` | `START` | - | `IDLE` | - | `ERR no mode selected` |
| `RUNNING` | `START` | - | unchanged | - | `ERR busy` |
| `CONFIGURED` | `START` | Custom with `nStims 0` | `CONFIGURED` | - | `ERR no stimuli` |
| `CONFIGURED` | `START` | `hue=1` and sensor not found on I2C | `CONFIGURED` | hue fields set to -99 | `ERR hue sensor not connected` |
| `CONFIGURED` | `START` | all pass | `RUNNING` | `trCnt=0`, trigger flag 0, press / STIM flags cleared, `started=true`. The experiment thread picks the run up on its next pass. | `OK START` |
| `RUNNING` | end of sequence (Linear, Grid, Custom) | - | `IDLE` | `started=false`, mode `NONE`, LEDs off, trigger LOW | `DONE` |
| any | `GET` / `GET p` | - | unchanged | - | parameter lines, or `ERR unknown param: p` |
| any | `PRESS`, `STIM` | see section 5 | unchanged | see section 5 | see section 5 |
| any | anything else | - | unchanged | - | `ERR unknown command: ...` |

Command words are accepted in all upper or all lower case (`START`, `start`;
not `Start`); parameter names are case-sensitive.

### Command acceptance matrix

| Command | `IDLE` | `CONFIGURED` | `RUNNING` |
|---|---|---|---|
| `MODE` | yes | yes (switches mode) | `ERR busy` |
| `SET` | `ERR no mode selected` | yes | Solid only; else `ERR busy` |
| `GET` | yes | yes | yes |
| `START` | `ERR no mode selected` | yes, if guards pass | `ERR busy` |
| `STOP` | yes (no-op, still replies) | yes | yes |
| `PRESS` | error | error | Solid, Behavioral only |
| `STIM` | error | error | ONECMD only |

---

## 5. Run level (inside `RUNNING`)

`START` only sets `started`. The experiment thread, spinning on `started`,
then calls the active mode's `run*()` function. That function is the
run-level machine: it returns when its sequence is finished or when it sees
`started` false.

### 5.1 Flicker phase (shared by Linear, Grid, Behavioral, Custom, ONECMD)

Each flickering trial starts the flicker timer with period `halfPeriod =
1 / (2 * freq)` (50 ms at 10 Hz). The mode seeds `flickerPhase = true`, so the
first interrupt lands on the stimulus phase.

```
          timer tick                     timer tick
   +-----------------+  ------------>  +-----------------+
   | STIMULUS phase  |                 | REFERENCE phase |
   | mode's stim LEDs|  <------------  | ref1, ref2, ref3|
   +-----------------+    timer tick   +-----------------+
```

On each tick the ISR turns all five LEDs off, then writes the new phase's LEDs.

| Mode | Stimulus phase LEDs | Reference phase LEDs |
|---|---|---|
| Linear | LEDA (current step) + bgStim1 + bgStim2 | ref1-3 |
| Grid | LEDA + LEDB (current grid point) + bgStim1 + bgStim2 | ref1-3 |
| Behavioral | LEDA + LEDB (live knobs) + bgStim1 + bgStim2 | ref1-3 |
| Custom | all five LEDs at the current row's values | ref1-3 |
| ONECMD | all five LEDs at the values from `STIM` | ref1-3 |

The timer is stopped at the end of every trial, so LEDs stay off during the ISI.

### 5.2 Linear, Grid, Custom: sequence machine

These three modes play a fixed sequence and then end on their own.

```
 START
   |
   v
 +----------------+   x nBaselinesStart   +----------+
 | START BASELINE |---------------------->|   ISI    |--+
 +----------------+                       +----------+  |
   (skipped if 0)                                       |
   +----------------------------------------------------+
   v
 +----------------+   x N trials          +----------+
 |     TRIAL      |---------------------->|   ISI    |--+
 |  (flickering)  |<----------------------+----------+  |
 +----------------+    next trial                       |
   +----------------------------------------------------+
   v
 +----------------+   x nBaselinesEnd     +----------+
 |  END BASELINE  |---------------------->|   ISI    |--+
 +----------------+                       +----------+  |
   (skipped if 0)                                       |
   +----------------------------------------------------+
   v
 COMPLETE --> experiment thread: IDLE, prints DONE

 STOP in any box --> loops exit, IDLE, no DONE
```

| Sub-state | Duration | LEDs | Trigger | `trCnt` | Leaves when |
|---|---|---|---|---|---|
| Start baseline | `trialLength` | baselineLed1-3 steady, no flicker | HIGH | 1001, 1002, ... | time elapsed, or `STOP` |
| Trial | `trialLength` | flicker (5.1) | HIGH | 1 .. N | time elapsed, or `STOP` |
| ISI (after every trial and baseline) | `interTrialWait` | off | LOW | unchanged | time elapsed, or `STOP` |
| End baseline | `trialLength` | baselineLed1-3 steady | HIGH | 1001 + nBaselinesStart, ... | time elapsed, or `STOP` |
| Complete | - | off | LOW | - | immediately: `DONE` |

N, and what changes from trial to trial:

| Mode | N | Trial i presents |
|---|---|---|
| Linear | `steps` | LEDA = `minA + (i-1)(maxA-minA)/(steps-1)` |
| Grid | `steps x steps` | the i-th point of the diagonal zig-zag over (LEDA, LEDB); `order` flips axes |
| Custom | `nStims x stimReps` | row `(i-1)/stimReps + 1` of the table (each row repeated back to back) |

`DONE` comes after the last ISI, so the total run time is
`(nBaselinesStart + N + nBaselinesEnd) x (trialLength + interTrialWait)`.

### 5.3 Solid

No sequence, no trials, no flicker. Runs until `STOP`.

```
 START --> +---------------------------+
           |  HOLD                     |  button / PRESS: trCnt+1, Press=1 in next frame
           |  LEDs = REDLED..CYANLED   |  SET <COLOR>LED v: LED changes at once
           +---------------------------+
                 | STOP
                 v
               IDLE (no DONE)
```

| Input | Action | Output |
|---|---|---|
| Entry | Write the five `<COLOR>LED` values (set before `START`) to the pins | LEDs on |
| Button falling edge | `trCnt++`, `pressFlag=true` | next frame has `Press=1` |
| `PRESS` | same as the button (done in the parser) | `OK PRESS`, then frame with `Press=1` |
| `SET <COLOR>LED v` | `ledVal` and pin updated | `OK SET <COLOR>LED` |
| `STOP` | loop exits | `OK STOP` |

Trigger is never raised. `trCnt` starts at 0 and counts presses.

### 5.4 Behavioral

Open-ended: trials follow each other until `STOP`. A trial ends with a press,
not with time.

```
 START
   |  target = 1/5 of each range from min
   v
 +-----------+       +------------------------+  press   +-----------+
 |  ANCHOR   |------>|  TRIAL (flickering)    |--------->|   ISI     |
 | knob      |       |  LEDA/LEDB follow knobs|          | LEDs off  |
 | offsets   |       |  every 1 ms            |          | trigger L |
 +-----------+       +------------------------+          +-----------+
       ^                                                       |
       |   new target = press point +/- range/3 (kept 1/5 from |
       |   the edges); with knobShuffle, 50% chance to swap    |
       +-------------------------------------------------------+

 STOP in TRIAL --> IDLE, no DONE
```

| Sub-state | Entry actions | Inputs handled | Exit |
|---|---|---|---|
| Anchor | Pick knob pins (swapped or not); compute offsets so the knobs' current positions read as the target; `trCnt++`; trigger HIGH; start flicker | - | immediately to Trial |
| Trial | - | Knobs: LEDA/LEDB = anchored knob reading mapped to `[min, max]`. Button falling edge or `PRESS`: press. `STOP`. | Press: record LEDA/LEDB, `pressFlag=true`, stop flicker, trigger LOW, **print one frame at once** (so the press values are reported before the LEDs are zeroed), LEDs off -> ISI. `STOP` -> leave the mode. |
| ISI | - | `STOP` | after `interTrialWait`: compute next target, maybe swap knobs -> Anchor. `STOP` -> leave the mode |

`PRESS` is accepted in Behavioral at any time while running (`OK PRESS`); if
it arrives during the ISI it is kept and ends the next trial immediately.
`hue` cannot be enabled in this mode.

### 5.5 ONECMD (One command)

Armed by `START`; plays one trial per `STIM`; never ends on its own.

```
 START
   |
   v
 +-----------+   STIM R Y G B C   +-----------------+  trialLength  +-----------+
 |   ARMED   |------------------->|      TRIAL      |-------------->|    ISI    |
 | LEDs off  |  "OK STIM"         | flicker 5 LEDs  |               | LEDs off  |
 | stimBusy=0|                    | vs ref, trig H  |               | trigger L |
 +-----------+                    +-----------------+               +-----------+
       ^                                                                  |
       |                     interTrialWait elapsed: stimBusy=0, "DONE"   |
       +------------------------------------------------------------------+

 STOP in any box --> IDLE, no DONE for an unfinished trial
 STIM while in TRIAL or ISI --> "ERR busy", discarded
```

| Sub-state | `stimBusy` | LEDs | Trigger | `trCnt` | Inputs | Exit |
|---|---|---|---|---|---|---|
| Armed | false | off | LOW | last trial's number (0 before the first) | `STIM` valid: copy values, `stimBusy=true`, `stimPending=true`, `OK STIM`. `STIM` malformed: `ERR bad stim`. `STOP`. | `stimPending` seen by the thread -> Trial |
| Trial | true | flicker (5.1) | HIGH | +1 on entry | `STIM`: `ERR busy`. `STOP`. | `trialLength` elapsed -> ISI; `STOP` -> leave the mode |
| ISI | true | off | LOW | unchanged | `STIM`: `ERR busy`. `STOP`. | `interTrialWait` elapsed -> `stimBusy=false`, print `DONE`, Armed; `STOP` -> leave the mode |

As in every mode, both waits check `STOP`, so `STOP` takes effect at once in
every sub-state. `STIM` outside ONECMD `RUNNING` gets
`ERR STIM only valid in ONECMD mode while running`.

---

## 6. Ending a run

A run ends in one of two ways. Both finish in the experiment thread with the
same clean-up; they differ only in who clears `started` and whether `DONE` is
printed.

```
 Completed (Linear / Grid / Custom)          Stopped (any mode)
 ----------------------------------          ------------------
 run*() returns, started still true          parser: started=false, IDLE, mode NONE,
                |                                    LEDs off, trigger LOW, "OK STOP"
                v                                            |
 thread: completed = true                    run*() sees started=false at its next
                |                            check, stops the flicker, returns
                v                                            |
 thread: started=false, IDLE, mode NONE,     thread: completed = false, same clean-up
         LEDs off, trigger LOW                               |
                |                                            v
                v                                        (no DONE)
             "DONE"
```

`started` is cleared before `DONE` (and before `OK STOP`) is printed, so no
periodic frame appears after either.

How fast `STOP` takes effect, by sub-state:

| Where the run is | Delay before the run loop exits |
|---|---|
| Trial, baseline or ISI, Linear / Grid / Custom / ONECMD | immediate (every wait is `waitWhileStarted()`, which checks `started`) |
| Armed, ONECMD | immediate |
| Trial or ISI, Behavioral | about 1 ms |
| Solid | about 1 ms |

Before issue F3 was fixed (2026-12-21), the ISI was a plain `delay()`: a
`STOP` took effect only after it, and a new `MODE` + `START` sent inside that
window could be taken over by the old run.

The LEDs and trigger are switched off by the parser as soon as `STOP` is
read, whatever the delay above.

---

## 7. Edge cases and known issues

- **`STOP` followed at once by a new run (was F3).** Fixed: every wait checks
  `STOP`, so the old run exits within about 1 ms. The parser still moves to
  `IDLE` before the experiment thread has finished its clean-up, so a `MODE` +
  `START` arriving within that last millisecond could in principle still be
  caught by it; no host sends that fast in practice.
- **F2, interleaved lines.** Replies (from `loop()`), periodic frames (timer
  ISR) and the forced Behavioral press frame (experiment thread) are printed
  from different contexts and can, rarely, be cut into each other mid-line.
- **`MODE` resets everything.** Every `MODE` (including re-selecting the same
  mode) loads the defaults, so `SET`s must come after `MODE`.
- **`SET` does not check the mode.** In `CONFIGURED` any known parameter is
  accepted, even one the selected mode does not use (it is simply ignored by
  that mode). The only mode-specific refusal is `hue` in Behavioral.
- **Hue polling follows `hue=1`, not the state.** `loop()` reads the sensor
  whenever `hue=1`, including in `CONFIGURED` before `START` and in `IDLE`
  after a `STOP` (the flag is only reset by the next `MODE`). The sensor is
  only initialised, and its presence checked, at `START`.
- **Behavioral `PRESS` is latched.** A `PRESS` received during the ISI is
  stored and ends the next trial as soon as it starts.
- **F4, timings are not range-checked.** A negative `trialLength` or
  `interTrialWait` wraps to a very long wait (`STOP` still ends it).
