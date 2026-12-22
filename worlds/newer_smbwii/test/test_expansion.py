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
        self.assertEqual(sum(FILLER_WEIGHTS[n] for n in INVENTORY_ITEMS), 8)
        self.assertTrue(all(FILLER_WEIGHTS[n] == 1 for n in INVENTORY_ITEMS))

    def test_all_starts_and_world_gates(self):
        self.assertEqual([r['world'] for r in MAP_DATA['starts']], list(range(1, 15)))
        for start in MAP_DATA['starts']:
            data = settings_bytes({'slot_data': {'starting_world': start['world']}})
            self.assertEqual(struct.unpack_from('>3I', data, 20),
                             (start['world'], start['map'], start['node']))
        self.assertEqual(set(StartingWorld.name_lookup.values()),
                         {'random_world', *[f'world_{i}' for i in range(1, 10)],
                          *[f'world_{i}' for i in 'abcde']})
        for bit in range(8):
            gates = [r for r in MAP_DATA['paths'] if r['bit'] == bit]
            self.assertTrue(any(r['map'] == 13 for r in gates))
            self.assertTrue(any(r['map'] != 13 for r in gates))
        self.assertTrue(any(r['map'] == 0 and r['bit'] == 8 for r in MAP_DATA['paths']))
        self.assertFalse(any(f'World {letter} Access' in PATH_ITEMS for letter in 'ABCDE'))

    def test_sanity_location_filter(self):
        filtered = locations_for_slot(dict(red_ring_sanity=False, checkpoint_sanity=False, shop_sanity=False))
        self.assertEqual(len(GAMEPLAY_LOCATIONS) - len(filtered), 87 + 130 + 60)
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

    def test_thirty_rings_are_independent_and_default_off(self):
        self.assertEqual(len(CHALLENGE_RED_RING_LOCATIONS), 30)
        for normal in (False, True):
            for challenge in (False, True):
                selected = locations_for_slot(dict(red_ring_sanity=normal, challenge_red_ring_sanity=challenge))
                rings = {code for name, code in selected.items() if ' - Red Ring ' in name}
                self.assertEqual(len(rings), 57 * normal + 30 * challenge)
                self.assertEqual(len(rings & CHALLENGE_RED_RING_LOCATIONS), 30 * challenge)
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
            self.assertEqual(extra in received, challenge)
            self.assertEqual(GAMEPLAY_BASE + 6 in received, normal)


class SelectiveMovementWorldTest(WorldTestBase):
    game = GAME
    options = dict(test_mode='gameplay', movement_items={'Run'}, randomize_powerups=False,
                   randomize_interactions=False, red_ring_sanity=False, checkpoint_sanity=False,
                   lock_super_mushroom=False, lock_checkpoints=False, entrance_locks=False,
                   shop_sanity=False, world_access=False, path_unlocks=False, starting_world='world_e',
                   trap_percentage=0)

    def test_selected_pool(self):
        self.assertEqual(self.world.unlock_names, ['Run Unlock'])
        self.assertEqual(self.world.start_world, 14)
        names = [item.name for item in self.multiworld.itempool]
        self.assertEqual(names.count('Run Unlock'), 1)
        self.assertNotIn('Star Coin', names)
        self.assertTrue(all(n in {'Run Unlock', *FILLER_WEIGHTS} for n in names))
        self.assertEqual(len(names), len(locations_for_slot(self.world.fill_slot_data())))


class SelectivePowerupWorldTest(WorldTestBase):
    game = GAME
    options = dict(test_mode='gameplay', movement_items=set(), powerup_items={'Fire Flower'},
                   randomize_interactions=False, world_access=False, path_unlocks=False,
                   lock_super_mushroom=False, lock_checkpoints=False, entrance_locks=False,
                   challenge_red_ring_sanity=True, red_ring_sanity=False)

    def test_powerups_and_movements_are_independent(self):
        self.assertEqual(self.world.unlock_names, ['Fire Flower Unlock'])
        self.assertTrue(self.world.default_unlocks & (1 << 8))  # Run starts enabled.
        self.assertTrue(self.world.default_unlocks & 1)  # Mushroom starts enabled.
        self.assertFalse(self.world.default_unlocks & (1 << 1))
        names = [item.name for item in self.multiworld.itempool]
        self.assertEqual(names.count('Fire Flower Unlock'), 1)
        self.assertNotIn('Run Unlock', names)
        self.assertNotIn('Super Mushroom Unlock', names)
        self.assertEqual(sum(' - Red Ring ' in loc.name for loc in self.multiworld.get_locations(self.player)), 30)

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
    options = dict(test_mode='gameplay', movement_items=set(), powerup_items=set(),
                   randomize_powerups=False, randomize_interactions=False, world_access=False,
                   path_unlocks=False, starting_world='world_1', shop_sanity=False,
                   lock_super_mushroom=False, lock_checkpoints=False, entrance_locks=False)

    def test_all_lock_combinations_control_pool_goals_and_native_baseline(self):
        from itertools import product
        from ..Items import UNLOCKS
        controls = {'lock_super_mushroom': ('Super Mushroom Unlock',),
                    'lock_checkpoints': ('Checkpoints Unlock',),
                    'entrance_locks': ('Doors Unlock', 'Pipes Unlock')}
        for master, *enabled in product((False, True), repeat=4):
            with self.subTest(master=master, enabled=enabled):
                for key, value in [('randomize_interactions', master), ('randomize_powerups', master),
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

    def test_legacy_mushroom_list_entry_does_not_override_its_toggle(self):
        from ..Options import PowerupItems
        self.assertNotIn('Super Mushroom', PowerupItems.valid_keys)
        for value in (['Super Mushroom', 'Fire Flower'], 'Super Mushroom, Fire Flower'):
            self.assertEqual(PowerupItems.from_any(value).value, {'Fire Flower'})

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
            required = len(self.world.unlock_names) + len(self.world.path_names)
            total = len(locations_for_slot(self.world.fill_slot_data()))
            self.assertEqual(sum(i.name in TRAPS for i in self.multiworld.itempool), (total - required) * percentage // 100)
        for invalid in (-1, 101):
            with self.assertRaises(Exception):
                TrapPercentage.from_any(invalid)


class CheckpointLockWithoutSanityTest(WorldTestBase):
    game = GAME
    options = {**IndependentLocksTest.options, 'lock_checkpoints': True, 'checkpoint_sanity': False}

    def test_lock_item_survives_without_checkpoint_checks(self):
        names = [item.name for item in self.multiworld.itempool]
        self.assertEqual(names.count('Checkpoints Unlock'), 1)
        self.assertFalse(any(' - Checkpoint ' in loc.name for loc in self.multiworld.get_locations(self.player)))
        self.assertFalse(self.world.default_unlocks & (1 << 34))
