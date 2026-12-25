from BaseClasses import Region, ItemClassification
from .Items import NewerSMBWItem, MAP_DATA
from .Locations import NewerSMBWLocation, locations_for_slot, LEVELS, GAMEPLAY_BASE
from .shuffle import course_for_location, LEVEL_BY_SLOT


WORLD_ACCESS = {row['world']: row['name'] for row in MAP_DATA['rights'] if row['kind'] == 'world'}


def location_worlds(world):
    """Use physical map slots after shuffle; houses and shops remain fixed."""
    inverse = {content: slot for slot, content in enumerate(world.level_mapping)}
    shops = {row['world_slot']: row['display_world'] for row in LEVELS if row['level_slot'] == 98}
    result = {}
    for name, address in locations_for_slot(world.fill_slot_data()).items():
        index = address - GAMEPLAY_BASE
        if 30000 <= index < 30060:
            number = shops[(index - 30000) // 6]
        else:
            course = course_for_location(address)
            number = LEVEL_BY_SLOT[inverse[course]]['display_world']
        result[name] = number
    return result


def create_regions(world):
    menu = Region("Menu", world.player, world.multiworld)
    gameplay = Region("Newer", world.player, world.multiworld)
    menu.connect(gameplay)
    regions = {}
    for number, access in WORLD_ACCESS.items():
        region = Region(f"World {number:X}", world.player, world.multiworld)
        gameplay.connect(region, rule=lambda state, item=access: state.has(item, world.player))
        regions[number] = region
    owners = location_worlds(world)
    for name, address in locations_for_slot(world.fill_slot_data()).items():
        region = regions[owners[name]]
        region.locations.append(NewerSMBWLocation(world.player, name, address, region))
    victory = NewerSMBWLocation(world.player, "Defeat Bowser", None, gameplay)
    victory.place_locked_item(NewerSMBWItem("Victory", ItemClassification.progression, None, world.player))
    gameplay.locations.append(victory)
    world.multiworld.regions.extend((menu, gameplay, *regions.values()))
