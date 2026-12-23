#ifndef NEWER_AP_GAMEPLAY_H
#define NEWER_AP_GAMEPLAY_H
void APInitGameplay();
void APReadUnlocks();
void APObserveSave(SaveBlock *save);
bool APAllowed(int bit);
void APRefreshSpaceGravity();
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
extern "C" void APResetLevelTraps();
extern "C" void APLeaveLevelTraps();
extern "C" void APTrapOnDeath();
extern "C" bool APSkipSavePrompt();
extern "C" void APRestoreLevelFacts(SaveBlock*);
extern "C" void APInvalidateMapReachability();
extern "C" int APNodeAvailability(struct dKPNode_s*);
extern "C" void APRefreshAllMapMarkers();
extern "C" void APCourseReturned(bool);
extern "C" void APSuspendTrapCamera();
void APFlushCoinSave();
void APRequestNativeSave();
void APRecordPlayerDeath(void *player);
void APResetDeathLinkActor();
bool APPrepareLevelShuffle(void *worldMap);
int APMappedCourse(int course);
void APShuffleMap(struct dKPLayer_s *layer, unsigned char *conditions);
void APRememberLevelOrigin(int map, int node);
bool APLevelShuffleEnabled();
#endif
