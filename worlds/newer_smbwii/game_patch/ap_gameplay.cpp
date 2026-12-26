// Included in ap_main.cpp: all hooks execute on the game's main thread.
// Original engine routines remain responsible for physics, pickups and saves.
#include "archipelago/ap_locations.h"
#include "koopatlas/mapdata.h"
#include <stage.h>

extern "C" u8 APStartInfo[16];
extern "C" u32 APStageFlags[8];
extern "C" u32 APCollectionCoins[3];
extern "C" bool APPlayerIsStatus(void *player, int status);
extern "C" bool APCaveMask();
extern bool APYoshiHouseEnabled();
struct BG_GM_hax;
extern BG_GM_hax *BG_GM_ptr;

struct APEvents {
    char magic[8];
    u32 version, size;
    u32 bits[1024];
    u32 requestPathsLow, requestPathsHigh, requestStars, requestBoughtLow, requestBoughtHigh;
    u32 walletTotal, walletSpent, inverseFrames, pathsLow, pathsHigh;
    u32 deathRequest, deathAck, naturalDeaths, linkedDeaths;
    u32 requestExtraPaths[16], extraPaths[16];
    u32 localCommit, localPowerup, localAck, localResult;
};
static volatile APEvents events = {{'N','S','M','W','A','P','E','1'}, 5, sizeof(APEvents)};
static u32 unlocks[2] = {0, 0};
static int activeRings[16];
static void *lastStage = 0;
static int lastArea = -1;
static int lastCourse = -1;
static bool coinSavePending = false;

void APFlushCoinSave() {
    if (!configured || !coinSavePending) return;
    SaveFile *file = GetSaveFile();
    if (!file || file->header.current_file != 0 || file->CheckIfWriting()) return;
    // Same native asynchronous save API used by Newer's in-level Palace Dude.
    // A pickup during another write remains queued for the next available tick.
    coinSavePending = false;
    SaveGame(0, false);
}

void APRequestNativeSave() {
    coinSavePending = true;
    APFlushCoinSave();
}

void APInitGameplay() {
    gAPMailbox.reserved[0] = (u32)&events;
    gAPMailbox.reserved[1] = sizeof(events);
    for (int i = 0; i < 16; ++i) activeRings[i] = -1;
}

bool APAllowed(int bit) {
    return !gameplay || (bit >= 0 && bit < 42 && (unlocks[bit >> 5] & (1U << (bit & 31))));
}

void APReadUnlocks() {
    // Client-owned absolute masks at 108/112, commit at 116; native acknowledgement at 120.
    u32 commit = gAPMailbox.spare[2];
    barrier();
    u32 low = gAPMailbox.spare[0], high = gAPMailbox.spare[1];
    barrier();
    if (gameplay && commit && commit == gAPMailbox.spare[2] && !(high & ~1023U)) {
        // Absolute effective state: the client combines AP ownership with local debug overrides.
        unlocks[0] = low;
        unlocks[1] = high;
        APExpansionSync();
        APRefreshSpaceGravity();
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
        if (level.house && (flags & 0x400)) events.bits[(base+5)>>5] |= 1U << ((base+5)&31);
        if (level.flags & 2) for (int coin = 0; coin < 3; ++coin)
            if (flags & (1 << coin)) events.bits[(base + coin) >> 5] |= 1U << ((base + coin) & 31);
        if ((level.flags & 0x10) && (flags & COND_NORMAL)) {
            if (!(events.bits[(base + 3) >> 5] & (1U << ((base + 3) & 31)))) coinSavePending = true;
            events.bits[(base + 3) >> 5] |= 1U << ((base + 3) & 31);
        }
        if ((level.flags & 0x20) && (flags & COND_SECRET)) {
            if (!(events.bits[(base + 4) >> 5] & (1U << ((base + 4) & 31)))) coinSavePending = true;
            events.bits[(base + 4) >> 5] |= 1U << ((base + 4) & 31);
        }
    }
}

