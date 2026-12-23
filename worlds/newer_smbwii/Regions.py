from BaseClasses import Region, ItemClassification
from .Items import NewerSMBWItem
from .Locations import NewerSMBWLocation, locations_for_slot


def create_regions(world):
    menu = Region("Menu", world.player, world.multiworld)
    gameplay = Region("Newer", world.player, world.multiworld)
    menu.connect(gameplay)
    for name, address in locations_for_slot(world.fill_slot_data()).items():
        gameplay.locations.append(NewerSMBWLocation(world.player, name, address, gameplay))
    victory = NewerSMBWLocation(world.player, "Defeat Bowser", None, gameplay)
    victory.place_locked_item(NewerSMBWItem("Victory", ItemClassification.progression, None, world.player))
    gameplay.locations.append(victory)
    world.multiworld.regions.extend((menu, gameplay))
