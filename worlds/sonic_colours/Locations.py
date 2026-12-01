from dataclasses import dataclass
from BaseClasses import Location
from .world_constants import BASE_ID, GAME, STAGES, WISPS, RANKS, BY_MISSION, GAME_LAND_EMERALD_COLOURS
from .capsules import CAPSULES


class SonicColoursLocation(Location):
    game = GAME


@dataclass(frozen=True)
class LocationData:
    code: int
    mission: str
    kind: str
    index: int = 0
    instance_key: str = ''


LOCATION_TABLE = {}
for stage_index, stage in enumerate(STAGES):
    mission, name = stage['mission_id'], stage['name']
    base = BASE_ID + 1000 + stage_index * 32
    LOCATION_TABLE[f'{name} - Clear'] = LocationData(base, mission, 'clear')
    if stage['normal']:
        for ring in range(1, 6):
            LOCATION_TABLE[f'{name} - Red Ring {ring}'] = LocationData(base + ring, mission, 'ring', ring)
        LOCATION_TABLE[f'{name} - All 5 Red Rings'] = LocationData(base + 6, mission, 'rings')
    if stage['rank_candidate']:
        for rank, label in enumerate(RANKS):
            LOCATION_TABLE[f'{name} - {label} Rank'] = LocationData(base + 8 + rank, mission, 'rank', rank)
    if stage['zone_index'] >= 7 and stage['slot'] == 3:
        land = stage['zone_index'] - 6
        LOCATION_TABLE[f'{GAME_LAND_EMERALD_COLOURS[land-1]} Chaos Emerald'] = LocationData(base + 16, mission, 'emerald', land)
# Native discovery table at PAL 80720B98, queried by 80228B30.
DISCOVERY_STAGES = {1:(0,3), 2:(1,1), 3:(1,3), 4:(2,1), 5:(2,5), 6:(3,1), 7:(5,1)}
for i, wisp in enumerate(WISPS):
    mission = next((s['mission_id'] for s in STAGES if (s['zone_index'],s['slot']) == DISCOVERY_STAGES.get(i)), '')
    LOCATION_TABLE[f'{wisp} Discovery'] = LocationData(BASE_ID + 4000 + i, mission, 'wisp', i)
for capsule in CAPSULES.values():
    if capsule.name:
        if capsule.name in LOCATION_TABLE:
            raise ValueError('capsule display identity collision: ' + capsule.name)
        LOCATION_TABLE[capsule.name] = LocationData(capsule.code, capsule.mission, 'capsule', instance_key=capsule.key)

from .medals import MEDALS
for medal in MEDALS:
    LOCATION_TABLE[medal['location_name']] = LocationData(medal['code'], medal['mission_id'], 'medal', medal['index'])


from .oneups import ONEUPS
for oneup in ONEUPS.values():
    LOCATION_TABLE[oneup['location_name']] = LocationData(oneup['code'], oneup['mission_id'], 'one_up', instance_key=oneup['key'])


from .checkpoints import CHECKPOINTS
for checkpoint in CHECKPOINTS.values():
    LOCATION_TABLE[checkpoint['name']] = LocationData(checkpoint['code'], checkpoint['mission'], 'checkpoint', instance_key=checkpoint['key'])

def enabled(data, options, respect_game_land=True):
    if data.kind == 'checkpoint':
        return bool(getattr(options,'checkpoint_checks',False) and (BY_MISSION[data.mission]['zone_index'] < 7 or options.game_land_checks))
    if data.kind == 'one_up':
        return bool(getattr(options,'one_up_sanity',False))
    if data.kind == 'medal':
        return bool(options.eggman_heart_sanity and (options.game_land_checks or not respect_game_land))
    if data.kind == 'clear':
        return BY_MISSION[data.mission]['zone_index'] < 7 or bool(options.game_land_checks)
    if data.kind == 'ring':
        return options.red_ring_checks.value == 1
    if data.kind == 'rings':
        return options.red_ring_checks.value == 2
    if data.kind == 'rank':
        if data.mission == 'stg720':
            return False  # Ending escape has no ordinary rank results screen.
        return RANKS[data.index] in options.rank_checks.value
    if data.kind == 'emerald':
        return bool(options.chaos_emerald_checks and (options.game_land_checks or not respect_game_land))
    if data.kind == 'capsule':
        capsule = CAPSULES[data.instance_key]
        return capsule.eligible and bool(options.wisp_capsules)
    # White Boost has no native colour-unlock flag/event in the PAL accessor.
    # Keep its stable catalog ID, but don't generate an unreportable location.
    return data.index != 0 and bool(options.wisp_discovery_checks)
