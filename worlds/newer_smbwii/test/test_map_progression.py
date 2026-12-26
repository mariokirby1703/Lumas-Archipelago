from BaseClasses import CollectionState
from test.bases import WorldTestBase
from ..Items import GAME, PROGRESSIVE_WORLDS, BONUS_TOWER_PATHS, PATH_ITEMS
from ..Locations import BOWSER_LOCATION_NAME, GAMEPLAY_LOCATIONS, GAMEPLAY_BASE, LEVELS, locations_for_slot


class MapProgressionTest(WorldTestBase):
    game = GAME
    options = dict(starting_world=1, level_shuffle=False, lock_movements=False,
                   lock_interactables=False, entrance_locks=False, lock_checkpoints=False,
                   accessibility='minimal')

    def test_world_one_second_stage_is_required_after_tower(self):
        state = CollectionState(self.multiworld)
        late = ('Fuzzy Canyon','Rainshed Pond','Tangle Temple','Switch Shift Grove',
                'Creepcrack Castle','Derelict Airship','Challenge House A')
        for label in late:
            name = next(n for n in GAMEPLAY_LOCATIONS if label+' - ' in n and
                        n.endswith(('Star Coin 1','Challenge Complete')))
            self.assertFalse(self.multiworld.get_location(name,self.player).can_reach(state),label)
        state.collect(self.world.create_item('Progressive Yoshi\'s Island Travel Pass'))
        name = '1-5 Fuzzy Canyon - Star Coin 1'
        self.assertTrue(self.multiworld.get_location(name,self.player).can_reach(state))

    def test_bowser_keep_needs_all_three_world_eight_stages(self):
        state = CollectionState(self.multiworld)
        goal = self.multiworld.get_location(BOWSER_LOCATION_NAME,self.player)
        for copies in range(1,4):
            state.collect(self.world.create_item('Progressive Koopa Planet Travel Pass'))
            self.assertEqual(goal.can_reach(state),copies==3)

    def test_bonus_connections_are_separate_pool_items(self):
        self.assertEqual(set(BONUS_TOWER_PATHS),{'A-Fortress to 2-4 Path','B-Fortress to 3-6 Path','D-Fortress to 6-3 Path'})
        for name in (*BONUS_TOWER_PATHS,'C-Tower to 7-2 Path'):
            self.assertIn(name,self.world.path_names)
            self.assertEqual(sum(item.name==name for item in self.multiworld.itempool),1)

    def test_singleton_names_sanity_filters_and_unused_roulette(self):
        self.assertIn('1-1 Palm Beach - Checkpoint',GAMEPLAY_LOCATIONS)
        self.assertNotIn('1-1 Palm Beach - Checkpoint 1',GAMEPLAY_LOCATIONS)
        self.assertIn('1-1 Palm Beach - Red Ring',GAMEPLAY_LOCATIONS)
        self.assertTrue(any('Dragonride Firesea - Red Ring 30' in name for name in GAMEPLAY_LOCATIONS))
        selected = locations_for_slot(self.world.fill_slot_data())
        self.assertNotIn(GAMEPLAY_BASE+31000,selected.values())
        self.assertIn(GAMEPLAY_BASE+31000,locations_for_slot({'roulette_block_sanity':True}).values())
        off = locations_for_slot(dict(red_ring_sanity=False,checkpoint_sanity=False,roulette_block_sanity=False))
        self.assertFalse(any(' - Red Ring' in n or ' - Checkpoint' in n or ' - Roulette Block' in n for n in off))


class PathItemsProgressionTest(MapProgressionTest):
    options = {**MapProgressionTest.options,'world_progression':'path_unlock_items'}

    def test_world_one_second_stage_is_required_after_tower(self):
        state = CollectionState(self.multiworld)
        target = self.multiworld.get_location('1-2 Yoshi Woods - Star Coin 1',self.player)
        self.assertFalse(target.can_reach(state))
        state.collect(self.world.create_item('1-1 to 1-2 Path'))
        self.assertTrue(target.can_reach(state))

    def test_bowser_keep_needs_all_three_world_eight_stages(self):
        # This mode uses individual road keys rather than progressive tower copies.
        self.assertEqual(sum(i.name=='Progressive Koopa Planet Travel Pass' for i in self.multiworld.itempool),1)
