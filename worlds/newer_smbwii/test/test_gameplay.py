import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
import asyncio
from unittest.mock import AsyncMock

from test.bases import WorldTestBase
from ..Items import GAME, UNLOCKS, unlock_mask
from ..Locations import GAMEPLAY_LOCATIONS, GAMEPLAY_BASE, LOCATION_INDEX, RED_RINGS, locations_for_slot
from ..Patch import validate_manifest, read_patch
from ..protocol import config_bytes
from ..client.memory import GameMemory
from ..client.journal import Journal
from .test_installer import game_manifest
from .test_protocol import FakeEngine, mailbox
from NetUtils import NetworkItem
from ..Items import EXTRA_LIFE_ID


def manifest():
    data = game_manifest()
    data["slot_data"].update(mode="gameplay", gameplay_unlocks=1, location_schema=2,
                             diagnostic_checks=len(locations_for_slot({})))
    return data


class GameplayWorldTest(WorldTestBase):
    game = GAME
    options = {"accessibility": "minimal"}

    def test_pool_and_schema(self):
        self.assertEqual(sum(loc.address is not None for loc in self.multiworld.get_locations(self.player)), len(locations_for_slot(self.world.fill_slot_data())))
        self.assertEqual(len(self.multiworld.itempool), len(locations_for_slot(self.world.fill_slot_data())))
        for name in UNLOCKS:
            self.assertEqual(sum(item.name == name for item in self.multiworld.itempool), 0 if name == "Super Mushroom" else 1)
        self.assertEqual(len(UNLOCKS), 42)
        self.assertEqual(sum(item.name == "Star Coin" for item in self.multiworld.itempool), 189)
        self.assertFalse(any(loc.name.startswith('9-Shop ') for loc in self.multiworld.get_locations(self.player)))
        self.assertEqual(self.world.fill_slot_data()["mode"], "gameplay")
        self.assertFalse(self.multiworld.completion_condition[self.player](self.multiworld.state))
        self.multiworld.state.collect(self.get_item_by_name("Victory"))
        self.assertTrue(self.multiworld.completion_condition[self.player](self.multiworld.state))

    def test_output_roundtrip(self):
        with TemporaryDirectory() as directory:
            self.world.generate_output(directory)
            path, = Path(directory).glob("*.apnewersmbw")
            self.assertEqual(read_patch(path)["slot_data"], self.world.fill_slot_data())


class GameplayEngine(FakeEngine):
    event_address = 0x81002000

    def __init__(self):
        super().__init__()
        self.manifest = manifest()
        self.data = mailbox(self.manifest, checked=0)
        struct.pack_into(">II", self.data, 88, self.event_address, 4168)
        self.events = bytearray(struct.pack(">8sII", b"NSMWAPE1", 3, 4168) + b"\0" * 4152)

    def read_bytes(self, address, size):
        if address == self.event_address and size == len(self.events):
            return self.events
        return super().read_bytes(address, size)

    def write_bytes(self, address, data):
        offset = address - self.address
        if (self.event_address + 4112 <= address and address + len(data) <= self.event_address + 4132) or (address == self.event_address + 4152 and len(data) == 4):
            self.events[address-self.event_address:address-self.event_address+len(data)] = data
            return
        assert 96 <= offset and offset + len(data) <= 120
        self.writes.append((offset, bytes(data)))
        self.data[offset:offset + len(data)] = data

    def check(self, index):
        offset = 16 + (index >> 5) * 4
        value, = struct.unpack_from(">I", self.events, offset)
        struct.pack_into(">I", self.events, offset, value | 1 << (index & 31))