extern "C" void APRecordBowserDefeated() {
    if (!APInCourse() || APStartInfo[12] != AP_BOWSER_WORLD || APStartInfo[13] != AP_BOWSER_LEVEL) return;
    APMark(AP_BOWSER_CLEAR_INDEX);
    SaveBlock *save = GetSaveFile()->GetBlock(0);
    if (save && !(save->GetLevelCondition(AP_BOWSER_WORLD, AP_BOWSER_LEVEL) & COND_NORMAL)) {
        save->SetLevelCondition(AP_BOWSER_WORLD, AP_BOWSER_LEVEL, COND_NORMAL);
        APRequestNativeSave();
    }
}

void APRecordHouse() {
    if (!APInCourse()) return;
    for (int i = 0; i < AP_LEVEL_COUNT; ++i)
        if (apLevels[i].house && apLevels[i].world == APStartInfo[12] && apLevels[i].level == APStartInfo[13])
        {
            APMark((APStartInfo[12] * 42 + APStartInfo[13]) * 64 + 5);
            GetSaveFile()->GetBlock(0)->SetLevelCondition(APStartInfo[12], APStartInfo[13], 0x400);
            APRequestNativeSave();
        }
}

extern "C" void APStarCoin(int coin, int player) {
    if (APInCourse() && coin >= 0 && coin < 3 && player >= 0 && player < 4) {
        APMark((APStartInfo[12] * 42 + APStartInfo[13]) * 64 + coin);
        SaveBlock *save = GetSaveFile()->GetBlock(0);
        if (save && !(save->GetLevelCondition(APStartInfo[12], APStartInfo[13]) & (1U << coin))) {
            // Persist only this coin; never invent a course clear or secret exit.
            save->SetLevelCondition(APStartInfo[12], APStartInfo[13], 1U << coin);
            APRequestNativeSave();
        }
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

extern "C" void APRecordYoshiPipe() {
    if (!APInCourse() || !APYoshiHouseEnabled() || APStartInfo[12]!=0 || APStartInfo[13]!=40 || GetAreaNum()!=1) return;
    int room=GetZoneNum();
    if (room>=0 && room<4) {
        int index=40*64+6+room;
        if (!(events.bits[index>>5] & (1U<<(index&31)))) APMark(index);
    }
}

static void APStageTick() {
    APFlushCoinSave();
    if (!configured || !APInCourse()) { APSuspendTrapCamera(); return; }
    int course = APStartInfo[12] * 42 + APStartInfo[13], area = GetAreaNum();
    if (StagePtr != lastStage || area != lastArea || course != lastCourse) {
        APResetDeathLinkActor();
        for (int i = 0; i < 16; ++i) activeRings[i] = -1;
        lastStage = StagePtr; lastArea = area; lastCourse = course;
    }
    APRecordYoshiPipe(); // Own seqlock, before the stage snapshot begins.
    ++gAPMailbox.sequence;
    barrier();
    ++gAPMailbox.heartbeat;
    gAPMailbox.state = 2;
    APReadUnlocks();
    APHandleInbox(true, true);
    APStageExtras();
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

// Generated entry gates restore the original arguments and replay the displaced instruction.
extern "C" void *dAcPy_c__ChangePowerupWithAnimation(void*, int);
extern "C" int daEnItem_c__GetWhetherPlayerCanGetPowerupOrNot(void*);

extern "C" void *APDamagePowerdown(void *player, int power) {
    if (gameplay && APInCourse() && !APAllowed(0) && power == 1) power = 0;
    return dAcPy_c__ChangePowerupWithAnimation(player, power);
}

static int APProgressiveBlockStage(void *item, int bit) {
    int result = daEnItem_c__GetWhetherPlayerCanGetPowerupOrNot(item);
    if (!gameplay || !APInCourse() || APAllowed(0) || !APAllowed(bit) || result != 0) return result;
    int owner = *(int*)((u8*)item + 0xD90);
    void *player = owner >= 0 && owner < 4 ? GetSpecificPlayerActor(owner) : 0;
    if (player && *(u32*)((u8*)player + 0x1090) == 0) return 1;
    return result;
}

extern "C" int APBlockFireStage(void *item) { return APProgressiveBlockStage(item, 1); }
extern "C" int APBlockIceStage(void *item) { return APProgressiveBlockStage(item, 2); }
extern "C" int APBlockPropellerStage(void *item) { return APProgressiveBlockStage(item, 4); }
extern "C" int APBlockPenguinStage(void *item) { return APProgressiveBlockStage(item, 3); }
extern "C" int APBlockHammerStage(void *item) { return APProgressiveBlockStage(item, 7); }

extern "C" dStateBase_c APBaseWalkState, APBaseCrouchState, APMarioCrouchState, APBaseSlipState, APMarioSlipState, APMarioPenguinSlideState;

extern "C" void APFilterPlayerState(void *actor, dStateBase_c **state, u32 *argument) {
    if (!gameplay || !APInCourse() || !actor || !state || !argument || !*state
        || ((fBase_c*)actor)->name != PLAYER) return;
    bool crouch = (*state == &APBaseCrouchState || *state == &APMarioCrouchState);
    bool slide = (*state == &APBaseSlipState || *state == &APMarioSlipState);
    if (*state == &APMarioPenguinSlideState && (!APAllowed(3) || !APAllowed(14))) {
        *state = &APBaseWalkState; *argument = 0;
        return;
    }
    if ((crouch && !APAllowed(13)) || (slide && !APAllowed(14))) {
        // Let the native state manager clean up the previous collision/animation
        // state, including the ground-pound landing's CrouchArg=FROM_OTHER.
        *state = &APBaseWalkState;
        *argument = 0;
        if (slide) *(float*)((u8*)actor + 0x10C) = 0.0f;
    }
}

extern "C" bool APGate(int gate, void *arg) {
    if (gate==112) return !APHiddenWallsLocked() || !APInCourse() || !APCaveMask();
    if (gate == 111) return !gameplay || APAllowed(0); // Growth requires Mushroom; activation/check stays native.
    if (gate == 109) { if (gameplay && arg == GetSpecificPlayerActor(0)) APTrapOnDeath(); APRecordPlayerDeath(arg); return true; }
    if (gate == 254) return true;
    if (gate == 255) { APStageTick(); return true; }
    if (gate == 108) { // Stock selection is a map operation, not a stage action.
        static const int bits[8] = {0, 1, 4, 2, 3, 5, 6, 7};
        int stock = (int)arg;
        return stock < 0 || stock >= 8 || APAllowed(bits[stock]);
    }
    if (!gameplay || !APInCourse()) return true;
    if (gate == 40) return !APObjectLocksEnabled() || APAllowed(40);
    if (gate == 113) return APGate(106, ((ActivePhysics*)arg)->owner);
    if (gate == 114) return !APPlayerIsStatus(arg, 0x33) || APAllowed(11); // Grid/vine shake jump.
    if (gate == 115) return APAllowed(33); // Cannon-pipe contact uses Pipes, never Crouch or Motion Control.
    if (gate == 13 && *(u32*)((u8*)arg+0x1090)==5 && APAllowed(3) && APAllowed(14)) return true;
    if (gate == 18) {
        int profile=((fBase_c*)arg)->name;
        if (profile==EN_JUMPDAI || profile==AC_LIGHT_BLOCK || profile==AC_PROP_BLOCK || profile==ENEMY_ICE)
            return APAllowed(19);
    }
    if (gate == 33 && APYoshiHouseEnabled() && APStartInfo[12]==0 && APStartInfo[13]==40 && GetAreaNum()==0) {
        // Source pipe mouths, confirmed from course1's entrance/object records.
        static const int x[4]={1792,1904,2016,2128}, y[4]={1440,1392,1344,1296}, palace[4]={27,28,25,26};
        Vec &pos=((dStageActor_c*)arg)->pos;
        for (int i=0;i<4;++i) {
            float dx=pos.x-x[i],dy=pos.y+y[i];
            if (dx>=-32 && dx<=48 && dy>=-32 && dy<=48 && !APAllowed(palace[i])) return false;
        }
    }
    if (gate == 100) { // Ground spin and midair spin are independent; propeller uses its own unlock.
        // Native propeller-box detection uses the carried actor ID at 0x2A78.
        // Its own flight belongs to Pickup, not Mario's spin or power-up rights.
        if (APAllowed(19)) {
            u32 heldID = *(u32*)((u8*)arg + 0x2A78);
            fBase_c *held = heldID ? fBase_c::search(heldID) : 0;
            if (held && held->name == AC_PROP_BLOCK) return true;
        }
        if (*(u32*)((u8*)arg + 0x1090) == 4) return APAllowed(4);
        return APAllowed((*(u32*)((u8*)arg + 0x10D4) & 1) ? 11 : 12);
    }
    if (gate == 101) { // Reproduce the tiny native counter setter, clamping unavailable tiers to a single jump.
        if (APAllowed(9) && APAllowed(10)) return true; // Fully owned: execute the untouched native timing/counter routine.
        int &counter = *(int*)((u8*)arg + 0x1564);
        if (!APPlayerIsStatus(arg, 0xAB)) {
            int next = counter + 1;
            if (next > 2 || (next == 1 && !APAllowed(9)) || (next == 2 && !APAllowed(10))) next = 0;
            counter = next;
        }
        return false; // The generated gate returns; do not increment twice.
    }
    if (gate == 103) { // Used only by the flutter test in calcYoshiJump, not by normal Yoshi jumps.
        return APAllowed(23);
    }
    if (gate == 104) { // Record the specific ring when its native activation routine runs.
        if (!APAllowed(35)) return false;
        if (!APInCourse()) return true;
        u32 settings = *(u32*)((u8*)arg + 4);
        int best = -1;
        float distance = 33.0f;
        int event=*((u8*)arg+0x355);
        Vec &pos = *(Vec*)((u8*)arg + 0xAC);
        for (int i = 0; i < AP_RING_COUNT; ++i) {
            const APRing &ring = apRings[i];
            if (ring.world != APStartInfo[12] || ring.level != APStartInfo[13]
                || ring.area != GetAreaNum() || ring.set != (settings & 15)) continue;
            // Event IDs remain stable even if a ring's displayed position moves.
            if (event && ring.event==event) { best=ring.index;break; }
            float dx = pos.x - ring.x, dy = pos.y + ring.y;
            if (dx < 0) dx = -dx;
            if (dy < 0) dy = -dy;
            if (dx + dy < distance) { distance = dx + dy; best = ring.index; }
        }
        if (best>=0) activeRings[settings & 15] = best;
        return true;
    }
    if (gate == 105) { // Called only by the native successful eighth-coin branch.
        if (APAllowed(35)) {
            int set=*(u32*)((u8*)arg+0x668),best=-1,count=0,event=*((u8*)arg+0x355);
            for (int i=0;i<AP_RING_COUNT;++i) {
                const APRing &ring=apRings[i];
                if (ring.world!=APStartInfo[12] || ring.level!=APStartInfo[13]
                    || ring.area!=GetAreaNum() || ring.set!=set) continue;
                ++count;best=ring.index;
                if (event && ring.event>0 && ring.event+1==event) {count=1;break;}
            }
            // Event-spawned groups such as Pyramid Castle need not retain the
            // ring actor. A unique verified group still identifies its check.
            if (count==1) APMark(best);
            else if (set>=0 && set<16) APMark(activeRings[set]);
        }
        return true;
    }
    if (gate == 106) {
        int profile = ((fBase_c*)arg)->name;
        // Keep the coaster and its collision surface, but do not execute its
        // movement/activation until the vehicle item is owned. Old seeds are free.
        if (profile == LINE_TRAIN) return !APExtraInteractablesEnabled() || APAllowed(37);
        if (profile == EN_PSWICH || profile == EN_BLPSWICH) return APAllowed(29);
        if (profile == EN_HNSWICH || profile == EN_BLSWICH || profile == EN_BIG_HNSWICH) return APAllowed(31);
        if (profile == EN_QSWICH || profile == EN_BLQSWICH) return APAllowed(30);
        return true;
    }
    return APAllowed(gate);
}

extern "C" bool APRedRingTouch(void *actor) {
    if (!APGate(104,actor)) return false;
    // Dragonride Firesea's 30 permanent event rings have no red coins. Their
    // successful native contact is the completion, not an eight-coin reward.
    if (gameplay && APInCourse() && actor && APStartInfo[12]==7 && APStartInfo[13]==7) {
        u32 settings=*(u32*)((u8*)actor+4);
        if (settings & 0x10000000) APMark(activeRings[settings & 15]);
    }
    return true;
}

// Unlock only hub access paths, stopping at level and other map-change nodes.
void APOpenWarpPaths(dKPLayer_s *layer, u8 *availability, bool hub) {
    if (!layer || layer->nodeCount > 4096 || layer->pathCount > 8192) return;
    APApplyPathRights(layer, availability);

}
