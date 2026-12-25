"""Newer gameplay integration with coarse world-access reachability."""
from pathlib import Path
from Options import OptionGroup

from BaseClasses import ItemClassification, Tutorial
from worlds.AutoWorld import WebWorld, World
from .Items import GAME, NewerSMBWItem, item_name_to_id, UNLOCKS, PATH_ITEMS, BASE_PATH_ITEMS, PATH_BITS, MAP_DATA, TRAPS, TRAP_OPTIONS, FILLER_WEIGHTS
from .Locations import location_name_to_id, GAMEPLAY_LOCATIONS, locations_for_slot, BOWSER_LOCATION
from .Options import (NewerSMBWOptions, LockMovements, LockInteractables, LockSuperMushroom,
                      LockCheckpoints, EntranceLocks, RedRingSanity, ChallengeRedRingSanity, CheckpointSanity,
                      YoshiHousePipeSanity, ChallengeHouseSanity, MusicHouseSanity, ShopSanity, FlagpoleTipSanity, RouletteBlockSanity, LevelShuffle, StartingWorld, WorldProgression, TrapPercentage, TimeAttackTrapFrequency,
                      InverseControlsTrapFrequency, ShortTrapFrequency, InverseControlsDuration, MusicShuffle, DeathLink,
                      IceblockTrapFrequency, FastTimerTrapFrequency, DarknessTrapFrequency, EarthquakeTrapFrequency, AutoscrollerTrapFrequency, DarknessDuration, EarthquakeDuration, AutoscrollerDuration)
from .Regions import create_regions
from .Rules import set_rules

VERSION = "0.12.10"


class NewerSMBWWeb(WebWorld):
    option_groups = [
        OptionGroup("Locks", [LockMovements, LockInteractables, LockSuperMushroom, LockCheckpoints, EntranceLocks]),
        OptionGroup("Sanities", [RedRingSanity, ChallengeRedRingSanity, CheckpointSanity, YoshiHousePipeSanity, ChallengeHouseSanity, MusicHouseSanity, ShopSanity, FlagpoleTipSanity, RouletteBlockSanity]),
        OptionGroup("World", [StartingWorld, WorldProgression, LevelShuffle]),
        OptionGroup("Traps", [TrapPercentage, TimeAttackTrapFrequency, InverseControlsTrapFrequency, ShortTrapFrequency, IceblockTrapFrequency, FastTimerTrapFrequency,
                              DarknessTrapFrequency, EarthquakeTrapFrequency, AutoscrollerTrapFrequency, InverseControlsDuration, DarknessDuration, EarthquakeDuration, AutoscrollerDuration]),
        OptionGroup("Miscellaneous", [MusicShuffle, DeathLink]),
    ]
    tutorials = [Tutorial("Newer SMBW setup", "Install the prototype, launch Dolphin and connect to Archipelago.",
                          "English", "setup.md", "setup/en", ["Luma"])]


