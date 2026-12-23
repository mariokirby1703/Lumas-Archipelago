import json
import struct
import unittest
from test.bases import WorldTestBase
from ..Items import (GAME, BASE_PATH_ITEMS, PATH_ITEMS, PATH_BITS, REGULAR_PATHS,
                     REGULAR_PATH_ITEMS, MAP_DATA, progression_snapshot)
from ..Options import LockAllPaths
from ..protocol import settings_bytes, EXTENDED_EVENT_SIZE
from ..client.memory import GameMemory
from .test_gameplay import GameplayEngine, manifest
from ..Patch import MAX_MANIFEST, validate_manifest


class ExtendedEngine(GameplayEngine):
    def __init__(self):
        super().__init__()
        self.events.extend(b'\0' * (EXTENDED_EVENT_SIZE - len(self.events)))
        struct.pack_into('>II', self.events, 8, 4, len(self.events))
        struct.pack_into('>I', self.data, 92, len(self.events))

    def write_bytes(self, address, data):
        if self.event_address + 4168 <= address and address + len(data) <= self.event_address + 4232:
            self.events[address-self.event_address:address-self.event_address+len(data)] = data
        else:
            super().write_bytes(address, data)


class AllPathsDataTest(unittest.TestCase):
    def test_routes_have_one_item_without_overlapping_special_paths(self):
        self.assertEqual(LockAllPaths.default, 0)
        self.assertEqual(len(REGULAR_PATH_ITEMS), 282)
        self.assertEqual(len(PATH_ITEMS), len(BASE_PATH_ITEMS) + len(REGULAR_PATH_ITEMS))
        existing = {(row['map'], row['path']) for row in MAP_DATA['paths']}
        added = [(row['map'], path) for row in REGULAR_PATHS for path in row['paths']]
        self.assertEqual(len(added), len(set(added)))
        self.assertFalse(existing & set(added))
        self.assertFalse(any(mid == 13 for mid, _ in added))
        self.assertIn('6-1 Bonechill Shaft to 6-2 Pumpkin Road - Path', REGULAR_PATH_ITEMS)
        codes = list(REGULAR_PATH_ITEMS.values())
        self.assertEqual(PATH_BITS[codes[0]], len(BASE_PATH_ITEMS))
        self.assertEqual(progression_snapshot(codes)[0], sum(1 << PATH_BITS[code] for code in codes))

    def test_extended_masks_roundtrip_and_legacy_transport(self):
        data = manifest()
        data['slot_data']['lock_all_paths'] = True
        engine = ExtendedEngine()
        memory = GameMemory(data, engine)
        memory.address = engine.address
        snapshot = memory.read_at(engine.address)
        snapshot['live'] = True
        paths = (1 << 5) | (1 << 63) | (1 << 64) | (1 << (len(PATH_ITEMS) - 1))
        self.assertFalse(memory.sync_unlocks(0, snapshot, paths=paths))
        words = struct.unpack_from('>16I', engine.events, 4168)
        sent = struct.unpack_from('>2I', engine.events, 4112)
        recovered = sent[0] | sent[1] << 32 | sum(value << (64 + i*32) for i, value in enumerate(words))
        self.assertEqual(recovered, paths)
        struct.pack_into('>16I', engine.events, 4232, *words)
        struct.pack_into('>2I', engine.events, 4144, *sent)
        self.assertEqual(memory.read_at(engine.address)['path_unlocks'], paths)
        legacy = GameMemory(manifest(), GameplayEngine())
        legacy.address = legacy.engine.address
        old = legacy.read_at(legacy.address)
        self.assertFalse(old['extended_paths'])
        old['live'] = True
        with self.assertRaisesRegex(ValueError, 'Prepare Seed'):
            legacy.sync_unlocks(0, old, paths=1 << 64)
        legacy.manifest['slot_data']['lock_all_paths'] = True
        with self.assertRaisesRegex(ValueError, 'Prepare Seed'):
            legacy.read_at(legacy.address)


class AllPathsOffTest(WorldTestBase):
    game = GAME
    options = dict(accessibility='minimal')

    def test_off_does_not_add_route_items(self):
        self.assertFalse(self.world.fill_slot_data()['lock_all_paths'])
        self.assertFalse(set(self.world.path_names) & set(REGULAR_PATH_ITEMS))


class AllPathsOnTest(WorldTestBase):
    game = GAME
    options = dict(lock_all_paths=True, starting_world='world_6', accessibility='minimal')

    def test_on_adds_every_route_once_and_sets_native_flag(self):
        slot = self.world.fill_slot_data()
        self.assertTrue(slot['lock_all_paths'])
        flags = struct.unpack_from('>I', settings_bytes({'slot_data': slot}), 16)[0]
        self.assertTrue(flags & 4096)
        names = [item.name for item in self.multiworld.itempool]
        for name in REGULAR_PATH_ITEMS:
            self.assertEqual(names.count(name), 1)
        # Validate metadata size in memory; do not generate a playable patch.
        data = dict(game=GAME, format_version=1, player=self.player,
                    player_name='Tester', slot_data=slot)
        validate_manifest(data)
        self.assertLessEqual(len(json.dumps(data).encode()), MAX_MANIFEST)


class AllPathsOverridesOpenTest(AllPathsOnTest):
    options = dict(lock_all_paths=True, world_progression='open', starting_world='world_a', accessibility='minimal')

    def test_tower_routes_stay_item_gated(self):
        slot = self.world.fill_slot_data()
        for bit, row in enumerate(MAP_DATA['rights']):
            if row['kind'] == 'tower':
                self.assertIn(row['name'], self.world.path_names)
                self.assertFalse(slot['default_paths'] & (1 << bit))
        bit = PATH_BITS[PATH_ITEMS['World A Access']]
        self.assertTrue(slot['default_paths'] & (1 << bit))

