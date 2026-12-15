#include <Arduino.h>
#include <Wire.h>
#include <TeensyThreads.h>
#include <Entropy.h>

#include "pinDefs.h"
#include "globals.h"
#include "ledControl.h"
#include "timerManager.h"
#include "serialParser.h"
#include "dataFrame.h"
#include "hueSensor.h"

#include "solidMode.h"
#include "linearMode.h"
#include "gridMode.h"
#include "behavioralMode.h"
#include "customMode.h"
#include "oneCmdMode.h"

// Experiment thread: waits for started=true, dispatches to mode, then resets.
// A run that returns with started still true ended on its own (not via STOP):
// report DONE. started is cleared first so no FRAME interleaves with it.
// runOneCmd() returns only on STOP (it prints its own DONE after every trial).
void experimentThread() {
    while (true) {
        if (!started) { threads.yield(); continue; }

        switch (activeMode) {
            case MODE_SOLID:      runSolid();      break;
            case MODE_LINEAR:     runLinear();     break;
            case MODE_GRID:       runGrid();       break;
            case MODE_BEHAVIORAL: runBehavioral(); break;
            case MODE_CUSTOM:     runCustom();     break;
            case MODE_ONECMD:     runOneCmd();     break;
            default:
                while (started) { threads.yield(); }
                break;
        }

        bool completed = started;
        started    = false;
        fwState    = STATE_IDLE;
        activeMode = MODE_NONE;
        allLedsOff();
        trigFlag = 0;
        digitalWrite(PIN_TRIGGER, LOW);
        if (completed) Serial.println("DONE");
    }
}

void setup() {
    Serial.begin(38400);
    while (!Serial);

    ledPinConfig();
    pinMode(PIN_TRIGGER, OUTPUT);
    pinMode(PIN_BUTTON,  INPUT_PULLUP);
    analogWriteResolution(12);
    analogReadResolution(12);

    // Seed random() from the hardware TRNG so Behavioral walk jumps and knob
    // shuffle differ on every power-up.
    Entropy.Initialize();
    randomSeed(Entropy.random());

    startStream();
    threads.addThread(experimentThread, 1);

    Serial.println("Ready.");
}

void loop() {
    if (hueEnabled) readHue();
    handleSerial();
}
