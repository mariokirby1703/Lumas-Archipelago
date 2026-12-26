#include <dCourse.h>
#include "koopatlas/core.h"
#include "archipelago/ap_expansion_data.h"

extern "C" void APSetTimer(void*, short);
extern "C" u32 GameTimer;
extern "C" void APIncCoin(int);
extern "C" void *dAcPy_c__ChangePowerupWithAnimation(void*, int);
extern "C" void APSetStar(void*, int, int);
extern "C" void APEndStar(void*);
extern "C" bool APForcedDamage(void*, void*, int);

struct APSettings {
    char magic[8];
    u32 version, size, flags, startWorld, startMap, startNode, unlockLow, unlockHigh;
    u32 pathsLow, pathsHigh, inverseDuration, darknessDuration, earthquakeDuration, scrollDuration;
};
static APSettings apSettings;
static dDvdLoader_c settingsLoader;
static bool settingsReady = false;
static dDvdLoader_c musicUsesLoader;
static u8 *musicUses=0;
static u32 musicUseCount=0;

static bool APPrepareMusicUses() {
    if (!(apSettings.flags & 65536) || musicUses) return true;
    u8 *data=(u8*)musicUsesLoader.load("/NewerRes/APMusic.bin");
    if (!data) return false;
    if (musicUsesLoader.size<16) {gAPMailbox.error=6;return false;}
    u32 count=((u32*)data)[3],logical=16+count*24;
    if (strncmp((char*)data,"APMUS001",8) || ((u32*)data)[2]!=1
        || !count || count>8192 || logical>musicUsesLoader.size || musicUsesLoader.size>((logical+31)&~31U)) {
        gAPMailbox.error=6;return false;
    }
    for (u32 i=0;i<count;++i) {
        u8 *row=data+16+i*24;
        if ((i && *(u32*)(row-24)>=*(u32*)row) || strncmp((char*)row+4,"APU",3) || row[23]) {
            gAPMailbox.error=6;return false;
        }
    }
    musicUses=data+16;musicUseCount=count;return true;
}

static const char *APMusicUseAt(u32 theme,int area,u32 zone) {
    if (!gameplay || !configured || !(apSettings.flags & 65536) || !musicUses
        || !theme || theme==134 || zone>=64 || area<0 || area>=4
        || APStartInfo[12]>=10 || APStartInfo[13]>=42) return 0;
    u32 key=((APStartInfo[12]*42+APStartInfo[13])*4+area)*64+zone;
    u32 low=0,high=musicUseCount;
    while(low<high) {
        u32 mid=(low+high)/2;u8 *row=musicUses+mid*24;u32 found=*(u32*)row;
        if(found==key)return (char*)row+4;
        if(found<key)low=mid+1;else high=mid;
    }
    return 0;
}

extern "C" const char *APMusicForUse(u32 theme,const void *zonePointer) {
    // The engine can query the destination area BEFORE StagePtr changes area.
    // Resolve the actual loaded zone record instead of using GetAreaNum().
    if (!zonePointer || !dCourseFull_c::instance) return 0;
    for (int area=0;area<4;++area) {
        dCourse_c *course=dCourseFull_c::instance->get(area);
        if (!course || course->zoneCount<1 || course->zoneCount>64 || !course->zone) continue;
        u32 first=(u32)course->zone,ptr=(u32)zonePointer,size=sizeof(dCourse_c::zone_s);
        if (ptr>=first && ptr<first+course->zoneCount*size && (ptr-first)%size==0)
            return APMusicUseAt(theme,area,((const dCourse_c::zone_s*)zonePointer)->entryID);
    }
    return 0;
}
bool APHiddenWallsLocked() { return gameplay && (apSettings.flags&32768) && !APAllowed(39); }
bool APExtraInteractablesEnabled() { return (apSettings.flags & 16384) != 0; }
bool APObjectLocksEnabled() { return (apSettings.flags & 262144) != 0; }
static u32 lastExtraTick = 0;
static u32 lastMapPaths[2] = {0xFFFFFFFF, 0xFFFFFFFF};
static u32 lastExtraMapPaths[16];
static bool appliedStart = false;
static bool startDefinitionSet = false;
extern float MarioDescentRate, MarioJumpMax, MarioJumpArc, MiniMarioJumpArc;
static bool spaceGravityRequested = false;

void APRefreshSpaceGravity() {
    if (!spaceGravityRequested) return;
    bool low = !gameplay || !(apSettings.flags & 2048) || APAllowed(36);
    MarioDescentRate = low ? -2.0f : -4.0f;
    MarioJumpArc = MiniMarioJumpArc = low ? 0.5f : 2.5f;
    MarioJumpMax = low ? 4.5f : 3.628f;
}

extern "C" void APSetSpaceGravity(bool requested) {
    spaceGravityRequested = requested;
    if (requested) APRefreshSpaceGravity();
    else {
        MarioDescentRate = -4.0f;
        MarioJumpArc = MiniMarioJumpArc = 2.5f;
        MarioJumpMax = 3.628f;
    }
}
// Newer normally derives a node's availability solely from its adjacent paths.
// A seed may spawn beyond locked incoming paths, so the exact seed start node
// must remain available independently, including after loading an existing save.
extern "C" bool APSeedStartNode(dKPLayer_s *layer, dKPNode_s *node, int map) {
    if (!gameplay || !settingsReady || !layer || !layer->nodes || !node || map != (int)apSettings.startMap
        || apSettings.startNode >= (u32)layer->nodeCount) return false;
    SaveFile *file = GetSaveFile();
    if (!file || file->header.current_file != 0) return false;
    return layer->nodes[apSettings.startNode] == node;
}

bool APStartingNodeUnlocked(dKPNode_s *node) {
    dScKoopatlas_c *wm = dScKoopatlas_c::instance;
    return wm && APSeedStartNode(wm->mapData.pathLayer, node, wm->currentMapID);
}

static void *linkedDeathActor = 0;
void APResetDeathLinkActor() { linkedDeathActor = 0; }

