#include "customMode.h"
#include "globals.h"
#include "pinDefs.h"
#include "ledControl.h"
#include "timerManager.h"
#include "baselineRunner.h"

static volatile bool flickerPhase = false;

// Stim phase: all five LEDs at the current row's values (ledVal[]). Ref phase: ref1 + ref2 + ref3.
static void customFlickerISR() {
    flickerPhase = !flickerPhase;

    if (!flickerPhase) {
        for (int i = 0; i < 5; i++) analogWrite(ledPin((LedId)i), ledVal[i]);
    } else {
        analogWrite(PIN_RED,    0);
        analogWrite(PIN_YELLOW, 0);
        analogWrite(PIN_GREEN,  0);
        analogWrite(PIN_BLUE,   0);
        analogWrite(PIN_CYAN,   0);
        int r1 = ledPin(ref1Led); if (r1 >= 0) analogWrite(r1, ref1Int);
        int r2 = ledPin(ref2Led); if (r2 >= 0) analogWrite(r2, ref2Int);
        int r3 = ledPin(ref3Led); if (r3 >= 0) analogWrite(r3, ref3Int);
    }
}

// Rows in table order, each repeated stimReps times back-to-back (blocked).
// Trial numbers run 1..nStims*stimReps; row = (trial - 1) / stimReps + 1.
void runCustom() {
    runBaselines(nBaselinesStart, 1001);

    for (int row = 0; row < nStims && started; row++) {
        for (int rep = 0; rep < stimReps && started; rep++) {
            trCnt = row * stimReps + rep + 1;

            // Row values are read by the ISR and the data frame
            for (int j = 0; j < 5; j++) ledVal[j] = stimTable[row][j];

            // Seed true so the first ISR toggle (true -> false) lands on the stim phase.
            flickerPhase = true;
            trigFlag = 1;
            digitalWrite(PIN_TRIGGER, HIGH);
            startFlicker(customFlickerISR, halfPeriod);

            unsigned long t0 = millis();
            while (millis() - t0 < trialLength && started) {}

            stopFlicker();
            trigFlag = 0;
            digitalWrite(PIN_TRIGGER, LOW);
            allLedsOff();

            delay(interTrialWait);
        }
    }

    if (started) runBaselines(nBaselinesEnd, 1001 + nBaselinesStart);
}
