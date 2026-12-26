from test.bases import WorldTestBase
from ..Items import GAME, UNLOCKS, BASE_PATH_ITEMS, PROGRESSIVE_WORLDS
from ..Locations import locations_for_slot

class GameplayWorldTest(WorldTestBase):
    game = GAME
    options = {}

    def test_only_gameplay_is_generated(self):
        data = self.world.fill_slot_data()
        self.assertEqual(data['mode'], 'gameplay')
        self.assertEqual(len(self.multiworld.get_unfilled_locations(self.player)), len(self.multiworld.itempool))
        self.assertEqual(len(self.multiworld.itempool), len(locations_for_slot(data)))
        self.assertEqual(data['goal'], 'bowser')

class OptionalLocksOffWorldTest(WorldTestBase):
    game = GAME
    options = dict(lock_movements=False, lock_interactables=False,
                   lock_super_mushroom=False, lock_checkpoints=False, entrance_locks=False)

    def test_fixed_powerup_and_world_locks(self):
        expected = list(UNLOCKS)[1:8]
        self.assertEqual(self.world.unlock_names, expected)
        self.assertEqual(self.world.default_unlocks, ((1 << len(UNLOCKS)) - 1) ^ sum(1 << i for i in range(1, 8)))
        for name, stages in PROGRESSIVE_WORLDS.items():
            self.assertEqual(self.world.path_names.count(name), len(stages))
        self.assertIn('C-Tower to 7-2 Path', self.world.path_names)
        self.assertFalse(self.world.default_paths & (1 << 17))
        self.assertTrue(self.world.fill_slot_data()['path_unlocks'])
        self.assertTrue(self.world.fill_slot_data()['world_access'])
        self.assertTrue(self.world.default_unlocks & 1)