void APRecordPlayerDeath(void *player) {
    if (!gameplay || !(apSettings.flags & 16) || !APInCourse() || !player || APPlayerIsStatus(player, 4)) return;
    bool actualPlayer = false;
    for (int i = 0; i < 4; ++i) if (GetSpecificPlayerActor(i) == player) actualPlayer = true;
    if (!actualPlayer) return;
    bool ownSequence = !(gAPMailbox.sequence & 1);
    if (ownSequence) ++gAPMailbox.sequence;
    barrier();
    if (player == linkedDeathActor) { ++events.linkedDeaths; linkedDeathActor = 0; }
    else ++events.naturalDeaths;
    barrier();
    if (ownSequence) ++gAPMailbox.sequence;
}

extern "C" void APDeathLinkTick() {
    if (!gameplay || !(apSettings.flags & 16) || !APInCourse()) return;
    u32 request = events.deathRequest;
    if (!request || request == events.deathAck) return;
    void *player = GetSpecificPlayerActor(0);
    if (!player) return;
    // An already dead/bubbled player does not need another queued death on respawn.
    if (APPlayerIsStatus(player, 4)) { events.deathAck = request; return; }
    linkedDeathActor = player;
    if (APForcedDamage(player, 0, 10)) events.deathAck = request;
    else linkedDeathActor = 0; // Demo/power-up transition: retain the request and retry.
}

extern "C" int APAddedArrivalWorld(int map,u32 settings) {
    if (!(settings&0x10000000)) return 0;
    int world=((settings>>20)&255)-200;
    static const int maps[6]={12,8,9,11,10,1};
    return world>=9 && world<=14 && maps[world-9]==map ? world : 0;
}

static void APApplyAddedArrival() {
    dScKoopatlas_c *wm=dScKoopatlas_c::instance;
    if (!gameplay || !wm || !wm->mapData.data) return;
    int world=APAddedArrivalWorld(wm->currentMapID,wm->settings);
    if (!world) return;
    dKPMapFile_s *data=wm->mapData.data;
    if (data->worldCount<1 || data->worldCount>64 || !data->worlds) return;
    for (int i=0;i<data->worldCount;++i) if (data->worlds[i].worldID==world) {
        wm->pathManager.copyWorldDefToSave(&data->worlds[i]);
        dKPMusic::play(data->worlds[i].trackID);
        return;
    }
}

void APFinishSeedMap() {
    APApplyAddedArrival();
    if (!appliedStart || startDefinitionSet || !gameplay) return;
    dScKoopatlas_c *wm = dScKoopatlas_c::instance;
    dKPLayer_s *layer = wm->mapData.pathLayer;
    if (!layer || apSettings.startNode >= (u32)layer->nodeCount) return;
    // The first level may be past the WORLD_CHANGE marker. Apply its nearest
    // world definition explicitly so the name, HUD and map music match the spawn.
    int *queue = new int[layer->nodeCount];
    bool *seen = new bool[layer->nodeCount];
    for (int i = 0; i < layer->nodeCount; ++i) seen[i] = false;
    int head = 0, tail = 1;
    queue[0] = apSettings.startNode; seen[queue[0]] = true;
    while (head < tail) {
        dKPNode_s *node = layer->nodes[queue[head++]];
        if (node->type == dKPNode_s::WORLD_CHANGE) {
            const dKPWorldDef_s *world = wm->mapData.findWorldDef(node->worldID);
            if (world) {
                wm->pathManager.copyWorldDefToSave(world);
                wm->pathManager.shouldRequestSave = true;
                break;
            }
        }
        for (int i = 0; i < 4; ++i) {
            dKPPath_s *path = node->exits[i];
            if (!path) continue;
            int other = layer->findNodeID(path->getOtherNodeTo(node));
            if (other >= 0 && !seen[other]) { seen[other] = true; queue[tail++] = other; }
        }
    }
    delete[] queue; delete[] seen;
    startDefinitionSet = true;
}

bool APInitSeedMap(void *worldMap) {
    if (!APEnsureConfigured()) return false;
    if (!settingsReady) {
        u8 *data = (u8*)settingsLoader.load("/NewerRes/APSettings.bin");
        if (!data) return false;
        if (settingsLoader.size != 64 || strncmp((char*)data, "APSET001", 8) || ((u32*)data)[2] != 1 || ((u32*)data)[3] != 64) {
            gAPMailbox.error = 4; return false;
        }
        memcpy(&apSettings, data, 64);
        unlocks[0] = apSettings.unlockLow; unlocks[1] = apSettings.unlockHigh;
        events.pathsLow = apSettings.pathsLow; events.pathsHigh = apSettings.pathsHigh;
        settingsReady = true;
    }
    dScKoopatlas_c *wm = (dScKoopatlas_c*)worldMap;
    if (!APPrepareMusicUses()) return false;
    if (!APPrepareLevelShuffle(worldMap)) return false;
    if (!appliedStart && (wm->settings & 0x80000000) && gameplay) {
        SaveFile *file = GetSaveFile();
        if (!file || file->CheckIfWriting()) return false;
        SaveBlock *save = file->GetBlock(0);
        if (save && file->header.current_file == 0) {
            save->current_world = apSettings.startMap;
            save->current_path_node = apSettings.startNode;
            wm->currentMapID = apSettings.startMap;
            wm->isFirstPlay = false;
            SaveGame(0, false);
        }
        appliedStart = true;
    }
    return true;
}

static bool APHasEvent(int index) {
    return (events.bits[index >> 5] & (1U << (index & 31))) != 0;
}

bool APShopMode() { return gameplay && (apSettings.flags & 2); }

int APShopCurrency() {
    if (!APShopMode()) return -1;
    int total = (int)events.walletTotal - (int)events.walletSpent;
    return total > 0 ? total : 0;
}

bool APShopCanBuy(int shop, int purchase) {
    if (shop < 0 || shop >= 10 || purchase < 0 || purchase >= 6) return false;
    return !APShopMode() || (gAPMailbox.spare[4] && !APHasEvent(30000 + shop * 6 + purchase));
}

