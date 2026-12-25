import json
import struct
import unittest

from test.bases import WorldTestBase
from ..Items import GAME, MAP_DATA, PATH_ITEMS, INVENTORY_ITEMS, FILLER_WEIGHTS, CONSUMABLE_IDS, MAP_ITEMS
from ..Locations import GAMEPLAY_LOCATIONS, locations_for_slot, CHALLENGE_RED_RING_LOCATIONS
from ..Options import StartingWorld
from ..protocol import settings_bytes, resource_bytes
from ..music import shuffled_groups
import random


class ExpansionDataTest(unittest.TestCase):
    def test_inventory_items_are_rare_map_consumables(self):
        self.assertEqual(len(INVENTORY_ITEMS), 8)
        self.assertEqual(list(INVENTORY_ITEMS.values()), list(range(0x4E530020, 0x4E530028)))
        self.assertTrue(set(INVENTORY_ITEMS.values()) <= CONSUMABLE_IDS & MAP_ITEMS)
        self.assertEqual(sum(FILLER_WEIGHTS.values()), 200)
        self.assertEqual(FILLER_WEIGHTS['Inventory Power-up'], 40)
        self.assertFalse(set(INVENTORY_ITEMS) & set(FILLER_WEIGHTS))

    def test_all_starts_and_world_gates(self):
        self.assertEqual([r['world'] for r in MAP_DATA['starts']], list(range(1, 15)))
        for start in MAP_DATA['starts']:
            data = settings_bytes({'slot_data': {'starting_world': start['world']}})
            self.assertEqual(struct.unpack_from('>3I', data, 20),
                             (start['world'], start['map'], start['node']))
        self.assertEqual(set(StartingWorld.name_lookup.values()),
                         {*[f'world_{i}' for i in range(1, 10)],
                          *[f'world_{i}' for i in 'abcde']})
        for bit in range(8):
            gates = [r for r in MAP_DATA['paths'] if r['bit'] == bit]
            self.assertTrue(any(r['map'] == 13 for r in gates))
            self.assertTrue(any(r['map'] != 13 for r in gates))
        self.assertTrue(any(r['map'] == 0 and r['bit'] == 8 for r in MAP_DATA['paths']))
        self.assertTrue(all(row['name'] in PATH_ITEMS for row in MAP_DATA['rights'] if row['kind']=='world' and row['world']>=10))

    def test_sanity_location_filter(self):
        filtered = locations_for_slot(dict(red_ring_sanity=False, checkpoint_sanity=False, shop_sanity=False))
        from ..Locations import ROULETTE_BLOCKS
        self.assertEqual(len(GAMEPLAY_LOCATIONS) - len(filtered), 87 + 130 + 60 + 107 + 32 + 15 + len(ROULETTE_BLOCKS) + 15)
        self.assertFalse(any(' - Red Ring ' in n or ' - Checkpoint ' in n or ' - Purchase ' in n for n in filtered))

    def test_music_permutation_preserves_pairs_and_file_bijection(self):
        groups = json.loads(resource_bytes('data/music_catalogue.json'))['native']
        first = list(shuffled_groups(groups, random.Random(123)))
        self.assertEqual(first, list(shuffled_groups(groups, random.Random(123))))
        source = [f for row, _ in first for f in row['files']]
        target = [f for _, row in first for f in row['files']]
        self.assertEqual(sorted(source), sorted(target))
        self.assertEqual(len(source), len(set(source)))
        self.assertTrue(any(a != b for a, b in first))
        self.assertTrue(all(a['channels'] == b['channels'] and len(a['files']) == len(b['files']) for a, b in first))

    def test_normal_and_hurry_tracks_are_shuffled_independently(self):
        groups = [dict(name=f'theme{i}', channels=2, files=[f'{i}', f'{i}_F']) for i in range(6)]
        pairs = list(shuffled_groups(groups, random.Random(17)))
        self.assertTrue(all(len(a['files']) == len(b['files']) == 1 for a, b in pairs))
        mapping = {a['files'][0]: b['files'][0] for a, b in pairs}
        self.assertEqual(set(mapping), set(mapping.values()))
        self.assertTrue(any(mapping[str(i)].removesuffix('_F') != mapping[f'{i}_F'].removesuffix('_F') for i in range(6)))

    def test_plain_item_names_keep_original_ids(self):
        from ..Items import UNLOCKS, item_name_to_id
        self.assertEqual(UNLOCKS, json.loads(resource_bytes('data/unlocks.json')))
        self.assertFalse(any(' Unlock' in name for name in item_name_to_id))

    def test_thirty_rings_are_independent_and_default_off(self):
        self.assertEqual(len(CHALLENGE_RED_RING_LOCATIONS), 30)
        for normal in (False, True):
            for challenge in (False, True):
                selected = locations_for_slot(dict(red_ring_sanity=normal, challenge_red_ring_sanity=challenge))
                rings = {code for name, code in selected.items() if ' - Red Ring ' in name}
                self.assertEqual(len(rings), 57 * normal + 30 * normal * challenge)
                self.assertEqual(len(rings & CHALLENGE_RED_RING_LOCATIONS), 30 * normal * challenge)
        self.assertFalse(set(locations_for_slot({}).values()) & CHALLENGE_RED_RING_LOCATIONS)

    def test_ring_option_filters_native_events_and_manifest_counts(self):
        from .test_gameplay import GameplayEngine
        from ..client.memory import GameMemory
        from ..Locations import GAMEPLAY_BASE
        from ..Patch import validate_manifest
        engine = GameplayEngine()
        extra = min(CHALLENGE_RED_RING_LOCATIONS)
        engine.check(extra - GAMEPLAY_BASE)
        engine.check(6)
        for normal, challenge in ((True, False), (False, True), (True, True), (False, False)):
            slot = engine.manifest['slot_data']
            slot.update(red_ring_sanity=normal, challenge_red_ring_sanity=challenge)
            slot['diagnostic_checks'] = len(locations_for_slot(slot))
            validate_manifest(engine.manifest)
            received = set(GameMemory(engine.manifest, engine).read_at(engine.address)['locations'])
            self.assertEqual(extra in received, normal and challenge)
            self.assertEqual(GAMEPLAY_BASE + 6 in received, normal)


