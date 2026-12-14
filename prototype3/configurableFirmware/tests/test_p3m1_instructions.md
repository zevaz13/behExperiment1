# P3-M1 Manual Test — Custom mode (stimulus table)

Open the Arduino IDE Serial Monitor at **38400 baud**, line ending **Newline**.
Flash and reset. Runs on a bare Teensy: everything is checked from serial output
(LED values in FRAME@ lines), no LEDs or sensor needed.

FRAME@ fields: `Trial@Red@Yellow@Green@Blue@Cyan@HUE_R@HUE_G@HUE_B@HUE_CT@HUE_L@LEDA@LEDB@Press@Trigger@Knob1@Knob2`

---

## 1. Mode and defaults

```
MODE CUSTOM
GET
```
**Expected**: `OK MODE CUSTOM`; GET ends with `nStims=0`, `stimReps=1`, `mode=CUSTOM` (no `stim` lines).

```
MODE LINEAR
GET
```
**Expected**: no `nStims`/`stimReps`/`stim` lines in Linear's GET.

---

## 2. Setting the table

```
MODE CUSTOM
SET nStims 2, stimReps 3, stim1 1100 2000 600 0 1200, stim2 1700 0 800 1000 1200
GET
```
**Expected**: `OK SET nStims`, `OK SET stimReps`, `OK SET stim1`, `OK SET stim2`; GET shows
`nStims=2`, `stimReps=3`, `stim1=1100 2000 600 0 1200`, `stim2=1700 0 800 1000 1200`.

```
GET stim2
```
**Expected**: `stim2=1700 0 800 1000 1200`.

---

## 3. Rejection and clamping

```
SET stim1 1 2 3
SET stim1 1 2 3 4 5 6
SET stim51 1 2 3 4 5
SET stimX 1 2 3 4 5
```
**Expected**: each gives `ERR unknown param: ...`; `GET stim1` still shows `1100 2000 600 0 1200`.

```
SET stim1 5000 -10 0 0 0, stimReps 99, nStims 80
GET
```
**Expected**: `stim1=4095 0 0 0 0`, `stimReps=20`, `nStims=50`.

---

## 4. START guard

```
MODE CUSTOM
START
```
**Expected**: `ERR no stimuli` (MODE resets the table to empty).

---

## 5. Run: blocked order and frame values

```
MODE CUSTOM
SET nStims 2, stimReps 3, trialLength 1000, interTrialWait 300, ref1Led BLUE, ref1Int 780, ref2Led YELLOW, ref2Int 2300
SET stim1 1100 2000 600 0 1200, stim2 1700 0 800 1000 1200
START
```
**Expected**:
- `OK START`, then FRAME@ lines every 100 ms.
- Trials 1, 2, 3: Red/Yellow/Green/Blue/Cyan = `1100@2000@600@0@1200` while Trigger=1.
- Trials 4, 5, 6: `1700@0@800@1000@1200` while Trigger=1.
- Between trials (Trigger=0) LED values are 0. LEDA/LEDB and Knob fields are `NONE`.
- After trial 6 the frames stop (run ends on its own) and the Teensy prints `DONE`;
  `GET mode` returns `mode=NONE`.

Note: frames report the stim values for the whole trial; the reference phase is
not visible in frames (same as Linear/Grid). Check the flicker visually on the rig.

---

## 6. Baselines and STOP

```
MODE CUSTOM
SET nStims 1, stimReps 2, stim1 100 200 300 400 500, nBaselinesStart 1, nBaselinesEnd 1, baselineLed1 RED, baselineLed1Val 900, trialLength 1000, interTrialWait 300
START
```
**Expected**: trial 1001 (Red=900 only), trials 1-2 (`100@200@300@400@500`), trial 1002 (Red=900).

Start again and send `STOP` mid-run. **Expected**: `OK STOP`, frames stop, values 0, and no `DONE`.

---

## 7. SET refused while running

During a run: `SET stim1 1 1 1 1 1` -> **Expected**: `ERR busy`.
