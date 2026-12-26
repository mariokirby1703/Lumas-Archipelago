import random
import unittest
from collections import Counter

from ..Items import PROGRESSIVE_WORLDS, item_name_to_id, progression_snapshot
from ..Options import StartingWorld


class ProgressiveItemsTest(unittest.TestCase):
    def test_stages_expand_in_order_and_cap(self):
        self.assertTrue(all(name.startswith('Progressive ') and name.endswith(' Travel Pass')
                            for name in PROGRESSIVE_WORLDS))
        for name, stages in PROGRESSIVE_WORLDS.items():
            code = item_name_to_id[name]
            for copies in range(len(stages) + 3):
                paths, coins = progression_snapshot([code] * copies)
                self.assertEqual(paths, sum(1 << bit for bit in stages[:copies]))
                self.assertEqual(coins, 0)
        self.assertEqual(len(PROGRESSIVE_WORLDS['Progressive Koopa Planet Travel Pass']), 3)
        self.assertFalse(any(17 in stages for stages in PROGRESSIVE_WORLDS.values()))

    def test_standard_random_can_select_every_world(self):
        # Exercise the exact standard Choice parser used by generation. Restore
        # its process RNG so this regression cannot influence any other seed.
        saved = random.getstate()
        try:
            random.seed(20261226)
            counts = Counter(StartingWorld.from_any('random').value for _ in range(1400))
        finally:
            random.setstate(saved)
        self.assertEqual(set(counts), set(range(1, 15)))
        self.assertLess(max(counts.values()), 150)
        self.assertGreater(min(counts.values()), 50)
