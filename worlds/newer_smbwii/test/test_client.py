import asyncio
import unittest
import json
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from NetUtils import NetworkItem
from ..client.client import NewerContext, NewerCommandProcessor
from ..Items import ITEM_ID
from ..Locations import LOCATION_BASE
from .test_installer import game_manifest


class ClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_rehook_preserves_connection_and_resyncs_unlocks(self):
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=game_manifest(), cache_root=directory)
            ctx.memory = Mock()
            ctx.slot = 1
            ctx.unlocks_acknowledged = True
            try:
                NewerCommandProcessor(ctx)._cmd_rehook()
                ctx.memory.reset_hook.assert_called_once_with()
                self.assertFalse(ctx.unlocks_acknowledged)
                self.assertEqual(ctx.slot, 1)
            finally:
                await ctx.shutdown()

    async def test_game_connect_uses_patch_server_once_per_live_session(self):
        data = game_manifest()
        data['server'] = 'archipelago.gg:57628'
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=data, cache_root=directory)
            ctx.server_address = 'old.example:1234'
            ctx.connect = AsyncMock()
            try:
                await ctx.connect_for_game(dict(live=False, session=1))
                ctx.connect.assert_not_awaited()
                await ctx.connect_for_game(dict(live=True, session=1))
                ctx.connect.assert_awaited_once_with('archipelago.gg:57628')
                # Disconnecting deliberately must not immediately reconnect.
                await ctx.connect_for_game(dict(live=True, session=1))
                self.assertEqual(ctx.connect.await_count, 1)
                await ctx.connect_for_game(dict(live=True, session=2))
                self.assertEqual(ctx.connect.await_count, 2)
            finally:
                await ctx.shutdown()

    async def test_game_connect_never_falls_back_to_last_server(self):
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=game_manifest(), cache_root=directory)
            ctx.server_address = 'old.example:1234'
            ctx.connect = AsyncMock()
            try:
                await ctx.connect_for_game(dict(live=True, session=1))
                ctx.connect.assert_not_awaited()
            finally:
                await ctx.shutdown()

    async def test_game_connect_preserves_an_existing_connection(self):
        data = game_manifest()
        data['server'] = 'archipelago.gg:57628'
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=data, cache_root=directory)
            ctx.slot = 1
            ctx.connect = AsyncMock()
            try:
                await ctx.connect_for_game(dict(live=True, session=1))
                ctx.connect.assert_not_awaited()
                ctx.slot = None
                await ctx.connect_for_game(dict(live=True, session=1))
                ctx.connect.assert_not_awaited()
            finally:
                await ctx.shutdown()

    async def test_server_address_is_loaded_from_hosted_patch(self):
        manifest = game_manifest()
        manifest["server"] = "archipelago.gg:57628"
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=manifest, cache_root=directory)
            try:
                self.assertEqual(ctx.server_address, "archipelago.gg:57628")
                self.assertEqual(ctx.suggested_address, "archipelago.gg:57628")
            finally:
                await ctx.shutdown()

    async def test_selecting_patch_prefills_server_in_gui(self):
        manifest = game_manifest()
        manifest["server"] = "archipelago.gg:57628"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "player.apnewersmbw"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("archipelago.json", json.dumps(manifest))
            ctx = NewerContext(cache_root=Path(directory) / "cache")
            update = Mock()
            ctx.ui = SimpleNamespace(update_address_bar=update)
            try:
                ctx.set_patch(path)
                update.assert_called_once_with("archipelago.gg:57628")
                self.assertEqual(ctx.server_address, "archipelago.gg:57628")
            finally:
                ctx.ui = None
                await ctx.shutdown()

    async def asyncSetUp(self):
        self.ctx = NewerContext()
        self.ctx.send_msgs = AsyncMock()
        self.ctx.disconnect = AsyncMock()
        self.ctx.slot = 1
        self.ctx.username = "Tester"
        self.ctx.room_seed = "Test"
        self.slot_data = {"mode": "diagnostic", "protocol_version": 0, "player": 1,
                          "seed_name": "Test", "diagnostic_checks": 1}

    async def asyncTearDown(self):
        await self.ctx.shutdown()

    async def test_check_and_receipt_goal(self):
        self.ctx.on_package("Connected", {"slot_data": self.slot_data})
        self.assertTrue(self.ctx.binding_valid)
        NewerCommandProcessor(self.ctx)._cmd_check("1")
        await asyncio.sleep(0)
        self.ctx.send_msgs.assert_awaited_with([{"cmd": "LocationChecks", "locations": [LOCATION_BASE + 1]}])
        self.ctx.items_received = [NetworkItem(ITEM_ID, LOCATION_BASE + 1, 1, 1)]
        self.ctx.on_package("ReceivedItems", {})
        await asyncio.sleep(0)
        self.assertTrue(self.ctx.finished_game)
        calls = self.ctx.send_msgs.await_count
        self.ctx.on_package("ReceivedItems", {})
        await asyncio.sleep(0)
        self.assertEqual(self.ctx.send_msgs.await_count, calls)

    async def test_wrong_seed_never_sends_checks(self):
        self.ctx.room_seed = "Wrong"
        self.ctx.on_package("Connected", {"slot_data": self.slot_data})
        NewerCommandProcessor(self.ctx)._cmd_check("1")
        await asyncio.sleep(0)
        self.ctx.disconnect.assert_awaited_once()
        self.ctx.send_msgs.assert_not_awaited()

    async def test_reset_disarms_checks(self):
        self.ctx.on_package("Connected", {"slot_data": self.slot_data})
        self.ctx.finished_game = True
        self.ctx.reset_server_state()
        self.assertFalse(self.ctx.binding_valid)
        self.assertFalse(self.ctx.finished_game)
        NewerCommandProcessor(self.ctx)._cmd_check("1")
        await asyncio.sleep(0)
        self.ctx.send_msgs.assert_not_awaited()

    async def test_base_client_rejects_wrong_room_before_auth_or_cached_checks(self):
        from CommonClient import process_server_cmd
        bound = NewerContext(manifest=game_manifest())
        bound.server_auth = AsyncMock()
        bound.send_msgs = AsyncMock()
        bound.gui_error = Mock()
        bound.locations_checked = {LOCATION_BASE + 1}
        try:
            self.assertEqual(bound.seed_name, "Seed")
            await process_server_cmd(bound, {"cmd": "RoomInfo", "seed_name": "Different seed"})
            bound.server_auth.assert_not_awaited()
            bound.send_msgs.assert_not_awaited()
        finally:
            await bound.shutdown()
