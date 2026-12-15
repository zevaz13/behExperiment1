#include <TeensyThreads.h>
#include "oneCmdMode.h"
#include "globals.h"
#include "pinDefs.h"
#include "ledControl.h"
#include "timerManager.h"
#include "customMode.h"

// Waits until ms have passed or STOP clears started.
static void waitWhileStarted(unsigned long ms) {
    unsigned long t0 = millis();
    while (millis() - t0 < ms && started) {}
}

// Armed session: each STIM (set by serialParser) plays one trial against the
// reference, then the ISI, then prints DONE. Returns only on STOP.
void runOneCmd() {
    while (started) {
        if (!stimPending) { threads.yield(); continue; }
        stimPending = false;

        trCnt++;
        for (int j = 0; j < 5; j++) ledVal[j] = pendingStim[j];

        seedFlickerPhase();
        trigFlag = 1;
        digitalWrite(PIN_TRIGGER, HIGH);
        startFlicker(customFlickerISR, halfPeriod);

        waitWhileStarted(trialLength);

        stopFlicker();
        trigFlag = 0;
        digitalWrite(PIN_TRIGGER, LOW);
        allLedsOff();

        waitWhileStarted(interTrialWait);

        if (started) {
            stimBusy = false;
            Serial.println("DONE");
        }
    }
}
