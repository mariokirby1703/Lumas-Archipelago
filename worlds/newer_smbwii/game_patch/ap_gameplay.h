#ifndef NEWER_AP_GAMEPLAY_H
#define NEWER_AP_GAMEPLAY_H
void APInitGameplay();
void APReadUnlocks();
void APObserveSave(SaveBlock *save);
bool APAllowed(int bit);
void APRecordShop(int shop, int purchase);
void APRecordHouse();
#endif
