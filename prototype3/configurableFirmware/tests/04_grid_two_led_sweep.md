# 04 - Grid: two LED sweep

**Needs:** bare Teensy; LEDs on the PCB to see the flicker.
**Uses:** `MODE GRID`, LEDA + LEDB ranges, `steps`, `order`, plus everything from test 03.
**Learn:** the same sequence machine as Linear, over a steps x steps grid of (LEDA, LEDB).

Serial Monitor, **38400 baud**, **Newline**. Frame layout: see test 01, section 7.

---

## 1. 2 x 2 grid, order 1 (default)

```
MODE GRID
SET LEDA RED, minA 500, maxA 3000, LEDB GREEN, minB 1000, maxB 2000, steps 2, ref1Led YELLOW, ref1Int 2000, freq 10, trialLength 1000, interTrialWait 300
START
```
**Expected:** four trials, Red and Green flicker together against Yellow 2000:

| TrialNumber | Red (LEDA) | Green (LEDB) |
|---|---|---|
| 1 | 500 | 1000 |
| 2 | 500 | 2000 |
| 3 | 3000 | 1000 |
| 4 | 3000 | 2000 |

Frames show `LEDA=RED`, `LEDB=GREEN`; trigger 1 in trials, 0 in ISIs. Then `DONE`.

The grid is walked diagonal by diagonal, alternating direction, so consecutive
points are neighbours.

---

## 2. Order flips the starting corner

Repeat section 1 adding `order 2`, then `order 3`, then `order 4`.
**Expected** first trial:

| order | First trial (Red, Green) | Flips |
|---|---|---|
| 0 or 1 | 500, 1000 | none |
| 2 | 500, 2000 | LEDB axis |
| 3 | 3000, 1000 | LEDA axis |
| 4 | 3000, 2000 | both |

---

## 3. Background and baselines

```
MODE GRID
SET LEDA RED, minA 500, maxA 3000, LEDB GREEN, minB 1000, maxB 2000, steps 2, bgStim1Led CYAN, bgStim1Int 1000, ref1Led YELLOW, ref1Int 2000, baselineLed1 YELLOW, baselineLed1Val 2000, nBaselinesStart 1, nBaselinesEnd 1, trialLength 1000, interTrialWait 300
START
```
**Expected:** baseline 1001 (Yellow steady), trials 1-4 (stimulus phase Red +
Green + Cyan 1000, reference Yellow 2000), baseline 1002, `DONE`.

---

## 4. LEDA and LEDB must differ

```
MODE GRID
SET LEDA RED
SET LEDB RED
GET LEDB
```
**Expected:** `OK SET LEDA`, `ERR unknown param: LEDB RED`, `LEDB=NONE`.

---

## 5. STOP mid-run

```
MODE GRID
SET LEDA RED, LEDB GREEN, steps 5, trialLength 1000, interTrialWait 300
START
```
Send `STOP` during a trial. **Expected:** `OK STOP`, LEDs off, frames stop, no `DONE`.

---

## Pass criteria

All steps x steps points visited in zig-zag order from the corner set by
`order`; LEDA and LEDB cannot be the same LED; ends with `DONE`.