class InventoryWorldTest(WorldTestBase):
    game = GAME
    options = dict(lock_movements=False, lock_interactables=False,
                   lock_super_mushroom=False, lock_checkpoints=False, entrance_locks=False,
                   )

    def test_inventory_is_filler_and_never_grants_an_unlock(self):
        from BaseClasses import ItemClassification
        from NetUtils import NetworkItem
        from ..Items import unlock_mask
        for name, code in INVENTORY_ITEMS.items():
            item = self.world.create_item(name)
            self.assertEqual(item.classification, ItemClassification.filler)
            self.assertEqual(item.code, code)
            self.assertEqual(unlock_mask([NetworkItem(code, -1, 1, 0)]), 0)

    def test_inventory_receipts_use_the_native_inbox_on_map_and_in_level(self):
        from .test_gameplay import GameplayEngine
        from ..client.memory import GameMemory
        for state in (1, 2):
            engine = GameplayEngine()
            struct.pack_into('>I', engine.data, 60, state)
            memory = GameMemory(engine.manifest, engine)
            memory.address = engine.address
            snapshot = memory.read_at(engine.address)
            snapshot['live'] = True
            for code in INVENTORY_ITEMS.values():
                pending = dict(item=code, index=1, session=snapshot['session'])
                memory.deliver(pending, snapshot)
                self.assertEqual(struct.unpack_from('>3I', engine.data, 96), (1, 1, code))




