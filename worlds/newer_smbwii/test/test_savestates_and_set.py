import asyncio
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from ..client.client import NewerContext, NewerCommandProcessor
from ..client.journal import Journal
from ..client.memory import GameMemory, GameNotReady
from ..client.unlocks import POWERUP_FORMS, parse_powerup
from ..Items import EXTRA_LIFE_ID
from ..Items import UNLOCKS, PATH_ITEMS, STAR_COIN_ID
from NetUtils import NetworkItem
from ..Locations import GAMEPLAY_BASE
from ..protocol import DEBUG_EVENT_SIZE, decode_snapshot
from .test_gameplay import GameplayEngine, manifest
from .test_protocol import mailbox


class DebugEngine(GameplayEngine):
    def __init__(self):
        super().__init__()
        self.events = bytearray(struct.pack('>8sII', b'NSMWAPE1', 5, DEBUG_EVENT_SIZE)
                                + bytes(DEBUG_EVENT_SIZE - 16))
        struct.pack_into('>I', self.data, 92, DEBUG_EVENT_SIZE)
        struct.pack_into('>I', self.data, 60, 2)

    def write_bytes(self, address, data):
        offset = address - self.event_address
        if (4168 <= offset and offset + len(data) <= 4232) or (4296 <= offset and offset + len(data) <= 4304):
            self.writes.append(('events', offset, bytes(data)))
            self.events[offset:offset + len(data)] = data
        else:
            super().write_bytes(address, data)


class SavestateJournalTest(unittest.TestCase):
    def test_rewind_replays_missing_receipts_but_preserves_checks_and_overrides(self):
        with TemporaryDirectory() as directory:
            j = Journal(Path(directory) / 'journal.json', manifest())
            before = dict(session='test', applied=0, checked=0, locations=[], heartbeat=10, sequence=20)
            j.observe(before)
            j.intent(1, EXTRA_LIFE_ID, before)
            after = dict(before, applied=1, checked=1, locations=[GAMEPLAY_BASE], heartbeat=12, sequence=24)
            j.observe(after)
            j.acknowledge_unlock(2, after)
            j.remember_unlocks(15)
            j.override_unlocks(2, False)
            j.remember_progression(8, 3)
            self.assertTrue(j.observe(before))
            self.assertEqual(j.data['cursor'], 0)
            self.assertEqual(j.data['checked'], 1)
            self.assertEqual(j.data['locations'], [GAMEPLAY_BASE])
            self.assertEqual(j.effective_unlocks(), (j.baseline | 15) & ~2)
            self.assertEqual((j.data['paths'], j.data['stars']), (8, 3))
            self.assertEqual(j.intent(1, EXTRA_LIFE_ID, before)['index'], 1)
            j.observe(after)
            self.assertEqual(j.data['cursor'], 1)
            j.observe(dict(after, applied=5, heartbeat=100, sequence=200))
            self.assertEqual(j.data['cursor'], 5)
            self.assertFalse(j.observe(dict(before, session='fresh-boot')))
            self.assertEqual(j.data['cursor'], 5)  # Normal restarts don't replay saved consumables.
            restored = Journal(j.path, manifest())
            self.assertTrue(restored.observe(before))  # A known older boot restored from a state.
            self.assertEqual(restored.data['cursor'], 0)

    def test_shallow_state_load_and_counter_wrap(self):
        with TemporaryDirectory() as directory:
            j = Journal(Path(directory) / 'journal.json', manifest())
            state = dict(session='test', applied=0, checked=0, heartbeat=100, sequence=200)
            j.observe(state)
            self.assertTrue(j.observe(dict(state, heartbeat=80, sequence=160)))
            j.observe(dict(state, heartbeat=0xFFFFFFFF, sequence=0xFFFFFFFE))
            self.assertFalse(j.observe(dict(state, heartbeat=0, sequence=0)))


