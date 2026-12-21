# 03 - Linear: one LED sweep, flicker, baselines

**Needs:** bare Teensy; LEDs on the PCB to see the flicker.
**Uses:** `MODE LINEAR`, LEDA / min / max / steps, ref1-3, bgStim1-2, baselines, timing; frame Trigger.
**Learn:** a run that plays a fixed sequence (baselines, trials, ISIs) and ends on its own with `DONE`.

Serial Monitor, **38400 baud**, **Newline**. Frame layout: see test 01, section 7.

---

## 1. Full run: baselines, three steps, DONE

```
MODE LINEAR
SET LEDA RED, minA 500, maxA 3000, steps 3, ref1Led YELLOW, ref1Int 2000, baselineLed1 YELLOW, baselineLed1Val 2000, freq 10, trialLength 1000, interTrialWait 300, nBaselinesStart 1, nBaselinesEnd 1
START
```
**Expected** (one `OK SET` per pair, then `OK START`), then:

| Phase | TrialNumber | LEDs (and frame values) | Trigger |
|---|---|---|---|
| Start baseline, 1 s | 1001 | Yellow steady at 2000 | 1 |
| ISI, 0.3 s | 1001 | off, all 0 | 0 |
| Trials 1-3, 1 s each | 1, 2, 3 | Red flickers at 10 Hz against Yellow 2000; frame Red = 500, 1750, 3000 | 1 |
| ISI after each trial | unchanged | off, all 0 | 0 |
| End baseline, 1 s | 1002 | Yellow steady at 2000 | 1 |
| End | - | off | - |

After the last ISI: `DONE`, frames stop, `GET mode` -> `mode=NONE`.

During trials the frame shows `LEDA=RED` (item 13): the name of the assigned LED.
Its intensity is in the Red column. The reference phase is not visible in frames.

Baselines use `baselineLed1-3`, not `ref1-3`: they are independent.

---

## 2. Background LEDs in the stimulus phase

```
MODE LINEAR
SET LEDA RED, minA 500, maxA 3000, steps 3, bgStim1Led GREEN, bgStim1Int 1000, ref1Led YELLOW, ref1Int 2000, trialLength 1000, interTrialWait 300
START
```
**Expected:** stimulus phase = Red + Green 1000, reference phase = Yellow 2000
only, alternating every 50 ms. No baselines (default 0). Ends with `DONE`.

---

## 3. LED rules

```
MODE LINEAR
SET LEDA RED
SET bgStim1Led RED
SET ref1Led RED
```
**Expected:** `OK SET LEDA`, `ERR unknown param: bgStim1Led RED` (same LED twice
in the stimulus phase), `OK SET ref1Led` (the reference is another phase, reuse
is allowed).

---

## 4. STOP mid-run

Repeat section 1 and send `STOP` during a trial.
**Expected:** `OK STOP`, LEDs off at once, frames stop, no `DONE`.

---

## Pass criteria

Baselines steady at 1001/1002; LEDA steps linearly minA -> maxA on trials
1..steps; trigger 1 during trials and baselines, 0 during ISIs; background LEDs
only in the stimulus phase; `DONE` after a full run, not after `STOP`.
