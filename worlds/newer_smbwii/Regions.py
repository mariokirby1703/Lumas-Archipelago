from BaseClasses import Region, ItemClassification
from .Items import NewerSMBWItem
from .Locations import NewerSMBWLocation, location_name_to_id, STAR_COIN_LOCATIONS, GAMEPLAY_LOCATIONS, locations_for_slot


def create_regions(world):
    menu = Region("Menu", world.player, world.multiworld)
    mode = world.options.test_mode.value
    diagnostic = Region({0: "Palm Beach", 1: "Connection Diagnostic", 2: "Gameplay Test"}[mode], world.player, world.multiworld)
    menu.connect(diagnostic)
    locations = ({f"Diagnostic Check {i}": location_name_to_id[f"Diagnostic Check {i}"]
                  for i in range(1, world.options.diagnostic_checks.value + 1)}
                 if mode == 1 else locations_for_slot(world.fill_slot_data()) if mode == 2 else STAR_COIN_LOCATIONS)
    for name, address in locations.items():
        diagnostic.locations.append(NewerSMBWLocation(world.player, name, address, diagnostic))
    if mode == 2:
        victory = NewerSMBWLocation(world.player, "Defeat Bowser", None, diagnostic)
        victory.place_locked_item(NewerSMBWItem("Victory", ItemClassification.progression, None, world.player))
        diagnostic.locations.append(victory)
    world.multiworld.regions.extend((menu, diagnostic))