class SavestateMemoryTest(unittest.TestCase):
    def memory(self):
        engine = DebugEngine()
        memory = GameMemory(engine.manifest, engine)
        memory.address = engine.address
        return engine, memory

    def test_unlock_request_is_reissued_after_ram_rollback(self):
        engine, memory = self.memory()
        state = dict(memory.read_at(engine.address), live=True)
        memory.sync_unlocks(15, state)
        first = memory.unlock_commit
        struct.pack_into('>II', engine.data, 120, first, 1)
        state = dict(memory.read_at(engine.address), live=True)
        self.assertTrue(memory.sync_unlocks(15, state))
        struct.pack_into('>III', engine.data, 116, 0, 0, 0)
        state = dict(memory.read_at(engine.address), live=True)
        self.assertFalse(memory.sync_unlocks(15, state))
        self.assertGreater(memory.unlock_commit, first)

    def test_mid_delivery_rewind_does_not_skip_restored_away_receipts(self):
        engine, memory = self.memory()
        state = dict(memory.read_at(engine.address), applied=3, heartbeat=100, sequence=200, live=True)
        pending = {'session': state['session'], 'index': 4, 'item': EXTRA_LIFE_ID}
        with self.assertRaises(GameNotReady):
            memory.deliver(pending, state)
        self.assertEqual(engine.writes, [])

    def test_incomplete_frame_does_not_discard_the_game_hook(self):
        engine, memory = self.memory()
        struct.pack_into('>I', engine.data, 52, 3)
        with self.assertRaises(GameNotReady):
            memory.poll()
        self.assertEqual(memory.address, engine.address)
        struct.pack_into('>I', engine.data, 52, 4)
        self.assertEqual(memory.poll()['sequence'], 4)
        self.assertEqual(engine.writes, [])

    def test_set_commit_ack_and_reload_retry_are_separate_from_ap_inbox(self):
        engine, memory = self.memory()
        state = dict(memory.read_at(engine.address), live=True)
        request = {'value': 4}
        self.assertFalse(memory.set_powerup(request, state))
        first = request['token']
        self.assertEqual(struct.unpack_from('>2I', engine.events, 4296), (first, 4))
        self.assertEqual(bytes(engine.data[96:108]), bytes(12))
        writes = len(engine.writes)
        self.assertFalse(memory.set_powerup(request, dict(memory.read_at(engine.address), live=True)))
        self.assertEqual(len(engine.writes), writes)
        struct.pack_into('>2I', engine.events, 4296, 0, 0)  # Restore an earlier state.
        self.assertFalse(memory.set_powerup(request, dict(memory.read_at(engine.address), live=True)))
        self.assertGreater(request['token'], first)
        collision = request['token']
        struct.pack_into('>4I', engine.events, 4296, collision, 7, collision, 1)
        self.assertFalse(memory.set_powerup(request, dict(memory.read_at(engine.address), live=True)))
        self.assertGreater(request['token'], collision)  # A forward state may reuse a token for another form.
        struct.pack_into('>2I', engine.events, 4304, request['token'], 1)
        self.assertTrue(memory.set_powerup(request, dict(memory.read_at(engine.address), live=True)))
        self.assertEqual(struct.unpack_from('>I', engine.data, 72)[0], 0)

    def test_previous_native_states_are_readable_but_not_a_different_seed(self):
        engine = GameplayEngine()
        engine.data[16:32] = bytes.fromhex('597136e9599dd7a9695b1bebf25324ec')
        state = decode_snapshot(engine.data, engine.manifest)
        self.assertEqual(state['applied'], 0)
        memory = GameMemory(engine.manifest, engine)
        memory.address = engine.address
        state = dict(memory.read_at(engine.address), live=True)
        self.assertFalse(state['debug_supported'])
        self.assertEqual(state['unlock_width'], 40)
        self.assertFalse(memory.sync_unlocks((1 << 42)-1, state))
        self.assertEqual(struct.unpack_from('>2I', engine.data, 108), (0xFFFFFFFF,255))
        with self.assertRaises(GameNotReady):
            memory.set_powerup({'value': 4}, state)
        engine.data[32] ^= 1
        with self.assertRaises(ValueError):
            memory.read_at(engine.address)


