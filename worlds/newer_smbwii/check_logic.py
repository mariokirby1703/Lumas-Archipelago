"""Reviewed sheet requirements, keyed by stable content location IDs.

Unreviewed checks retain world access only during logic development. Power-up
source notes are metadata, never grants or substitutes for received abilities.
"""
import json
import pkgutil
import re

from .Items import UNLOCKS

DATA = json.loads(pkgutil.get_data(__package__, "data/check_logic.json"))
ALIASES = {"Pipe": "Pipes", "Propeller": "Propeller Mushroom", "Mini": "Mini Mushroom",
           "Ice": "Ice Flower", "Penguin": "Penguin Suit", "Slide": "Slope Slide",
           "Hidden Wall": "Hidden Walls"}
BIG_FORMS = ("Super Mushroom", "Fire Flower", "Ice Flower", "Penguin Suit",
             "Propeller Mushroom", "Hammer Suit")


def compile_requirement(expression):
    routes = []
    for alternative in re.split(r"\s+or\s+", expression.strip(), flags=re.IGNORECASE):
        terms = []
        for token in re.split(r"\s*\+\s*", alternative):
            token = ALIASES.get(token, token)
            coins = re.fullmatch(r"(\d+) Star Coins?", token)
            if coins:
                terms.append(("Star Coin", int(coins[1])))
            elif token == "Big":
                terms.append((BIG_FORMS, 1))
            elif token == "None":
                continue
            elif token in UNLOCKS:
                terms.append((token, 1))
            else:
                raise ValueError(f"Unknown reviewed check requirement: {token!r}")
        routes.append(tuple(terms))
    return tuple(routes)


REQUIREMENTS = {int(address): compile_requirement(text) for address, text in DATA["checks"].items()}


def check_rule(world, routes):
    free = {name for bit, name in enumerate(UNLOCKS) if world.default_unlocks & (1 << bit)}

    def owns(state, item, count):
        if isinstance(item, tuple):
            return any(owns(state, form, 1) for form in item)
        return item in free or state.has(item, world.player, count)

    return lambda state: any(all(owns(state, item, count) for item, count in route) for route in routes)