void APRecordShop(int shop, int purchase) {
    if (!configured || !gameplay || !APShopCanBuy(shop, purchase)) return;
    SaveFile *file = GetSaveFile();
    if (!file || file->header.current_file != 0) return;
    static const int costs[6] = {1, 2, 2, 3, 5, 8};
    int index = 30000 + shop * 6 + purchase;
    if (APHasEvent(index)) return;
    ++gAPMailbox.sequence;
    barrier();
    events.bits[index >> 5] |= 1U << (index & 31);
    if (APShopMode()) events.walletSpent += costs[purchase];
    barrier();
    ++gAPMailbox.sequence;
}

void APExpansionSync() {
    u32 low = events.requestPathsLow, high = events.requestPathsHigh;
    if (events.requestStars > 100000) return;
    events.pathsLow = low; events.pathsHigh = high;
    for (int i = 0; i < 16; ++i) events.extraPaths[i] = events.requestExtraPaths[i];
    events.walletTotal = events.requestStars;
    static const int costs[6] = {1, 2, 2, 3, 5, 8};
    u32 spent = 0;
    for (int i = 0; i < 60; ++i) {
        u32 received = i < 32 ? events.requestBoughtLow : events.requestBoughtHigh;
        if (received & (1U << (i & 31))) events.bits[(30000+i) >> 5] |= 1U << ((30000+i) & 31);
        if (APHasEvent(30000+i)) spent += costs[i % 6];
    }
    events.walletSpent = spent;
}

bool APPathAllowed(int bit) {
    if (bit < 0 || bit >= AP_PATH_RIGHT_COUNT) return false;
    if (bit >= 64) return (events.extraPaths[(bit - 64) >> 5] & (1U << (bit & 31))) != 0;
    return ((bit < 32 ? events.pathsLow : events.pathsHigh) & (1U << (bit & 31))) != 0;
}

static bool APClearExpression(const u16 *&cursor) {
    u16 token = *cursor++;
    if (!(token & 0xC000)) return APPathAllowed(token);
    bool both = (token & 0x8000) != 0, result = both;
    for (int i = 0; i < (token & 0x3FFF); ++i) {
        bool value = APClearExpression(cursor); // Always consume every operand.
        result = both ? result && value : result || value;
    }
    return result;
}

extern "C" bool APSkipSavePrompt() {
    if (!gameplay) return false;
    APRequestNativeSave();
    return true;
}

extern "C" void APRestoreLevelFacts(SaveBlock *save) {
    if (!gameplay || !save) return;
    bool restored = false;
    dScKoopatlas_c *wm = dScKoopatlas_c::instance;
    if (wm && !(wm->settings & 0x10000000) && wm->mapData.pathLayer
        && save->current_path_node >= wm->mapData.pathLayer->nodeCount) {
        dKPLayer_s *layer = wm->mapData.pathLayer;
        for (int i = 0; i < layer->nodeCount; ++i) {
            dKPNode_s *node = layer->nodes[i];
            bool usable = node->type == dKPNode_s::LEVEL;
            if (wm->currentMapID == 13 && node->type == dKPNode_s::STOP)
                for (int d = 0; d < 4; ++d)
                    if (node->exits[d] && node->exits[d]->isAvailable == dKPPath_s::ALWAYS_AVAILABLE) usable = true;
            if (usable) { save->current_path_node = i; restored = true; break; }
        }
    }
    // Older hub saves can point at a shared marker retired by the new layout.
    // Move only isolated cursors onto the nearest free shared stop, never a pipe.
    if (wm && wm->currentMapID == 13 && !(wm->settings & 0x10000000)) {
        dKPLayer_s *layer = wm->mapData.pathLayer;
        int old = save->current_path_node;
        if (layer && old >= 0 && old < layer->nodeCount && !layer->nodes[old]->getAnyExit()) {
            dKPNode_s *from = layer->nodes[old]; int best = -1, distance = 0x7FFFFFFF;
            for (int i = 0; i < layer->nodeCount; ++i) {
                dKPNode_s *node = layer->nodes[i];
                if (node->type != dKPNode_s::STOP) continue;
                bool free = false;
                for (int d = 0; d < 4; ++d)
                    if (node->exits[d] && node->exits[d]->isAvailable == dKPPath_s::ALWAYS_AVAILABLE) free = true;
                int dx = node->x - from->x, dy = node->y - from->y, value = dx * dx + dy * dy;
                if (free && value < distance) { best = i; distance = value; }
            }
            if (best >= 0) { save->current_path_node = best; restored = true; }
        }
    }
    for (int i = 0; i < AP_LEVEL_COUNT; ++i) {
        const APLevel &level = apLevels[i];
        int base = (level.world * 42 + level.level) * 64;
        u32 known = 0;
        if (level.flags & 2) for (int coin = 0; coin < 3; ++coin)
            if (APHasEvent(base + coin)) known |= 1U << coin;
        if ((level.flags & 16) && APHasEvent(base + 3)) known |= 16;
        if ((level.flags & 32) && APHasEvent(base + 4)) known |= 32;
        // A failed/abandoned house must remain available. Native music houses
        // use BEAT_LEVEL even after a failure, so only our success event counts.
        if (level.house) {
            if (APHasEvent(base + 5) || (save->GetLevelCondition(level.world, level.level) & 0x400)) known |= COND_NORMAL | 0x400;
            else if (save->GetLevelCondition(level.world, level.level) & 0x30) {
                save->UnsetLevelCondition(level.world, level.level, 0x30);
                restored = true;
            }
        }
        u32 missing = known & ~save->GetLevelCondition(level.world, level.level);
        if (missing) { save->SetLevelCondition(level.world, level.level, missing); restored = true; }
    }
    if (restored) APRequestNativeSave();
}

static dKPLayer_s *reachableLayer = 0;
static int reachableRoot = -1;
static bool reachValid = false, reachableNodes[4096];
static int reachQueue[4096];
extern "C" void APInvalidateMapReachability() { reachValid = false; }

