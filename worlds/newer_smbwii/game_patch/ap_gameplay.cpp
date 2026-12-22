// Included in ap_main.cpp: all hooks execute on the game's main thread.
// Original engine routines remain responsible for physics, pickups and saves.
#include "archipelago/ap_locations.h"
#include "koopatlas/mapdata.h"
#include <stage.h>

extern "C" u8 APStartInfo[16];
extern "C" u32 APStageFlags[8];
extern "C" u32 APCollectionCoins[3];
extern "C" bool APPlayerIsStatus(void *player, int status);
struct BG_GM_hax;
extern BG_GM_hax *BG_GM_ptr;

struct APEvents {
    char magic[8];
    u32 version, size;
    u32 bits[1024];
};
static volatile APEvents events = {{'N','S','M','W','A','P','E','1'}, 1, sizeof(APEvents)};
static u32 unlocks[2] = {0, 0};
static int activeRings[16];
static void *lastStage = 0;
static int lastArea = -1;
static int lastCourse = -1;

void APInitGameplay() {
    gAPMailbox.reserved[0] = (u32)&events;
    gAPMailbox.reserved[1] = sizeof(events);
    for (int i = 0; i < 16; ++i) activeRings[i] = -1;
}

bool APAllowed(int bit) {
    return !gameplay || (bit >= 0 && bit < 36 && (unlocks[bit >> 5] & (1U << (bit & 31))));
}

void APReadUnlocks() {
    // Client-owned absolute masks at 108/112, commit at 116; native acknowledgement at 120.
    u32 commit = gAPMailbox.spare[2];
    barrier();
    u32 low = gAPMailbox.spare[0], high = gAPMailbox.spare[1];
    barrier();
    if (gameplay && commit && commit == gAPMailbox.spare[2] && !(high & ~15U)) {
        // Absolute effective state: the client combines AP ownership with local debug overrides.
        unlocks[0] = low;
        unlocks[1] = high;
        gAPMailbox.spare[3] = commit;
        gAPMailbox.spare[4] = 1;
    }
    // Palace blocks are AP-owned in gameplay mode, independently of native palace clears.
    if (gameplay && GameMgrP) {
        u8 flags = 0;
        if (APAllowed(25)) flags |= 1; // red
        if (APAllowed(26)) flags |= 8; // blue
        if (APAllowed(27)) flags |= 4; // yellow
        if (APAllowed(28)) flags |= 2; // green
        GameMgrP->switchPalaceFlag = flags;
        // Existing Newer tile behaviour reads a cached copy in BG_GM.
        if (StagePtr && BG_GM_ptr) *((u8*)BG_GM_ptr + 0x90AA8) = flags;
    }
}

extern "C" void APSkipOpening() {
    DontShowPreGame = false;
    // Same save/map transition as the end of Newer's opening, without loading its stage/movie.
    SaveGame(0, false);
    DoSceneChange(WORLD_MAP, 0x80000000, 0);
}

static bool APInCourse() {
    if (!configured || !StagePtr || APStartInfo[4] || APStartInfo[7]) return false;
    if (((u32*)APStartInfo)[2] || APStageFlags[1] || *((u8*)APStageFlags + 29)
        || *((u8*)APStageFlags + 30) || *((u8*)APStageFlags + 31)) return false;
    SaveFile *file = GetSaveFile();
    return file && file->header.current_file == 0 && APStartInfo[12] < 10 && APStartInfo[13] < 42;
}

static void APMark(int index) {
    if (!configured || !gameplay || index < 0 || index >= 32768) return;
    SaveFile *file = GetSaveFile();
    if (!file || file->header.current_file != 0) return;
    ++gAPMailbox.sequence;
    barrier();
    events.bits[index >> 5] |= 1U << (index & 31);
    barrier();
    ++gAPMailbox.sequence;
}

void APObserveSave(SaveBlock *save) {
    if (!gameplay) return;
    // Called inside the mailbox seqlock. Only catalogue-confirmed exits become locations.
    for (int i = 0; i < AP_LEVEL_COUNT; ++i) {
        const APLevel &level = apLevels[i];
        u32 flags = save->GetLevelCondition(level.world, level.level);
        int base = (level.world * 42 + level.level) * 64;
        if (level.flags & 2) for (int coin = 0; coin < 3; ++coin)
            if (flags & (1 << coin)) events.bits[(base + coin) >> 5] |= 1U << ((base + coin) & 31);
        if ((level.flags & 0x10) && (flags & COND_NORMAL))
            events.bits[(base + 3) >> 5] |= 1U << ((base + 3) & 31);
        if ((level.flags & 0x20) && (flags & COND_SECRET))
            events.bits[(base + 4) >> 5] |= 1U << ((base + 4) & 31);
    }
}

