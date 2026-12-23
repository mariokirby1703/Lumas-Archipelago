"""Small seed-only AP container. Never contains disc resources or item placements."""
import json
from pathlib import Path
import zipfile

from .Items import GAME

MAX_MANIFEST = 65536  # optional route-item names plus the full course permutation


def validate_manifest(data):
    if not isinstance(data, dict) or data.get("game") != GAME or data.get("format_version") != 1:
        raise ValueError("Unsupported Newer AP seed container.")
    slot = data.get("slot_data")
    if not isinstance(slot, dict) or slot.get("mode") not in ("diagnostic", "star_coins", "gameplay"):
        raise ValueError("Unsupported Newer seed mode.")
    protocol = 0 if slot["mode"] == "diagnostic" else 1
    if type(slot.get("protocol_version")) is not int or slot["protocol_version"] != protocol:
        raise ValueError("Unsupported Newer game protocol.")
    if protocol:
        from .protocol import compatible_seed_builds
        from .Locations import locations_for_slot
        expected_count = len(locations_for_slot(slot)) if slot["mode"] == "gameplay" else 3
        if (slot.get("game_build") not in compatible_seed_builds() or slot.get("native_save_slot") != 0
                or slot.get("diagnostic_checks") != expected_count):
            raise ValueError("This seed requires a different Newer AP build. Install the matching APWorld.")
        if slot["mode"] == "gameplay" and (slot.get("gameplay_unlocks") != 1 or slot.get("location_schema") != 2):
            raise ValueError("Unsupported gameplay location schema.")
        if slot["mode"] == "gameplay":
            if slot.get("level_shuffle") and "level_mapping" not in slot:
                raise ValueError("Missing level shuffle table.")
            if "level_mapping" in slot:
                from .shuffle import validate_mapping
                validate_mapping(slot["level_mapping"], allow_legacy_finale=not slot.get('finale_fixed', False))
            for name in ("always_unlocked", "default_paths"):
                value = slot.get(name, 0)
                from .Items import UNLOCKS, PATH_ITEMS
                width = len(UNLOCKS) if name == 'always_unlocked' else min(64, len(PATH_ITEMS))
                if type(value) is not int or value < 0 or value >> width:
                    raise ValueError(f"Invalid {name} mask.")
            for name, low, high, default in (("starting_world", 1, 14, 1),
                                              ("path_layout", 1, 2, 1),
                                              ("inverse_controls_duration", 5, 600, 30), ("darkness_duration", 5, 600, 60),
                                              ("earthquake_duration", 5, 600, 30), ("autoscroller_duration", 5, 600, 180)):
                value = slot.get(name, default)
                if type(value) is not int or not low <= value <= high:
                    raise ValueError(f"Invalid {name}.")
    if type(data.get("player")) is not int or not 1 <= data["player"] <= 65535 or slot.get("player") != data["player"]:
        raise ValueError("Invalid player slot.")
    if type(slot.get("diagnostic_checks")) is not int or not 1 <= slot["diagnostic_checks"] <= 32768:
        raise ValueError("Invalid diagnostic check count.")
    if slot["mode"] == "diagnostic" and slot["diagnostic_checks"] > 16:
        raise ValueError("Invalid diagnostic check count.")
    for value in (data.get("player_name"), slot.get("seed_name")):
        if not isinstance(value, str) or not value or len(value) > 256:
            raise ValueError("Missing or invalid seed/player name.")
    return data


def write_patch(path: Path, slot_data: dict, player_name: str):
    data = validate_manifest({"game": GAME, "format_version": 1, "version": 7, "compatible_version": 7,
                              "patch_file_ending": ".apnewersmbw", "server": "", "procedure": "custom",
                              "player": slot_data["player"],
                              "player_name": player_name, "slot_data": slot_data})
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("archipelago.json", json.dumps(data, ensure_ascii=False))


def read_patch(path):
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) != 1 or entries[0].filename != "archipelago.json" or entries[0].file_size > MAX_MANIFEST:
            raise ValueError("Invalid seed container contents (expected one small archipelago.json).")
        return validate_manifest(json.loads(archive.read(entries[0])))
