"""Experimental Newer gameplay unlocks and event transport, without reachability logic."""
from pathlib import Path
from Options import OptionGroup

from BaseClasses import ItemClassification, Tutorial
from worlds.AutoWorld import WebWorld, World
from .Items import GAME, NewerSMBWItem, item_name_to_id, UNLOCKS, PATH_ITEMS, MAP_DATA, TRAPS, FILLER_WEIGHTS
from .Locations import location_name_to_id, GAMEPLAY_LOCATIONS, locations_for_slot, BOWSER_LOCATION
from .Options import (NewerSMBWOptions, PowerupItems, RandomizePowerups, MovementItems,
                      LockSuperMushroom, LockCheckpoints, EntranceLocks, RandomizeInteractions,
                      TrapPercentage, InverseControlsDuration)
from .Regions import create_regions
from .Rules import set_rules

VERSION = "0.3.4"


class NewerSMBWWeb(WebWorld):
    option_groups = [OptionGroup("Power-ups", [LockSuperMushroom, PowerupItems, RandomizePowerups]),
                     OptionGroup("Movements", [MovementItems]),
                     OptionGroup("Interaction Locks", [LockCheckpoints, EntranceLocks, RandomizeInteractions]),
                     OptionGroup("Traps", [TrapPercentage, InverseControlsDuration])]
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

    def generate_early(self):
        names = list(UNLOCKS)
        separate_locks = {"Super Mushroom Unlock": self.options.lock_super_mushroom.value,
                          "Checkpoints Unlock": self.options.lock_checkpoints.value,
                          "Doors Unlock": self.options.entrance_locks.value,
                          "Pipes Unlock": self.options.entrance_locks.value}
        self.unlock_names = []
        for i, name in enumerate(names):
            if name in separate_locks:
                locked = separate_locks[name]
            elif i < 8:
                locked = self.options.randomize_powerups.value and name.removesuffix(" Unlock") in self.options.powerup_items.value
            elif i < 25:
                locked = name.removesuffix(" Unlock") in self.options.movement_items.value
            else:
                locked = self.options.randomize_interactions.value
            if locked:
                self.unlock_names.append(name)
        self.default_unlocks = sum(1 << i for i, name in enumerate(names) if name not in self.unlock_names)
        self.path_names = [
                               name for name, row in zip(PATH_ITEMS, MAP_DATA["rights"])
                               if (self.options.world_access.value if row["kind"] == "world" else self.options.path_unlocks.value)]
        self.default_paths = sum(1 << i for i, name in enumerate(PATH_ITEMS) if name not in self.path_names)
        self.start_world = self.options.starting_world.value or self.random.randint(1, 14)
        self.free_access = f"World {self.start_world} Access" if self.start_world <= 9 and self.options.world_access.value else None
        if self.options.test_mode.value == 2 and self.free_access:
            self.multiworld.push_precollected(self.create_item(self.free_access))
            self.default_paths |= 1 << (self.start_world - 1)

    def create_regions(self):
        create_regions(self)

    def set_rules(self):
        set_rules(self)

    def create_items(self):
        if self.options.test_mode.value == 2:
            required = [*self.unlock_names, *[name for name in self.path_names if name != self.free_access]]
            if self.options.shop_sanity.value:
                required.extend(["Star Coin"] * 210)
            count = len(locations_for_slot(self.fill_slot_data()))
            if len(required) > count:
                raise ValueError("Not enough locations for selected unlocks and shop currency")
            self.multiworld.itempool.extend(self.create_item(name) for name in required)
            remaining = count - len(required)
            traps = remaining * self.options.trap_percentage.value // 100
            self.multiworld.itempool.extend(self.create_item(self.random.choice(tuple(TRAPS))) for _ in range(traps))
            self.multiworld.itempool.extend(self.create_item(self.get_filler_item_name()) for _ in range(remaining - traps))
            return
        self.multiworld.itempool.extend(self.create_item(self.get_filler_item_name())
                                       for _ in range(self.options.diagnostic_checks.value if self.options.test_mode.value else 3))

    def create_item(self, name):
        classification = (ItemClassification.trap if name in TRAPS else
                          ItemClassification.progression if name in UNLOCKS or name in PATH_ITEMS or name == "Diagnostic Receipt" else
                          ItemClassification.progression_skip_balancing if name == "Star Coin" else
                          ItemClassification.progression if self.options.test_mode.value == 0 else ItemClassification.filler)
        return NewerSMBWItem(name, classification, item_name_to_id[name], self.player)

    def get_filler_item_name(self):
        if self.options.test_mode.value == 1:
            return "Diagnostic Receipt"
        if self.options.test_mode.value == 0:
            return "1-Up"
        return self.random.choices(tuple(FILLER_WEIGHTS), weights=tuple(FILLER_WEIGHTS.values()))[0]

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
            data.update(mode="gameplay", gameplay_unlocks=1, location_schema=2,
                        always_unlocked=self.default_unlocks, default_paths=self.default_paths,
                        starting_world=self.start_world, inverse_controls_duration=self.options.inverse_controls_duration.value,
                        goal="bowser", goal_location=BOWSER_LOCATION,
                        unlock_items=self.unlock_names, path_items=self.path_names,
                        trap_percentage=self.options.trap_percentage.value,
                        **{name: bool(getattr(self.options, name).value) for name in
                           ("red_ring_sanity", "challenge_red_ring_sanity", "checkpoint_sanity", "shop_sanity", "music_shuffle", "path_unlocks", "world_access",
                            "lock_super_mushroom", "lock_checkpoints", "entrance_locks")})
            data["diagnostic_checks"] = len(locations_for_slot(data))
        return data

    def generate_output(self, output_directory):
        from .Patch import write_patch
        write_patch(Path(output_directory) / (self.multiworld.get_out_file_name_base(self.player) + ".apnewersmbw"),
                    self.fill_slot_data(), self.player_name)


from . import components  # noqa: E402,F401