void APRecordShop(int shop, int purchase) {
    if (shop >= 0 && shop < 10 && purchase >= 0 && purchase < 6) APMark(30000 + shop * 6 + purchase);
}

void APRecordHouse() {
    if (!APInCourse()) return;
    for (int i = 0; i < AP_LEVEL_COUNT; ++i)
        if (apLevels[i].house && apLevels[i].world == APStartInfo[12] && apLevels[i].level == APStartInfo[13])
            APMark((APStartInfo[12] * 42 + APStartInfo[13]) * 64 + 5);
}

extern "C" void APStarCoin(int coin, int player) {
    if (APInCourse() && coin >= 0 && coin < 3 && player >= 0 && player < 4) {
        APMark((APStartInfo[12] * 42 + APStartInfo[13]) * 64 + coin);
        if (!gameplay && APStartInfo[12] == 0 && APStartInfo[13] == 0) {
            ++gAPMailbox.sequence;
            barrier();
            gAPMailbox.checked |= 1U << coin;
            barrier();
            ++gAPMailbox.sequence;
        }
    }
    if (coin >= 0 && coin < 3) APCollectionCoins[coin] = player;
}

static void APStageTick() {
    if (!configured || !APInCourse()) return;
    int course = APStartInfo[12] * 42 + APStartInfo[13], area = GetAreaNum();
    if (StagePtr != lastStage || area != lastArea || course != lastCourse) {
        for (int i = 0; i < 16; ++i) activeRings[i] = -1;
        lastStage = StagePtr; lastArea = area; lastCourse = course;
    }
    ++gAPMailbox.sequence;
    barrier();
    ++gAPMailbox.heartbeat;
    gAPMailbox.state = 2; // Unlocks may arrive in stages; consumables remain map-only.
    APReadUnlocks();
    barrier();
    ++gAPMailbox.sequence;
}

extern "C" bool APPickupLocked(void *item) {
    if (!APInCourse()) return false;
    const int kind = *(u16*)((u8*)item + 0xDCA);
    int bit = -1;
    switch (kind) {
        case 0: bit = 0; break; // mushroom
        case 1: bit = 1; break; // fire
        case 4: bit = 2; break; // ice
        case 14: bit = 3; break; // penguin
        case 11: bit = 4; break; // propeller
        case 13: bit = 5; break; // mini
        case 2: bit = 6; break; // star: intercepted before invincibility is applied
        case 5: bit = 7; break; // Newer hammer
    }
    return bit >= 0 && !APAllowed(bit);
}

static bool APWaterKey(void *key) {
    // Match actual player managers; never infer an owner by subtracting an address from arbitrary keys.
    for (int i = 0; i < 4; ++i) {
        void *player = GetSpecificPlayerActor(i);
        if (player && (u8*)player + 0xEA4 == key)
            return (*(u32*)((u8*)player + 0x10D4) & 0x1C000) != 0;
    }
    return false;
}

// Generated entry gates restore the original arguments and replay the displaced instruction.
extern "C" bool APGate(int gate, void *arg) {
    if (gate == 255) { APStageTick(); return true; }
    if (gate == 108) { // Stock selection is a map operation, not a stage action.
        static const int bits[8] = {0, 1, 4, 2, 3, 5, 6, 7};
        int stock = (int)arg;
        return stock < 0 || stock >= 8 || APAllowed(bits[stock]);
    }
    if (!gameplay || !APInCourse()) return true;
    if (gate == 100) { // Ground spin and midair spin are independent; propeller uses its own unlock.
        if (*(u32*)((u8*)arg + 0x1090) == 4) return APAllowed(4);
        return APAllowed((*(u32*)((u8*)arg + 0x10D4) & 1) ? 11 : 12);
    }
    if (gate == 101) { // Reproduce the tiny native counter setter, clamping unavailable tiers to a single jump.
        int &counter = *(int*)((u8*)arg + 0x1564);
        if (!APPlayerIsStatus(arg, 0xAB)) {
            int next = counter + 1;
            if (next > 2 || (next == 1 && !APAllowed(9)) || (next == 2 && !APAllowed(10))) next = 0;
            counter = next;
        }
        return false; // The generated gate returns; do not increment twice.
    }
    if (gate == 102) return APAllowed(21) || !APWaterKey(arg);
    if (gate == 103) { // Used only by the flutter test in calcYoshiJump, not by normal Yoshi jumps.
        return APAllowed(23);
    }
    if (gate == 104) { // Record the specific ring when its native activation routine runs.
        if (!APAllowed(35)) return false;
        if (!APInCourse()) return true;
        u32 settings = *(u32*)((u8*)arg + 4);
        int best = -1;
        float distance = 33.0f;
        Vec &pos = *(Vec*)((u8*)arg + 0xAC);
        for (int i = 0; i < AP_RING_COUNT; ++i) {
            const APRing &ring = apRings[i];
            if (ring.world != APStartInfo[12] || ring.level != APStartInfo[13]
                || ring.area != GetAreaNum() || ring.set != (settings & 15)) continue;
            float dx = pos.x - ring.x, dy = pos.y + ring.y;
            if (dx < 0) dx = -dx;
            if (dy < 0) dy = -dy;
            if (dx + dy < distance) { distance = dx + dy; best = ring.index; }
        }
        activeRings[settings & 15] = best;
        return true;
    }
    if (gate == 105) { // Native eighth-coin branch; timeout/touching the ring never calls this.
        if (APInCourse()) {
            int set = *(u32*)((u8*)arg + 0x668);
            if (set >= 0 && set < 16) APMark(activeRings[set]);
        }
        return true;
    }
    if (gate == 106) {
        int profile = ((fBase_c*)arg)->name;
        if (profile == EN_PSWICH || profile == EN_BLPSWICH) return APAllowed(29);
        if (profile == EN_HNSWICH || profile == EN_BLSWICH || profile == EN_BIG_HNSWICH) return APAllowed(30);
        if (profile == EN_QSWICH || profile == EN_BLQSWICH) return APAllowed(31);
        return true;
    }
    return APAllowed(gate);
}

