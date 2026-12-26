import unittest
from types import SimpleNamespace

from BaseClasses import CollectionState
from Fill import distribute_items_restrictive
from test.bases import WorldTestBase
from ..Items import GAME
from ..Locations import BOWSER_LOCATION_NAME
from ..Regions import WORLD_ACCESS, location_worlds
from ..shuffle import SLOT_COUNT


class ShuffledWorldOwnershipTest(unittest.TestCase):
    def test_two_player_access_progression_with_different_starts(self):
        from test.general import setup_multiworld
        from .. import NewerSMBWWorld
        multiworld = setup_multiworld([NewerSMBWWorld, NewerSMBWWorld], seed=129,
                                     options=[{'starting_world': 5, 'accessibility': 'minimal'},
                                              {'starting_world': 10, 'accessibility': 'minimal', 'world_progression': 'open_world'}])
        distribute_items_restrictive(multiworld)
        state = CollectionState(multiworld)
        pending = set(multiworld.get_locations())
        while pending:
            sphere = {loc for loc in pending if loc.can_reach(state)}
            if not sphere:
                break
            pending -= sphere
            for loc in sphere:
                if loc.item:
                    state.collect(loc.item, True, loc)
        for player in multiworld.player_ids:
            self.assertTrue(all(state.has(name, player) for name in WORLD_ACCESS.values()))
            self.assertTrue(multiworld.has_beaten_game(state, player))

    def test_content_follows_map_slot_but_shops_and_houses_stay_fixed(self):
        mapping = list(range(SLOT_COUNT))
        mapping[0], mapping[378] = mapping[378], mapping[0]
        world = SimpleNamespace(level_mapping=mapping, fill_slot_data=lambda: {'yoshi_house_pipe_sanity': True})
        owners = location_worlds(world)
        self.assertEqual(owners['1-1 Palm Beach - Star Coin 1'], 10)
        self.assertEqual(owners['A-1 Autumn Plateau - Star Coin 1'], 1)
        self.assertEqual(next(w for name, w in owners.items() if 'Fallmart - Purchase 1' in name), 10)
        self.assertEqual(next(w for name, w in owners.items() if 'Yoshi' in name and name.endswith('Yellow Pipe')), 1)


class WorldAccessLogicTest(WorldTestBase):
    game = GAME
    options = {'starting_world': 5, 'accessibility': 'minimal'}

    def test_shuffled_start_clear_needs_no_locked_reviewed_ability(self):
        from ..map_logic import MAPS
        from ..Items import MAP_DATA
        from ..check_logic import REQUIREMENTS, check_rule
        from ..Locations import GAMEPLAY_BASE
        from ..shuffle import validate_mapping
        for start in (2,7):
            with self.subTest(start=start):
                self.options = {**type(self).options, 'starting_world':start}
                self.world_setup(seed=12000+start)
                marker = next(s for s in MAP_DATA['starts'] if s['world']==start)
                node = next(n for m in MAPS if m['id']==marker['map']
                            for n in m['nodes'] if n['id']==marker['node'])
                actual = self.world.level_mapping[node['world']*42+node['level']]
                rules = REQUIREMENTS.get(GAMEPLAY_BASE+actual*64+3)
                self.assertTrue(rules is None or check_rule(self.world,rules)(CollectionState(self.multiworld)))
                validate_mapping(self.world.level_mapping)

    def test_only_start_world_is_initially_reachable(self):
        state = CollectionState(self.multiworld)
        for number, name in WORLD_ACCESS.items():
            region = self.multiworld.get_region(f'World {number:X}', self.player)
            self.assertEqual(region.can_reach(state), number == 5)
            if number != 5:
                state.collect(self.world.create_item(name))
                self.assertTrue(region.can_reach(state))
                state.remove(self.world.create_item(name))
        self.assertFalse(self.multiworld.get_location(BOWSER_LOCATION_NAME, self.player).can_reach(state))

    def test_all_fourteen_starts_fill_without_world_access_deadlocks(self):
        for start in range(1, 15):
            with self.subTest(start=start):
                self.options = {**type(self).options, 'starting_world': start}
                self.world_setup(seed=12000 + start)
                distribute_items_restrictive(self.multiworld)
                self.world.post_fill()
                self.assertEqual(self.world.options.accessibility.current_key, 'minimal')
                next_world = next(w for w, rank in self.world.world_access_rank.items() if rank == 1)
                region = self.multiworld.get_region(f'World {start:X}', self.player)
                self.assertTrue(any(loc.item and loc.item.name == WORLD_ACCESS[next_world] for loc in region.locations))
                for number, access in WORLD_ACCESS.items():
                    own_region = self.multiworld.get_region(f'World {number:X}', self.player)
                    if number != start:
                        self.assertTrue(all(not loc.item_rule(self.world.create_item(access)) for loc in own_region.locations))
                state = CollectionState(self.multiworld)
                pending = set(self.multiworld.get_locations(self.player))
                while pending:
                    sphere = {loc for loc in pending if loc.can_reach(state)}
                    if not sphere:
                        break
                    pending -= sphere
                    for loc in sphere:
                        if loc.item:
                            state.collect(loc.item, True, loc)
                self.assertTrue(all(state.has(name, self.player) for name in WORLD_ACCESS.values()))
                self.assertTrue(self.multiworld.has_beaten_game(state, self.player))
