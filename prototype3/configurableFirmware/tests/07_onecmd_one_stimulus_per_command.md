# 07 - One command (ONECMD): one stimulus per command

**Needs:** bare Teensy. **Uses:** `MODE ONECMD`, `START` (arm), `STIM R Y G B C`, per-trial `DONE`.
**Learn:** the host decides when each stimulus plays; the Teensy refuses a new one
until the previous trial and its ISI are over.

Serial Monitor, **38400 baud**, **Newline**. Frame layout: see test 01, section 7.

---

## 1. Arm the session

```
MODE ONECMD
SET freq 10, trialLength 1000, interTrialWait 500, ref1Led BLUE, ref1Int 780
START
```
**Expected:** `OK MODE ONECMD`, one `OK SET` per pair, `OK START`. Frames stream
with TrialNumber 0, all LEDs 0, Trigger 0. Nothing is presented yet, and no `DONE`.

---

## 2. One command = one trial + ISI + DONE

```
STIM 1100 2000 600 0 1200
```
**Expected:** `OK STIM`. For ~1 s frames show TrialNumber 1, Red..Cyan =
`1100@2000@600@0@1200`, Trigger 1. Then all 0, Trigger 0 for ~0.5 s, then
`DONE`. Frames keep streaming: the session stays armed.

Send another `STIM`: TrialNumber 2, its values, then `DONE`.

---

## 3. Refusals

| Send | When | Expected |
|---|---|---|
| `STIM 1 2 3 4 5` | during a trial or its ISI | `ERR busy` (running trial unaffected) |
| `STIM 1 2 3` | after `DONE` | `ERR bad stim` |
| `STIM 1 2 3 4 5 6` | after `DONE` | `ERR bad stim` |
| `STIM 5000 0 0 0 0` | after `DONE` | `OK STIM`, frame Red = 4095 |
| `SET freq 20` | any time while armed | `ERR busy` |

```
STOP
STIM 1 2 3 4 5
```
**Expected:** `OK STOP`, `ERR STIM only valid in ONECMD mode while running`.

---

## 4. STOP mid-trial and mid-ISI

```
MODE ONECMD
SET trialLength 5000, interTrialWait 5000
START
STIM 1 2 3 4 5
```
Send `STOP` during the trial (Trigger 1). **Expected:** `OK STOP`, frames stop,
no `DONE`. Repeat, sending `STOP` during the ISI (Trigger 0). Same result.

`STOP` takes effect immediately, so you can re-arm at once: `MODE ONECMD`, `START`, `STIM 1 2 3 4 5` -> TrialNumber 1, no `ERR busy`.

---

## Pass criteria

Each `STIM` plays exactly one trial and ISI, then `DONE`; overlapping or
malformed `STIM`s are refused; `STOP` works at any point and gives no `DONE`.
