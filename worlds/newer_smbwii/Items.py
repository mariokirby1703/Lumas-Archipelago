from BaseClasses import Item
import json
import pkgutil

GAME = "Newer Super Mario Bros. Wii"
ITEM_ID = 0x4E530001
EXTRA_LIFE_ID = 0x4E530002


class NewerSMBWItem(Item):
    game = GAME


item_name_to_id = {"Diagnostic Receipt": ITEM_ID, "1-Up": EXTRA_LIFE_ID}
UNLOCKS = {name: code for name, code in
           json.loads(pkgutil.get_data(__package__, "data/unlocks.json")).items()}
UNLOCK_BITS = {code: bit for bit, code in enumerate(UNLOCKS.values())}
item_name_to_id.update(UNLOCKS)


def unlock_mask(items):
    mask = 0
    for item in items:
        code = item.item if hasattr(item, "item") else item
        if code in UNLOCK_BITS:
            mask |= 1 << UNLOCK_BITS[code]
    return mask

COINS_ID = 0x4E530003
POWERUP_ID = 0x4E530004
STAR_COIN_ID = 0x4E530005
EXTRA_HIT_ID = 0x4E530006
INVENTORY_POWERUP_ID = 0x4E530007
TRAPS = {"Time Attack Trap": 0x4E530010, "Inverse Controls Trap": 0x4E530011, "Short Trap": 0x4E530012,
         "Iceblock Trap": 0x4E530013, "Fast Timer Trap": 0x4E530014,
         "Darkness Trap": 0x4E530015, "Earthquake Trap": 0x4E530016, "Autoscroller Trap": 0x4E530017}
TRAP_OPTIONS = {name: name.lower().replace(" ", "_") + "_frequency" for name in TRAPS}
# IDs follow Newer's eight stock-menu slots, not the player transformation IDs.
INVENTORY_ITEMS = {"Inventory " + name: 0x4E530020 + slot for slot, name in enumerate(
    ("Super Mushroom", "Fire Flower", "Propeller Mushroom", "Ice Flower",
     "Penguin Suit", "Mini Mushroom", "Star", "Hammer Suit"))}
FILLER_WEIGHTS = {"Coins": 98, "1-Up": 50, "Extra Hit": 10, "Random Power-up": 2,
                  "Inventory Power-up": 40}
CONSUMABLE_IDS = {EXTRA_LIFE_ID, COINS_ID, POWERUP_ID, EXTRA_HIT_ID, INVENTORY_POWERUP_ID, *TRAPS.values(), *INVENTORY_ITEMS.values()}
MAP_ITEMS = {EXTRA_LIFE_ID, COINS_ID, INVENTORY_POWERUP_ID, *INVENTORY_ITEMS.values()}
MAP_DATA = json.loads(pkgutil.get_data(__package__, "data/map_catalogue.json"))
BASE_PATH_ITEMS = {row["name"]: 0x4E550000 + bit for bit, row in enumerate(MAP_DATA["rights"])}
REGULAR_PATHS = json.loads(pkgutil.get_data(__package__, "data/regular_paths.json"))
REGULAR_PATH_ITEMS = {row['name']: 0x4E560000 + index for index, row in enumerate(REGULAR_PATHS)}
PATH_ITEMS = {**BASE_PATH_ITEMS, **REGULAR_PATH_ITEMS}
PATH_BITS = {code: bit for bit, code in enumerate(PATH_ITEMS.values())}
# Old patches used 282 individual segment-group IDs. Keep their transport bits
# readable without exposing obsolete items in new worlds or the item creator.
LEGACY_REGULAR_PATHS = json.loads(pkgutil.get_data(__package__, "data/legacy_regular_paths.json"))
PATH_BITS.update({0x4E560000+i: len(BASE_PATH_ITEMS)+i for i in range(len(LEGACY_REGULAR_PATHS))})
# Append beyond every legacy transport bit; never shift an existing item.
YOSHI_PATH_NAME = '1-1 to 1-Yoshi Path'
YOSHI_PATH_ID = 0x4E550100
PATH_ITEMS[YOSHI_PATH_NAME] = YOSHI_PATH_ID
BASE_PATH_ITEMS[YOSHI_PATH_NAME] = YOSHI_PATH_ID
PATH_BITS[YOSHI_PATH_ID] = 323
PATH_BIT_COUNT = max(PATH_BITS.values()) + 1
BONUS_TOWER_PATHS = {row['name']: REGULAR_PATH_ITEMS[row['name']] for row in REGULAR_PATHS
                    if tuple(row['source']) in ((9,4), (9,9), (9,14))}
BASE_PATH_ITEMS.update(BONUS_TOWER_PATHS)
BONUS_TOWER_BITS = {17, *(PATH_BITS[code] for code in BONUS_TOWER_PATHS.values())}
item_name_to_id.update({"Coins": COINS_ID, "Random Power-up": POWERUP_ID, "Star Coin": STAR_COIN_ID, "Extra Hit": EXTRA_HIT_ID,
                        "Inventory Power-up": INVENTORY_POWERUP_ID,
                        **TRAPS, **PATH_ITEMS, **INVENTORY_ITEMS})

# Keep old world/path IDs readable by existing patches. New progressive items
# expand to those same absolute transport bits, never shifting saved rights.
PROGRESSIVE_WORLDS = {}
WORLD_ACCESS_ITEMS = {}
for bit, row in enumerate(MAP_DATA['rights']):
    if row['kind'] != 'world':
        continue
    number = row['world']
    if number <= 8:
        name = 'Progressive ' + row['name']
        stages = (bit, *(i for i, tower in enumerate(MAP_DATA['rights'])
                        if tower['kind'] == 'tower' and tower['world'] == number - 1))
        PROGRESSIVE_WORLDS[name] = stages
        item_name_to_id[name] = 0x4E570000 + number
        WORLD_ACCESS_ITEMS[number] = name
    else:
        WORLD_ACCESS_ITEMS[number] = row['name']
PROGRESSIVE_CODES = {item_name_to_id[name]: stages for name, stages in PROGRESSIVE_WORLDS.items()}


def progression_snapshot(items):
    paths = stars = 0
    progressive = {}
    for item in items:
        code = item.item if hasattr(item, "item") else item
        if code in PATH_BITS:
            paths |= 1 << PATH_BITS[code]
        if code == STAR_COIN_ID:
            stars += 1
        if code in PROGRESSIVE_CODES:
            count = progressive.get(code, 0)
            stages = PROGRESSIVE_CODES[code]
            if count < len(stages):
                paths |= 1 << stages[count]
            progressive[code] = count + 1
    return paths, stars
