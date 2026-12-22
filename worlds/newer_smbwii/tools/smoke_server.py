"""Run an actual local MultiServer/CommonClient diagnostic roundtrip, without Dolphin."""
import argparse
import asyncio
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import struct
import sys
from tempfile import TemporaryDirectory
import zipfile

from CommonClient import server_loop
from ..client.client import NewerContext, NewerCommandProcessor
from ..Items import ITEM_ID, EXTRA_LIFE_ID
from ..Locations import LOCATION_BASE, STAR_COIN_BASE
from ..Patch import validate_manifest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]


async def until(predicate, description, timeout=20):
    async def poll():
        while not predicate():
            await asyncio.sleep(0.05)
    try:
        await asyncio.wait_for(poll(), timeout)
    except asyncio.TimeoutError:
        raise RuntimeError(f"Timed out: {description}") from None


async def connect(port, manifest):
    ctx = NewerContext(f"127.0.0.1:{port}", manifest=manifest)
    ctx.server_task = asyncio.create_task(server_loop(ctx))
    try:
        await until(lambda: ctx.binding_valid, "matching seed/slot connection")
    except BaseException:
        await ctx.shutdown()
        raise
    return ctx


async def exercise(port, manifest):
    if manifest["slot_data"]["mode"] == "gameplay":
        return await exercise_gameplay_model(port, manifest)
    if manifest["slot_data"]["mode"] == "star_coins":
        return await exercise_game_model(port, manifest)
    count = manifest["slot_data"]["diagnostic_checks"]
    expected_checks = {LOCATION_BASE + n for n in range(1, count + 1)}
    ctx = await connect(port, manifest)
    try:
        processor = NewerCommandProcessor(ctx)
        for n in range(1, count + 1):
            processor._cmd_check(str(n))
        await until(lambda: len(ctx.items_received) == count and expected_checks <= ctx.checked_locations,
                    "server checks and received items")
        assert all(item.item == ITEM_ID for item in ctx.items_received)
        assert ctx.finished_game
        history = list(ctx.items_received)
        processor._cmd_check("1")
        await asyncio.sleep(0.3)
        assert ctx.items_received == history, "Duplicate check changed item history"
    finally:
        await ctx.shutdown()

    ctx = await connect(port, manifest)
    try:
        await until(lambda: len(ctx.items_received) == count, "reconnect item history")
        assert ctx.items_received == history
        assert expected_checks <= ctx.checked_locations
        return {"server": "repository MultiServer.py", "transport": "localhost WebSocket",
                "authenticated": True, "checks_registered": count, "receipts_received": count,
                "duplicate_check_deduplicated": True, "reconnect_restored_history": True,
                "client_goal_sent": ctx.finished_game, "dolphin_tested": False,
                "ingame_roundtrip_tested": False}
    finally:
        await ctx.shutdown()


async def exercise_gameplay_model(port, manifest):
    """Real server/client/watcher; explicitly simulated native event/ack memory."""
    from ..test.test_gameplay import GameplayEngine
    from ..test.test_protocol import mailbox
    from ..client.memory import GameMemory
    from ..client.journal import Journal
    from ..Locations import GAMEPLAY_BASE

    class Model(GameplayEngine):
        def __init__(self):
            super().__init__()
            self.manifest = manifest
            self.data = mailbox(manifest, checked=0)
            struct.pack_into(">II", self.data, 88, self.event_address, 4152)
            struct.pack_into(">I", self.data, 60, 2)
            self.mask = 0
            self.lives = 0

        def read_bytes(self, address, size):
            if address == self.address and size == 128:
                heartbeat, = struct.unpack_from(">I", self.data, 56)
                struct.pack_into(">I", self.data, 56, heartbeat + 1)
            return super().read_bytes(address, size)

        def write_bytes(self, address, data):
            super().write_bytes(address, data)
            if address == self.address + 116 and data != b"\0" * 4:
                low, high = struct.unpack_from(">II", self.data, 108)
                self.mask |= low | high << 32
                struct.pack_into(">II", self.data, 120, int.from_bytes(data, "big"), 1)
            elif address == self.address + 96:
                index, item = struct.unpack_from(">II", self.data, 100)
                from ..Items import CONSUMABLE_IDS
                assert item in CONSUMABLE_IDS
                applied, = struct.unpack_from(">I", self.data, 72)
                if index > applied:
                    self.lives += int(item == EXTRA_LIFE_ID)
                    struct.pack_into(">I", self.data, 72, index)

    engine = Model()
    with TemporaryDirectory() as directory:
        async def open_context():
            ctx = NewerContext(f"127.0.0.1:{port}", manifest=manifest, cache_root=directory)
            ctx.server_task = asyncio.create_task(server_loop(ctx))
            await until(lambda: ctx.binding_valid, "gameplay seed connection")
            ctx.memory = GameMemory(manifest, engine)
            ctx.memory.address = engine.address
            ctx.journal = Journal(Path(directory) / "journal.json", manifest)
            ctx.installation = {"test_model": True}
            watcher = asyncio.create_task(ctx.game_watcher())
            return ctx, watcher

        ctx, watcher = await open_context()
        try:
            await ctx.send_msgs([{"cmd": "Say", "text": "!getitem Run Unlock"}])
            await until(lambda: engine.mask & (1 << 8), "real AP receipt -> stage unlock commit")
            inventory_test = tuple(map(int, manifest["slot_data"]["world_version"].split("."))) >= (0, 3, 2)
            if inventory_test:
                from ..Items import INVENTORY_ITEMS
                await ctx.send_msgs([{"cmd": "Say", "text": "!getitem Inventory Star"}])
                await until(lambda: struct.unpack_from(">I", engine.data, 104)[0] == INVENTORY_ITEMS["Inventory Star"]
                            and ctx.journal.data["cursor"] == len(ctx.items_received),
                            "real AP inventory receipt -> simulated native inbox acknowledgement")
            engine.check(0)
            await until(lambda: GAMEPLAY_BASE in ctx.checked_locations and len(ctx.items_received) >= 2,
                        "native event -> real server check and returned item")
            await until(lambda: ctx.journal.data["cursor"] == len(ctx.items_received), "map acknowledgement")
            history = list(ctx.items_received)
            lives = engine.lives
            engine.check(0)
            await asyncio.sleep(0.3)
            assert ctx.items_received == history
        finally:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)
            await ctx.shutdown()

        ctx, watcher = await open_context()
        try:
            await until(lambda: len(ctx.items_received) == len(history), "reconnected gameplay history")
            await until(lambda: getattr(ctx, "unlocks_acknowledged", False), "reconnected absolute unlock acknowledgement")
            assert ctx.items_received == history and GAMEPLAY_BASE in ctx.checked_locations
            assert engine.lives == lives
            return {"server": "repository MultiServer.py", "authenticated": True,
                    "gameplay_check_registered": True, "real_unlock_receipt": "Run Unlock",
                    "inventory_inbox_acknowledged": inventory_test,
                    "in_stage_unlock_acknowledged": True, "reconnect_restored_history": True,
                    "duplicate_check_deduplicated": True, "no_duplicate_life": True,
                    "native_memory": "simulated", "dolphin_tested": False}
        finally:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)
            await ctx.shutdown()



