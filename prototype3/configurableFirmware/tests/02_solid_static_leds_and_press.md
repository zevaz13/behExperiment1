# 02 - Solid: static LEDs and presses

**Needs:** bare Teensy; LEDs on the PCB to see the light; the button for section 4.
**Uses:** `MODE SOLID`, `SET <COLOR>LED`, `PRESS`, frame fields Red..Cyan, TrialNumber, Press.
**Learn:** the simplest mode: no flicker, no trials, no trigger, runs until `STOP`.

Serial Monitor, **38400 baud**, **Newline**. Frame layout: see test 01, section 7.

---

## 1. Values set before START are applied at START

```
MODE SOLID
SET REDLED 2000
START
```
**Expected:** `OK MODE SOLID`, `OK SET REDLED`, `OK START`. Red LED on; frames
show `Red` (item 3) = `2000`. Trigger (item 16) stays 0.

---

## 2. SET while running changes the LED at once

```
SET CYANLED 1500, GREENLED 800
SET REDLED 5000
```
**Expected:** `OK SET CYANLED`, `OK SET GREENLED`, `OK SET REDLED`. Cyan and
Green light up; frames show `Cyan=1500`, `Green=800`, `Red=4095` (clamped).

---

## 3. PRESS from serial

```
PRESS
```
**Expected:** `OK PRESS`. The next frame has `Press=1` (item 15) and TrialNumber
(item 2) goes 0 -> 1. The frame after that is back to `Press=0`.

---

## 4. Physical button

Press the PCB button three times. **Expected:** each press gives one frame with
`Press=1` and TrialNumber +1.

---

## 5. STOP turns everything off

```
STOP
PRESS
```
**Expected:** `OK STOP`, all LEDs off, frames stop, then
`ERR PRESS only valid in SOLID or BEHAVIORAL mode while running`.
No `DONE`: Solid never ends on its own.

---

## Pass criteria

LEDs match the values; `SET` works while running; each press (button or
`PRESS`) sets `Press=1` for one frame and increments TrialNumber; `STOP` turns
all LEDs off.
