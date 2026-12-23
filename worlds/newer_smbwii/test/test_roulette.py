import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .test_gameplay import GameplayEngine
from ..Locations import ROULETTE_BLOCKS, GAMEPLAY_BASE, locations_for_slot
from ..shuffle import course_for_location
from ..protocol import settings_bytes
from ..client.memory import GameMemory
from ..client.journal import Journal


class RouletteTest(unittest.TestCase):
    def test_option_and_stable_original_course_ids(self):
        off = locations_for_slot({'roulette_block_sanity': False})
        on = locations_for_slot({'roulette_block_sanity': True})
        self.assertEqual(len(on) - len(off), 8)
        self.assertEqual(len(ROULETTE_BLOCKS), 8)
        self.assertEqual(off, locations_for_slot({}))  # Old seeds gain no checks.
        for row in ROULETTE_BLOCKS:
            code = GAMEPLAY_BASE + row['index']
            self.assertNotIn(code, off.values())
            self.assertIn(code, on.values())
            self.assertEqual(course_for_location(code), row['world'] * 42 + row['level'])
        before = settings_bytes({'slot_data': {'roulette_block_sanity': False}})
        after = settings_bytes({'slot_data': {'roulette_block_sanity': True}})
        self.assertEqual(struct.unpack_from('>I', before, 16)[0] ^ struct.unpack_from('>I', after, 16)[0], 128)

    def test_offline_journal_and_disabled_filter(self):
        engine = GameplayEngine()
        engine.manifest['slot_data']['roulette_block_sanity'] = True
        memory = GameMemory(engine.manifest, engine)
        memory.address = engine.address
        codes = sorted(GAMEPLAY_BASE + row['index'] for row in ROULETTE_BLOCKS)
        for row in ROULETTE_BLOCKS:
            engine.check(row['index'])
        snapshot = memory.read_at(engine.address)
        self.assertEqual(sorted(snapshot['locations']), codes)
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'journal.json'
            journal = Journal(path, engine.manifest)
            journal.observe(snapshot)
            journal.observe(snapshot)
            restored = Journal(path, engine.manifest)
            self.assertEqual(restored.data['locations'], codes)
        engine.manifest['slot_data']['roulette_block_sanity'] = False
        self.assertEqual(memory.read_at(engine.address)['locations'], [])
