"""Newer gameplay integration with map progression and reviewed check logic."""
from pathlib import Path
from Options import OptionGroup

from BaseClasses import ItemClassification, Tutorial
from worlds.AutoWorld import WebWorld, World
from .Items import GAME, NewerSMBWItem, item_name_to_id, UNLOCKS, PATH_ITEMS, BASE_PATH_ITEMS, PATH_BITS, MAP_DATA, TRAPS, TRAP_OPTIONS, FILLER_WEIGHTS, PROGRESSIVE_WORLDS, WORLD_ACCESS_ITEMS
from .Locations import location_name_to_id, GAMEPLAY_LOCATIONS, locations_for_slot, BOWSER_LOCATION, GAMEPLAY_BASE, SHOP_COSTS
from .Options import (NewerSMBWOptions, LockMovements, LockInteractables, LockSuperMushroom,
                      LockCheckpoints, EntranceLocks, RedRingSanity, ChallengeRedRingSanity, CheckpointSanity,
                      YoshiHousePipeSanity, ChallengeHouseSanity, MusicHouseSanity, ShopSanity, FlagpoleTipSanity, RouletteBlockSanity, LevelShuffle, StartingWorld, WorldProgression, TrapPercentage, TimeAttackTrapFrequency,
                      InverseControlsTrapFrequency, ShortTrapFrequency, InverseControlsDuration, MusicShuffle, DeathLink,
                      IceblockTrapFrequency, FastTimerTrapFrequency, DarknessTrapFrequency, EarthquakeTrapFrequency, AutoscrollerTrapFrequency, DarknessDuration, EarthquakeDuration, AutoscrollerDuration)
from .Regions import create_regions
from .Rules import set_rules

