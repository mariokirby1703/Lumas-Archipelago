"""Diagnostic completion only; no Newer gameplay logic."""


def set_rules(world):
    if world.options.test_mode.value == 2:
        from .Items import UNLOCKS
        world.multiworld.completion_condition[world.player] = lambda state: state.has_all(UNLOCKS, world.player)
        return
    diagnostic = world.options.test_mode.value == 1
    count = world.options.diagnostic_checks.value if diagnostic else 3
    world.multiworld.completion_condition[world.player] = lambda state: state.has(
        "Diagnostic Receipt" if diagnostic else "Extra Life", world.player, count)
