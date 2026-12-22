from pathlib import Path
from tempfile import TemporaryDirectory

from test.bases import WorldTestBase
from ..Items import GAME
from ..Patch import read_patch


class DiagnosticWorldTest(WorldTestBase):
    game = GAME
    options = {"test_mode": "diagnostic"}

    def test_pool_and_regions(self):
        self.assertEqual(len(self.multiworld.get_locations(self.player)), 3)
        self.assertEqual(len(self.multiworld.itempool), 3)
        self.assertTrue(all(location.can_reach(self.multiworld.state)
                            for location in self.multiworld.get_locations(self.player)))
        self.assertFalse(self.multiworld.completion_condition[self.player](self.multiworld.state))
        self.collect_all_but([])
        self.assertTrue(self.multiworld.completion_condition[self.player](self.multiworld.state))

    def test_seed_output(self):
        with TemporaryDirectory() as directory:
            self.world.generate_output(directory)
            path, = Path(directory).glob("*.apnewersmbw")
            manifest = read_patch(path)
            self.assertEqual(manifest["slot_data"], self.world.fill_slot_data())
            self.assertNotIn("locations", manifest)


class SingleCheckTest(DiagnosticWorldTest):
    options = {"test_mode": "diagnostic", "diagnostic_checks": 1}

    def test_pool_and_regions(self):
        self.assertEqual(len(self.multiworld.itempool), 1)
        self.assertEqual(len(self.multiworld.get_locations(self.player)), 1)


class MaximumChecksTest(DiagnosticWorldTest):
    options = {"test_mode": "diagnostic", "diagnostic_checks": 16}

    def test_pool_and_regions(self):
        self.assertEqual(len(self.multiworld.itempool), 16)
        self.assertEqual(len(self.multiworld.get_locations(self.player)), 16)


class StarCoinWorldTest(DiagnosticWorldTest):
    options = {"test_mode": "star_coins"}

    def test_native_test_items_and_locations(self):
        self.assertEqual({item.name for item in self.multiworld.itempool}, {"Extra Life"})
        self.assertEqual(len(self.multiworld.get_locations(self.player)), 3)
        self.assertTrue(all("Palm Beach" in location.name for location in self.multiworld.get_locations(self.player)))
        self.assertEqual(self.world.fill_slot_data()["protocol_version"], 1)
