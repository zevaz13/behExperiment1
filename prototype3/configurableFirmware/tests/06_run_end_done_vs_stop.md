# 06 - How a run ends: DONE vs STOP

**Needs:** bare Teensy. **Uses:** `DONE`, `STOP`.
**Learn:** sequence modes end on their own with `DONE`; `STOP` never produces `DONE`;
Solid and Behavioral only end with `STOP`.

Serial Monitor, **38400 baud**, **Newline**. Short runs with default LEDs (none
assigned): only TrialNumber, Trigger and `DONE` matter here.

---

## 1. Linear, Grid, Custom print DONE once

```
MODE LINEAR
SET steps 2, trialLength 500, interTrialWait 200
START
```
**Expected:** frames for trials 1-2, then `DONE` once, then no more frames.
`GET mode` -> `mode=NONE`.

```
MODE GRID
SET steps 2, trialLength 500, interTrialWait 200
START
```
**Expected:** trials 1-4, then `DONE`.

```
MODE CUSTOM
SET nStims 1, stimReps 2, stim1 100 200 300 400 500, trialLength 500, interTrialWait 200
START
```
**Expected:** trials 1-2, then `DONE`.

`DONE` comes after the last trial's ISI: no frame ever follows it.

---

## 2. STOP never prints DONE

```
MODE LINEAR
SET steps 2, trialLength 3000
START
```
Send `STOP` during trial 1. **Expected:** `OK STOP`, frames stop, no `DONE`.

---

## 3. STOP during a long ISI, then a new run at once

```
MODE LINEAR
SET steps 3, trialLength 1000, interTrialWait 20000
START
```
Wait for trial 1 to end (Trigger drops to 0), then within the 20 s ISI send:
```
STOP
MODE GRID
SET steps 2, trialLength 500, interTrialWait 200
START
```
**Expected:** `OK STOP`, `OK MODE GRID`, `OK SET` x3, `OK START`, then Grid
trials 1-4 right away and `DONE`. No Linear trial 2 appears.
(Before the F3 fix the old Linear run woke up after its ISI and took over.)

---

## 4. Solid and Behavioral run until STOP

```
MODE SOLID
START
```
Wait a few seconds, then `STOP`. **Expected:** frames until `OK STOP`, no `DONE`.
Same with `MODE BEHAVIORAL`.

---

## Pass criteria

Exactly one `DONE` per completed Linear/Grid/Custom run, none after `STOP`, none
from Solid or Behavioral; `STOP` ends a run at once, even inside an ISI.
