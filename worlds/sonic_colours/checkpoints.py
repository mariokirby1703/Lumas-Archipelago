from .world_constants import BASE_ID, BY_MISSION, WORLDS, load_data


def _load():
    rows = load_data('checkpoints.json')['checkpoints']
    result = {}
    codes = set()
    for row in rows:
        row = dict(row)
        mission = row['mission']
        if mission not in BY_MISSION or row['layer'] != '00':
            raise ValueError('Unsupported checkpoint mission/layer: ' + row['key'])
        expected = f"{mission}:{row['layer']}:{row['object_id']}:{row['instance']}"
        row['code'] = BASE_ID + row['id_offset']
        row['name'] = f"{BY_MISSION[mission]['name']} - Checkpoint {row['object_id']}"
        if row['instance']:
            row['name'] += f".{row['instance']}"
        if row['key'] != expected or expected in result or row['code'] in codes:
            raise ValueError('Duplicate or invalid checkpoint identity')
        result[expected] = row
        codes.add(row['code'])
    return result


CHECKPOINTS = _load()
BY_NATIVE_ID = {(row['mission'], row['object_id'], row['instance']): row
                for row in CHECKPOINTS.values()}


def unlock_items(options):
    mode = int(options.get('checkpoint_unlocks', 0) if isinstance(options, dict) else getattr(options, 'checkpoint_unlocks', 0))
    if mode == 1:
        return ('Checkpoints',)
    if mode == 2:
        return tuple(f'{world} Checkpoints' for world in WORLDS[:6]) + (
            ('Game Land Checkpoints',) if options.game_land_checks else ())
    return ()


def permissions(options, counts):
    mode = int(options.get('checkpoint_unlocks', 0) if isinstance(options, dict) else getattr(options, 'checkpoint_unlocks', 0))
    game_land = options.get('game_land_checks', True) if isinstance(options, dict) else getattr(options, 'game_land_checks', True)
    vanilla_land = 0 if game_land else 64
    if mode == 0:
        return 127
    if mode == 1:
        return 127 if counts.get('Checkpoints', 0) else vanilla_land
    if mode != 2:
        raise ValueError('Invalid checkpoint unlock mode')
    names = tuple(f'{world} Checkpoints' for world in WORLDS[:6]) + ('Game Land Checkpoints',)
    return vanilla_land | sum(1 << index for index, name in enumerate(names) if counts.get(name, 0))


def checks_locked(options):
    def enabled(name):
        return bool(options.get(name, 0) if isinstance(options, dict) else getattr(options, name, False))
    return enabled('checkpoint_checks') and enabled('checkpoint_check_lock')


def required_item(options, mission):
    if not checks_locked(options):
        return None
    mode = int(options.get('checkpoint_unlocks', 0) if isinstance(options, dict) else options.checkpoint_unlocks)
    if mode == 1:
        return 'Checkpoints'
    if mode == 2:
        zone = BY_MISSION[mission]['zone_index']
        return f'{WORLDS[zone]} Checkpoints' if zone < 6 else 'Game Land Checkpoints'
    raise ValueError('Checkpoint Check Lock requires global or per_world Checkpoint Unlocks')


def validate_routes(routes):
    from .logic import token_parts
    if not isinstance(routes, list) or not routes:
        raise ValueError('Checkpoint logic requires at least one route (use none for an empty route)')
    for route in routes:
        if not isinstance(route, list):
            raise ValueError('Checkpoint routes must be lists')
        for token in route:
            token_parts(token)


def validate_for_generation(options):
    if not getattr(options, 'checkpoint_checks', False):
        return
    if checks_locked(options) and not int(options.checkpoint_unlocks):
        raise ValueError('Checkpoint Check Lock requires global or per_world Checkpoint Unlocks')


def can_reach(world, state, key):
    from .Rules import can_complete
    row = CHECKPOINTS[key]
    item = required_item(world.options, row['mission'])
    return (item is None or state.has(item, world.player)) and can_complete(world, state, row['mission'])
