# P3-M3 Manual Test — One command mode (ONECMD)

Serial Monitor at **38400 baud**, line ending **Newline**. Bare Teensy is enough.

## 1. Arm the session

```
MODE ONECMD
SET freq 10, trialLength 1000, interTrialWait 500, ref1Led BLUE, ref1Int 780
GET mode
START
```
**Expected**: `OK MODE ONECMD`, `OK SET ...` per param, `mode=ONECMD`, `OK START`.
Frames stream with TrialNumber 0, all LED fields 0, Trigger 0. No `DONE`.

## 2. One command = one trial + ISI + DONE

```
STIM 1100 2000 600 0 1200
```
**Expected**: `OK STIM`. For ~1 s frames show TrialNumber 1, Red..Cyan = 1100 2000 600 0 1200,
Trigger 1. Then LED fields 0, Trigger 0 for ~0.5 s, then `DONE`. Frames keep streaming.

Send a second command: TrialNumber 2, its own values, then `DONE`.

## 3. Rejections

- During a trial or ISI, send `STIM 1 2 3 4 5` -> `ERR busy` (the running trial is unaffected).
- After `DONE`: `STIM 1 2 3` -> `ERR bad stim`; `STIM 1 2 3 4 5 6` -> `ERR bad stim`.
- `STIM 5000 0 0 0 0` -> accepted, frame shows Red = 4095.
- While armed: `SET freq 20` -> `ERR busy`.
- After `STOP`: `STIM 1 2 3 4 5` -> `ERR STIM only valid in ONECMD mode while running`.
- `MODE LINEAR`, `START`, then `STIM 1 2 3 4 5` -> same error. `STOP`.

## 4. STOP mid-trial and mid-ISI

Arm again with `trialLength 5000, interTrialWait 5000`. Send a STIM, then `STOP` during the
trial. **Expected**: `OK STOP`, frames stop, no `DONE`.
Repeat, sending `STOP` during the ISI (after Trigger drops to 0). Same result.
Then `MODE ONECMD`, `START`, `STIM 1 2 3 4 5` works again (TrialNumber 1, no `ERR busy`).

## 5. Other modes unchanged

Run the P3-M2 Custom check (`tests/test_p3m2_instructions.md` section 1): frames for trials 1-2, then `DONE`.
