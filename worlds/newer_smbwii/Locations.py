from BaseClasses import Location
from .Items import GAME
import json
import pkgutil

LOCATION_BASE = 0x4E531000
location_name_to_id = {f"Diagnostic Check {i}": LOCATION_BASE + i for i in range(1, 17)}
STAR_COIN_BASE = 0x4E532000
# Verified against the supplied v1.30 LevelInfo.bin (worldSlot=0, levelSlot=0).
STAR_COIN_LOCATIONS = {f"1-1 Palm Beach - Star Coin {i}": STAR_COIN_BASE + i for i in range(1, 4)}
location_name_to_id.update(STAR_COIN_LOCATIONS)
GAMEPLAY_BASE = 0x4E540000
LEVELS = json.loads(pkgutil.get_data(__package__, "data/level_catalogue.json"))
BOWSER_LEVEL = next(row for row in LEVELS if row["display_world"] == 8 and row["name"] == "Bowser's Castle")
BOWSER_LOCATION = GAMEPLAY_BASE + (BOWSER_LEVEL["world_slot"] * 42 + BOWSER_LEVEL["level_slot"]) * 64 + 3
BOWSER_LOCATION_NAME = "8-23 Bowser's Castle - Level Clear"
RED_RINGS = json.loads(pkgutil.get_data(__package__, "data/red_rings.json"))
CHECKPOINTS = json.loads(pkgutil.get_data(__package__, "data/checkpoints.json"))
FLAGPOLES = json.loads(pkgutil.get_data(__package__, "data/flagpoles.json"))
ROULETTE_BLOCKS = json.loads(pkgutil.get_data(__package__, "data/roulette_blocks.json"))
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
    prefix = f"{row['display_world']:X}-{row['display_level']} {row['name']}"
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
    if row["flags"] & 0x20:
        add_location(f"{prefix} - Secret Exit", base + 4)
    if row["display_level"] == 38:
        add_location(f"{prefix} - Challenge Complete", base + 5)
    stage_rings = [ring for ring in RED_RINGS if (ring["world"], ring["level"]) == (w, level)]
    for n, ring in enumerate(stage_rings, 1):
        add_location(f"{prefix} - Red Ring {n} (Area {ring['area'] + 1})", ring["index"])
        if (w, level) == (7, 7):
            CHALLENGE_RED_RING_LOCATIONS.add(GAMEPLAY_BASE + ring["index"])

for point in CHECKPOINTS:
    row = next(r for r in LEVELS if (r["world_slot"], r["level_slot"]) == (point["world"], point["level"]))
    add_location(f"{row['display_world']:X}-{row['display_level']} {row['name']} - Checkpoint {point['index'] - 27999} (Area {point['area'] + 1})", point["index"])

for point in FLAGPOLES:
    row = next(r for r in LEVELS if (r['world_slot'], r['level_slot']) == (point['world'], point['level']))
    add_location(f"{row['display_world']:X}-{row['display_level']} {row['name']} - Flagpole Tip", point['index'])


for point in ROULETTE_BLOCKS:
    row = next(r for r in LEVELS if (r['world_slot'], r['level_slot']) == (point['world'], point['level']))
    number = sum(r['index'] <= point['index'] and (r['world'], r['level']) == (point['world'], point['level']) for r in ROULETTE_BLOCKS)
    add_location(f"{row['display_world']:X}-{row['display_level']} {row['name']} - Roulette Block {number} (Area {point['area'] + 1})", point['index'])


def locations_for_slot(slot):
    return {name: code for name, code in GAMEPLAY_LOCATIONS.items()
            if (slot.get("red_ring_sanity", True) and slot.get("challenge_red_ring_sanity", False) if code in CHALLENGE_RED_RING_LOCATIONS else
                (slot.get("red_ring_sanity", True) or " - Red Ring " not in name))
            and (slot.get("checkpoint_sanity", True) or " - Checkpoint " not in name)
            and (slot.get('flagpole_tip_sanity', False) or ' - Flagpole Tip' not in name)
            and (slot.get('roulette_block_sanity', False) or ' - Roulette Block ' not in name)
            and (slot.get("shop_sanity", True) or " - Purchase " not in name)}


location_name_to_id.update(GAMEPLAY_LOCATIONS)


class NewerSMBWLocation(Location):
    game = GAME
