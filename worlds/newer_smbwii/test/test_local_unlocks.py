import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock

from NetUtils import NetworkItem
from ..client.client import NewerContext, NewerCommandProcessor
from ..client.journal import Journal, RecoveryRequired
from ..client.unlocks import parse_unlocks
from ..Items import UNLOCKS
from ..Patch import validate_manifest
from .test_gameplay import manifest


class LocalUnlockNamesTest(unittest.TestCase):
    def test_exact_names_aliases_and_all(self):
        for bit, name in enumerate(UNLOCKS):
            self.assertEqual(parse_unlocks(name)[0], 1 << bit)
            self.assertEqual(parse_unlocks(name + " Unlock")[0], 1 << bit)
            self.assertEqual(parse_unlocks(name.removesuffix(" Unlock").lower())[0], 1 << bit)
        self.assertEqual(parse_unlocks('"Super Mushroom"')[0], 1)
        self.assertEqual(parse_unlocks("pilz")[0], 1)
        self.assertEqual(parse_unlocks("yoshi_flutter")[0], 1 << 23)
        self.assertEqual(parse_unlocks('Climb')[0],1<<16)
        self.assertEqual(parse_unlocks('Vine Climb')[0],1<<16)
        self.assertEqual(parse_unlocks('Swing')[0],1<<20)
        self.assertEqual(parse_unlocks('Vine Swing')[0],1<<20)
        self.assertEqual(parse_unlocks("all")[0], (1 << len(UNLOCKS)) - 1)
        for name in ("", "spin", "Extra Life", '"unterminated'):
            with self.assertRaises(ValueError):
                parse_unlocks(name)

    def test_020_seed_requires_major_upgrade(self):
        data = manifest()
        data["slot_data"].update(world_version="0.2.0", game_build="87287ee39519d30d0bc4472ee793cfc1")
        with self.assertRaises(ValueError):
            validate_manifest(data)
        data["slot_data"]["game_build"] = "0" * 32
        with self.assertRaises(ValueError):
            validate_manifest(data)

    def test_journal_old_format_migration_and_invalid_masks(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = Journal(path, manifest())
            journal.remember_unlocks(1)
            data = journal.data.copy()
            data.pop("local_grants")
            data.pop("local_removals")
            path.write_text(json.dumps(data))
            journal = Journal(path, manifest())
            self.assertEqual(journal.effective_unlocks(), 1)
            data.update(local_grants=1, local_removals=1)
            path.write_text(json.dumps(data))
            with self.assertRaises(RecoveryRequired):
                Journal(path, manifest())


class LocalUnlockCommandsTest(unittest.IsolatedAsyncioTestCase):
    async def test_give_remove_parser_persistence_and_ap_independence(self):
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=manifest(), cache_root=directory)
            ctx.send_msgs = AsyncMock()
            ctx.journal = Journal(Path(directory) / "journal.json", manifest())
            ctx.journal.remember_unlocks(1)
            ctx.items_received = [NetworkItem(UNLOCKS["Super Mushroom"], -1, 1, 1)]
            history = list(ctx.items_received)
            processor = NewerCommandProcessor(ctx)
            try:
                processor("/remove Super Mushroom")
                self.assertEqual(ctx.journal.effective_unlocks(), 0)
                ctx.journal.remember_unlocks(1)
                self.assertEqual(ctx.journal.effective_unlocks(), 0)
                processor("/give Yoshi Flutter")
                self.assertEqual(ctx.journal.effective_unlocks(), 1 << 23)
                restarted = Journal(ctx.journal.path, manifest())
                self.assertEqual(restarted.effective_unlocks(), 1 << 23)
                processor("/give all")
                self.assertEqual(ctx.journal.effective_unlocks(), (1 << len(UNLOCKS)) - 1)
                processor("/remove all")
                self.assertEqual(ctx.journal.effective_unlocks(), 0)
                processor("/unlock_reset")
                self.assertEqual(ctx.journal.effective_unlocks(), 1)
                self.assertEqual(ctx.journal.data["cursor"], 0)
                self.assertEqual(ctx.items_received, history)
                ctx.send_msgs.assert_not_awaited()
                self.assertFalse(ctx.finished_game)
            finally:
                await ctx.shutdown()

    async def test_give_all_does_not_goal_or_change_ap_history(self):
        with TemporaryDirectory() as directory:
            ctx = NewerContext(manifest=manifest(), cache_root=directory)
            ctx.send_msgs = AsyncMock()
            ctx.journal = Journal(Path(directory) / "journal.json", manifest())
            ctx.binding_valid = True
            ctx.slot = 1
            try:
                NewerCommandProcessor(ctx)("/give all")
                ctx.maybe_goal()
                self.assertFalse(ctx.finished_game)
                self.assertEqual(ctx.items_received, [])
                ctx.send_msgs.assert_not_awaited()
            finally:
                await ctx.shutdown()
