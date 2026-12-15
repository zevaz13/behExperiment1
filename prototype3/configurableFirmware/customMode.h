#ifndef CUSTOM_MODE_H
#define CUSTOM_MODE_H

void runCustom();
void customFlickerISR();  // stim phase: ledVal[] on all five LEDs; ref phase: ref1-3
void seedFlickerPhase();  // next ISR toggle lands on the stim phase

#endif