class NewerSMBWWorld(World):
    """World-access logic; course, path and movement reachability is still incomplete."""
    game = GAME
    web = NewerSMBWWeb()
    options_dataclass = NewerSMBWOptions
    options: NewerSMBWOptions
    item_name_to_id = item_name_to_id
    location_name_to_id = location_name_to_id
    topology_present = True

    def generate_early(self):
        from .shuffle import make_mapping
        self.level_mapping = make_mapping(self.random, self.options.level_shuffle.value)
        names = list(UNLOCKS)
        separate_locks = {"Super Mushroom": self.options.lock_super_mushroom.value,
                          "Checkpoints": self.options.lock_checkpoints.value,
                          "Doors": self.options.entrance_locks.value,
                          "Pipes": self.options.entrance_locks.value}
        separate_locks['Screen Transitions'] = self.options.entrance_locks.value
        separate_locks['Hidden Walls'] = self.options.entrance_locks.value
        self.unlock_names = []
        for i, name in enumerate(names):
            if name in separate_locks:
                locked = separate_locks[name]
            elif i < 8:
                locked = True
            elif i < 25 or name == 'Space Low Gravity':
                locked = self.options.lock_movements.value
            else:
                locked = self.options.lock_interactables.value
            if locked:
                self.unlock_names.append(name)
        self.default_unlocks = sum(1 << i for i, name in enumerate(names) if name not in self.unlock_names)
        self.path_names = list(PATH_ITEMS if self.options.world_progression.value == WorldProgression.option_path_unlock_items else BASE_PATH_ITEMS)
        self.default_paths = 0
        if self.options.world_progression.value == WorldProgression.option_open_world:
            for bit, row in enumerate(MAP_DATA['rights']):
                if row['kind'] == 'tower':
                    self.path_names.remove(row['name'])
                    self.default_paths |= 1 << bit
        self.start_world = self.options.starting_world.value
        self.free_access = next(row["name"] for row in MAP_DATA["rights"] if row["kind"] == "world" and row["world"] == self.start_world)
        if self.free_access:
            self.multiworld.push_precollected(self.create_item(self.free_access))
            self.default_paths |= 1 << PATH_BITS[PATH_ITEMS[self.free_access]]

    def create_regions(self):
        create_regions(self)

    def set_rules(self):
        set_rules(self)

    def create_items(self):
        required = [*self.unlock_names, *[name for name in self.path_names if name != self.free_access]]
        if self.options.shop_sanity.value:
            required.extend(["Star Coin"] * 210)
        count = len(locations_for_slot(self.fill_slot_data()))
        if len(required) > count:
            raise ValueError("Not enough locations for selected unlocks and shop currency")
        self.multiworld.itempool.extend(self.create_item(name) for name in required)
        remaining = count - len(required)
        traps = remaining * self.options.trap_percentage.value // 100
        weights = [getattr(self.options, field).value for field in TRAP_OPTIONS.values()]
        self.multiworld.itempool.extend(self.create_item(name) for name in self.random.choices(tuple(TRAPS), weights=weights, k=traps))
        self.multiworld.itempool.extend(self.create_item(self.get_filler_item_name()) for _ in range(remaining - traps))

    def create_item(self, name):
        classification = (ItemClassification.trap if name in TRAPS else
                          ItemClassification.progression if name in UNLOCKS or name in PATH_ITEMS else
                          ItemClassification.progression_skip_balancing if name == "Star Coin" else ItemClassification.filler)
        return NewerSMBWItem(name, classification, item_name_to_id[name], self.player)

    def get_filler_item_name(self):
        return self.random.choices(tuple(FILLER_WEIGHTS), weights=tuple(FILLER_WEIGHTS.values()))[0]

    def fill_slot_data(self):
        from .protocol import build_id
        data = dict(world_version=VERSION, protocol_version=1, mode="gameplay",
                    seed_name=self.multiworld.seed_name, player=self.player,
                    game_build=build_id().hex(), native_save_slot=0, gameplay_unlocks=1, location_schema=2,
                    always_unlocked=self.default_unlocks, default_paths=self.default_paths,
                    starting_world=self.start_world, path_layout=2, extra_interactables=True, hidden_walls=True, world_progression=self.options.world_progression.value, lock_all_paths=bool(self.options.world_progression.value == WorldProgression.option_path_unlock_items),
                    verified_goal_checks=True, yoshi_house=True, secret_exit_flagpoles=True, extended_hub=True, finale_fixed=True, space_gravity_lock=True,
                    inverse_controls_duration=self.options.inverse_controls_duration.value,
                    darkness_duration=self.options.darkness_duration.value, earthquake_duration=self.options.earthquake_duration.value,
                    autoscroller_duration=self.options.autoscroller_duration.value,
                    goal="bowser", goal_location=BOWSER_LOCATION, level_mapping=self.level_mapping, unlock_items=self.unlock_names, path_items=self.path_names,
                    trap_percentage=self.options.trap_percentage.value, path_unlocks=True, world_access=True, lock_powerups=True,
                    **{name: bool(getattr(self.options, name).value) for name in
                       ("red_ring_sanity", "challenge_red_ring_sanity", "checkpoint_sanity", "challenge_house_sanity", "music_house_sanity", "yoshi_house_pipe_sanity", "shop_sanity", "music_shuffle",
                        "lock_super_mushroom", "lock_checkpoints", "entrance_locks",
                        "lock_movements", "lock_interactables", "death_link", "flagpole_tip_sanity", "roulette_block_sanity", "level_shuffle")})
        data["diagnostic_checks"] = len(locations_for_slot(data))  # Internal legacy transport count.
        return data

    def extend_hint_information(self, hint_data):
        from .shuffle import course_for_location, label, POOL
        inverse = {content:slot for slot,content in enumerate(self.level_mapping)}
        info = hint_data.setdefault(self.player,{})
        for code in locations_for_slot(self.fill_slot_data()).values():
            course = course_for_location(code)
            if course in POOL and self.options.level_shuffle.value:
                info[code] = label(inverse[course])

    def generate_output(self, output_directory):
        from .Patch import write_patch
        write_patch(Path(output_directory) / (self.multiworld.get_out_file_name_base(self.player) + ".apnewersmbw"),
                    self.fill_slot_data(), self.player_name)


from . import components  # noqa: E402,F401
