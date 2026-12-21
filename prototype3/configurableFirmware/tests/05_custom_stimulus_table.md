# 05 - Custom: table of five-LED stimuli

**Needs:** bare Teensy (everything is checked in the frames).
**Uses:** `MODE CUSTOM`, `nStims`, `stimReps`, `stim<N> R Y G B C`, the `ERR no stimuli` guard.
**Learn:** the same sequence machine as Linear/Grid, but each trial is a row you write.

Serial Monitor, **38400 baud**, **Newline**. Frame layout: see test 01, section 7.

---

## 1. Defaults

```
MODE CUSTOM
GET
```
**Expected:** `OK MODE CUSTOM`; the end of GET is `nStims=0`, `stimReps=1`,
`mode=CUSTOM` (no `stim` lines). These three lines appear only in Custom.

---

## 2. Writing the table

```
SET nStims 2, stimReps 3, stim1 1100 2000 600 0 1200, stim2 1700 0 800 1000 1200
GET stim2
```
**Expected:** `OK SET nStims`, `OK SET stimReps`, `OK SET stim1`, `OK SET stim2`,
then `stim2=1700 0 800 1000 1200`. Values are in LED order Red Yellow Green Blue Cyan.

---

## 3. Rejection and clamping

```
SET stim1 1 2 3
SET stim1 1 2 3 4 5 6
SET stim51 1 2 3 4 5
GET stim1
SET stim1 5000 -10 0 0 0, stimReps 99
GET stim1
GET stimReps
```
**Expected:** three `ERR unknown param: ...` (not five values; row 51 does not
exist), `stim1=1100 2000 600 0 1200` (unchanged), two `OK SET`,
`stim1=4095 0 0 0 0`, `stimReps=20`.

---

## 4. START needs at least one row

```
MODE CUSTOM
START
```
**Expected:** `ERR no stimuli` (MODE emptied the table). State stays CONFIGURED.

---

## 5. Run: rows in order, each repeated back to back

```
SET nStims 2, stimReps 3, stim1 1100 2000 600 0 1200, stim2 1700 0 800 1000 1200, ref1Led BLUE, ref1Int 780, trialLength 1000, interTrialWait 300
START
```
**Expected:**
- Trials 1, 2, 3: frame Red..Cyan = `1100@2000@600@0@1200`, Trigger 1.
- Trials 4, 5, 6: `1700@0@800@1000@1200`, Trigger 1.
- Between trials: all 0, Trigger 0. LEDA/LEDB and Knob fields `NONE`.
- After trial 6's ISI: `DONE`, frames stop.

Frames report the stimulus values for the whole trial; the Blue 780 reference
phase is only visible on the LEDs.

`SET stim1 1 1 1 1 1` during the run -> `ERR busy`.

---

## 6. Baselines and STOP

```
MODE CUSTOM
SET nStims 1, stimReps 2, stim1 100 200 300 400 500, nBaselinesStart 1, nBaselinesEnd 1, baselineLed1 RED, baselineLed1Val 900, trialLength 1000, interTrialWait 300
START
```
**Expected:** trial 1001 (Red 900 only), trials 1-2 (`100@200@300@400@500`),
trial 1002 (Red 900), `DONE`.

Run it again and send `STOP` mid-run: `OK STOP`, frames stop, no `DONE`.

---

## Pass criteria

Table rows play in order, each `stimReps` times back to back; trial count =
`nStims x stimReps`; malformed rows refused; empty table refused at `START`.