extern "C" int APReachableNode(dKPLayer_s *layer, dKPNode_s *node, int root) {
    if (!layer || layer->nodeCount < 1 || layer->nodeCount > 4096 || root < 0 || root >= layer->nodeCount) return -1;
    int target = layer->findNodeID(node);
    if (target < 0) return -1;
    if (!reachValid || reachableLayer != layer || reachableRoot != root) {
        for (int i = 0; i < layer->nodeCount; ++i) reachableNodes[i] = false;
        int head = 0, tail = 1; reachQueue[0] = root; reachableNodes[root] = true;
        while (head < tail) {
            int current = reachQueue[head++];
            dKPNode_s *at = layer->nodes[current];
            if (current != root && at->type == dKPNode_s::CHANGE) continue;
            for (int direction = 0; direction < 4; ++direction) {
                dKPPath_s *path = at->exits[direction];
                if (!path || !path->isAvailable) continue;
                int next = layer->findNodeID(path->getOtherNodeTo(at));
                if (next >= 0 && !reachableNodes[next]) {
                    reachableNodes[next] = true; reachQueue[tail++] = next;
                }
            }
        }
        reachableLayer = layer; reachableRoot = root; reachValid = true;
    }
    return reachableNodes[target] ? 1 : 0;
}

extern "C" int APNodeAvailability(dKPNode_s *node) {
    if (!gameplay || !node || !dScKoopatlas_c::instance) return -1;
    dScKoopatlas_c *wm = dScKoopatlas_c::instance;
    dKPLayer_s *layer = wm->mapData.pathLayer;
    if (!layer || layer->nodeCount < 1 || layer->nodeCount > 4096) return -1;
    int target = layer->findNodeID(node);
    if (target < 0) return -1;
    int root = wm->pathManager.currentNode ? layer->findNodeID(wm->pathManager.currentNode) : -1;
    if (root < 0 && (wm->settings & 0x10000000)) {
        int entrance = (wm->settings >> 20) & 255;
        for (int i = 0; i < layer->nodeCount; ++i)
            if (layer->nodes[i]->type == dKPNode_s::CHANGE && layer->nodes[i]->thisID == entrance) { root = i; break; }
    }
    if (root < 0) {
        SaveFile *file = GetSaveFile();
        SaveBlock *save = file ? file->GetBlock(0) : 0;
        if (save && save->current_world == wm->currentMapID && save->current_path_node < layer->nodeCount)
            root = save->current_path_node;
    }
    if (root < 0 && settingsReady && wm->currentMapID == (int)apSettings.startMap
        && apSettings.startNode < (u32)layer->nodeCount) root = apSettings.startNode;
    if (root < 0) return -1;
    return APReachableNode(layer, node, root);
}

extern "C" void APRefreshAllMapMarkers() {
    if (!gameplay || !dScKoopatlas_c::instance) return;
    APInvalidateMapReachability();
    dKPLayer_s *layer = dScKoopatlas_c::instance->mapData.pathLayer;
    if (!layer) return;
    for (int i = 0; i < layer->nodeCount; ++i) {
        dKPNode_s *node = layer->nodes[i];
        if (node->type != dKPNode_s::LEVEL || !node->extra) continue;
        if (node->extra->model.scnObj) node->extra->model._vf10();
        node->setupNodeExtra();
    }
}

// Vanilla hub labels depend on beating a previous world's boss. AP uses the
// world-access branch gates instead, including starts in a later world.
bool APUseWorldAccess() { return gameplay; }
bool APYoshiHouseEnabled() { return gameplay && (apSettings.flags & 131072); }
bool APExtendedHub() { return gameplay && (apSettings.flags & 1024); }

static bool APOpenSecretAllowed(int map,int path) {
    for (int i=0;i<AP_OPEN_DEPENDENCY_COUNT;++i) {
        const APOpenDependency &dep=apOpenDependencies[i];
        if (dep.map!=map || dep.path!=path) continue;
        for (int t=0;t<dep.count;++t) {
            const APOpenTerm &term=apOpenTerms[dep.first+t];
            if ((events.pathsLow&term.low)==term.low && (events.pathsHigh&term.high)==term.high) return true;
        }
        return false;
    }
    return true;
}

static bool APBonusExpression(const u16 *&cursor) {
    u16 token=*cursor++;
    if (!(token&0xC000)) {
        bool special=token<41;
        for (int i=0;i<AP_BONUS_PATH_BIT_COUNT;++i) if (token==apBonusPathBits[i]) special=true;
        return !special || APPathAllowed(token);
    }
    bool both=(token&0x8000)!=0,result=both;
    for (int i=0;i<(token&0x3FFF);++i) {
        bool value=APBonusExpression(cursor);
        result=both?(result&&value):(result||value);
    }
    return result;
}

