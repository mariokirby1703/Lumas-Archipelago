import json
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from test.bases import WorldTestBase
from ..Items import (GAME, BASE_PATH_ITEMS, PATH_ITEMS, PATH_BITS, REGULAR_PATHS,
                     REGULAR_PATH_ITEMS, BONUS_TOWER_PATHS, MAP_DATA, progression_snapshot)
from ..Options import WorldProgression, NewerSMBWOptions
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
    def test_legacy_high_route_bit_survives_new_smaller_catalogue(self):
        from ..Items import PATH_BIT_COUNT
        from ..client.journal import Journal
        bit=len(MAP_DATA["rights"])+281
        self.assertGreaterEqual(bit,len(PATH_ITEMS))
        self.assertEqual(PATH_BIT_COUNT,324)
        self.assertEqual(progression_snapshot([0x4E560000+281])[0],1<<bit)
        with TemporaryDirectory() as directory:
            path=Path(directory)/'journal.json'
            journal=Journal(path,manifest());journal.data['paths']=1<<bit;journal.save()
            self.assertEqual(Journal(path,manifest()).data['paths'],1<<bit)

    def test_fork_routes_share_approach_but_gate_each_destination(self):
        from ..map_patch import MapFile
        root=Path(__file__).resolve().parents[1]
        path=root/'notes/Newer Super Mario Bros Wii Mod Files/NewerSMBW/Maps/YoshiIsland.kpbin.LZ'
        if not path.exists():self.skipTest('Optional original Newer map unavailable')
        m=MapFile(path.read_bytes())
        rules=json.loads((root/'data/regular_path_rules.json').read_text())
        def evaluate(expr,mask):
            if 'bit' in expr:return bool(mask&(1<<expr['bit']))
            values=[evaluate(t,mask) for t in expr['terms']]
            return all(values) if expr['kind']=='and' else any(values)
        def reachable(mask):
            available={i:bool(m.data[p+16]) for i,p in enumerate(m.paths)}
            for r in MAP_DATA['paths']:
                if r['map']==0:available[r['path']]=bool(mask&(1<<r['bit']))
            for r in rules:
                if r['map']==0:
                    for p in r['paths']:available[p]=evaluate(r['expression'],mask)
            for r in MAP_DATA['blue_routes']:
                if r['map']==0:available[r['path']]=True
            seen={m.nodes[7]};queue=list(seen)
            while queue:
                node=queue.pop()
                for i,p in enumerate(m.paths):
                    if not available[i] or node not in(m.u(p),m.u(p+4)):continue
                    other=m.u(p+4) if m.u(p)==node else m.u(p)
                    if other not in seen:seen.add(other);queue.append(other)
            return seen
        left=1<<PATH_BITS[PATH_ITEMS['1-2 to 1-3 Path']]
        right=1<<PATH_BITS[PATH_ITEMS['1-2 to 1-4 Path']]
        self.assertIn(m.nodes[15],reachable(left));self.assertNotIn(m.nodes[17],reachable(left))
        self.assertIn(m.nodes[17],reachable(right));self.assertNotIn(m.nodes[15],reachable(right))
        self.assertTrue({m.nodes[15],m.nodes[17]}<=reachable(left|right))

    def test_choice_modes_and_legacy_patch_flags(self):
        for choice, expected in ((0, 0), (2, 4096), (1, 256)):
            data = settings_bytes({'slot_data': {'world_progression': choice}})
            self.assertEqual(struct.unpack_from('>I', data, 16)[0] & (256 | 4096), expected)
        for old_mode in (0, 1):
            data = settings_bytes({'slot_data': {'world_progression': old_mode, 'lock_all_paths': True}})
            self.assertTrue(struct.unpack_from('>I', data, 16)[0] & 4096)

    def test_routes_have_one_item_without_overlapping_special_paths(self):
        self.assertEqual(WorldProgression.default, 0)
        self.assertNotIn("lock_all_paths", NewerSMBWOptions.type_hints)
        self.assertEqual(list(WorldProgression.name_lookup.values()), ["progressive", "path_unlock_items", "open_world"])
        self.assertEqual(WorldProgression.get_option_name(2), "Path Unlock Items")
        self.assertEqual(WorldProgression.get_option_name(1), "Open World")
        self.assertEqual(WorldProgression.from_any('progressive_path_locks').value, 2)
        self.assertEqual(WorldProgression.from_any('open').value, 1)
        self.assertEqual(len(REGULAR_PATH_ITEMS), 128)
        self.assertEqual(len(PATH_ITEMS), len(BASE_PATH_ITEMS) + len(REGULAR_PATH_ITEMS) - len(BONUS_TOWER_PATHS))
        existing = {(row['map'], row['path']) for row in MAP_DATA['paths']}
        rules = json.loads(__import__('pkgutil').get_data('worlds.newer_smbwii', 'data/regular_path_rules.json'))
        added = [(row['map'], path) for row in rules for path in row['paths']]
        self.assertEqual(len(added), len(set(added)))
        self.assertFalse(existing & set(added))
        self.assertFalse({(r['map'],r['path']) for r in MAP_DATA['blue_routes']} & set(added))
        self.assertFalse(any(mid == 13 for mid, _ in added))
        self.assertIn('6-1 to 6-2 Path', REGULAR_PATH_ITEMS)
        self.assertIn('3-Airship to 4-1 Path', REGULAR_PATH_ITEMS)
        self.assertIn('1-8 Switch Shift Grove - Secret Exit Path', BASE_PATH_ITEMS)
        self.assertFalse(any('Junction' in name or ' - Path' in name for name in REGULAR_PATH_ITEMS))
        for rule in rules:
            def validate(expr):
                if 'bit' in expr:self.assertLess(expr['bit'],len(PATH_ITEMS))
                else:
                    self.assertIn(expr['kind'],('and','or'))
                    for term in expr['terms']:validate(term)
            validate(rule['expression'])
        codes = list(REGULAR_PATH_ITEMS.values())
        self.assertEqual(PATH_BITS[codes[0]], len(MAP_DATA["rights"]))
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
        self.assertEqual(set(self.world.path_names) & set(REGULAR_PATH_ITEMS), set(BONUS_TOWER_PATHS))


class AllPathsOnTest(WorldTestBase):
    game = GAME
    options = dict(world_progression='path_unlock_items', starting_world='world_6', accessibility='minimal')

    def test_on_adds_every_route_once_and_sets_native_flag(self):
        slot = self.world.fill_slot_data()
        self.assertTrue(slot['lock_all_paths'])
        self.assertEqual(slot['path_layout'], 2)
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


class ProgressivePathLocksStartingWorldATest(AllPathsOnTest):
    options = dict(world_progression='path_unlock_items', starting_world='world_a', accessibility='minimal')

    def test_tower_routes_stay_item_gated(self):
        slot = self.world.fill_slot_data()
        for bit, row in enumerate(MAP_DATA['rights']):
            if row['kind'] == 'tower':
                self.assertIn(row['name'], self.world.path_names)
                self.assertFalse(slot['default_paths'] & (1 << bit))
        bit = PATH_BITS[PATH_ITEMS['Goldwood Forest Travel Pass']]
        self.assertTrue(slot['default_paths'] & (1 << bit))

