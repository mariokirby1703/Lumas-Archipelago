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
    u32 pathsLow, pathsHigh, inverseDuration, reserved[3];
};
static APSettings apSettings;
static dDvdLoader_c settingsLoader;
static bool settingsReady = false;
static u32 lastExtraTick = 0;
static u32 lastMapPaths[2] = {0xFFFFFFFF, 0xFFFFFFFF};
static bool appliedStart = false;
static bool startDefinitionSet = false;

void APFinishSeedMap() {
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
    return ((bit < 32 ? events.pathsLow : events.pathsHigh) & (1U << (bit & 31))) != 0;
}

void APApplyMapRights(dKPLayer_s *layer, u8 *availability, int map) {
    if (!gameplay || !layer) return;
    for (int i = 0; i < AP_PATH_RULE_COUNT; ++i) {
        const APPathRule &rule = apPathRules[i];
        if (rule.map != map || rule.path >= layer->pathCount) continue;
        bool available = APPathAllowed(rule.bit);
        dKPPath_s *path = layer->paths[rule.path];
        path->isAvailable = available ? dKPPath_s::ALWAYS_AVAILABLE : dKPPath_s::NOT_AVAILABLE;
        availability[rule.path] = path->isAvailable;
        path->setLayerAlpha(available ? 255 : 0);
    }
}

void APApplyPathRights(dKPLayer_s *layer, u8 *availability) {
    if (dScKoopatlas_c::instance) APApplyMapRights(layer, availability, dScKoopatlas_c::instance->currentMapID);
}

void APRefreshMapRights() {
    if (gameplay && dScKoopatlas_c::instance && (events.pathsLow != lastMapPaths[0] || events.pathsHigh != lastMapPaths[1])) {
        lastMapPaths[0] = events.pathsLow; lastMapPaths[1] = events.pathsHigh;
        dScKoopatlas_c::instance->pathManager.unlockPaths();
    }
}

static u32 APRoll(u32 index, u32 salt) {
    u32 value = index * 1664525U + ((u32*)gAPMailbox.seed)[0] + salt;
    value ^= value << 13; value ^= value >> 17; value ^= value << 5;
    return value;
}

void APHandleInbox(bool allowed, bool inCourse) {
    if (!allowed) return;
    u32 commit = gAPMailbox.commit;
    barrier();
    u32 index = gAPMailbox.inboxIndex, item = gAPMailbox.inboxItem;
    barrier();
    if (!commit || commit == handledCommit || commit != gAPMailbox.commit) return;
    if (index <= gAPMailbox.applied) { handledCommit = commit; return; }
    bool inventory = item >= 0x4E530020 && item < 0x4E530028;
    if (item != 0x4E530002 && item != 0x4E530003 && !inventory && !inCourse) return;
    int player = Player_ID[0];
    SaveFile *file = GetSaveFile();
    if (!file || file->header.current_file != 0 || player < 0 || player > 3) return;
    SaveBlock *save = file->GetBlock(0);
    if (!save) return;
    void *actor = inCourse ? GetSpecificPlayerActor(0) : 0;
    if (inCourse && !actor) return;
    if (inventory) {
        int slot = item - 0x4E530020;
        // Newer deliberately expands the stock to eight slots, using the byte
        // immediately after the vanilla seven-byte array for Hammer Suit.
        u8 *stock = (u8*)save + offsetof(SaveBlock, powerups_available);
        if (stock[slot] < 99) ++stock[slot];
        if (!inCourse && dScKoopatlas_c::instance && dScKoopatlas_c::instance->stockItem)
            dScKoopatlas_c::instance->stockItem->newCounts[slot] = stock[slot];
        APRequestNativeSave();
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
            int power = APRoll(index, 2) % 8 + 1;
            if (power == 8) APSetStar(actor, 0, 660);
            else if (*(u32*)((u8*)actor+0x1090) != (u32)power && !dAcPy_c__ChangePowerupWithAnimation(actor, power)) return;
            break;
        }
        case 0x4E530010:
            if (!GameTimer) return;
            APSetTimer((void*)GameTimer, 100);
            break;
        case 0x4E530011:
            events.inverseFrames += apSettings.inverseDuration ? apSettings.inverseDuration : 1800;
            if (events.inverseFrames > 7200) events.inverseFrames = 7200;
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

void APStageExtras() {
    if (GlobalTickCount != lastExtraTick) {
        lastExtraTick = GlobalTickCount;
        if (events.inverseFrames) --events.inverseFrames;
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
