# 08 - Behavioral: knobs and button

**Needs:** PCB with knobs (pins 20, 21), button (pin 12) and LEDs.
**Uses:** `MODE BEHAVIORAL`, LEDA/LEDB ranges, `PRESS`, frame Press.
**Learn:** an open-ended mode: the participant ends each trial with a press; it runs until `STOP`.

Serial Monitor, **38400 baud**, **Newline**. Frame layout: see test 01, section 7.

---

## 1. Knobs drive the LEDs, the button ends the trial

```
MODE BEHAVIORAL
SET LEDA RED, minA 500, maxA 3000, LEDB GREEN, minB 500, maxB 2000, ref1Led YELLOW, ref1Int 2400, freq 10, interTrialWait 300
START
```
**Expected:**
- Trial 1 starts near the low-interior point (1/5 of each range from min,
  about Red 1000, Green 800) wherever the knobs are physically: the knobs are
  re-anchored at every trial start.
- Turning knob A / B changes Red / Green live, flickering at 10 Hz against Yellow 2400.
- Frames: TrialNumber 1, `LEDA=RED`, `LEDB=GREEN`, Red/Green columns live, Trigger 1.
- Press the button: LEDs off for 0.3 s (Trigger 0), then trial 2 starts at a new
  target (about a third of the range away from where you pressed).
- This repeats with no end; TrialNumber never jumps to 1001 (no baselines).

---

## 2. The press frame carries the pressed values

Turn the knobs to clearly non-zero values, then press the button.
**Expected:** the next frame has `Press=1` and Red/Green equal to the values just
before the press, not 0/0. Frames during the ISI show 0/0 and `Press=0`.

---

## 3. PRESS from serial

```
PRESS
```
**Expected:** `OK PRESS`, same effect as the button.

---

## 4. Refusals

```
STOP
MODE BEHAVIORAL
SET hue 1
SET LEDA RED
SET LEDB RED
GET LEDB
```
**Expected:** `OK STOP`, `OK MODE BEHAVIORAL`, `ERR unknown param: hue 1` (no hue
in Behavioral), `OK SET LEDA`, `ERR unknown param: LEDB RED`, `LEDB=NONE`.

---

## 5. Background and several reference LEDs

```
MODE BEHAVIORAL
SET LEDA RED, minA 500, maxA 3000, LEDB GREEN, minB 500, maxB 3000, bgStim1Led CYAN, bgStim1Int 1000, ref1Led YELLOW, ref1Int 2000, ref2Led BLUE, ref2Int 2000, freq 10, interTrialWait 300
START
```
**Expected:** stimulus phase Red + Green (knobs) + Cyan 1000; reference phase
Yellow + Blue 2000.

---

## 6. STOP

Send `STOP` mid-trial. **Expected:** `OK STOP`, LEDs off, frames stop, no `DONE`.

---

## Pass criteria

Knobs drive LEDA/LEDB live; each press (button or `PRESS`) ends the trial,
reports the pressed values with `Press=1`, then the ISI and a new target; hue
and duplicate LEDs refused; runs until `STOP`.