void APApplyMapRights(dKPLayer_s *layer, u8 *availability, int map) {
    if (!gameplay || !layer) return;
    APInvalidateMapReachability();
    // WSEL path 72 is an isolated visual-control edge: its tile layer draws
    // the shared walking route between all eight world stops. Vanilla hides
    // it until Palm Beach clears. Show that route independently of pipe rights.
    // World-specific branches below still require their World Access items.
    if (map == 13 && layer->pathCount > 72) {
        dKPPath_s *base = layer->paths[72];
        base->isAvailable = dKPPath_s::ALWAYS_AVAILABLE;
        availability[72] = base->isAvailable;
        base->setLayerAlpha(255);
    }
    if ((apSettings.flags & 256) && map != 13) {
        for (int i = 0; i < AP_OPEN_ROUTE_COUNT; ++i) {
            const APOpenRoute &route = apOpenRoutes[i];
            if (route.map != map || route.path >= layer->pathCount) continue;
            dKPPath_s *path = layer->paths[route.path];
            // Secret side branches cannot open backwards from their far end.
            if (!APOpenSecretAllowed(map,route.path)) {
                path->isAvailable=dKPPath_s::NOT_AVAILABLE;
                availability[route.path]=0;path->setLayerAlpha(0);continue;
            }
            if ((events.pathsLow & route.low) != route.low || (events.pathsHigh & route.high) != route.high) continue;
            path->isAvailable = dKPPath_s::ALWAYS_AVAILABLE;
            availability[route.path] = path->isAvailable;
            path->setLayerAlpha(255);
        }
    }
    for (int i = 0; i < AP_PATH_RULE_COUNT; ++i) {
        const APPathRule &rule = apPathRules[i];
        if (rule.map != map || rule.path >= layer->pathCount) continue;
        bool available = APPathAllowed(rule.bit);
        dKPPath_s *path = layer->paths[rule.path];
        path->isAvailable = available ? dKPPath_s::ALWAYS_AVAILABLE : dKPPath_s::NOT_AVAILABLE;
        availability[rule.path] = path->isAvailable;
        path->setLayerAlpha(available ? 255 : 0);
    }
    if (apSettings.flags & 524288) {
        for (int i=0;i<AP_BONUS_PATH_RULE_COUNT;++i) {
            const APPathRule &rule=apBonusPathRules[i];
            if (rule.map!=map || rule.path>=layer->pathCount) continue;
            const u16 *expression=apClearExpressions+rule.bit;
            bool available=APBonusExpression(expression);
            dKPPath_s *path=layer->paths[rule.path];
            path->isAvailable=available?dKPPath_s::ALWAYS_AVAILABLE:dKPPath_s::NOT_AVAILABLE;
            availability[rule.path]=path->isAvailable;path->setLayerAlpha(available?255:0);
        }
    }
    if (apSettings.flags & 4096) {
        // Clear facts cannot bypass route items. Native junction AND/OR rules
        // operate on complete routes; local blue-pipe exits are exempt below.
        bool grouped = (apSettings.flags & 8192) != 0;
        int count = grouped ? AP_CLEAR_PATH_RULE_COUNT : AP_REGULAR_PATH_RULE_COUNT;
        for (int i = 0; i < count; ++i) {
            const APPathRule &rule = grouped ? apClearPathRules[i] : apRegularPathRules[i];
            if (rule.map != map || rule.path >= layer->pathCount) continue;
            const u16 *expression = apClearExpressions + (grouped ? rule.bit : 0);
            bool available = grouped ? APClearExpression(expression) : APPathAllowed(rule.bit);
            dKPPath_s *path = layer->paths[rule.path];
            path->isAvailable = available ? dKPPath_s::ALWAYS_AVAILABLE : dKPPath_s::NOT_AVAILABLE;
            availability[rule.path] = path->isAvailable;
            path->setLayerAlpha(available ? 255 : 0);
        }
    }
    {
        // These local hub exits are deliberately exempt from ordinary route
        // locks, including legacy segment-item seeds. Hub entrances stay gated.
        for (int i = 0; i < AP_BLUE_ROUTE_COUNT; ++i) {
            const APBlueRoute &route = apBlueRoutes[i];
            if (route.map != map || route.path >= layer->pathCount) continue;
            dKPPath_s *path = layer->paths[route.path];
            path->isAvailable = dKPPath_s::ALWAYS_AVAILABLE;
            availability[route.path] = path->isAvailable;
            path->setLayerAlpha(255);
        }
        // Local exits to the pipe hub stay usable even when entering a bonus
        // world through a secret path without owning that world's hub entrance.
        for (int i = 0; i < AP_EXTRA_BLUE_ROUTE_COUNT; ++i) {
            const APPathRule &route = apExtraBlueRoutes[i];
            if (route.map != map || route.path >= layer->pathCount) continue;
            dKPPath_s *path = layer->paths[route.path];
            path->isAvailable = dKPPath_s::ALWAYS_AVAILABLE;
            availability[route.path] = path->isAvailable;
            path->setLayerAlpha(255);
        }
    }
    if (APYoshiHouseEnabled() && map==0) {
        for (int i=1;i<=3 && i<layer->pathCount;++i) {
            bool available=APPathAllowed(323);
            layer->paths[i]->isAvailable=available?dKPPath_s::ALWAYS_AVAILABLE:dKPPath_s::NOT_AVAILABLE;
            availability[i]=layer->paths[i]->isAvailable;layer->paths[i]->setLayerAlpha(available?255:0);
        }
    }
    // Native return routes to the previous world are not the free hub exits.
    // Keep route-item/native requirements, and additionally require that world.
    int returnPath=map==6?6:(map==9?16:-1),returnBit=map==6?6:1;
    if (returnPath>=0 && returnPath<layer->pathCount) {
        dKPPath_s *path=layer->paths[returnPath];
        bool available=path->isAvailable && APPathAllowed(returnBit);
        path->isAvailable=available?dKPPath_s::ALWAYS_AVAILABLE:dKPPath_s::NOT_AVAILABLE;
        availability[returnPath]=path->isAvailable;path->setLayerAlpha(available?255:0);
    }
}

extern "C" void APAfterGoalScore(void *manager, void *position, int popup, int player) {
    if (!gameplay || !(apSettings.flags & 32) || !configured || !StagePtr || popup != 16 || player < 0 || player > 3
        || APStartInfo[4] || APStartInfo[7] || ((u32*)APStartInfo)[2]) return;
    int best = -1;
    float distance = 128.0f;
    for (int i = 0; i < AP_FLAGPOLE_COUNT; ++i) {
        const APFlagpole &pole = apFlagpoles[i];
        if (pole.world != APStartInfo[12] || pole.level != APStartInfo[13]) continue;
        if (!(apSettings.flags & 512)) { APMark(pole.legacy); return; }
        if (!position || pole.area != GetAreaNum()) continue;
        float dx = ((Vec*)position)->x - pole.x;
        if (dx < 0) dx = -dx;
        if (dx < distance) { distance = dx; best = pole.index; }
    }
    APMark(best);
}

void APApplyPathRights(dKPLayer_s *layer, u8 *availability) {
    if (dScKoopatlas_c::instance) APApplyMapRights(layer, availability, dScKoopatlas_c::instance->currentMapID);
}

