"""Acyclic world access plus the reviewed subset of content-specific check rules."""
from .Locations import BOWSER_LOCATION_NAME
from .Items import GAME, PROGRESSIVE_WORLDS, PATH_ITEMS
from .check_logic import REQUIREMENTS, check_rule
from .Regions import WORLD_ACCESS, location_worlds


def set_rules(world):
    from .map_logic import map_logic
    logic = map_logic(world)
    # A randomized placement order prevents world-access cycles even with
    # minimal accessibility. Rank one must be in a starting world in solo play.
    later = [number for number in WORLD_ACCESS if number != world.start_world]
    world.random.shuffle(later)
    world.world_access_rank = {number: rank for rank, number in enumerate([world.start_world, *later])}
    access_worlds = {name: number for number, name in WORLD_ACCESS.items()}
    for name, number in location_worlds(world).items():
        rank = world.world_access_rank[number]
        location = world.multiworld.get_location(name, world.player)
        def permits(item, source_rank=rank, address=location.address):
            if item.game != GAME:
                return True
            if item.player==world.player and (item.name in PATH_ITEMS or item.name in PROGRESSIVE_WORLDS):
                # The nth copy may require earlier copies, never itself. This
                # explicit guard also protects optional routes under minimal accessibility.
                if not logic.permits(item,address): return False
            if item.name not in access_worlds: return True
            recipient = world.multiworld.worlds[item.player]
            if item.name in PROGRESSIVE_WORLDS and (getattr(item,'progression_stage',1)>1 or access_worlds[item.name] == recipient.start_world):
                return True
            return recipient.world_access_rank[access_worlds[item.name]] > source_rank

        location.item_rule = permits
        path_rule = logic.location_rule(location.address)
        local_rule = check_rule(world, REQUIREMENTS[location.address]) if location.address in REQUIREMENTS else lambda state:True
        location.access_rule = lambda state, paths=path_rule, local=local_rule: paths(state) and local(state)
    world.multiworld.get_location("Defeat Bowser", world.player).access_rule = (
        lambda state: state.can_reach_location(BOWSER_LOCATION_NAME, world.player))
    world.multiworld.completion_condition[world.player] = lambda state: state.has("Victory", world.player)
