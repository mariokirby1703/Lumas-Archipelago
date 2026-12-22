from BaseClasses import Region
from .Locations import NewerSMBWLocation, location_name_to_id, STAR_COIN_LOCATIONS, GAMEPLAY_LOCATIONS


def create_regions(world):
    menu = Region("Menu", world.player, world.multiworld)
    mode = world.options.test_mode.value
    diagnostic = Region({0: "Palm Beach", 1: "Connection Diagnostic", 2: "Gameplay Test"}[mode], world.player, world.multiworld)
    menu.connect(diagnostic)
    locations = ({f"Diagnostic Check {i}": location_name_to_id[f"Diagnostic Check {i}"]
                  for i in range(1, world.options.diagnostic_checks.value + 1)}
                 if mode == 1 else GAMEPLAY_LOCATIONS if mode == 2 else STAR_COIN_LOCATIONS)
    for name, address in locations.items():
        diagnostic.locations.append(NewerSMBWLocation(world.player, name, address, diagnostic))
    world.multiworld.regions.extend((menu, diagnostic))