// Unlock only hub access paths, stopping at level and other map-change nodes.
void APOpenWarpPaths(dKPLayer_s *layer, u8 *availability, bool hub) {
    if (!layer || layer->nodeCount > 4096 || layer->pathCount > 8192) return;
    if (!hub) {
        // Find only the connector from each blue pipe to the nearest level node.
        // Do not open unrelated branches off a STOP junction or another map change.
        int *parent = new int[layer->nodeCount];
        int *via = new int[layer->nodeCount];
        int *queue = new int[layer->nodeCount];
        for (int root = 0; root < layer->nodeCount; ++root) {
            dKPNode_s *node = layer->nodes[root];
            if (node->type != dKPNode_s::CHANGE || strcmp(node->destMap, "/Maps/WSEL.kpbin")) continue;
            for (int i = 0; i < layer->nodeCount; ++i) parent[i] = -1;
            parent[root] = root;
            int head = 0, tail = 1, target = -1;
            queue[0] = root;
            while (head < tail && target < 0) {
                int current = queue[head++];
                for (int p = 0; p < layer->pathCount; ++p) {
                    dKPPath_s *path = layer->paths[p];
                    int other = -1;
                    if (path->start == layer->nodes[current]) other = layer->findNodeID(path->end);
                    else if (path->end == layer->nodes[current]) other = layer->findNodeID(path->start);
                    if (other < 0 || parent[other] >= 0) continue;
                    int type = layer->nodes[other]->type;
                    if (type != dKPNode_s::LEVEL && type != dKPNode_s::PASS_THROUGH && type != dKPNode_s::STOP) continue;
                    parent[other] = current; via[other] = p;
                    if (type == dKPNode_s::LEVEL) { target = other; break; }
                    queue[tail++] = other;
                }
            }
            while (target >= 0 && target != root) {
                int p = via[target];
                layer->paths[p]->isAvailable = dKPPath_s::ALWAYS_AVAILABLE;
                availability[p] = dKPPath_s::ALWAYS_AVAILABLE;
                layer->paths[p]->setLayerAlpha(255);
                target = parent[target];
            }
        }
        delete[] parent; delete[] via; delete[] queue;
        return;
    }
    bool *seen = new bool[layer->nodeCount];
    for (int i = 0; i < layer->nodeCount; ++i) seen[i] = false;
    for (int i = 0; i < layer->nodeCount; ++i) {
        dKPNode_s *node = layer->nodes[i];
        if (node->type == dKPNode_s::CHANGE && (hub || !strcmp(node->destMap, "/Maps/WSEL.kpbin"))) seen[i] = true;
    }
    bool changed = true;
    while (changed) {
        changed = false;
        for (int p = 0; p < layer->pathCount; ++p) {
            dKPPath_s *path = layer->paths[p];
            int a = layer->findNodeID(path->start), b = layer->findNodeID(path->end);
            if (a < 0 || b < 0 || (!seen[a] && !seen[b])) continue;
            path->isAvailable = dKPPath_s::ALWAYS_AVAILABLE;
            availability[p] = dKPPath_s::ALWAYS_AVAILABLE;
            path->setLayerAlpha(255);
            int other = seen[a] ? b : a;
            dKPNode_s *node = layer->nodes[other];
            if (!seen[other] && (node->type == dKPNode_s::PASS_THROUGH || node->type == dKPNode_s::STOP)) {
                seen[other] = true; changed = true;
            }
        }
    }
    delete[] seen;
}
