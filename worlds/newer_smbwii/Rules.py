"""Bowser victory event; course reachability logic is not implemented yet."""
from .Locations import BOWSER_LOCATION_NAME


def set_rules(world):
    world.multiworld.get_location("Defeat Bowser", world.player).access_rule = (
        lambda state: state.can_reach_location(BOWSER_LOCATION_NAME, world.player))
    world.multiworld.completion_condition[world.player] = lambda state: state.has("Victory", world.player)
