# 09 - Behavioral: knob shuffle

**Needs:** PCB with knobs (pins 20, 21), button (pin 12) and LEDs. Run test 08 first.
**Uses:** `knobShuffle`, frame Knob1/Knob2 (items 17-18).
**Learn:** with `knobShuffle 1` each new trial has a 50% chance of swapping which
knob drives which LED, so the participant cannot rely on a fixed mapping.

Serial Monitor, **38400 baud**, **Newline**.

---

## 1. SET / GET

```
MODE BEHAVIORAL
GET knobShuffle
SET knobShuffle 1
GET knobShuffle
MODE BEHAVIORAL
GET knobShuffle
```
**Expected:** `knobShuffle=0`, `OK SET knobShuffle`, `knobShuffle=1`,
`OK MODE BEHAVIORAL`, `knobShuffle=0` (MODE resets it, like every parameter).

---

## 2. Off: knob A always drives LEDA

```
MODE BEHAVIORAL
SET LEDA RED, minA 500, maxA 3000, LEDB GREEN, minB 500, maxB 2000, freq 10, interTrialWait 300
START
```
**Expected:** knob A moves only Red, knob B only Green. Every frame ends
`@LEDA@LEDB`, over several presses. `STOP`.

---

## 3. On: the mapping changes between trials

```
MODE BEHAVIORAL
SET knobShuffle 1, LEDA RED, minA 500, maxA 3000, LEDB GREEN, minB 500, maxB 2000, freq 10, interTrialWait 300
START
```
Press 20 times or more. **Expected:**
- About half the trials end `@LEDA@LEDB`, half `@LEDB@LEDA` (random per trial,
  not strictly alternating).
- When swapped, knob A really drives Green and knob B drives Red.

---

## 4. The press frame shows the trial that just ended

Note the mapping in the frames, then press. **Expected:** the `Press=1` frame
shows that same mapping. Any swap is decided after the ISI, for the next trial.
`STOP`.

---

## 5. Other modes

In any other mode the frames end `@NONE@NONE`.

---

## Pass criteria

Default 0; off -> fixed mapping; on -> roughly 50/50 over 20+ trials, physically
and in the frames; the press frame reports the mapping of the trial it ends.
