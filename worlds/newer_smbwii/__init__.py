"""Experimental Newer gameplay unlocks and event transport, without reachability logic."""
from pathlib import Path

from BaseClasses import ItemClassification, Tutorial
from worlds.AutoWorld import WebWorld, World
from .Items import GAME, NewerSMBWItem, item_name_to_id, UNLOCKS
from .Locations import location_name_to_id, GAMEPLAY_LOCATIONS
from .Options import NewerSMBWOptions
from .Regions import create_regions
from .Rules import set_rules

VERSION = "0.2.1"


class NewerSMBWWeb(WebWorld):
    tutorials = [Tutorial("Newer SMBW setup", "Install the prototype, launch Dolphin and connect to Archipelago.",
                          "English", "setup.md", "setup/en", ["Luma"])]


class NewerSMBWWorld(World):
    """Experimental gameplay unlocks and checks. No reachability logic; use controlled test seeds."""
    game = GAME
    web = NewerSMBWWeb()
    options_dataclass = NewerSMBWOptions
    options: NewerSMBWOptions
    item_name_to_id = item_name_to_id
    location_name_to_id = location_name_to_id
    topology_present = False

    def create_regions(self):
        create_regions(self)

    def set_rules(self):
        set_rules(self)

    def create_items(self):
        if self.options.test_mode.value == 2:
            self.multiworld.itempool.extend(self.create_item(name) for name in UNLOCKS)
            self.multiworld.itempool.extend(self.create_item("Extra Life")
                                           for _ in range(len(GAMEPLAY_LOCATIONS) - len(UNLOCKS)))
            return
        self.multiworld.itempool.extend(self.create_item(self.get_filler_item_name())
                                       for _ in range(self.options.diagnostic_checks.value if self.options.test_mode.value else 3))

    def create_item(self, name):
        classification = ItemClassification.filler if name == "Extra Life" and self.options.test_mode.value == 2 else ItemClassification.progression
        return NewerSMBWItem(name, classification, item_name_to_id[name], self.player)

    def get_filler_item_name(self):
        return "Diagnostic Receipt" if self.options.test_mode.value == 1 else "Extra Life"

    def fill_slot_data(self):
        diagnostic = self.options.test_mode.value == 1
        data = {"world_version": VERSION, "protocol_version": 0 if diagnostic else 1,
                "mode": "diagnostic" if diagnostic else "star_coins",
                "seed_name": self.multiworld.seed_name, "player": self.player,
                "diagnostic_checks": self.options.diagnostic_checks.value if diagnostic else 3}
        if not diagnostic:
            from .protocol import build_id
            data.update(game_build=build_id().hex(), native_save_slot=0)
        if self.options.test_mode.value == 2:
            data.update(mode="gameplay", diagnostic_checks=len(GAMEPLAY_LOCATIONS), gameplay_unlocks=1,
                        location_schema=1)
        return data

    def generate_output(self, output_directory):
        from .Patch import write_patch
        write_patch(Path(output_directory) / (self.multiworld.get_out_file_name_base(self.player) + ".apnewersmbw"),
                    self.fill_slot_data(), self.player_name)


from . import components  # noqa: E402,F401
