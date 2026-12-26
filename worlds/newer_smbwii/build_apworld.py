"""Build a deterministic, allowlisted development APWorld; exclude all local assets."""
import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
DOCS = ("setup", "newer_smbwii", "build", "architecture", "memory_protocol", "riivolution", "save_system",
        "level_data", "worldmap_logic", "options", "testing", "compatibility", "roadmap", "shop_sanity",
        "troubleshooting", "feature_matrix", "reference_options", "licenses", "workspace_report", "toolchain_setup",
        "prototype_status", "gameplay_testing", "local_commands", "expansion", "todo_2026_12", "map_progression", "apstar_assets")
FILES = ("__init__.py", "Items.py", "Locations.py", "Options.py", "Regions.py", "Rules.py", "check_logic.py", "data/check_logic.json", "map_logic.py", "data/map_logic.json", "data/bonus_path_rules.json", "Patch.py", "Installer.py",
         "protocol.py", "music.py", "stage_archive.py", "shuffle.py", "names.py", "map_patch.py", "requirements.txt", "components.py", "archipelago.json", "README.md",
         "client/__init__.py", "client/client.py", "client/gui.py", "client/memory.py", "client/journal.py", "client/pickups.py",
         "client/unlocks.py",
         "data/game_build.json", "data/newer130_files.json", "game_patch/newer_ap_code.zip",
         "data/extended_hub.json", "data/open_dependencies.json", "data/regular_paths.json", "data/regular_path_rules.json", "data/legacy_regular_paths.json", "data/roulette_blocks.json", "data/flagpoles.json", "data/legacy_flagpoles.json", "data/shuffle_levels.json", "data/checkpoints.json", "data/map_catalogue.json", "data/music_catalogue.json", "data/unlocks.json", "data/level_catalogue.json", "data/red_rings.json",
         "game_patch/ap_shuffle.cpp", "game_patch/ap_traps.cpp", "game_patch/ap_expansion.cpp", "game_patch/ap_gameplay.cpp", "game_patch/ap_gameplay.h", "game_patch/hooks.json",
         "game_patch/ap_main.cpp", "game_patch/LICENSE-Newer.txt",
         "game_patch/README.md", "manifests/upstream.lock.json", "manifests/compatibility.json", "manifests/toolchain.lock.json",
         "examples/NewerSMBW_Gameplay.yaml",
         *(f"docs/{name}.md" for name in DOCS))


def build(output):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(FILES):
            info = zipfile.ZipInfo(f"newer_smbwii/{name}", (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, (ROOT / name).read_bytes())
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/newer_smbwii.apworld")
    build(parser.parse_args().output)
