#ifndef NEWER_AP_GAMEPLAY_H
#define NEWER_AP_GAMEPLAY_H
void APInitGameplay();
void APReadUnlocks();
void APObserveSave(SaveBlock *save);
bool APAllowed(int bit);
void APRecordShop(int shop, int purchase);
void APRecordHouse();
bool APEnsureConfigured();
void APHandleInbox(bool allowed, bool inCourse);
void APExpansionSync();
void APRefreshMapRights();
void APApplyPathRights(struct dKPLayer_s *layer, u8 *availability);
bool APInitSeedMap(void *worldMap);
int APShopCurrency();
bool APShopMode();
bool APShopCanBuy(int shop, int purchase);
void APStageExtras();
void APFlushCoinSave();
void APRequestNativeSave();
#endif