VERSION = "0.14.1"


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
    """Map progression with a reviewed subset of course gameplay requirements."""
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
                if row['kind'] == 'tower' and row['world'] < 8:
                    self.path_names.remove(row['name'])
                    self.default_paths |= 1 << bit
        self.start_world = self.options.starting_world.value
        if self.options.level_shuffle.value:
            self._ensure_start_course()
        for bit, row in enumerate(MAP_DATA['rights']):
            if row['kind'] == 'world' and row['world'] <= 8:
                self.path_names.remove(row['name'])
            if self.options.world_progression.value == WorldProgression.option_progressive and row['kind'] == 'tower' and row['world'] < 8:
                self.path_names.remove(row['name'])
        for name, stages in PROGRESSIVE_WORLDS.items():
            copies = len(stages) if self.options.world_progression.value == WorldProgression.option_progressive else 1
            self.path_names.extend([name] * copies)
        self.free_access = WORLD_ACCESS_ITEMS[self.start_world]
        if self.free_access:
            self.multiworld.push_precollected(self.create_item(self.free_access))
            world_bit = next(bit for bit, row in enumerate(MAP_DATA['rights'])
                             if row['kind'] == 'world' and row['world'] == self.start_world)
            self.default_paths |= 1 << world_bit

    def _ensure_start_course(self):
        # A reviewed clear requirement on the very first shuffled course must
        # not strand all ability and world keys beyond that same course.
        # Unreviewed courses retain the current coarse-logic assumption.
        from .map_logic import MAPS
        from .check_logic import REQUIREMENTS, check_rule
        from .Locations import GAMEPLAY_BASE
        from .shuffle import POOL
        from BaseClasses import CollectionState
        start = next(s for s in MAP_DATA['starts'] if s['world'] == self.start_world)
        node = next(n for m in MAPS if m['id'] == start['map']
                    for n in m['nodes'] if n['id'] == start['node'])
        slot = node['world'] * 42 + node['level']
        state = CollectionState(self.multiworld)
        def free(content):
            routes = REQUIREMENTS.get(GAMEPLAY_BASE + content * 64 + 3)
            return routes is None or check_rule(self, routes)(state)
        if not free(self.level_mapping[slot]):
            candidates = [other for other in POOL if free(self.level_mapping[other])]
            if not candidates:
                raise ValueError('No shuffled starting course satisfies the reviewed starting requirements')
            other = self.random.choice(candidates)
            self.level_mapping[slot], self.level_mapping[other] = self.level_mapping[other], self.level_mapping[slot]

    def create_regions(self):
        create_regions(self)

    def set_rules(self):
        set_rules(self)

    def create_items(self):
        routes = list(self.path_names)
        routes.remove(self.free_access)  # Only the access stage is precollected, not every copy.
        required = [*self.unlock_names, *routes]
        if self.options.shop_sanity.value:
            shop_currency = sum(SHOP_COSTS[(code-GAMEPLAY_BASE-30000) % 6]
                                for code in locations_for_slot(self.fill_slot_data()).values()
                                if 30000 <= code-GAMEPLAY_BASE < 30060)
            required.extend(["Star Coin"] * shop_currency)
        count = len(locations_for_slot(self.fill_slot_data()))
        if len(required) > count:
            raise ValueError("Not enough locations for selected unlocks and shop currency")
        stages = {self.free_access: 1}
        for name in required:
            item = self.create_item(name)
            if name in PROGRESSIVE_WORLDS:
                stages[name] = stages.get(name, 0) + 1
                item.progression_stage = stages[name]
            self.multiworld.itempool.append(item)
        remaining = count - len(required)
        traps = remaining * self.options.trap_percentage.value // 100
        weights = [getattr(self.options, field).value for field in TRAP_OPTIONS.values()]
        self.multiworld.itempool.extend(self.create_item(name) for name in self.random.choices(tuple(TRAPS), weights=weights, k=traps))
        self.multiworld.itempool.extend(self.create_item(self.get_filler_item_name()) for _ in range(remaining - traps))

    def create_item(self, name):
        classification = (ItemClassification.trap if name in TRAPS else
                          ItemClassification.progression if name in UNLOCKS or name in PATH_ITEMS or name in PROGRESSIVE_WORLDS else
                          ItemClassification.progression_skip_balancing if name == "Star Coin" else ItemClassification.filler)
        return NewerSMBWItem(name, classification, item_name_to_id[name], self.player)

    def get_filler_item_name(self):
        return self.random.choices(tuple(FILLER_WEIGHTS), weights=tuple(FILLER_WEIGHTS.values()))[0]

    @classmethod
    def stage_fill_hook(cls, multiworld, progitempool, usefulitempool, filleritempool, fill_locations):
        # Optional map keys must remain collectible after Bowser is beatable.
        # Use the normal multiworld fill, including abilities needed to clear
        # intervening courses, but require item reachability for our players.
        # Do not isolate their progression items from other games' locations.
        from Options import Accessibility
        for world in multiworld.worlds.values():
            if isinstance(world, cls) and world.options.accessibility == Accessibility.option_minimal:
                world._fill_accessibility = world.options.accessibility.value
                world.options.accessibility.value = Accessibility.option_full
        # Reverse fill consumes the end first. Place constrained map keys while
        # abilities are still in the assumed pool, then place those abilities
        # using the established map chain rather than stranding the last key.
        progitempool.sort(key=lambda item: int(isinstance(multiworld.worlds[item.player], cls)
                           and (item.name in PATH_ITEMS or item.name in PROGRESSIVE_WORLDS)))

    def post_fill(self):
        if hasattr(self, '_fill_accessibility'):
            self.options.accessibility.value = self._fill_accessibility
            del self._fill_accessibility

    def fill_slot_data(self):
        from .protocol import build_id
        data = dict(world_version=VERSION, protocol_version=1, mode="gameplay",
                    seed_name=self.multiworld.seed_name, player=self.player,
                    game_build=build_id().hex(), native_save_slot=0, gameplay_unlocks=1, location_schema=2,
                    always_unlocked=self.default_unlocks, default_paths=self.default_paths,
                    starting_world=self.start_world, path_layout=2, extra_interactables=True, hidden_walls=True, object_locks=True, bonus_tower_paths=True, reachable_roulette=True, real_shops=True, world_progression=self.options.world_progression.value, lock_all_paths=bool(self.options.world_progression.value == WorldProgression.option_path_unlock_items),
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
