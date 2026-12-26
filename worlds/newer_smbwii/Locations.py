from BaseClasses import Location
from .Items import GAME
import json
import pkgutil
from collections import Counter
from .names import course_label

LOCATION_BASE = 0x4E531000
location_name_to_id = {f"Diagnostic Check {i}": LOCATION_BASE + i for i in range(1, 17)}
STAR_COIN_BASE = 0x4E532000
# Verified against the supplied v1.30 LevelInfo.bin (worldSlot=0, levelSlot=0).
STAR_COIN_LOCATIONS = {f"1-1 Palm Beach - Star Coin {i}": STAR_COIN_BASE + i for i in range(1, 4)}
location_name_to_id.update(STAR_COIN_LOCATIONS)
GAMEPLAY_BASE = 0x4E540000
SHOP_COSTS = (1, 2, 2, 3, 5, 8)
# The old extracted catalogue listed an unused World 9 shop. Retain its IDs
# for old patches, but omit it from new seeds without renumbering Fallmart.
UNUSED_SHOP_LOCATIONS = {GAMEPLAY_BASE + 30000 + 8 * 6 + n for n in range(6)}
LEVELS = json.loads(pkgutil.get_data(__package__, "data/level_catalogue.json"))
BOWSER_LEVEL = next(row for row in LEVELS if row["display_world"] == 8 and row["name"] == "Bowser's Keep")
BOWSER_LOCATION = GAMEPLAY_BASE + (BOWSER_LEVEL["world_slot"] * 42 + BOWSER_LEVEL["level_slot"]) * 64 + 3
BOWSER_LOCATION_NAME = course_label(BOWSER_LEVEL) + ' - Level Clear'
RED_RINGS = json.loads(pkgutil.get_data(__package__, "data/red_rings.json"))
CHECKPOINTS = json.loads(pkgutil.get_data(__package__, "data/checkpoints.json"))
FLAGPOLES = json.loads(pkgutil.get_data(__package__, "data/flagpoles.json"))
LEGACY_FLAGPOLES = json.loads(pkgutil.get_data(__package__, "data/legacy_flagpoles.json"))
ROULETTE_BLOCKS = json.loads(pkgutil.get_data(__package__, "data/roulette_blocks.json"))
# Palm Beach's roulette is in an unused room: its only incoming main-course
# pipe is exit-only. Preserve the old ID for old patches, exclude it in new seeds.
UNREACHABLE_ROULETTE = {GAMEPLAY_BASE + 31000}
CHECKPOINT_COUNTS = Counter((p['world'],p['level']) for p in CHECKPOINTS)
ROULETTE_COUNTS = Counter((p['world'],p['level']) for p in ROULETTE_BLOCKS)
SECRET_POLE_COURSES = {(p['world'], p['level']) for p in FLAGPOLES if 'secret_index' in p}
LEGACY_SECRET_POLE_COURSES = {(p['world'], p['level']) for p in LEGACY_FLAGPOLES if 'secret_index' in p}
LEGACY_SECRET_ONLY_TIPS = {GAMEPLAY_BASE + p['index'] for p in LEGACY_FLAGPOLES if all(q['secret'] for q in p['poles'])}
EXTRACTED_SECRET_EXITS = {GAMEPLAY_BASE + (r['world_slot']*42+r['level_slot'])*64+4 for r in LEVELS
                          if (r['world_slot'], r['level_slot']) in LEGACY_SECRET_POLE_COURSES and not r['flags'] & 32}
VALID_POLE_INDICES = {p['index'] for p in FLAGPOLES} | {p['secret_index'] for p in FLAGPOLES if 'secret_index' in p}
RETIRED_GOAL_CHECKS = EXTRACTED_SECRET_EXITS | {
    GAMEPLAY_BASE + index for p in LEGACY_FLAGPOLES for index in (p['index'], p.get('secret_index', p['index']))
    if index not in VALID_POLE_INDICES}
GAMEPLAY_LOCATIONS = {}
LOCATION_INDEX = {}
CHALLENGE_RED_RING_LOCATIONS = set()


def add_location(name, index):
    if name in GAMEPLAY_LOCATIONS or index in LOCATION_INDEX:
        raise ValueError("Duplicate Newer location")
    GAMEPLAY_LOCATIONS[name] = GAMEPLAY_BASE + index
    LOCATION_INDEX[index] = name