class GameplayTransportTest(unittest.TestCase):
    def test_catalogue_distinct_events(self):
        self.assertEqual(len(GAMEPLAY_LOCATIONS), len(set(GAMEPLAY_LOCATIONS.values())))
        self.assertEqual(len(RED_RINGS), 87)
        self.assertEqual(len([name for name in GAMEPLAY_LOCATIONS if "Red Ring" in name]), 87)
        self.assertEqual(len([name for name in GAMEPLAY_LOCATIONS if "Purchase" in name]), 60)
        self.assertEqual(len([name for name in GAMEPLAY_LOCATIONS if "Challenge Complete" in name]), 8)
        self.assertTrue(all(0 <= index < 32768 for index in LOCATION_INDEX))
        # A normal clear and its secret exit can never alias a coin or a ring.
        self.assertTrue({0, 1, 2, 3, 6}.issubset(LOCATION_INDEX))

    def test_config_opt_in_and_manifest(self):
        data = manifest()
        validate_manifest(data)
        self.assertEqual(struct.unpack_from(">I", config_bytes(data), 52)[0], 1)
        self.assertEqual(struct.unpack_from(">I", config_bytes(game_manifest()), 52)[0], 0)
        data["slot_data"]["location_schema"] = 999
        with self.assertRaises(ValueError):
            validate_manifest(data)

    def test_event_bitset_and_durable_offline_checks(self):
        engine = GameplayEngine()
        memory = GameMemory(engine.manifest, engine)
        memory.address = engine.address
        for index in (0, 3, 6, 30005):
            engine.check(index)
        snapshot = memory.read_at(engine.address)
        expected = [GAMEPLAY_BASE + index for index in (0, 3, 6, 30005)]
        self.assertEqual(set(snapshot["locations"]), set(expected))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = Journal(path, engine.manifest)
            journal.observe(snapshot)
            self.assertEqual(journal.data["locations"], expected)
            restarted = Journal(path, engine.manifest)
            self.assertEqual(restarted.data["locations"], expected)
        self.assertEqual(engine.writes, [])

    def test_reject_event_pointer_and_header(self):
        for pointer in (0, 0x81002001, 0x817FFFF0, 0x94000000):
            engine = GameplayEngine()
            struct.pack_into(">I", engine.data, 88, pointer)
            memory = GameMemory(engine.manifest, engine)
            with self.assertRaises(ValueError):
                memory.read_at(engine.address)
            self.assertEqual(engine.writes, [])
        engine = GameplayEngine()
        engine.events[0] = 0
        with self.assertRaises(ValueError):
            GameMemory(engine.manifest, engine).read_at(engine.address)

    def test_absolute_unlock_commit_ack_and_restart(self):
        engine = GameplayEngine()
        memory = GameMemory(engine.manifest, engine)
        memory.address = engine.address
        snapshot = memory.read_at(engine.address)
        snapshot["live"] = True
        mask = unlock_mask(UNLOCKS.values())
        self.assertEqual(mask, (1 << len(UNLOCKS)) - 1)
        self.assertFalse(memory.sync_unlocks(mask, snapshot))
        self.assertEqual([offset for offset, _ in engine.writes], [116, 108, 116])
        self.assertEqual(struct.unpack_from(">II", engine.data, 108), (0xFFFFFFFF, 1023))
        struct.pack_into(">II", engine.data, 120, memory.unlock_commit, 1)
        snapshot = memory.read_at(engine.address)
        snapshot["live"] = True
        self.assertTrue(memory.sync_unlocks(mask, snapshot))
        restarted = GameMemory(engine.manifest, engine)
        restarted.address = engine.address
        self.assertFalse(restarted.sync_unlocks(mask, snapshot))
        self.assertNotEqual(restarted.unlock_commit, snapshot["unlock_ack"])

    def test_unlocks_are_monotonic_and_independent_of_life_cursor(self):
        engine = GameplayEngine()
        snapshot = GameMemory(engine.manifest, engine).read_at(engine.address)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = Journal(path, engine.manifest)
            journal.remember_unlocks(1 << 35)
            journal.remember_unlocks(1)
            journal.remember_unlocks(0)
            self.assertEqual(journal.data["unlocks"], (1 << 35) | 1)
            journal.acknowledge_unlock(1, snapshot)
            restarted = Journal(path, engine.manifest)
            self.assertEqual(restarted.data["unlocks"], (1 << 35) | 1)
            self.assertEqual(restarted.data["cursor"], 1)


class StageExtractionTest(unittest.TestCase):
    def test_compression_backreferences_and_bounds(self):
        from ..tools.build_gameplay_data import decompress, rings
        self.assertEqual(decompress(bytes.fromhex("10060000106162630002")), b"abcabc")
        with self.assertRaises(ValueError):
            decompress(bytes.fromhex("10030000800000"))
        course = bytearray(128)
        struct.pack_into(">II", course, 56, 112, 16)
        with self.assertRaises(ValueError):
            rings(course)


