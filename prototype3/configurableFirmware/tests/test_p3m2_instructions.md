# P3-M2 Manual Test — DONE at end of run

Serial Monitor at **38400 baud**, line ending **Newline**. Bare Teensy is enough.

## 1. Linear, Grid, Custom report DONE

```
MODE LINEAR
SET steps 2, trialLength 500, interTrialWait 200
START
```
**Expected**: frames for trials 1-2, then `DONE` once, then no more frames.

```
MODE GRID
SET steps 2, trialLength 500, interTrialWait 200
START
```
**Expected**: frames for trials 1-4, then `DONE`.

```
MODE CUSTOM
SET nStims 1, stimReps 2, stim1 100 200 300 400 500, trialLength 500, interTrialWait 200
START
```
**Expected**: frames for trials 1-2, then `DONE`.

## 2. STOP does not report DONE

Repeat any run above with `trialLength 3000` and send `STOP` mid-run.
**Expected**: `OK STOP`, no `DONE`.

## 3. Solid and Behavioral never report DONE

`MODE SOLID`, `START`, wait, `STOP` -> no `DONE`. Same for `MODE BEHAVIORAL`.
