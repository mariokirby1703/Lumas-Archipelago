import asyncio
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock

from .test_gameplay import GameplayEngine, manifest
from ..client.client import NewerContext
from ..client.journal import Journal
from ..client.memory import GameMemory
from ..protocol import settings_bytes


class DeathLinkTest(unittest.IsolatedAsyncioTestCase):
    async def test_receive_queue_ack_dedup_and_no_echo(self):
        with TemporaryDirectory() as directory:
            data = manifest()
            data['slot_data']['death_link'] = True
            ctx = NewerContext(manifest=data, cache_root=directory)
            engine = GameplayEngine()
            engine.manifest = data
            ctx.memory = GameMemory(data, engine)
            ctx.memory.address = engine.address
            ctx.journal = Journal(Path(directory) / 'journal.json', data)
            ctx.binding_valid = True
            ctx.slot = 1
            ctx.send_death = AsyncMock()
            try:
                self.assertIn('DeathLink', ctx.tags)
                snapshot = ctx.memory.read_at(engine.address)
                snapshot['live'] = True
                await ctx.sync_deathlink(snapshot)
                # Remote clock skew is allowed; duplicate source/time is ignored.
                event = dict(source='Other Player', time=ctx.last_death_link - 10, cause='test')
                ctx.on_deathlink(event)
                self.assertTrue(ctx.deathlink_pending)
                await ctx.sync_deathlink(snapshot)
                self.assertEqual(struct.unpack_from('>I', engine.events, 4152)[0], 1)
                # Another poll never creates a second request while awaiting acknowledgement.
                await ctx.sync_deathlink(snapshot)
                self.assertEqual(struct.unpack_from('>I', engine.events, 4152)[0], 1)
                struct.pack_into('>I', engine.events, 4156, 1)
                struct.pack_into('>I', engine.events, 4164, 1)
                snapshot = ctx.memory.read_at(engine.address)
                snapshot['live'] = True
                await ctx.sync_deathlink(snapshot)
                self.assertFalse(ctx.deathlink_pending)
                ctx.send_death.assert_not_awaited()
                ctx.on_deathlink(event)
                self.assertFalse(ctx.deathlink_pending)
                # A subsequent natural death is sent once and persisted before sending.
                struct.pack_into('>I', engine.events, 4160, 1)
                snapshot = ctx.memory.read_at(engine.address)
                snapshot['live'] = True
                await ctx.sync_deathlink(snapshot)
                await ctx.sync_deathlink(snapshot)
                ctx.send_death.assert_awaited_once()
                ctx.journal = Journal(ctx.journal.path, data)
                await ctx.sync_deathlink(snapshot)
                ctx.send_death.assert_awaited_once()
            finally:
                await ctx.shutdown()

    async def test_disabled_and_offline_do_not_send_or_queue(self):
        with TemporaryDirectory() as directory:
            data = manifest()
            ctx = NewerContext(manifest=data, cache_root=directory)
            ctx.journal = Journal(Path(directory) / 'journal.json', data)
            ctx.send_death = AsyncMock()
            try:
                self.assertNotIn('DeathLink', ctx.tags)
                ctx.binding_valid = True
                ctx.on_deathlink(dict(source='Other', time=ctx.last_death_link + 1))
                self.assertFalse(ctx.deathlink_pending)
                await ctx.sync_deathlink(dict(session='a', natural_deaths=0))
                await ctx.sync_deathlink(dict(session='a', natural_deaths=1))
                ctx.send_death.assert_not_awaited()
                data['slot_data']['death_link'] = True
                ctx.binding_valid = False
                await ctx.sync_deathlink(dict(session='a', natural_deaths=2))
                ctx.binding_valid = True
                await ctx.sync_deathlink(dict(session='a', natural_deaths=2))
                ctx.send_death.assert_not_awaited()
            finally:
                await ctx.shutdown()

    def test_settings_flag_and_owned_write_bounds(self):
        data = manifest()
        data['slot_data']['death_link'] = True
        self.assertTrue(struct.unpack_from('>I', settings_bytes(data), 16)[0] & 16)
        engine = GameplayEngine()
        engine.manifest = data
        memory = GameMemory(data, engine)
        memory.address = engine.address
        snapshot = memory.read_at(engine.address)
        snapshot['live'] = True
        before = bytes(engine.events)
        self.assertEqual(memory.request_death_link(snapshot), (snapshot['session'], 1))
        self.assertEqual(before[:4152], bytes(engine.events[:4152]))
        self.assertEqual(before[4156:], bytes(engine.events[4156:]))
        self.assertEqual(memory.request_death_link(snapshot), (snapshot['session'], 1))