class GameplayWatcherTest(unittest.IsolatedAsyncioTestCase):
    async def test_only_confirmed_bowser_defeat_goals_not_unlock_ownership(self):
        from ..client.client import NewerContext
        from ..Locations import BOWSER_LOCATION
        with TemporaryDirectory() as directory:
            data = manifest()
            ctx = NewerContext(manifest=data, cache_root=directory)
            ctx.journal = Journal(Path(directory) / 'journal.json', data)
            ctx.send_msgs = AsyncMock()
            ctx.binding_valid = True
            ctx.slot = 1
            try:
                ctx.items_received = [NetworkItem(code, -1, 1, 1) for code in UNLOCKS.values()]
                ctx.maybe_goal()
                self.assertFalse(ctx.finished_game)
                ctx.checked_locations = {BOWSER_LOCATION}
                ctx.maybe_goal()  # A server-side release alone is not a native defeat.
                self.assertFalse(ctx.finished_game)
                ctx.journal.data['locations'] = [BOWSER_LOCATION]
                ctx.journal.save()
                ctx.journal = Journal(ctx.journal.path, data)
                ctx.checked_locations = set()
                ctx.items_received = []
                ctx.maybe_goal()  # Wait for the real check to be registered.
                self.assertFalse(ctx.finished_game)
                ctx.checked_locations.add(BOWSER_LOCATION)
                ctx.maybe_goal()
                await asyncio.sleep(0)
                self.assertTrue(ctx.finished_game)
                ctx.send_msgs.assert_awaited_once()
                self.assertEqual(ctx.send_msgs.await_args.args[0][0]['cmd'], 'StatusUpdate')
                ctx.maybe_goal()
                await asyncio.sleep(0)
                ctx.send_msgs.assert_awaited_once()
            finally:
                await ctx.shutdown()

    async def exercise(self, connected):
        from ..client.client import NewerContext
        engine = GameplayEngine()
        struct.pack_into(">I", engine.data, 60, 1)
        engine.check(0)
        original_write = engine.write_bytes

        def write(address, data):
            original_write(address, data)
            if address == engine.address + 116 and data != b"\0" * 4:
                struct.pack_into(">II", engine.data, 120, int.from_bytes(data, "big"), 1)

        engine.write_bytes = write
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=engine.manifest, cache_root=directory)
            ctx.installation = {"test": True}
            ctx.memory = GameMemory(engine.manifest, engine)
            ctx.memory.address = engine.address
            ctx.journal = Journal(Path(directory) / "journal.json", engine.manifest)
            ctx.check_locations = AsyncMock()
            ctx.binding_valid = connected
            ctx.slot = 1 if connected else None
            mask = 1 << 35
            if connected:
                # The unlock is behind a held consumable in AP history. It must still apply in-stage.
                ctx.items_received = [NetworkItem(0x4E530010, 1, 1, 0),
                                      NetworkItem(UNLOCKS["Red Rings"], 2, 1, 1)]
            else:
                ctx.journal.remember_unlocks(mask)
            watcher = asyncio.create_task(ctx.game_watcher())
            try:
                async def wait_ack():
                    while not getattr(ctx, "unlocks_acknowledged", False):
                        await asyncio.sleep(0.01)
                await asyncio.wait_for(wait_ack(), 2)
                self.assertEqual(ctx.journal.data["unlocks"], mask)
                self.assertEqual(ctx.journal.data["cursor"], 0)
                self.assertEqual(ctx.journal.data["locations"], [GAMEPLAY_BASE])
                self.assertFalse(any(offset in (96, 100) for offset, _ in engine.writes))
                if connected:
                    ctx.check_locations.assert_awaited_with([GAMEPLAY_BASE])
                else:
                    ctx.check_locations.assert_not_awaited()
            finally:
                watcher.cancel()
                await asyncio.gather(watcher, return_exceptions=True)
                await ctx.shutdown()

    async def test_unlock_sync_ignores_queued_stage_only_trap(self):
        await self.exercise(True)

    async def test_cached_unlocks_reapply_while_offline(self):
        await self.exercise(False)
