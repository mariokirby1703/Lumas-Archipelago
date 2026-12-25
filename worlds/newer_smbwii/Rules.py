"""World-access logic only; individual course/check requirements remain unmodeled."""
from .Locations import BOWSER_LOCATION_NAME
from .Items import GAME
from .Regions import WORLD_ACCESS, location_worlds


def set_rules(world):
    # A randomized placement order prevents world-access cycles even with
    # minimal accessibility. Rank one must be in a starting world in solo play.
    later = [number for number in WORLD_ACCESS if number != world.start_world]
    world.random.shuffle(later)
    world.world_access_rank = {number: rank for rank, number in enumerate([world.start_world, *later])}
    access_worlds = {name: number for number, name in WORLD_ACCESS.items()}
    for name, number in location_worlds(world).items():
        rank = world.world_access_rank[number]

        def permits(item, source_rank=rank):
            if item.game != GAME or item.name not in access_worlds:
                return True
            recipient = world.multiworld.worlds[item.player]
            return recipient.world_access_rank[access_worlds[item.name]] > source_rank

        world.multiworld.get_location(name, world.player).item_rule = permits
    world.multiworld.get_location("Defeat Bowser", world.player).access_rule = (
        lambda state: state.can_reach_location(BOWSER_LOCATION_NAME, world.player))
    world.multiworld.completion_condition[world.player] = lambda state: state.has("Victory", world.player)
