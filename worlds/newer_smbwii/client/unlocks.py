"""Exact local debug-command names and aliases; never send synthetic AP items."""
import shlex

from ..Items import UNLOCKS, UNLOCK_BITS, PATH_ITEMS, PATH_BITS, PATH_BIT_COUNT, MAP_DATA, PROGRESSIVE_WORLDS


def normalize(value):
    return " ".join(value.casefold().replace("_", " ").replace("-", " ").split())


ALIASES = {
    "mushroom": "Super Mushroom", "pilz": "Super Mushroom", "normaler pilz": "Super Mushroom",
    "fire": "Fire Flower", "feuerblume": "Fire Flower", "ice": "Ice Flower", "eisblume": "Ice Flower",
    "penguin": "Penguin Suit", "pinguinanzug": "Penguin Suit", "propeller": "Propeller Mushroom",
    "minipilz": "Mini Mushroom", "mini": "Mini Mushroom", "star": "Super Star", "stern": "Super Star",
    "hammer": "Hammer Suit", "hammeranzug": "Hammer Suit", "rennen": "Run",
    "doppelsprung": "Double Jump", "dreifachsprung": "Triple Jump", "spinjump": "Ground Spin",
    "mid air spin": "Midair Spin", "groundpound": "Ground Pound", "klettern": "Climb",
    "wandsprung": "Wall Jump", "swing": "Swing", "swimming": "Swim", "schwimmen": "Swim",
    "vine climb": "Climb", "vine swing": "Swing",
    "flutter": "Yoshi Flutter", "tongue": "Yoshi Tongue", "p switch": "P-Switch",
    "! switch": "!-Switch", "? switch": "?-Switch", "checkpoint": "Checkpoints",
    "door": "Doors", "pipe": "Pipes", "red ring": "Red Rings",
    "hidden wall": "Hidden Walls", "versteckte w?nde": "Hidden Walls",
    "spine coaster": "Bone Coaster", "screen transition": "Screen Transitions",
    "cloud": "Lakitu Cloud", "lakitu": "Lakitu Cloud", "motion": "Motion Control", "tilt": "Motion Control",
}
NAMES = {}
for name, code in UNLOCKS.items():
    NAMES[normalize(name)] = NAMES[normalize(name + " Unlock")] = code
for alias, name in ALIASES.items():
    NAMES[normalize(alias)] = UNLOCKS[name]


def parse_unlocks(text):
    text = " ".join(shlex.split(text))
    if normalize(text) in ("all", "alles"):
        return (1 << len(UNLOCKS)) - 1, "all unlocks"
    code = NAMES.get(normalize(text))
    if code is None:
        raise ValueError("Unknown unlock. Use /unlocks for names; e.g. /give Run or /remove Super Mushroom.")
    return 1 << UNLOCK_BITS[code], next(name for name, value in UNLOCKS.items() if value == code)


ABILITY_BUNDLES = {
    "powerups": sum(1 << i for i in range(8)),
    "movements": sum(1 << i for i in (*range(8, 25), 36)),
    "interactables": sum(1 << i for i in (*range(25, 32), 35, 37, 40, 41)),
    "entrances": sum(1 << i for i in (32, 33, 38, 39)),
    "switches": sum(1 << i for i in range(25, 32)),
    "yoshi abilities": sum(1 << i for i in range(22, 25)),
}
WORLD_MASK = sum(1 << i for i, row in enumerate(MAP_DATA["rights"]) if row["kind"] == "world")
PATH_NAMES = {normalize(name): 1 << PATH_BITS[code] for name, code in PATH_ITEMS.items()}
PATH_NAMES.update({normalize(name): sum(1 << bit for bit in stages) for name, stages in PROGRESSIVE_WORLDS.items()})
# Keep previous short progressive names usable in local debug commands.
PATH_NAMES.update({normalize(name.removesuffix(' Travel Pass')): sum(1 << bit for bit in stages)
                   for name, stages in PROGRESSIVE_WORLDS.items()})
for bit, row in enumerate(MAP_DATA["rights"]):
    if row["kind"] == "world":
        number = str(row["world"]) if row["world"] <= 9 else chr(ord("A") + row["world"] - 10)
        for alias in (f"world {number}", f"world {number} access"):
            PATH_NAMES[normalize(alias)] = 1 << bit


def parse_overrides(text):
    """Return ability mask, path/world mask and label for local commands."""
    key = normalize(text.strip().strip('"'))
    aliases = {"power ups": "powerups", "powerup": "powerups", "movement": "movements",
               "abilities": "movements", "world": "worlds", "path": "paths", "entrance": "entrances"}
    key = aliases.get(key, key)
    if key in ABILITY_BUNDLES:
        return ABILITY_BUNDLES[key], 0, key
    if key in ("all", "alles"):
        return (1 << len(UNLOCKS)) - 1, (1 << PATH_BIT_COUNT) - 1, "all unlocks and routes"
    if key == "worlds":
        return 0, WORLD_MASK, "all worlds"
    if key == "paths":
        return 0, ((1 << PATH_BIT_COUNT) - 1) & ~WORLD_MASK, "all paths"
    if key in PATH_NAMES:
        return 0, PATH_NAMES[key], text.strip()
    mask, label = parse_unlocks(text)
    return mask, 0, label


POWERUP_FORMS = {"small": 0, "mushroom": 1, "fire": 2, "mini": 3,
                 "propeller": 4, "penguin": 5, "ice": 6, "hammer": 7, "star": 8}


def parse_powerup(text):
    key = normalize(text)
    if key not in POWERUP_FORMS:
        raise ValueError("Use /set " + ", ".join(POWERUP_FORMS))
    return POWERUP_FORMS[key]
