"""Exact local debug-command names and aliases; never send synthetic AP items."""
import shlex

from ..Items import UNLOCKS, UNLOCK_BITS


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