async def exercise_game_model(port, manifest):
    """Real server/client, simulated native mailbox. This does not execute Dolphin/C++."""
    from ..client.journal import Journal
    from ..client.memory import GameMemory
    from ..test.test_protocol import FakeEngine, mailbox

    class Model(FakeEngine):
        def __init__(self):
            super().__init__()
            self.data = mailbox(manifest, checked=7)
            self.lives = 5

        def write_bytes(self, address, data):
            super().write_bytes(address, data)
            if address == self.address + 96:
                commit, index, item = struct.unpack_from(">III", self.data, 96)
                applied, = struct.unpack_from(">I", self.data, 72)
                assert commit == index and item == EXTRA_LIFE_ID
                if index > applied:
                    self.lives += int(item == EXTRA_LIFE_ID)
                    struct.pack_into(">I", self.data, 72, index)

    model = Model()
    with TemporaryDirectory() as directory:
        history = None
        for attempt in range(2):
            ctx = await connect(port, manifest)
            ctx.installation = {"test": "model"}
            ctx.journal = Journal(Path(directory) / "journal.json", manifest)
            ctx.memory = GameMemory(manifest, model)
            watcher = asyncio.create_task(ctx.game_watcher())
            try:
                await until(lambda: len(ctx.items_received) == 3 and ctx.journal.data["cursor"] == 3
                            and ctx.finished_game, "model checks, real server receipts and acknowledged item applications")
                assert {STAR_COIN_BASE + i for i in range(1, 4)} <= ctx.checked_locations
                assert model.lives == 8
                if attempt:
                    assert ctx.items_received == history
                history = list(ctx.items_received)
                await asyncio.sleep(.4)
                assert model.lives == 8
            finally:
                watcher.cancel()
                await asyncio.gather(watcher, return_exceptions=True)
                await ctx.shutdown()
        return {"server": "repository MultiServer.py", "transport": "localhost WebSocket",
                "authenticated": True, "game_source": "simulated mailbox, not Dolphin",
                "checks_registered": 3, "extra_life_items_received": 3, "game_model_lives": model.lives,
                "journal_cursor": 3, "reconnect_did_not_reapply_items": True,
                "dolphin_tested": False, "native_cpp_tested": False}
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed_zip", type=Path)
    args = parser.parse_args()
    with zipfile.ZipFile(args.seed_zip) as archive:
        names = [name for name in archive.namelist() if name.endswith(".apnewersmbw")]
        if len(names) != 1:
            raise ValueError("Smoke test expects exactly one diagnostic player.")
        with zipfile.ZipFile(io.BytesIO(archive.read(names[0]))) as patch:
            manifest = validate_manifest(json.loads(patch.read("archipelago.json")))
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    (ROOT / "local").mkdir(exist_ok=True)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with (ROOT / "local/smoke-server.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen([sys.executable, "MultiServer.py", str(args.seed_zip.resolve()),
                                    "--host", "127.0.0.1", "--port", str(port), "--disable_save",
                                    "--password", "", "--auto_shutdown", "0"], cwd=REPO,
                                   stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=flags)
        try:
            report = asyncio.run(exercise(port, manifest))
            name = ("gameplay-server-smoke-result.json" if manifest["slot_data"]["mode"] == "gameplay" else
                    "game-server-smoke-result.json" if manifest["slot_data"]["mode"] == "star_coins" else "server-smoke-result.json")
            (ROOT / "local" / name).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(report, indent=2))
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
