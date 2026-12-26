// Map slots are permuted; the launched courses keep their original native identities.
static u16 apCourseMap[420];
static bool courseMapReady = false;
static dDvdLoader_c courseMapLoader;
static int originMap = -1, originNode = -1;
static bool awaitingCourseReturn = false;
static u32 musicEpoch = 0;
extern "C" u32 APMusicEpoch() { return musicEpoch; }
extern "C" void APCourseReturned(bool cleared) {
    if (!gameplay || !awaitingCourseReturn) return;
    awaitingCourseReturn = false;
    ++musicEpoch; // Reinstall stream aliases after a death/clear, even on the same checkpoint/course.
    if (cleared) {
        bool ownSequence = !(gAPMailbox.sequence & 1);
        if (ownSequence) ++gAPMailbox.sequence;
        barrier();
        APResetLevelTraps();
        SaveFile *file = GetSaveFile();
        SaveBlock *save = file ? file->GetBlock(0) : 0;
        if (save) APObserveSave(save);
        barrier();
        if (ownSequence) ++gAPMailbox.sequence;
        APRequestNativeSave();
    }
}
bool APLevelShuffleEnabled() { return gameplay && (apSettings.flags & 64); }

int APMappedCourse(int course) {
    return courseMapReady && course >= 0 && course < 420 ? apCourseMap[course] : course;
}

void APRememberLevelOrigin(int map, int node) {
    if (gameplay) awaitingCourseReturn = true;
    if (gameplay && (apSettings.flags & 64)) { originMap = map; originNode = node; }
}

bool APPrepareLevelShuffle(void *worldMap) {
    if (!courseMapReady) {
        for (int i = 0; i < 420; ++i) apCourseMap[i] = i;
        if (apSettings.flags & 64) {
            u8 *data = (u8*)courseMapLoader.load("/NewerRes/APLevels.bin");
            if (!data) return false;
            // dDvdLoader reports the DVD transfer length rounded to 32 bytes.
            // The format's logical size remains 856; accept its 864-byte transfer too.
            if ((courseMapLoader.size != 856 && courseMapLoader.size != 864)
                || strncmp((char*)data, "APLVL001", 8) || ((u32*)data)[2] != 1 || ((u32*)data)[3] != 856) {
                gAPMailbox.error = 5; return false;
            }
            bool seen[420]; for (int i = 0; i < 420; ++i) seen[i] = false;
            for (int i = 0; i < 420; ++i) {
                u16 value = ((u16*)(data + 16))[i];
                if (value >= 420 || seen[value]) { gAPMailbox.error = 5; return false; }
                seen[value] = true; apCourseMap[i] = value;
            }
        }
        courseMapReady = true;
    }
    dScKoopatlas_c *wm = (dScKoopatlas_c*)worldMap;
    if ((apSettings.flags & 64) && originMap >= 0) {
        SaveFile *file = GetSaveFile();
        if (!file || file->CheckIfWriting()) return false;
        if (!wm->isAfter8Castle && !wm->isEndingScene) {
            SaveBlock *save = file->GetBlock(0);
            save->current_world = originMap; save->current_path_node = originNode;
            wm->currentMapID = originMap;
            wm->isAfterKamekCutscene = false;
            wm->settings &= ~0x40000000U;
        }
        originMap = originNode = -1;
    }
    return true;
}

static u8 *APShuffleCondition(u8 *data, int depth) {
    if (depth > 32) return data;
    u8 *control = data++;
    int kind = *control >> 6;
    if (kind == 1) {
        int content = APMappedCourse((*control & 15) * 42 + *data);
        *control = (*control & 0xF0) | (content / 42);
        *data++ = content % 42;
    } else if (kind >= 2) {
        for (int i = 0; i < (*control & 63) + 1; ++i) data = APShuffleCondition(data, depth + 1);
    } else if ((*control & 63) < 4) data += 2;
    return data;
}

void APShuffleMap(dKPLayer_s *layer, u8 *conditions) {
    APInvalidateMapReachability();
    if (!gameplay || !(apSettings.flags & 64) || !courseMapReady || !layer) return;
    // The hub's world-selection markers are not course entrances.
    if (dScKoopatlas_c::instance && dScKoopatlas_c::instance->currentMapID == 13) return;
    for (int i = 0; i < layer->nodeCount; ++i) {
        dKPNode_s *node = layer->nodes[i];
        if (node->type != dKPNode_s::LEVEL || !node->levelNumber[0] || !node->levelNumber[1] || node->levelNumber[1] > 42) continue;
        int content = APMappedCourse((node->levelNumber[0] - 1) * 42 + node->levelNumber[1] - 1);
        node->levelNumber[0] = content / 42 + 1; node->levelNumber[1] = content % 42 + 1;
        dLevelInfo_c::entry_s *entry = dLevelInfo_c::s_info.searchBySlot(content / 42, content % 42);
        if (entry) node->hasSecret = (entry->flags & 0x20) != 0;
    }
    if (conditions) {
        u8 *data = conditions;
        for (int count = 0; *data && count < 4096; ++count) {
            data = APShuffleCondition(data, 0);
            int paths = *data++; data += paths * 2;
        }
    }
}


dLevelInfo_c::entry_s *APPhysicalLevelEntry(dLevelInfo_c::entry_s *entry) {
    if (!entry || !gameplay || !(apSettings.flags & 64) || !courseMapReady) return entry;
    int content = entry->worldSlot * 42 + entry->levelSlot;
    for (int i = 0; i < 420; ++i) if (apCourseMap[i] == content) {
        dLevelInfo_c::entry_s *physical = dLevelInfo_c::s_info.searchBySlot(i / 42, i % 42);
        return physical ? physical : entry;
    }
    return entry;
}
