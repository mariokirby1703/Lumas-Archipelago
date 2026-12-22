"""Bowser victory event; course reachability logic is still intentionally absent."""


def set_rules(world):
    if world.options.test_mode.value == 2:
        from .Locations import BOWSER_LOCATION_NAME
        world.multiworld.get_location("Defeat Bowser", world.player).access_rule = (
            lambda state: state.can_reach_location(BOWSER_LOCATION_NAME, world.player))
        world.multiworld.completion_condition[world.player] = lambda state: state.has("Victory", world.player)
        return
    diagnostic = world.options.test_mode.value == 1
    count = world.options.diagnostic_checks.value if diagnostic else 3
    world.multiworld.completion_condition[world.player] = lambda state: state.has(
        "Diagnostic Receipt" if diagnostic else "1-Up", world.player, count)