class IndependentLocksTest(WorldTestBase):
    game = GAME
    options = dict(lock_movements=False, lock_interactables=False, world_access=False,
                   starting_world='world_1', shop_sanity=False,
                   lock_super_mushroom=False, lock_checkpoints=False, entrance_locks=False)

    def test_all_lock_combinations_control_pool_goals_and_native_baseline(self):
        from itertools import product
        from ..Items import UNLOCKS
        controls = {'lock_super_mushroom': ('Super Mushroom',),
                    'lock_checkpoints': ('Checkpoints',),
                    'entrance_locks': ('Doors', 'Pipes')}
        for master, *enabled in product((False, True), repeat=4):
            with self.subTest(master=master, enabled=enabled):
                for key, value in [('lock_interactables', master),
                                   *zip(controls, enabled)]:
                    option_type = type(getattr(self.world.options, key))
                    setattr(self.world.options, key, option_type.from_any(value))
                self.world.generate_early()
                self.multiworld.itempool.clear()
                self.world.create_items()
                names = [item.name for item in self.multiworld.itempool]
                slot = self.world.fill_slot_data()
                low, high = struct.unpack_from('>2I', settings_bytes({'slot_data': slot}), 32)
                native_baseline = low | high << 32
                for (key, unlocks), locked in zip(controls.items(), enabled):
                    for name in unlocks:
                        bit = list(UNLOCKS).index(name)
                        self.assertEqual(names.count(name), int(locked))
                        self.assertEqual(name in slot['unlock_items'], locked)
                        self.assertEqual(bool(native_baseline & (1 << bit)), not locked)
                    self.assertEqual(slot[key], locked)
                self.assertEqual(slot['goal'], 'bowser')
                self.assertEqual(sum(' - Checkpoint ' in n for n in locations_for_slot(slot)), 130)

    def test_options_are_toggles_and_grouped(self):
        from Options import Toggle, OptionSet
        from ..Options import NewerSMBWOptions, StartingWorld
        from .. import NewerSMBWWeb
        hints = NewerSMBWOptions.type_hints
        for removed in ('test_mode', 'diagnostic_checks', 'powerup_items', 'movement_items',
                        'randomize_powerups', 'randomize_interactions', 'lock_powerups', 'world_access', 'path_unlocks'):
            self.assertNotIn(removed, hints)
        for name in ('lock_movements', 'lock_interactables'):
            self.assertTrue(issubclass(hints[name], Toggle))
        self.assertFalse(any(issubclass(t, OptionSet) for t in hints.values() if t.__module__.startswith('worlds.newer_smbwii')))
        groups = {g.name: set(g.options) for g in NewerSMBWWeb.option_groups}
        self.assertTrue({hints[n] for n in ('lock_movements', 'lock_interactables')} <= groups['Locks'])
        self.assertTrue({hints[n] for n in ('red_ring_sanity', 'challenge_red_ring_sanity', 'checkpoint_sanity', 'shop_sanity')} <= groups['Sanities'])
        self.assertTrue({hints['death_link'], hints['music_shuffle']} <= groups['Miscellaneous'])
        self.assertNotIn('random_world', StartingWorld.options)
        self.assertEqual(StartingWorld.default, 'random')
        self.assertTrue(1 <= StartingWorld.from_any('random').value <= 14)

    def test_trap_percentage_endpoints_and_intermediate_share(self):
        from ..Items import TRAPS
        from ..Options import TrapPercentage, NewerSMBWOptions
        from .. import NewerSMBWWeb
        self.assertNotIn('lock_doors', NewerSMBWOptions.type_hints)
        self.assertNotIn('lock_pipes', NewerSMBWOptions.type_hints)
        self.assertIn('entrance_locks', NewerSMBWOptions.type_hints)
        self.assertTrue(any(g.name == 'Traps' and TrapPercentage in g.options for g in NewerSMBWWeb.option_groups))
        for percentage in (0, 37, 100):
            self.world.options.trap_percentage = TrapPercentage.from_any(percentage)
            self.multiworld.itempool.clear()
            self.world.create_items()
            required = len(self.world.unlock_names) + len(self.world.path_names) - int(bool(self.world.free_access))
            total = len(locations_for_slot(self.world.fill_slot_data()))
            self.assertEqual(sum(i.name in TRAPS for i in self.multiworld.itempool), (total - required) * percentage // 100)
        for invalid in (-1, 101):
            with self.assertRaises(Exception):
                TrapPercentage.from_any(invalid)

    def test_individual_trap_frequencies_control_the_weighted_pool(self):
        from ..Options import TrapPercentage
        from ..Items import TRAPS
        from unittest.mock import patch
        self.world.options.trap_percentage = TrapPercentage.from_any(100)
        from ..Items import TRAP_OPTIONS
        fields = tuple(TRAP_OPTIONS.values())
        for selected in range(len(fields)):
            for i, field in enumerate(fields):
                option_type = type(getattr(self.world.options, field))
                option = option_type.from_any('high' if i == selected else 'low')
                setattr(self.world.options, field, option)
            calls = []
            original = self.world.random.choices
            def choices(population, weights=None, **kwargs):
                calls.append((population, weights))
                return original(population, weights=weights, **kwargs)
            self.multiworld.itempool.clear()
            self.world.random.seed(12345)
            with patch.object(self.world.random, 'choices', side_effect=choices):
                self.world.create_items()
            expected_weights = [4 if i == selected else 1 for i in range(len(fields))]
            self.assertEqual(calls[0], (tuple(TRAPS), expected_weights))
            counts = {name: sum(item.name == name for item in self.multiworld.itempool) for name in TRAPS}
            target = list(TRAPS)[selected]
            self.assertGreater(counts[target], max(v for n, v in counts.items() if n != target))


class CheckpointLockWithoutSanityTest(WorldTestBase):
    game = GAME
    options = {**IndependentLocksTest.options, 'lock_checkpoints': True, 'checkpoint_sanity': False}

    def test_lock_item_survives_without_checkpoint_checks(self):
        names = [item.name for item in self.multiworld.itempool]
        self.assertEqual(names.count('Checkpoints'), 1)
        self.assertFalse(any(' - Checkpoint ' in loc.name for loc in self.multiworld.get_locations(self.player)))
        self.assertFalse(self.world.default_unlocks & (1 << 34))