class LocalSetAndWatcherTest(unittest.IsolatedAsyncioTestCase):
    async def test_resync_batches_progression_without_skipping_consumables(self):
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=manifest(), cache_root=directory)
            ctx.journal = Journal(Path(directory) / 'journal.json', manifest())
            ctx.installation = {'prepared': True}
            ctx.binding_valid = True
            ctx.slot = 1
            codes = [UNLOCKS['Run'], next(iter(PATH_ITEMS.values())), STAR_COIN_ID, EXTRA_LIFE_ID]
            ctx.items_received = [NetworkItem(code, -1, 1, 1) for code in codes]
            engine = DebugEngine()
            base = dict(GameMemory(engine.manifest, engine).read_at(engine.address), live=True)
            states = [dict(base, heartbeat=i, sequence=i * 2, applied=4 if i == 3 else 0) for i in (1, 2, 3)]
            cursors = []
            def poll():
                cursors.append(ctx.journal.data['cursor'])
                value = states.pop(0)
                if not states:
                    ctx.exit_event.set()
                return value
            delivered = []
            ctx.memory = SimpleNamespace(poll=poll, sync_unlocks=lambda *args: True,
                                         deliver=lambda pending, snapshot: delivered.append(dict(pending)))
            try:
                await asyncio.wait_for(ctx.game_watcher(), 3)
                self.assertEqual(cursors, [0, 3, 3])
                self.assertEqual([(p['index'], p['item']) for p in delivered], [(4, EXTRA_LIFE_ID)])
                self.assertEqual(ctx.journal.data['cursor'], 4)
            finally:
                await ctx.shutdown()

    async def test_short_commands_do_not_grant_unlocks_or_fake_ap_items(self):
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=manifest(), cache_root=directory)
            processor = NewerCommandProcessor(ctx)
            try:
                for name, value in POWERUP_FORMS.items():
                    processor('/set ' + name)
                    self.assertEqual(ctx.local_powerup_request, {'value': value})
                    self.assertEqual(parse_powerup(name.upper()), value)
                for bad in ('', 'super mushroom', 'unknown'):
                    with self.assertRaises(ValueError):
                        parse_powerup(bad)
                self.assertEqual(ctx.items_received, [])
                self.assertIsNone(ctx.journal)
            finally:
                await ctx.shutdown()

    async def test_watcher_continues_sending_new_checks_after_state_load(self):
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=manifest(), cache_root=directory)
            ctx.journal = Journal(Path(directory) / 'journal.json', manifest())
            ctx.installation = {'prepared': True}
            ctx.binding_valid = True
            ctx.slot = 1
            engine = DebugEngine()
            reader = GameMemory(engine.manifest, engine)
            base = dict(reader.read_at(engine.address), live=True)
            states = [dict(base, heartbeat=100, sequence=200, locations=[GAMEPLAY_BASE]),
                      dict(base, heartbeat=90, sequence=180, locations=[]),
                      dict(base, heartbeat=91, sequence=182, locations=[GAMEPLAY_BASE + 1])]
            invalidated = []
            def poll():
                state = states.pop(0)
                if not states:
                    ctx.exit_event.set()
                return state
            ctx.memory = SimpleNamespace(poll=poll, invalidate_sync=lambda: invalidated.append(True),
                                         sync_unlocks=lambda *args: True)
            sent = []
            async def checks(values):
                sent.append(set(values))
                ctx.checked_locations.update(values)
            ctx.check_locations = checks
            try:
                await asyncio.wait_for(ctx.game_watcher(), 3)
                self.assertEqual(invalidated, [True])
                self.assertEqual(sent, [{GAMEPLAY_BASE}, {GAMEPLAY_BASE, GAMEPLAY_BASE + 1}])
                self.assertEqual(set(ctx.journal.data['locations']), {GAMEPLAY_BASE, GAMEPLAY_BASE + 1})
            finally:
                await ctx.shutdown()
