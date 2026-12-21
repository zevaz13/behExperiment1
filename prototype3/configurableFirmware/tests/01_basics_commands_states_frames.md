# 01 - Basics: commands, states and frames

**Needs:** bare Teensy. **Uses:** `MODE`, `GET`, `SET`, `START`, `STOP`, the FRAME line.
**Learn:** the three states (IDLE, CONFIGURED, RUNNING) and what each accepts.
Background: `prototype3/docs/state-machine.md`.

Arduino IDE Serial Monitor, **38400 baud**, line ending **Newline**. Flash
`configurableFirmware.ino`, open the monitor, press reset. Run the checks in order.

---

## 1. Boot

**Expected:** `Ready.`

---

## 2. IDLE: only GET and STOP do anything

```
GET mode
SET freq 5
START
STOP
HELLO
```
**Expected**, one line each:
```
mode=NONE
ERR no mode selected
ERR no mode selected
OK STOP
ERR unknown command: HELLO
```
`STOP` is accepted in every state, even when there is nothing to stop.

---

## 3. MODE: IDLE -> CONFIGURED

```
MODE SOLID
MODE BOGUS
GET mode
```
**Expected:** `OK MODE SOLID`, `ERR unknown mode: BOGUS`, `mode=SOLID` (a bad
`MODE` changes nothing).

---

## 4. GET: full configuration

```
GET
```
**Expected:** one `name=value` line per parameter, always ending with
`mode=SOLID`. Some defaults to check: `freq=10`, `trialLength=3000`,
`interTrialWait=750`, `steps=10`, `LEDA=NONE`, `hue=0`, `knobShuffle=0`.

```
GET freq
GET bogus
```
**Expected:** `freq=10`, `ERR unknown param: bogus`.

---

## 5. SET: one, several, clamped, rejected

```
SET freq 20
SET freq 15, trialLength 2000
SET freq 9999
GET freq
SET LEDA RED
SET LEDA BLU
GET LEDA
```
**Expected:**
```
OK SET freq
OK SET freq
OK SET trialLength
OK SET freq
freq=500
OK SET LEDA
ERR unknown param: LEDA BLU
LEDA=RED
```
Several pairs are separated by comma + space; each gets its own reply. Numbers
out of range are clamped (freq is 1-500), not refused. Invalid LED names are
refused and the old value stays.

---

## 6. MODE resets every parameter

```
SET freq 20
MODE SOLID
GET freq
```
**Expected:** `OK SET freq`, `OK MODE SOLID`, `freq=10`. Always send `SET`s
after `MODE`.

---

## 7. START: CONFIGURED -> RUNNING, frames stream

```
START
```
**Expected:** `OK START`, then a line every ~100 ms (about 10 per second):
```
FRAME@0@0@0@0@0@0@-99@-99@-99@-99@-99@NONE@NONE@0@0@NONE@NONE
```
18 items separated by `@`:

| # | Field | Here |
|---|---|---|
| 1 | `FRAME` | line marker |
| 2 | TrialNumber | 0 |
| 3-7 | Red, Yellow, Green, Blue, Cyan | LED intensities, 0 |
| 8-12 | HUE_R, HUE_G, HUE_B, HUE_CT, HUE_L | -99 (hue off) |
| 13-14 | LEDA, LEDB | LED names, `NONE` |
| 15 | Press | 0 |
| 16 | Trigger | 0 |
| 17-18 | Knob1, Knob2 | `NONE` (Behavioral only) |

---

## 8. RUNNING: configuration is locked

Still running Solid from step 7:
```
MODE LINEAR
START
GET mode
```
**Expected:** `ERR busy`, `ERR busy`, `mode=SOLID`. Frames keep streaming.
(Solid is the one mode that accepts `SET` while running; see test 02.)

---

## 9. STOP: RUNNING -> IDLE, mode cleared

```
STOP
GET mode
START
```
**Expected:** `OK STOP`, frames stop at once, `mode=NONE`,
`ERR no mode selected`. To run again you need `MODE` (and its `SET`s) again.

---

## Pass criteria

Every reply matches; frames have 18 items, appear only between `OK START` and
`OK STOP`, about 10 per second.
