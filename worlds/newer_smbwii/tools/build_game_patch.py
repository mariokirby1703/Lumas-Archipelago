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
    gameplay_files = ("ap_gameplay.cpp", "ap_gameplay.h", "hooks.json", "ap_expansion.cpp")
    build_id = hashlib.sha256(expected.encode() + implementation + assembly.encode() + locations.encode()
                              + b"".join((ROOT / "game_patch" / name).read_bytes() for name in gameplay_files)
                              + expansion.encode() + Path(__file__).read_bytes()).digest()[:16]
    work = ROOT / "local" / ("ap-build-" + build_id.hex())
    if not work.exists():
        shutil.copytree(source, work, ignore=shutil.ignore_patterns(".git", "NewerASM", "Build_*", "processed", "tmp"))
    kamek = work / "Kamek"
    (kamek / "src/archipelago").mkdir(exist_ok=True)
    (kamek / "src/archipelago/ap_main.cpp").write_bytes(implementation)
    for name in ("ap_gameplay.cpp", "ap_gameplay.h", "ap_expansion.cpp"):
        shutil.copyfile(ROOT / "game_patch" / name, kamek / "src/archipelago" / name)
    (kamek / "src/archipelago/ap_hooks.S").write_text(assembly)
    (kamek / "src/archipelago/ap_locations.h").write_text(locations)
    (kamek / "src/archipelago/ap_expansion_data.h").write_text(expansion)
    header = "#define AP_BUILD_BYTES {" + ",".join(str(value) for value in build_id) + "}\n"
    (kamek / "src/archipelago/ap_build.h").write_text(header)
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
    symbols.update(APStartInfo=0x80315E90, APStageFlags=0x8042A4E0, APCollectionCoins=0x803744B0,
                   APPlayerIsStatus=0x80056CF0, APSetTimer=0x800E3A00, APIncCoin=0x80060250,
                   APSetStar=0x80145C90, APEndStar=0x80145D90, APForcedDamage=0x80146310)
    linker = (source / "Kamek/kamek_pal.x").read_text()
    closing = linker.rfind("}")
    linker = linker[:closing] + "\n" + "".join(f"{name} = 0x{value:08X};\n" for name, value in symbols.items()) + linker[closing:]
    (kamek / "kamek_pal.x").write_text(linker)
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
    glue = (source / "Kamek/src/sceneGlue.cpp").read_text()
    marker = 'extern "C" void EnterOpeningLevel() {'
    if glue.count(marker) != 1:
        raise RuntimeError("Opening integration marker changed")
    start = glue.index(marker)
    end = glue.index("\n}", start) + 2
    glue = ('extern "C" void APSkipOpening();\n' + glue[:start]
            + 'extern "C" void EnterOpeningLevel() { APSkipOpening(); }' + glue[end:])
    (kamek / "src/sceneGlue.cpp").write_text(glue)
    log_path = ROOT / "local/combined-build.log"
    with log_path.open("w") as log:
        result = subprocess.run([sys.executable, "makeGame.py", "NewerProject.yaml"], cwd=kamek,
                                stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        print(log_path.read_text(errors="replace")[-6000:])
        raise SystemExit(result.returncode)
    output = kamek / "Build_NewerProject"
    binary_names = [f"{prefix}{variant}.bin" for prefix in ("System", "DLCode", "DLRelocs") for variant in VARIANTS]
    manifest = {"protocol_version": 1, "build_id": build_id.hex(), "upstream_commit": expected,
                # Schema 2 defaults still expose the same 788 checks. The extra
                # thirty rings are opt-in, so existing 0.3.0 seeds retain identity.
                "compatible_seed_builds": ["d11b2f9261138471ed05e9a441e08619", "3c84dc32ac19a2a7ad24ff9bd77d13ca",
                                           "bcf989a3a1a73c556d55c262ad997667"],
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
