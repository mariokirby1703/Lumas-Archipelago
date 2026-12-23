"""Course identity stays stable; map slots receive a seed-specific permutation."""
import json
from .protocol import resource_bytes
from .Locations import LEVELS, CHECKPOINTS, FLAGPOLES, ROULETTE_BLOCKS, GAMEPLAY_BASE
POOL = tuple(json.loads(resource_bytes('data/shuffle_levels.json')))
SLOT_COUNT = 420
LEVEL_BY_SLOT = {r['world_slot']*42+r['level_slot']:r for r in LEVELS if r['level_slot']<42}

def make_mapping(rng, enabled):
    mapping = list(range(SLOT_COUNT))
    if enabled:
        targets = list(POOL); rng.shuffle(targets)
        for source,target in zip(POOL,targets): mapping[source]=target
    return mapping

def validate_mapping(mapping):
    if not isinstance(mapping,list) or len(mapping)!=SLOT_COUNT or any(type(x) is not int for x in mapping):
        raise ValueError('Invalid level shuffle table')
    if sorted(mapping)!=list(range(SLOT_COUNT)) or any(mapping[i]!=i for i in range(SLOT_COUNT) if i not in POOL):
        raise ValueError('Invalid level shuffle permutation/fixed course')
    return mapping

def label(slot):
    row=LEVEL_BY_SLOT[slot]
    return f"{row['display_world']:X}-{row['display_level']} {row['name']}"

def course_for_location(code):
    index=code-GAMEPLAY_BASE
    if 0<=index<28000: return index//64
    for row in [*CHECKPOINTS,*FLAGPOLES,*ROULETTE_BLOCKS]:
        if row['index']==index:return row['world']*42+row['level']
    return None
