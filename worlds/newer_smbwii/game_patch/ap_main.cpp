// Newer SMBW Archipelago prototype. Native game actions run on the Koopatlas thread.
// Newer engine declarations and the map execution entry point are from the pinned cw source.
#include <game.h>
#include "archipelago/ap_build.h"
#include "archipelago/ap_gameplay.h"

extern "C" unsigned long long OSGetTime();

struct APMailbox {
    u8 magic[8];
    u32 protocol, size;
    u8 build[16], seed[16];
    u32 slot, sequence, heartbeat, state, saveSlot, checked, applied, error;
    u32 sessionHigh, sessionLow, reserved[2];
    u32 commit, inboxIndex, inboxItem, spare[5];
};
typedef char APSizeCheck[(sizeof(APMailbox) == 128) ? 1 : -1];
typedef char APInboxOffsetCheck[(offsetof(APMailbox, commit) == 96) ? 1 : -1];

// The dynamically linked object owns this memory; no guessed fixed RAM reservation.
volatile APMailbox gAPMailbox = {{'N','S','M','W','A','P','0','1'}, 1, 128};
static dDvdLoader_c configLoader;
static bool configured = false;
static bool gameplay = false;
static u32 handledCommit = 0;
static const u8 buildIdentity[16] = AP_BUILD_BYTES;

static void barrier() { asm { sync } }

bool APEnsureConfigured() {
    if (!configured) {
        u8 *config = (u8*)configLoader.load("/NewerRes/APConfig.bin");
        if (!config) return false;
        if (configLoader.size != 64 || strncmp((const char*)config, "NSMWAPC1", 8) != 0
            || ((u32*)config)[2] != 1 || ((u32*)config)[3] != 64) {
            gAPMailbox.error = 1;
            return false;
        }
        for (int i = 0; i < 16; ++i) {
            if (config[36+i] != buildIdentity[i]) { gAPMailbox.error = 2; return false; }
            gAPMailbox.build[i] = buildIdentity[i];
            gAPMailbox.seed[i] = config[16+i];
        }
        gAPMailbox.slot = ((u32*)config)[8];
        gameplay = ((u32*)config)[13] == 1;
        unsigned long long session = OSGetTime();
        gAPMailbox.sessionHigh = (u32)(session >> 32);
        gAPMailbox.sessionLow = (u32)session;
        configured = true;
        APInitGameplay();
    }
    return true;
}

void APMapTick(bool canApplyItems) {
    APLeaveLevelTraps();
    if (!APEnsureConfigured()) return;
    APFlushCoinSave();
    ++gAPMailbox.sequence;
    barrier();
    ++gAPMailbox.heartbeat;
    APReadUnlocks();
    gAPMailbox.state = 0;
    SaveFile *file = GetSaveFile();
    if (file) {
        gAPMailbox.saveSlot = file->header.current_file;
        // This first prototype binds the seed to native save slot 1 only.
        if (file->header.current_file == 0 && !file->CheckIfWriting()) {
            SaveBlock *save = file->GetBlock(0);
            if (save) {
                APObserveSave(save);
                gAPMailbox.state = canApplyItems ? 1 : 0;
                // Palm Beach is worldSlot 0, levelSlot 0 in verified LevelInfo.bin.
                // Commit checks from the game's saved flags, never synthetic pickups.
                gAPMailbox.checked |= save->GetLevelCondition(0, 0) & 7;
                APHandleInbox(canApplyItems, false);
                if (canApplyItems) APRefreshMapRights();
            }
        }
    }
    barrier();
    ++gAPMailbox.sequence;
}

#include "archipelago/ap_gameplay.cpp"

#include "archipelago/ap_expansion.cpp"
#include "archipelago/ap_shuffle.cpp"
