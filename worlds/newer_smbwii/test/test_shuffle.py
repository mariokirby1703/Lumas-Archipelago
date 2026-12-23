import json
import random
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from .test_gameplay import GameplayWorldTest
from ..shuffle import POOL, SLOT_COUNT, LEVEL_BY_SLOT, make_mapping, validate_mapping, course_for_location, label
from ..Locations import FLAGPOLES, GAMEPLAY_LOCATIONS, GAMEPLAY_BASE, locations_for_slot, BOWSER_LOCATION
from ..protocol import level_mapping_bytes, resource_bytes
from ..Options import DeathLink
from ..music import shuffled_groups, is_looping, prepare_music
from ..Patch import MAX_MANIFEST, validate_manifest


class ShuffleDataTest(unittest.TestCase):
    def test_pool_and_fixed_exceptions(self):
        self.assertEqual(len(POOL), 130)
        self.assertEqual(len(set(POOL)), len(POOL))
        self.assertIn(next(i for i, r in LEVEL_BY_SLOT.items() if r['name'] == 'Yoshi Woods'), POOL)
        for i, row in LEVEL_BY_SLOT.items():
            if row['name'] in ("Yoshi's House", 'Yoshi House') or row['display_level'] in (37, 38):
                self.assertNotIn(i, POOL)
        self.assertNotIn(7 * 42 + 24, POOL)
        self.assertNotIn(7 * 42 + 23, POOL)
        self.assertTrue(any(LEVEL_BY_SLOT[i]['display_level'] == 21 for i in POOL))

    def test_all_switch_palaces_can_swap_with_normal_courses(self):
        palaces = {i for i, row in LEVEL_BY_SLOT.items() if row['display_level'] in (39, 40, 41, 42)}
        self.assertEqual(palaces, {30, 3*42+30, 6*42+30, 9*42+30})
        self.assertTrue(palaces.issubset(POOL))
        for palace in sorted(palaces):
            mapping = list(range(SLOT_COUNT))
            mapping[0], mapping[palace] = palace, 0
            self.assertEqual(validate_mapping(mapping), mapping)
            wire = level_mapping_bytes({'slot_data': {'level_mapping': mapping}})
            self.assertEqual(struct.unpack_from('>H', wire, 16)[0], palace)
            self.assertEqual(struct.unpack_from('>H', wire, 16 + 2*palace)[0], 0)
            # Palace checks retain their original identity even at a normal slot.
            name = label(palace) + ' - Level Clear'
            code = GAMEPLAY_LOCATIONS[name]
            self.assertEqual(course_for_location(code), palace)
            self.assertIn(name, locations_for_slot({'verified_goal_checks': True}))
        shuffled = make_mapping(random.Random(123), True)
        self.assertTrue(any(shuffled[i] not in palaces for i in palaces))

    def test_permutation_and_wire_format(self):
        mapping = make_mapping(random.Random(123), True)
        self.assertEqual(mapping, make_mapping(random.Random(123), True))
        self.assertEqual(validate_mapping(mapping), mapping)
        self.assertNotEqual(mapping, list(range(SLOT_COUNT)))
        self.assertEqual(make_mapping(random.Random(123), False), list(range(SLOT_COUNT)))
        self.assertTrue(all(mapping[i] == i for i in set(range(SLOT_COUNT)) - set(POOL)))
        data = level_mapping_bytes({'slot_data': {'level_mapping': mapping}})
        self.assertEqual(len(data), 856)
        self.assertEqual(struct.unpack_from('>8sII', data), (b'APLVL001', 1, 856))
        self.assertEqual(list(struct.unpack_from('>420H', data, 16)), mapping)
        for bad in (mapping[:-1], [True] + mapping[1:], [0] * SLOT_COUNT):
            with self.assertRaises(ValueError):
                validate_mapping(bad)
        bad = mapping.copy()
        bad[318], bad[0] = bad[0], bad[318]
        with self.assertRaises(ValueError):
            validate_mapping(bad)

    def test_flagpole_sanity_and_original_identity(self):
        self.assertEqual(len(FLAGPOLES), 105)
        self.assertEqual(len({(r['world'], r['level']) for r in FLAGPOLES}), 105)
        off = locations_for_slot({'flagpole_tip_sanity': False})
        on = locations_for_slot({'flagpole_tip_sanity': True})
        self.assertEqual(len(on) - len(off), 107)
        for row in FLAGPOLES:
            code = GAMEPLAY_BASE + row['index']
            self.assertEqual(course_for_location(code), row['world'] * 42 + row['level'])
            self.assertIn(code, on.values())
            self.assertNotIn(code, off.values())
        self.assertEqual(DeathLink.display_name, 'Death Link')
        maps = json.loads(resource_bytes('data/map_catalogue.json'))
        self.assertEqual({r['bit'] for r in maps['blue_routes']}, set(range(8)))

    def test_only_looping_music_is_a_source_or_target(self):
        catalogue = json.loads(resource_bytes('data/music_catalogue.json'))['native']
        finite = {f for r in catalogue for f, loop in zip(r['files'], r['looping']) if not loop}
        self.assertEqual(len(finite), 21)
        pairs = list(shuffled_groups(catalogue, random.Random(12)))
        used = {f for pair in pairs for r in pair for f in r['files']}
        self.assertFalse(used & finite)
        for name in ('DOWN', 'COURSE_CLEAR', 'DEMO_OP'):
            rows = [r for r in catalogue if name in r['name']]
            self.assertTrue(rows, name)
            self.assertTrue(all(not any(r['looping']) for r in rows))
        header = bytearray(128)
        header[:4] = b'RSTM'
        struct.pack_into('>I', header, 16, 32)
        struct.pack_into('>I', header, 44, 24)
        self.assertFalse(is_looping(header))
        header[65] = 1
        self.assertTrue(is_looping(header))

    def test_real_music_overlay_keeps_finite_file_references(self):
        root = Path(__file__).resolve().parents[1]
        resources = next((root / 'local/runtime-cache/resources').glob('*/NewerSMBW'), None)
        if resources is None:
            self.skipTest('Optional local validated Newer resources are unavailable')
        original = (resources / 'Music/rsar/wii_mj2d_sound.brsar').read_bytes()
        base = struct.unpack_from('>I', original, 24)[0] + 8
        table = base + struct.unpack_from('>I', original, base + 28)[0]
        with TemporaryDirectory() as directory:
            mappings = prepare_music(resources.parent, directory, 'music-overlay-regression')
            archive = next(p for target, p in mappings if target == '/Sound/wii_mj2d_sound.brsar')
            patched = archive.read_bytes()
        changed = 0
        for row in json.loads(resource_bytes('data/music_catalogue.json'))['native']:
            for file_id, looping in zip(row['files'], row['looping']):
                offset = table + 4 + file_id * 8
                before, after = original[offset:offset+8], patched[offset:offset+8]
                if not looping:
                    self.assertEqual(before, after, row['name'])
                changed += before != after
        self.assertGreater(changed, 20)