extern "C" void APRevealAvailableMapLayers(dKPLayer_s *layer) {
    // Paths/nodes may share artwork. Hide first, then OR every visible owner;
    // a later locked branch must not erase a newly granted route's graphics.
    for (int i = 0; i < layer->pathCount; ++i) layer->paths[i]->setLayerAlpha(0);
    for (int i = 0; i < layer->nodeCount; ++i) {
        layer->nodes[i]->isNew = false;
        layer->nodes[i]->setLayerAlpha(0);
    }
    for (int i = 0; i < layer->pathCount; ++i)
        if (layer->paths[i]->isAvailable) layer->paths[i]->setLayerAlpha(255);
    for (int i = 0; i < layer->nodeCount; ++i)
        if (layer->nodes[i]->isUnlocked()) layer->nodes[i]->setLayerAlpha(255);
}

bool APMapJumpInFront(bool nativeHub, dWMPathManager_c *manager) {
    if (nativeHub) return true;
    if (!gameplay || !manager || !manager->isMoving || !manager->currentPath) return false;
    dKPPath_s *jump = manager->currentPath;
    if (jump->animation != dKPPath_s::JUMP) return false;
    dKPNode_s *ends[2] = {jump->start, jump->end};
    for (int i = 0; i < 2; ++i) if (ends[i]) for (int d = 0; d < 4; ++d) {
        dKPPath_s *path = ends[i]->exits[d];
        if (!path || path->animation != dKPPath_s::PIPE) continue;
        dKPNode_s *portal = path->getOtherNodeTo(ends[i]);
        if (portal && portal->type == dKPNode_s::CHANGE && portal->thisID >= 209 && portal->thisID <= 214) return true;
    }
    return false;
}

extern "C" bool APAddedPipeCameraPosition(dWMPathManager_c *manager, int map, float *x, float *y) {
    if (!gameplay || map != 11 || !manager || !manager->pathLayer) return false;
    dKPLayer_s *layer=manager->pathLayer;
    bool onConnector=false;dKPNode_s *anchor=0;
    for (int i=0; i<AP_EXTRA_BLUE_ROUTE_COUNT; ++i) {
        const APPathRule &rule=apExtraBlueRoutes[i];
        if (rule.map!=map || rule.path>=layer->pathCount) continue;
        dKPPath_s *path=layer->paths[rule.path];
        if (manager->isMoving && manager->currentPath==path) onConnector=true;
        dKPNode_s *ends[2]={path->start,path->end};
        for (int j=0; j<2; ++j) if (ends[j]) {
            if (ends[j]->type==dKPNode_s::LEVEL) anchor=ends[j];
            else if (!manager->isMoving && manager->currentNode==ends[j]) onConnector=true;
        }
    }
    if (!onConnector || !anchor) return false;
    *x=anchor->x;*y=-anchor->y;
    return true;
}

extern "C" u64 APTileInfoOriginal(void *bg, u16 x, u16 y, u8 layer);
extern "C" bool APCaveMask();
extern "C" u16 *APForegroundTile(void*, int, int, int, int*, bool);
extern "C" u64 APHiddenWallTile(void *bg, u32 x, u32 y, u32 layer, u32 type, u32 kind) {
    u64 native = ((u64)type << 32) | kind;
    if (!gameplay || !APInCourse() || !(apSettings.flags & 32768) || APAllowed(39)
        || layer != 0 || !BGDatClass || !APCaveMask()) return native;
    // dBgGlobal maps course L1/L2/L0 to unit indices 0/1/2. L0 is the
    // concealing foreground; only its solid tiles become ordinary collision.
    int area = GetAreaNum();
    if (area < 0 || area >= 4 || !((void**)((u8*)BGDatClass + 0x34 + area*12))[2]) return native;
    u16 *foreground=APForegroundTile(bg,x,y,2,0,false);
    // Decorative lower edges (including Tangle Temple's P-switch recess) are
    // visible foreground too. Only the authored solid interior is a wall.
    if (foreground && *foreground && *foreground!=0xFFFF
        && (APTileInfoOriginal(bg,x,y,2) & ((u64)1 << 32))) native |= (u64)1 << 32;
    return native;
}

extern "C" void APRefreshMapState(dWMPathManager_c *manager) {
    bool extraChanged = false;
    for (int i = 0; i < 16; ++i) if (events.extraPaths[i] != lastExtraMapPaths[i]) extraChanged = true;
    if (!gameplay || !manager || !manager->pathLayer || manager->doingThings()
        || (!extraChanged && events.pathsLow == lastMapPaths[0] && events.pathsHigh == lastMapPaths[1])) return;
    dKPLayer_s *layer = manager->pathLayer;
    bool *before = new bool[layer->nodeCount];
    for (int i = 0; i < layer->nodeCount; ++i) {
        before[i] = layer->nodes[i]->isUnlocked();
        // A completed native fade leaves isNew set. Clear it before detecting
        // this update, otherwise an unrelated item can hide old markers again.
        layer->nodes[i]->isNew = false;
    }
    manager->unlockPaths();
    for (int i = 0; i < layer->nodeCount; ++i) {
        dKPNode_s *node = layer->nodes[i];
        if (node->type != dKPNode_s::LEVEL || !node->extra || before[i] == node->isUnlocked()) continue;
        // mdl_c's remove virtual releases the old model/callback before replacing
        // its baked-in locked/unlocked colour. Do not accumulate scene objects.
        if (node->extra->model.scnObj) node->extra->model._vf10();
        node->setupNodeExtra();
    }
    delete[] before;
    // The hub camera has a fixed view; starting the native pan there can leave
    // panningCameraToPaths set forever. Live AP updates reveal instantly.
    APRevealAvailableMapLayers(layer);
    manager->newlyAvailablePaths = manager->newlyAvailableNodes = 0;
    manager->countdownToFadeIn = manager->waitAfterUnlock = manager->waitBeforePanBack = 0;
    manager->panningCameraToPaths = manager->panningCameraFromPaths = false;
    manager->unlockingAlpha = -1;
    manager->camBoundsValid = false;
    lastMapPaths[0] = events.pathsLow; lastMapPaths[1] = events.pathsHigh;
    for (int i = 0; i < 16; ++i) lastExtraMapPaths[i] = events.extraPaths[i];
}

