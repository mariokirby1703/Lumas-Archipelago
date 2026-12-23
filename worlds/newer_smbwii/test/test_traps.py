import unittest

from BaseClasses import ItemClassification
from test.bases import WorldTestBase
from .. import NewerSMBWWeb
from ..Items import (GAME, EXTRA_HIT_ID, TRAPS, TRAP_OPTIONS, FILLER_WEIGHTS,
                     CONSUMABLE_IDS, MAP_ITEMS, item_name_to_id)
from ..Options import NewerSMBWOptions


class TrapDataTest(unittest.TestCase):
    def test_new_ids_and_stage_only_delivery(self):
        new = {'Extra Hit': EXTRA_HIT_ID, **{name: TRAPS[name] for name in (
            'Iceblock Trap', 'Fast Timer Trap', 'Darkness Trap', 'Earthquake Trap', 'Autoscroller Trap')}}
        self.assertEqual(len(set(item_name_to_id.values())), len(item_name_to_id))
        self.assertEqual(EXTRA_HIT_ID, 0x4E530006)
        self.assertEqual(list(new.values())[1:], list(range(0x4E530013, 0x4E530018)))
        self.assertTrue(set(new.values()) <= CONSUMABLE_IDS)
        self.assertFalse(set(new.values()) & MAP_ITEMS)
        self.assertEqual(FILLER_WEIGHTS['Extra Hit'], 10)
        self.assertEqual(sum(FILLER_WEIGHTS.values()), 200)

    def test_each_trap_has_a_grouped_frequency_option(self):
        grouped = next(group.options for group in NewerSMBWWeb.option_groups if group.name == 'Traps')
        self.assertEqual(set(TRAP_OPTIONS), set(TRAPS))
        for field in TRAP_OPTIONS.values():
            option = NewerSMBWOptions.type_hints[field]
            self.assertIn(option, grouped)
            self.assertEqual([option.from_any(name).value for name in ('low', 'medium', 'high')], [1, 2, 4])


class TrapPoolTest(WorldTestBase):
    game = GAME
    options = dict(trap_percentage=100, accessibility='minimal')

    def test_classification_and_unchanged_location_pool_size(self):
        for name in TRAPS:
            item = self.world.create_item(name)
            self.assertEqual(item.classification, ItemClassification.trap)
        extra = self.world.create_item('Extra Hit')
        self.assertEqual(extra.classification, ItemClassification.filler)
        self.assertEqual(extra.code, EXTRA_HIT_ID)
        self.assertEqual(len(self.multiworld.itempool), len(self.multiworld.get_locations(self.player)) - 1)
        self.assertTrue(any(item.name in TRAPS for item in self.multiworld.itempool))