class ShuffleWorldTest(GameplayWorldTest):
    def test_shuffled_hints_and_manifest_fit(self):
        slot = self.world.fill_slot_data()
        self.assertTrue(slot['level_shuffle'])
        self.assertTrue(slot['flagpole_tip_sanity'])
        mapping = slot['level_mapping']
        hints = {}
        self.world.extend_hint_information(hints)
        moved = 0
        for name, code in locations_for_slot(slot).items():
            course = course_for_location(code)
            if course in POOL:
                physical = mapping.index(course)
                self.assertEqual(hints[self.player][code], label(physical))
                self.assertTrue(name.startswith(label(course)))
                moved += physical != course
        self.assertGreater(moved, 0)
        self.assertNotIn(BOWSER_LOCATION, hints[self.player])
        manifest = dict(game=self.world.game, format_version=1, player=self.player,
                        player_name='Luma', slot_data=slot)
        validate_manifest(manifest)
        self.assertLess(len(json.dumps(manifest).encode()), MAX_MANIFEST)
        invalid = dict(manifest, slot_data={k: v for k, v in slot.items() if k != 'level_mapping'})
        with self.assertRaisesRegex(ValueError, 'Missing level shuffle'):
            validate_manifest(invalid)


class UnshuffledWorldTest(GameplayWorldTest):
    options = {'accessibility': 'minimal', 'level_shuffle': False, 'flagpole_tip_sanity': False}

    def test_disabled_has_no_shuffle_hints_or_tip_checks(self):
        self.assertEqual(self.world.level_mapping, list(range(SLOT_COUNT)))
        hints = {}
        self.world.extend_hint_information(hints)
        self.assertEqual(hints[self.player], {})
        self.assertFalse(any(' - Flagpole Tip' in loc.name for loc in self.multiworld.get_locations(self.player)))
