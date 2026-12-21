# 10 - Hue sensor

**Needs:** PCB with LEDs and the TCS34725 hue sensor on I2C (section 2 needs it unplugged).
**Uses:** `hue`, the `ERR hue sensor not connected` guard, frame items 8-12.
**Learn:** hue is optional per run; when on, every frame carries the sensor's reading.

Serial Monitor, **38400 baud**, **Newline**. Frame layout: see test 01, section 7.
Hue fields: HUE_R, HUE_G, HUE_B (raw counts), HUE_CT (colour temperature, K), HUE_L (lux).

---

## 1. Hue off (default): fields are -99

```
MODE SOLID
START
```
**Expected:** frames like `FRAME@0@0@0@0@0@0@-99@-99@-99@-99@-99@NONE@NONE@0@0@NONE@NONE`. `STOP`.

---

## 2. Sensor missing: START refused

Unplug the sensor, then:
```
MODE SOLID
SET hue 1
START
GET mode
```
**Expected:** `OK MODE SOLID`, `OK SET hue`, `ERR hue sensor not connected`,
`mode=SOLID` (still CONFIGURED, no frames). Plug the sensor back in and press
reset before continuing.

---

## 3. Solid: readings follow the light

```
MODE SOLID
SET hue 1, REDLED 2000
START
```
**Expected:** `OK START`; items 8-12 are real numbers, not -99.
- `SET REDLED 0, BLUELED 2000`: HUE_B rises, HUE_R falls.
- `SET hue 0`: next frames show -99 again; `SET hue 1`: readings return.

`STOP`.

---

## 4. Linear and Grid

```
MODE LINEAR
SET LEDA RED, minA 500, maxA 3000, steps 3, ref1Led YELLOW, ref1Int 2000, trialLength 1000, interTrialWait 300, hue 1
START
```
**Expected:** live hue values in every frame, changing between trials as Red
steps up. Ends with `DONE`.

Repeat with `MODE GRID` (add `LEDB GREEN, minB 1000, maxB 2000, steps 2`):
same, over four trials.

---

## 5. Custom and One command

```
MODE CUSTOM
SET nStims 2, stim1 3000 0 0 0 0, stim2 0 0 0 3000 0, trialLength 1000, interTrialWait 300, hue 1
START
```
**Expected:** HUE_R high in trial 1, HUE_B high in trial 2. Ends with `DONE`.

```
MODE ONECMD
SET hue 1
START
STIM 0 0 3000 0 0
```
**Expected:** hue values in frames while armed and during the trial; Green
light raises HUE_G. `STOP`.

---

## 6. Behavioral has no hue

```
MODE BEHAVIORAL
SET hue 1
```
**Expected:** `ERR unknown param: hue 1`.

---

## Pass criteria

-99 when hue is off; `START` refused when hue is on and the sensor is missing;
real readings that follow the LEDs in Solid, Linear, Grid, Custom and One command.
