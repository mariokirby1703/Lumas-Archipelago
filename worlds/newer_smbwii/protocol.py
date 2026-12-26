"""The versioned, big-endian mailbox owned by the combined Kamek module."""
import hashlib
import json
import pkgutil
import struct

MAGIC = b"NSMWAP01"
SIZE = 128
INBOX_OFFSET = 96


def resource_bytes(name):
    data = pkgutil.get_data(__package__, name)
    if data is None:
        raise RuntimeError(f"Missing Newer AP resource: {name}")
    return data


def build_id():
    return bytes.fromhex(json.loads(resource_bytes("data/game_build.json"))["build_id"])


def compatible_seed_builds():
    data = json.loads(resource_bytes("data/game_build.json"))
    return {data["build_id"], *data.get("compatible_seed_builds", [])}


def seed_digest(seed):
    return hashlib.sha256(seed.encode("utf-8")).digest()[:16]


def config_bytes(manifest):
    return (struct.pack(">8sII16sI16s", b"NSMWAPC1", 1, 64,
                        seed_digest(manifest["slot_data"]["seed_name"]), manifest["player"], build_id())
            + struct.pack(">III", int(manifest["slot_data"].get("gameplay_unlocks", 0)), 0, 0))


def decode_snapshot(data, manifest):
    if len(data) != SIZE or data[:8] != MAGIC or struct.unpack_from(">II", data, 8) != (1, SIZE):
        raise ValueError("Waiting for the matching Newer AP game patch.")
    metadata = json.loads(resource_bytes('data/game_build.json'))
    native_builds = metadata.get('compatible_native_builds', [])
    accepted = {build_id(), *(bytes.fromhex(value) for value in native_builds)}
    if bytes(data[16:32]) not in accepted or data[32:48] != seed_digest(manifest["slot_data"]["seed_name"]):
        raise ValueError("Incorrect game build or seed. Launch this seed's game descriptor.")
    slot, sequence, heartbeat, state, save_slot, checked, applied, error, high, low = struct.unpack_from(">10I", data, 48)
    if slot != manifest["player"]:
        raise ValueError("Incorrect player slot.")
    if sequence & 1:
        raise ValueError("Game snapshot changed while reading; retrying.")
    if checked & ~7 or state not in (0, 1, 2):
        raise ValueError("Invalid game mailbox state.")
    return {"sequence": sequence, "heartbeat": heartbeat, "state": state, "save_slot": save_slot,
            "checked": checked, "applied": applied, "error": error, "session": f"{high:08x}{low:08x}",
            "events_address": struct.unpack_from(">I", data, 88)[0],
            "events_size": struct.unpack_from(">I", data, 92)[0],
            "unlock_commit": struct.unpack_from(">I", data, 116)[0],
            "unlock_ack": struct.unpack_from(">I", data, 120)[0],
            "unlock_ready": struct.unpack_from(">I", data, 124)[0],
            "unlock_width": 42 if bytes(data[16:32]) == build_id() else metadata.get('native_unlock_widths',{}).get(bytes(data[16:32]).hex(),40)}


EVENT_SIZE = 4168  # legacy version 3
EXTENDED_EVENT_SIZE = 4296  # version 4, append-only path masks
DEBUG_EVENT_SIZE = 4312  # version 5, append-only local power-up command/ack
EXTRA_PATH_WORDS = 16


def path_locks_enabled(slot):
    # Old seed patches keep their explicit internal flag. New YAML uses one choice.
    return slot.get('world_progression', 0) == 2 or bool(slot.get('lock_all_paths', False))


def settings_bytes(manifest):
    from .Items import MAP_DATA
    slot = manifest["slot_data"]
    flags = sum(int(slot.get(name, False)) << bit for bit, name in enumerate(
        ("checkpoint_sanity", "shop_sanity", "path_unlocks", "world_access", "death_link", "flagpole_tip_sanity", "level_shuffle", "roulette_block_sanity")))
    flags |= int(slot.get('world_progression', 0) == 1) << 8
    flags |= int(slot.get('secret_exit_flagpoles', False)) << 9
    flags |= int(slot.get('extended_hub', False)) << 10
    flags |= int(slot.get('space_gravity_lock', False)) << 11
    flags |= int(path_locks_enabled(slot)) << 12
    flags |= int(slot.get('path_layout', 1) >= 2) << 13
    flags |= int(slot.get('extra_interactables', False)) << 14
    flags |= int(slot.get('hidden_walls', False)) << 15
    flags |= int(slot.get('yoshi_house', False)) << 17
    flags |= int(slot.get('object_locks', False)) << 18
    flags |= int(slot.get('bonus_tower_paths', False)) << 19
    flags |= int(slot.get('music_shuffle', False)) << 16
    start = MAP_DATA["starts"][slot.get("starting_world", 1) - 1]
    mask, paths = slot.get("always_unlocked", 0), slot.get("default_paths", 0)
    return struct.pack(">8s14I", b"APSET001", 1, 64, flags, start["world"], start["map"], start["node"],
                       mask & 0xFFFFFFFF, mask >> 32, paths & 0xFFFFFFFF, paths >> 32,
                       slot.get("inverse_controls_duration", 30) * 60, slot.get("darkness_duration", 60) * 60,
                       slot.get("earthquake_duration", 30) * 60, slot.get("autoscroller_duration", 180) * 60)


def level_mapping_bytes(manifest):
    from .shuffle import validate_mapping, SLOT_COUNT
    mapping=validate_mapping(manifest['slot_data'].get('level_mapping',list(range(SLOT_COUNT))),
                             allow_legacy_finale=not manifest['slot_data'].get('finale_fixed',False))
    return struct.pack('>8sII420H',b'APLVL001',1,856,*mapping)
