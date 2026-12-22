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
RED_RINGS = json.loads(pkgutil.get_data(__package__, "data/red_rings.json"))
GAMEPLAY_LOCATIONS = {}
LOCATION_INDEX = {}


def add_location(name, index):
    if name in GAMEPLAY_LOCATIONS or index in LOCATION_INDEX:
        raise ValueError("Duplicate Newer location")
    GAMEPLAY_LOCATIONS[name] = GAMEPLAY_BASE + index
    LOCATION_INDEX[index] = name


for row in LEVELS:
    w, level = row["world_slot"], row["level_slot"]
    prefix = f"{row['display_world']:X} {row['name']}"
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

location_name_to_id.update(GAMEPLAY_LOCATIONS)


class NewerSMBWLocation(Location):
    game = GAME
