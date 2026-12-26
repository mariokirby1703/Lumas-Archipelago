"""Build combined Newer/AP code in an isolated source copy; never edit release resources."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
import yaml
from gameplay_hooks import generate, location_header, expansion_header

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ("EU_1", "EU_2", "US_1", "US_2", "JP_1", "JP_2", "KR_3", "TW_4")


def main():
    source = ROOT / "vendor/NewerSMBW"
    expected = json.loads((ROOT / "manifests/upstream.lock.json").read_text())["newer"]["commit"]
    actual = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if actual != expected or subprocess.check_output(["git", "-C", str(source), "diff", "--name-only"]):
        raise RuntimeError("The pinned pristine Newer checkout is required.")
    baseline = source / "Kamek/Build_NewerProject"
    if not all((baseline / f"{prefix}{variant}.bin").is_file()
               for prefix in ("System", "DLCode", "DLRelocs") for variant in VARIANTS):
        raise RuntimeError("Run the unmodified baseline build first.")
    implementation = (ROOT / "game_patch/ap_main.cpp").read_bytes()
    assembly, hooks, symbols = generate(ROOT)
    locations = location_header(ROOT)
    expansion = expansion_header(ROOT)
    gameplay_files = ("ap_gameplay.cpp", "ap_gameplay.h", "hooks.json", "ap_expansion.cpp", "ap_shuffle.cpp", "ap_traps.cpp")
    build_id = hashlib.sha256(expected.encode() + implementation + assembly.encode() + locations.encode()
                              + b"".join((ROOT / "game_patch" / name).read_bytes() for name in gameplay_files)
                              + expansion.encode() + Path(__file__).read_bytes()).digest()[:16]
    work = ROOT / "local" / ("ap-build-" + build_id.hex())
    if not work.exists():
        shutil.copytree(source, work, ignore=shutil.ignore_patterns(".git", "NewerASM", "Build_*", "processed", "tmp"))
    kamek = work / "Kamek"
    (kamek / "src/archipelago").mkdir(exist_ok=True)
    (kamek / "src/archipelago/ap_main.cpp").write_bytes(implementation)
    for name in ("ap_gameplay.cpp", "ap_gameplay.h", "ap_expansion.cpp", "ap_shuffle.cpp", "ap_traps.cpp"):
        shutil.copyfile(ROOT / "game_patch" / name, kamek / "src/archipelago" / name)
    (kamek / "src/archipelago/ap_hooks.S").write_text(assembly)
    (kamek / "src/archipelago/ap_locations.h").write_text(locations)
    (kamek / "src/archipelago/ap_expansion_data.h").write_text(expansion)
    header = "#define AP_BUILD_BYTES {" + ",".join(str(value) for value in build_id) + "}\n"
    (kamek / "src/archipelago/ap_build.h").write_text(header)
    credits = (source / 'Kamek/creditsMgr.yaml').read_text()
    if credits.count("target_func: 'AutoScrollInjector'") != 1:
        raise RuntimeError('Native camera centre integration changed')
    (kamek / 'creditsMgr.yaml').write_text(credits.replace("target_func: 'AutoScrollInjector'",'target_func: APHookStableScroll'))
    original = (source / "Kamek/src/koopatlas/core.cpp").read_text()
    marker = "\tif (!canDoStuff()) return true;"
    if original.count(marker) != 1:
        raise RuntimeError("Upstream map execution entry point changed.")
    patched = "extern void APMapTick(bool);\n" + original.replace(marker, marker + "\n\tAPMapTick(mapIsRunning());")
    (kamek / "src/koopatlas/core.cpp").write_text(patched)
    project = (source / "Kamek/NewerProject.yaml").read_text()
    (kamek / "NewerProject.yaml").write_text(project.rstrip() + "\n  - processed/archipelago.yaml\n")
    (kamek / "archipelago.yaml").write_text(yaml.safe_dump(dict(
        source_files=["../src/archipelago/ap_main.cpp", "../src/archipelago/ap_hooks.S"], hooks=hooks), sort_keys=False))
    # Add only documented PAL symbols; makeGame's existing address mapper produces all variants.
    symbols.update(APCaveMask=0x800CD3B0, APForegroundTile=0x80077520)
    symbols.update(APLoopType=0x8042A4E8, APWrapLeft=0x800789A0, APWrapRight=0x80078B40)
    symbols.update(APStartInfo=0x80315E90, APStageFlags=0x8042A4E0, APCollectionCoins=0x803744B0,
                   APPlayerIsStatus=0x80056CF0, APSetTimer=0x800E3A00, APIncCoin=0x80060250,
                   APTrapDrawPriority=0x802577B0, APPlayerInDemo=0x8004DD00, APSetStar=0x80145C90, APEndStar=0x80145D90, APForcedDamage=0x80146310)
    symbols.update(APBaseWalkState=0x8035455C, APBaseCrouchState=0x8035469C, APMarioCrouchState=0x8037602C,
                   APBaseSlipState=0x803546DC, APMarioSlipState=0x803760AC, APMarioPenguinSlideState=0x80376630)
    linker = (source / "Kamek/kamek_pal.x").read_text()
    closing = linker.rfind("}")
    linker = linker[:closing] + "\n" + "".join(f"{name} = 0x{value:08X};\n" for name, value in symbols.items()) + linker[closing:]
    (kamek / "kamek_pal.x").write_text(linker)
    special = (source / 'Kamek/src/levelspecial.cpp').read_text()
    marker_state = 'void MarioStateChanger(void *Mario, dStateBase_c *state, u32 unk) {'
    if special.count(marker_state) != 1:
        raise RuntimeError('Mario state filter integration marker changed')
    (kamek / 'src/levelspecial.cpp').write_text(
        'extern "C" void APFilterPlayerState(void*, struct dStateBase_c**, unsigned int*);\n'
        + special.replace(marker_state, marker_state + '\n\tAPFilterPlayerState(Mario, &state, &unk);'))
    special_path = kamek / 'src/levelspecial.cpp'
    special = special_path.read_text()
    low_gravity = '\t\t\t\t\tMarioDescentRate = -2;\n\t\t\t\t\tMarioJumpArc = 0.5;\n\t\t\t\t\tMiniMarioJumpArc = 0.5;\n\t\t\t\t\tMarioJumpMax = 4.5;'
    if special.count(low_gravity) != 1:
        raise RuntimeError('Space gravity integration marker changed')
    special = special.replace(low_gravity, '\t\t\t\t\tAPSetSpaceGravity(true);')
    special = 'extern \"C\" void APLeaveLevelTraps();\n' + special
    special = special.replace('bool ResetAfterLevel(bool didItWork) {',
        'bool ResetAfterLevel(bool didItWork) {\n\tAPLeaveLevelTraps();\n\tAPSetSpaceGravity(false);')
    special = special.replace('\t\t\t\tMarioDescentRate = -4;',
        '\t\t\t\tAPSetSpaceGravity(false);\n\t\t\t\tMarioDescentRate = -4;')
    special = special.replace('\t\t\t\t\tMarioDescentRate = 0.5;',
        '\t\t\t\t\tAPSetSpaceGravity(false);\n\t\t\t\t\tMarioDescentRate = 0.5;')
    special_path.write_text('extern "C" void APSetSpaceGravity(bool);\n' + special)
    power_asm = (source / 'Kamek/src/poweruphax.S').read_text()
    marker_hammer = '\tbl daEnItem_c__GetWhetherPlayerCanGetPowerupOrNot'
    if power_asm.count(marker_hammer) != 1:
        raise RuntimeError('Progressive hammer item integration marker changed')
    (kamek / 'src/poweruphax.S').write_text('.extern APBlockHammerStage\n' + power_asm.replace(
        marker_hammer, '\tbl APBlockHammerStage'))
    player_path = source / "Kamek/src/koopatlas/player.cpp"
    player_source = player_path.read_text()
    jump_marker = 'dScKoopatlas_c::instance->warpZoneHacks && (currentAnim == jump || currentAnim == jumped)'
    if player_source.count(jump_marker) != 1:
        raise RuntimeError('Native pipe jump depth marker changed')
    player_source = 'extern bool APMapJumpInFront(bool, class dWMPathManager_c*);\n' + player_source.replace(
        jump_marker, 'APMapJumpInFront(dScKoopatlas_c::instance->warpZoneHacks, &dScKoopatlas_c::instance->pathManager) && (currentAnim == jump || currentAnim == jumped)')
    (kamek / "src/koopatlas/player.cpp").write_text(player_source)
    camera_source = (source / "Kamek/src/koopatlas/camera.cpp").read_text()
    marker_camera = '\t} else if (panning) {'
    if camera_source.count(marker_camera) != 1:
        raise RuntimeError('Added pipe camera anchor marker changed')
    camera_source = 'extern "C" bool APAddedPipeCameraPosition(class dWMPathManager_c*, int, float*, float*);\n' + camera_source.replace(
        marker_camera, '\t} else if (APAddedPipeCameraPosition(&dScKoopatlas_c::instance->pathManager, dScKoopatlas_c::instance->currentMapID, &currentX, &currentY)) {\n\t\t// Keep Sky City scenery fixed while using its added cloud-platform pipe.\n' + marker_camera)
    (kamek / "src/koopatlas/camera.cpp").write_text(camera_source)
    music_source = (source / "Kamek/src/music.cpp").read_text()
    music_marker = 'extern "C" u8 after_course_getMusicForZone(u8 realThemeID) {'
    if music_source.count(music_marker) != 1:
        raise RuntimeError('Per-use music integration marker changed')
    music_source = 'extern "C" unsigned int APMusicEpoch();\nextern "C" const char *APMusicForUse(unsigned int,const void*);\n' + music_source.replace(
        music_marker, 'extern "C" u8 after_course_getMusicForZone(u8 realThemeID, const void *zone) {\n'
        '\tstatic const char *lastUse=0;\n\tstatic unsigned int lastEpoch=0;\n\tconst char *use=APMusicForUse(realThemeID,zone);\n'
        '\tif (use) {\n\t\tunsigned int epoch=APMusicEpoch();\n\t\tif (!lastUse || strcmp(lastUse,use) || lastEpoch!=epoch) { Hijackers[0].currentCustomTheme=0;lastUse=use;lastEpoch=epoch; }\n'
        '\t\treturn hijackMusicWithSongName(use,254,true,2,1,0);\n\t}\n\tlastUse=0;')
    (kamek / "src/music.cpp").write_text(music_source)
    # A newly unlocked world can request a track before StrmPlayer has opened
    # its DVD stream. Defer that swap instead of dereferencing a null stream.
    map_music = (source / 'Kamek/src/koopatlas/mapmusic.cpp').read_text()
    stream_marker = '\t\t\tu8 *fileStream = *fileStreamPointer;'
    if map_music.count(stream_marker) != 1:
        raise RuntimeError('Map music stream readiness marker changed')
    map_music = map_music.replace('\t\t\tu8 *player = sound+0x110;',
        '\t\t\tif (!sound) { s_countdownToSwitch=1;return; }\n\t\t\tu8 *player = sound+0x110;')
    map_music = map_music.replace(stream_marker, stream_marker +
        '\n\t\t\tif (!fileStream || !s_adpcmInfoLoader.buffer) { s_countdownToSwitch=1; return; }')
    open_marker = '\t\t\tDVDCancel(fileInfo);'
    map_music = map_music.replace(open_marker,
        '\t\t\ts32 entry=DVDConvertPathToEntrynum(brstmPath);\n'
        '\t\t\tif (entry<0) { s_nextSong=-1;s_countdownToSwitch=-1;return; }\n' + open_marker)
    map_music = map_music.replace('DVDFastOpen(DVDConvertPathToEntrynum(brstmPath), fileInfo)',
                                'DVDFastOpen(entry, fileInfo)')
    (kamek / 'src/koopatlas/mapmusic.cpp').write_text(map_music)
    path_source = (source / "Kamek/src/koopatlas/pathmanager.cpp").read_text()
    marker = '\tSpammyReport("UNLOCKING PATHS: All complete @ %p\\n", in);'
    if path_source.count(marker) != 1:
        raise RuntimeError("Warp path integration marker changed")
    path_source = 'extern void APOpenWarpPaths(struct dKPLayer_s*, unsigned char*, bool);\n' + path_source.replace(
        marker, marker + "\n\tAPOpenWarpPaths(pathLayer, PathAvailabilityData, dScKoopatlas_c::instance->warpZoneHacks);")
    (kamek / "src/koopatlas/pathmanager.cpp").write_text(path_source)
    marker = '\tfinalisePathUnlocks();'
    if path_source.count(marker) != 1:
        raise RuntimeError("Starting world definition marker changed")
    (kamek / "src/koopatlas/pathmanager.cpp").write_text('extern void APFinishSeedMap();\n' + path_source.replace(
        marker, '\tAPFinishSeedMap();\n' + marker))
    header = (source / "Kamek/src/koopatlas/pathmanager.h").read_text().replace("\tprivate:", "\tpublic:")
    (kamek / "src/koopatlas/pathmanager.h").write_text(header)
    mapdata = (source / "Kamek/src/koopatlas/mapdata.cpp").read_text()
    marker = 'bool dKPNode_s::isUnlocked() {'
    if mapdata.count(marker) != 1:
        raise RuntimeError("Seed starting-node availability marker changed")
    (kamek / "src/koopatlas/mapdata.cpp").write_text('extern \"C\" int APNodeAvailability(struct dKPNode_s*);\n' + mapdata.replace(
        marker, marker + '\n\tint apAvailability = APNodeAvailability(this);\n\tif (apAvailability >= 0) return apAvailability != 0;'))
    mapdata_path = kamek / "src/koopatlas/mapdata.cpp"
    mapdata = mapdata_path.read_text()
    marker_shuffle = "\t// before we finish here, create the Node Extra classes"
    if mapdata.count(marker_shuffle) != 1:
        raise RuntimeError("Map shuffle fixup marker changed")
    mapdata_path.write_text('extern void APShuffleMap(struct dKPLayer_s*, unsigned char*);\n' + mapdata.replace(
        marker_shuffle, '\tAPShuffleMap(pathLayer, data->unlockData);\n' + marker_shuffle))
    path_source = (kamek / "src/koopatlas/pathmanager.cpp").read_text()
    marker_origin = "\t\tenteredLevel = dLevelInfo_c::s_info.searchBySlot(w, l);"
    if path_source.count(marker_origin) != 1:
        raise RuntimeError("Level origin marker changed")
    path_source = 'extern bool APLevelShuffleEnabled();\nextern void APRememberLevelOrigin(int,int);\n' + path_source.replace(
        marker_origin, '\t\tAPRememberLevelOrigin(dScKoopatlas_c::instance->currentMapID, pathLayer->findNodeID(currentNode));\n' + marker_origin)
    # Native fortress/airship auto-walking uses content IDs and hard-coded
    # directions. Neither matches shuffled slots, and AP route items must remain
    # authoritative even without shuffle. Disable both native entry points.
    path_source = path_source.replace('afterFortressMode = ((wm->settings & 0x20000) != 0);',
        'afterFortressMode = !APUseWorldAccess() && ((wm->settings & 0x20000) != 0);')
    marker_auto_walk = 'if (shouldRequestSave && !checkedForMoveAfterEndLevel) {'
    marker_movement = 'void dWMPathManager_c::startMovementTo(dKPPath_s *path) {'
    if path_source.count(marker_auto_walk) != 1 or path_source.count(marker_movement) != 1:
        raise RuntimeError('Native post-clear movement integration marker changed')
    path_source = path_source.replace(marker_auto_walk,
        'if (shouldRequestSave && !checkedForMoveAfterEndLevel && !APUseWorldAccess()) {')
    path_source = path_source.replace(marker_movement,
        marker_movement + '\n\tif (!path) return; // A shuffled slot may have no exit in the native direction.')
    marker_hub = '\t\t\t\tif (wzHack) {'
    if path_source.count(marker_hub) != 1:
        raise RuntimeError('Hub world-label integration marker changed')
    path_source = 'extern bool APUseWorldAccess();\n' + path_source.replace(
        marker_hub, '\t\t\t\tif (APUseWorldAccess()) wzHack = false;\n' + marker_hub)
    (kamek / "src/koopatlas/pathmanager.cpp").write_text(path_source)
    hud = (source / "Kamek/src/koopatlas/hud.cpp").read_text()
    marker_number = 'getNewerLevelNumberString(infEntry->displayWorld, infEntry->displayLevel, levelNumber);'
    if hud.count(marker_number) != 1:
        raise RuntimeError("Shuffled HUD number marker changed")
    hud = '#include "koopatlas/core.h"\nextern dLevelInfo_c::entry_s *APPhysicalLevelEntry(dLevelInfo_c::entry_s*);\n' + hud.replace(
        marker_number, 'dLevelInfo_c::entry_s *physicalEntry = APPhysicalLevelEntry(infEntry);\n\tgetNewerLevelNumberString(physicalEntry->displayWorld, physicalEntry->displayLevel, levelNumber);')
    (kamek / "src/koopatlas/hud.cpp").write_text(hud)
    camera = (kamek / 'src/koopatlas/camera.cpp').read_text()
    camera = camera.replace('currentX = 2040.0f;', 'currentX = APExtendedHub() ? 2400.0f : 2040.0f;')
    camera = camera.replace('zoomLevel = 3.4f;', 'zoomLevel = APExtendedHub() ? 6.0f : 3.4f;')
    (kamek / 'src/koopatlas/camera.cpp').write_text('extern bool APExtendedHub();\n' + camera)
    core = (kamek / "src/koopatlas/core.cpp").read_text()
    marker = '\treturn wm->mapListLoader.load("/Maps/List.txt");'
    if core.count(marker) != 1:
        raise RuntimeError("Map initialization marker changed")
    (kamek / "src/koopatlas/core.cpp").write_text('extern bool APInitSeedMap(void*);\n' + core.replace(
        marker, '\tif (!APInitSeedMap(ptr)) return false;\n' + marker))
    newer = (source / "Kamek/src/newer.cpp").read_text()
    marker = "int getUnspentStarCoinCount() {"
    (kamek / "src/newer.cpp").write_text('extern int APShopCurrency();\n' + newer.replace(
        marker, marker + "\n\tint apCash = APShopCurrency(); if (apCash >= 0) return apCash;"))
    shop = (source / "Kamek/src/koopatlas/shop.cpp").read_text()
    marker = "\tcoinsRemaining = cost;"
    if shop.count(marker) != 1:
        raise RuntimeError("Shop integration marker changed")
    (kamek / "src/koopatlas/shop.cpp").write_text('extern void APRecordShop(int, int);\n' + shop.replace(
        marker, "\tAPRecordShop(shopKind, item);\n" + marker))
    shop = (kamek / "src/koopatlas/shop.cpp").read_text()
    shop = ('extern bool APShopMode();\nextern bool APShopCanBuy(int,int);\n' + shop.replace(
        'void dWMShop_c::buyItem(int item) {', 'void dWMShop_c::buyItem(int item) {\n\tif (!APShopCanBuy(shopKind, item)) { MapSoundPlayer(SoundRelatedClass, SE_SYS_INVALID, 1); return; }'))
    shop = shop.replace("\tcoinsRemaining = cost;", "\tcoinsRemaining = cost;\n\tif (APShopMode()) { state.setState(&StateID_CoinCountdown); HideSelectCursor(SelectCursorPointer, 0); return; }")
    shop = shop.replace("save->spentStarCoins++;", "if (!APShopMode()) save->spentStarCoins++;")
    (kamek / "src/koopatlas/shop.cpp").write_text(shop)
    bowser = (source / "Kamek/src/bossCaptainBowser.cpp").read_text()
    marker = 'void daCaptainBowser::beginState_Outro() {'
    if bowser.count(marker) != 1:
        raise RuntimeError("Final Bowser defeat integration marker changed")
    (kamek / "src/bossCaptainBowser.cpp").write_text('extern "C" void APRecordBowserDefeated();\n' + bowser.replace(
        marker, marker + '\n\tAPRecordBowserDefeated();'))
    challenge = (source / "Kamek/src/challengeStar.cpp").read_text()
    marker = "\tif (GlobalStarsCollected == 0) {"
    if challenge.count(marker) != 1:
        raise RuntimeError("Challenge integration marker changed")
    (kamek / "src/challengeStar.cpp").write_text('extern void APRecordHouse();\n' + challenge.replace(
        marker, marker + "\n\t\tAPRecordHouse();"))
    music_house = (source / 'Kamek/src/bonusRoom.cpp').read_text()
    marker_win = 'void dSingAlong::beginState_Win() {'
    if music_house.count(marker_win) != 1: raise RuntimeError('Music house completion integration changed')
    (kamek / 'src/bonusRoom.cpp').write_text('extern void APRecordHouse();\n' + music_house.replace(marker_win,marker_win+'\n\tAPRecordHouse();'))
    glue = (source / "Kamek/src/sceneGlue.cpp").read_text()
    marker = 'extern "C" void EnterOpeningLevel() {'
    if glue.count(marker) != 1:
        raise RuntimeError("Opening integration marker changed")
    start = glue.index(marker)
    end = glue.index("\n}", start) + 2
    glue = ('extern "C" void APSkipOpening();\n' + glue[:start]
            + 'extern "C" void EnterOpeningLevel() { APSkipOpening(); }' + glue[end:])
    (kamek / "src/sceneGlue.cpp").write_text(glue)
    debug_draw = (source / "Kamek/src/apDebug.cpp").read_text()
    marker = 'int APDebugDraw() {'
    if debug_draw.count(marker) != 1:
        raise RuntimeError("Stage overlay integration marker changed")
    (kamek / "src/apDebug.cpp").write_text('extern "C" void APDrawTrapOverlay();\n' + debug_draw.replace(
        marker, marker + '\n\tAPDrawTrapOverlay();'))
    # Automatic save prompts become persistent queued saves. Keep unrelated
    # quit/continue confirmation windows intact.
    core_path = kamek / "src/koopatlas/core.cpp"
    core = core_path.read_text()
    core = 'extern "C" bool APSkipSavePrompt();\nextern "C" void APRefreshAllMapMarkers();\n' + core
    for marker in ('void dScKoopatlas_c::showSaveWindow() {', 'void dScKoopatlas_c::executeState_SaveOpen() {',
                   'void dScKoopatlas_c::executeState_QuickSaveOpen() {'):
        if core.count(marker) != 1: raise RuntimeError('Save prompt integration changed')
        action = 'if (APSkipSavePrompt()) { state.setState(&StateID_Normal); hud->unhideAll(); return; }'
        core = core.replace(marker, marker + '\n\t' + action)
    core = core.replace('wm->pathManager.setup();', 'wm->pathManager.setup();\n\tAPRefreshAllMapMarkers();')
    core_path.write_text(core)
    path_file = kamek / "src/koopatlas/pathmanager.cpp"
    body = path_file.read_text()
    marker = 'SaveBlock *save = GetSaveFile()->GetBlock(-1);'
    # First occurrence belongs to path-manager setup, before unlock conditions.
    body = body.replace(marker, marker + '\n\tAPRestoreLevelFacts(save);\n\tAPCourseReturned(LastPowerupStoreType == BEAT_LEVEL && LastLevelPlayed[0] < 0x80);', 1)
    path_file.write_text('extern "C" void APRestoreLevelFacts(struct SaveBlock*);\nextern "C" void APCourseReturned(bool);\n' + body)
    log_path = ROOT / "local/combined-build.log"
    with log_path.open("w") as log:
        result = subprocess.run([sys.executable, "makeGame.py", "NewerProject.yaml"], cwd=kamek,
                                stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        print(log_path.read_text(errors="replace")[-6000:])
        raise SystemExit(result.returncode)
    unresolved = [line for line in log_path.read_text(errors="replace").splitlines()
                  if "points to 0:" in line and "UNKNOWN NAME" not in line]
    if unresolved:
        raise RuntimeError("Unresolved named game-code symbols: " + "\n".join(unresolved))
    output = kamek / "Build_NewerProject"
    binary_names = [f"{prefix}{variant}.bin" for prefix in ("System", "DLCode", "DLRelocs") for variant in VARIANTS]
    manifest = {"protocol_version": 1, "build_id": build_id.hex(), "upstream_commit": expected,
                # Schema 2 defaults still expose the same 788 checks. The extra
                # thirty rings are opt-in, so existing 0.3.0 seeds retain identity.
                "compatible_seed_builds": ["c04039f70531744d05849dbcd305c0bc", "16a41e834810efa049e0e3e2ee7c694e", "9e58880d0fb52b4b8743548952e7972e", "a0a0bc10b385e52e6489562b4e8ae9d4", "0821cd3aae25e696449150778c356639", "82a59f3e5b7be1305d2a206f5dd240cd", "927ebbf32f69eba81e0f4e9380398a03", "fb3e7dd8867ae6dc903999003d0e138e", "a4958a5a0009611052d3c14258fd30a8", "caa7a4adbdc1abab00e3dafb2e551746", "ea2c9595250aae7a6e743a700f78bfa2", "5390126fe1b2084031829606ccebdad1", "3fad2397019aa8a12c21f4849568ec32", "7abe249c51dcb90125ad359e50a60d2d", "2a005bfb0799d1dd714de447149195a8", "fdb9c061e868a18ba670a001873a8496", "22e5514a2c50cc643af7c20abbd677e5", "8c2d57f23303effc6cbdca9db3247b9a", "56ebab77730cdc2aa64ba9e3f82a4aee", "e97132a8d23f7803258587615c5b69c5", "802ee176885bc070ea25ede618b9d710", "c46e6ea7a04c539a27dd711e72471d75", "3da8031fa6171be4bfb4cf30b14c9553", "d11b2f9261138471ed05e9a441e08619", "3c84dc32ac19a2a7ad24ff9bd77d13ca",
                                           "bcf989a3a1a73c556d55c262ad997667", "58acb31d8f47b7d3e974a5666ee4193a", "b874777364a56653efa5ad789398b77a", "14ec8da253b9d009eef5d26e5b0b0b73", "597136e9599dd7a9695b1bebf25324ec", "af2d6221b6cd277c57693e6f4790531d", "afb669b46e9d37fd1fd72a7d38acc869", "984c1dff6f514c7522358dc790ac6686"],
                "compatible_native_builds": ["597136e9599dd7a9695b1bebf25324ec", "af2d6221b6cd277c57693e6f4790531d", "afb669b46e9d37fd1fd72a7d38acc869", "984c1dff6f514c7522358dc790ac6686"],
                "native_unlock_widths": {"984c1dff6f514c7522358dc790ac6686": 42},
                "status": "experimental; compiled, not Dolphin validated", "files": {
                    name: hashlib.sha256((output / name).read_bytes()).hexdigest() for name in binary_names}}
    bundle = ROOT / "game_patch/newer_ap_code.zip"
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as archive:
        contents = {name: (output / name).read_bytes() for name in binary_names}
        contents["LICENSE-Newer.txt"] = (source / "LICENSE").read_bytes()
        contents["manifest.json"] = json.dumps(manifest, indent=2).encode()
        for name, data in sorted(contents.items()):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data/game_build.json").write_text(json.dumps(manifest, indent=2) + "\n")
    shutil.copyfile(source / "LICENSE", ROOT / "game_patch/LICENSE-Newer.txt")
    print(f"Compiled combined Newer/AP code: {build_id.hex()}, {len(binary_names)} binaries")


if __name__ == "__main__":
    main()