void APRefreshMapRights() {
    if (dScKoopatlas_c::instance) APRefreshMapState(&dScKoopatlas_c::instance->pathManager);
}

static u32 APRoll(u32 index, u32 salt) {
    u32 value = index * 1664525U + ((u32*)gAPMailbox.seed)[0] + salt;
    value ^= value << 13; value ^= value >> 17; value ^= value << 5;
    return value;
}

extern "C" int APRandomUnlockedPowerup(u32 index) {
    static const int modes[8] = {1, 2, 6, 5, 4, 3, 8, 7}; // 8 means Star.
    int choices[8], count = 0;
    for (int bit = 0; bit < 8; ++bit) if (APAllowed(bit)) choices[count++] = modes[bit];
    return count ? choices[APRoll(index, 2) % count] : 0;
}

static void APGrantInventoryPowerup(SaveBlock *save, int slot, bool inCourse) {
    u8 *stock = (u8*)save + offsetof(SaveBlock, powerups_available);
    if (stock[slot] < 99) ++stock[slot];
    if (!inCourse && dScKoopatlas_c::instance && dScKoopatlas_c::instance->stockItem)
        dScKoopatlas_c::instance->stockItem->newCounts[slot] = stock[slot];
    APRequestNativeSave();
}

#include "archipelago/ap_traps.cpp"

extern "C" u32 APLoopType;
extern "C" float APWrapLeft(void*);
extern "C" float APWrapRight(void*);

extern "C" void APBeforePlayerWrap(void *actor, int status) {
    // postExecute wraps X next. Clamp only playable actors in looping areas;
    // do not touch enemies, entrances, vertical movement or demo transitions.
    if (!gameplay || !APInCourse() || !APExtraInteractablesEnabled() || APAllowed(38)
        || !actor || status != 2 || !APLoopType || !BG_GM_ptr) return;
    int profile = ((fBase_c*)actor)->name;
    if ((profile != PLAYER && profile != YOSHI) || APPlayerInDemo(actor)
        || APPlayerIsStatus(actor,4)) return;
    float left = APWrapLeft(BG_GM_ptr) + 8, right = APWrapRight(BG_GM_ptr) - 8;
    if (right <= left) return;
    dActor_c *player = (dActor_c*)actor;
    float x = player->pos.x;
    if (!(x < left || x > right)) return;
    bool low = x < left;
    player->pos.x = low ? left : right;
    if ((low && player->speed.x < 0) || (!low && player->speed.x > 0)) player->speed.x = 0;
    float &forward = *(float*)((u8*)actor+0x10C);
    if ((low && forward < 0) || (!low && forward > 0)) forward = 0;
}

extern "C" void APHandleLocalPowerup(bool allowed) {
    if (!allowed || !gameplay || !APInCourse()) return;
    u32 commit=events.localCommit;
    barrier();
    u32 power=events.localPowerup;
    barrier();
    if (!commit || commit==events.localAck || commit!=events.localCommit) return;
    if (power>8) {events.localResult=2;barrier();events.localAck=commit;return;}
    void *actor=GetSpecificPlayerActor(0);
    if (!APTrapPlayerReady(actor) || !APTrapClockRunning()) return;
    // Deliberate local test override, independent of AP ownership/history.
    if (power==8) APSetStar(actor,0,660);
    else {
        APEndStar(actor);
        if (*(u32*)((u8*)actor+0x1090)!=power && !dAcPy_c__ChangePowerupWithAnimation(actor,power)) return;
    }
    events.localResult=1;
    barrier();
    events.localAck=commit;
}