for row in LEVELS:
    w, level = row["world_slot"], row["level_slot"]
    prefix = course_label(row)
    if level == 98:
        for purchase in range(6):
            add_location(f"{prefix} - Purchase {purchase + 1}", 30000 + w * 6 + purchase)
        continue
    base = (w * 42 + level) * 64
    if row["flags"] & 2:
        for coin in range(3):
            add_location(f"{prefix} - Star Coin {coin + 1}", base + coin)
    if row["flags"] & 0x10:
        add_location(f"{prefix} - Level Clear", base + 3)
    if row["flags"] & 0x20 or (w, level) in LEGACY_SECRET_POLE_COURSES:
        add_location(f"{prefix} - Secret Exit", base + 4)
    if row["display_level"] == 38:
        add_location(f"{prefix} - Challenge Complete", base + 5)
    if (w, level) == (0, 40):
        for n, colour in enumerate(('Yellow', 'Green', 'Red', 'Blue')):
            add_location(f"{prefix} - {colour} Pipe", base + 6 + n)
    if row["display_level"] == 36:
        add_location(f"{prefix} - Music House Complete", base + 5)
    stage_rings = [ring for ring in RED_RINGS if (ring["world"], ring["level"]) == (w, level)]
    for n, ring in enumerate(stage_rings, 1):
        suffix = f" {ring.get('number', n)}" if len(stage_rings)>1 else ''
        add_location(f"{prefix} - Red Ring{suffix}", ring["index"])
        if (w, level) == (7, 7):
            CHALLENGE_RED_RING_LOCATIONS.add(GAMEPLAY_BASE + ring["index"])

for point in CHECKPOINTS:
    row = next(r for r in LEVELS if (r["world_slot"], r["level_slot"]) == (point["world"], point["level"]))
    number = sum(r['index'] <= point['index'] and (r['world'], r['level']) == (point['world'], point['level']) for r in CHECKPOINTS)
    suffix = f" {number}" if CHECKPOINT_COUNTS[point['world'],point['level']]>1 else ''
    add_location(f"{course_label(row)} - Checkpoint{suffix}", point["index"])

for point in LEGACY_FLAGPOLES:
    row = next(r for r in LEVELS if (r['world_slot'], r['level_slot']) == (point['world'], point['level']))
    add_location(f"{course_label(row)} - Flagpole Tip", point['index'])
    if 'secret_index' in point:
        add_location(f"{course_label(row)} - Secret Exit Flagpole Tip", point['secret_index'])


for point in ROULETTE_BLOCKS:
    row = next(r for r in LEVELS if (r['world_slot'], r['level_slot']) == (point['world'], point['level']))
    number = sum(r['index'] <= point['index'] and (r['world'], r['level']) == (point['world'], point['level']) for r in ROULETTE_BLOCKS)
    suffix = f" {number}" if ROULETTE_COUNTS[point['world'],point['level']]>1 else ''
    add_location(f"{course_label(row)} - Roulette Block{suffix}", point['index'])


def locations_for_slot(slot):
    return {name: code for name, code in GAMEPLAY_LOCATIONS.items()
            if (not slot.get('verified_goal_checks', False) or code not in RETIRED_GOAL_CHECKS)
            and (slot.get("red_ring_sanity", True) and slot.get("challenge_red_ring_sanity", False) if code in CHALLENGE_RED_RING_LOCATIONS else
                (slot.get("red_ring_sanity", True) or " - Red Ring" not in name))
            and (slot.get("checkpoint_sanity", True) or " - Checkpoint" not in name)
            and (slot.get('flagpole_tip_sanity', False) or 'Flagpole Tip' not in name)
            and (slot.get('secret_exit_flagpoles', False) or ' - Secret Exit Flagpole Tip' not in name)
            and (not slot.get('secret_exit_flagpoles', False) or code not in LEGACY_SECRET_ONLY_TIPS)
            and (slot.get('secret_exit_flagpoles', False) or code not in EXTRACTED_SECRET_EXITS)
            and (slot.get('roulette_block_sanity', False) or ' - Roulette Block' not in name)
            and (not slot.get('reachable_roulette', False) or code not in UNREACHABLE_ROULETTE)
            and (slot.get('yoshi_house_pipe_sanity', False) or ' House - ' not in name or not name.endswith(' Pipe'))
            and (slot.get('challenge_house_sanity', True) or ' - Challenge Complete' not in name)
            and (slot.get('music_house_sanity', False) or ' - Music House Complete' not in name)
            and (slot.get("shop_sanity", True) or " - Purchase " not in name)
            and (not slot.get('real_shops', False) or code not in UNUSED_SHOP_LOCATIONS)}


location_name_to_id.update(GAMEPLAY_LOCATIONS)


class NewerSMBWLocation(Location):
    game = GAME