void APHandleInbox(bool allowed, bool inCourse) {
    APHandleLocalPowerup(allowed && inCourse);
    if (!allowed) return;
    u32 commit = gAPMailbox.commit;
    barrier();
    u32 index = gAPMailbox.inboxIndex, item = gAPMailbox.inboxItem;
    barrier();
    if (!commit || commit == handledCommit || commit != gAPMailbox.commit) return;
    if (index <= gAPMailbox.applied) { handledCommit = commit; return; }
    bool inventory = item == 0x4E530007 || (item >= 0x4E530020 && item < 0x4E530028);
    if (item != 0x4E530002 && item != 0x4E530003 && !inventory && !inCourse) return;
    int player = Player_ID[0];
    SaveFile *file = GetSaveFile();
    if (!file || file->header.current_file != 0 || player < 0 || player > 3) return;
    SaveBlock *save = file->GetBlock(0);
    if (!save) return;
    void *actor = inCourse ? GetSpecificPlayerActor(0) : 0;
    if (inCourse && !actor) return;
    bool newEffect = item == 0x4E530006 || (item >= 0x4E530010 && item <= 0x4E530017);
    if (newEffect && (!APTrapPlayerReady(actor) || !APTrapClockRunning())) return;
    if (inventory) {
        int slot = item == 0x4E530007 ? APRoll(index, 4) % 8 : item - 0x4E530020;
        // Newer deliberately expands the stock to eight slots, using the byte
        // immediately after the vanilla seven-byte array for Hammer Suit.
        APGrantInventoryPowerup(save, slot, inCourse);
    } else switch (item) {
        case 0x4E530002:
            if (Player_Lives[player] < 99) ++Player_Lives[player];
            save->player_lives[player] = Player_Lives[player];
            break;
        case 0x4E530003: {
            int amount = APRoll(index, 1) % 99 + 1;
            if (inCourse) {
                for (int i = 0; i < amount; ++i) APIncCoin(0);
            } else {
                int total = amount;
                for (int i = 0; i < 4; ++i) { total += Player_Coins[i]; Player_Coins[i] = 0; }
                if (total >= 100 && Player_Lives[player] < 99) ++Player_Lives[player];
                Player_Coins[player] = total % 100;
                for (int i = 0; i < 4; ++i) save->player_coins[i] = Player_Coins[i];
                save->player_lives[player] = Player_Lives[player];
            }
            break;
        }
        case 0x4E530004: {
            int power = APRandomUnlockedPowerup(index);
            if (!power) APGrantInventoryPowerup(save, APRoll(index, 3) % 8, inCourse);
            else if (power == 8) APSetStar(actor, 0, 660);
            else if (*(u32*)((u8*)actor+0x1090) != (u32)power && !dAcPy_c__ChangePowerupWithAnimation(actor, power)) return;
            break;
        }
        case 0x4E530006:
            if (apTraps.extraHits < 99) ++apTraps.extraHits;
            break;
        case 0x4E530013:
            // Native DAMAGE_10 freezes Small Mario too, without power loss.
            if (!APForcedDamage(actor, 0, 16)) return;
            break;
        case 0x4E530014:
            apTraps.fastTimer = true;
            apTraps.timerSample = false;
            break;
        case 0x4E530015:
            apTraps.darknessFrames = apSettings.darknessDuration ? apSettings.darknessDuration : 3600;
            break;
        case 0x4E530016:
            apTraps.earthquakeFrames = apSettings.earthquakeDuration ? apSettings.earthquakeDuration : 1800;
            break;
        case 0x4E530017:
            apTraps.scrollFrames = apSettings.scrollDuration ? apSettings.scrollDuration : 10800;
            break;
        case 0x4E530010:
            if (!GameTimer) return;
            APSetTimer((void*)GameTimer, 100);
            apTraps.timerSample = false;
            break;
        case 0x4E530011:
            events.inverseFrames = apSettings.inverseDuration ? apSettings.inverseDuration : 1800;
            if (events.inverseFrames > 36000) events.inverseFrames = 36000;
            break;
        case 0x4E530012:
            APEndStar(actor);
            if (*(u32*)((u8*)actor+0x1090) && !dAcPy_c__ChangePowerupWithAnimation(actor, 0)) return;
            break;
        default:
            gAPMailbox.error = 3; return;
    }
    gAPMailbox.applied = index;
    handledCommit = commit;
}

extern "C" void APCheckSwimHazard(void *player) {
    if (!gameplay || !APInCourse() || APAllowed(21) || !player) return;
    // Native BGC_WATER_SUBMERGED (head below the surface), not TOUCH or SHALLOW.
    // Keep jump inputs untouched in puddles and while wading.
    if (*(u32*)((u8*)player + 0x10D4) & 0x10000)
        APForcedDamage(player, 0, 7); // dAcPy_c::setForcedDamage, DAMAGE_YOGAN
}

extern "C" void APMotionControlTick() {
    if (!gameplay || !APInCourse() || !APObjectLocksEnabled() || APAllowed(41) || !RemoconMng) return;
    // Neutralise the native tilt sample before the later-executing objects
    // consume it. Keep their collision, animation, and pipe/shoot actions alive;
    // freezing whole actors can strand Mario inside a remote-controlled cannon.
    for (int i=0;i<4;++i) if (RemoconMng->controllers[i]) RemoconMng->controllers[i]->tiltAmount=0;
}

void APStageExtras() {
    APMotionControlTick();
    APRefreshSpaceGravity();
    APDeathLinkTick();
    if (GlobalTickCount != lastExtraTick) {
        lastExtraTick = GlobalTickCount;
        APTickLevelTraps(GetSpecificPlayerActor(0));
        for (int i = 0; i < 4; ++i) APCheckSwimHazard(GetSpecificPlayerActor(i));
    }
}

extern "C" void APAfterKeyUpdate(void *key) {
    if (!gameplay || !APInCourse() || !events.inverseFrames || (*(u16*)((u8*)key+0x12) & 0x181)) return;
    u16 *buttons = (u16*)((u8*)key+4);
    for (int i = 0; i < 2; ++i) {
        u16 value = buttons[i];
        buttons[i] = (value & ~15) | ((value & 1) << 1) | ((value & 2) >> 1)
                     | ((value & 4) << 1) | ((value & 8) >> 1);
    }
}

extern "C" void APAfterRoulettePrize(dStageActor_c *actor) {
    if (!gameplay || !(apSettings.flags & 128) || !APInCourse() || !actor || actor->name != EN_RULETBLOCK) return;
    Vec pos = actor->pos;
    int best = -1;
    float distance = 25.0f;
    for (int i = 0; i < AP_ROULETTE_COUNT; ++i) {
        const APRoulette &point = apRoulettes[i];
        if (point.world != APStartInfo[12] || point.level != APStartInfo[13] || point.area != GetAreaNum()) continue;
        float dx = pos.x - (point.x + 8), dy = pos.y + point.y + 16;
        if (dx < 0) dx = -dx;
        if (dy < 0) dy = -dy;
        if (dx + dy < distance) { distance = dx + dy; best = point.index; }
    }
    APMark(best);
}

extern "C" void APAfterCheckpoint(ActivePhysics *self, ActivePhysics *other) {
    if (!gameplay || !(apSettings.flags & 1) || !APInCourse() || !APAllowed(34) || !self || !other) return;
    bool player = false;
    for (int i = 0; i < 4; ++i) if ((void*)GetSpecificPlayerActor(i) == (void*)other->owner) player = true;
    if (!player) return;
    Vec pos = self->owner->pos;
    int best = -1;
    float distance = 49.0f;
    for (int i = 0; i < AP_CHECKPOINT_COUNT; ++i) {
        const APCheckpoint &point = apCheckpoints[i];
        if (point.world != APStartInfo[12] || point.level != APStartInfo[13] || point.area != GetAreaNum()) continue;
        float dx = pos.x-point.x, dy = pos.y+point.y;
        if (dx < 0) dx = -dx;
        if (dy < 0) dy = -dy;
        if (dx+dy < distance) { distance = dx+dy; best = point.index; }
    }
    APMark(best);
}
