import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..client.journal import Journal, RecoveryRequired
from ..client.memory import GameMemory
from ..Items import EXTRA_LIFE_ID
from ..protocol import MAGIC, build_id, seed_digest, decode_snapshot, config_bytes
from .test_installer import game_manifest


def mailbox(manifest=None, applied=0, checked=1, session=17):
    manifest = manifest or game_manifest()
    data = bytearray(128)
    data[:8] = MAGIC
    struct.pack_into(">II", data, 8, 1, 128)
    data[16:32] = build_id()
    data[32:48] = seed_digest(manifest["slot_data"]["seed_name"])
    struct.pack_into(">10I", data, 48, manifest["player"], 2, 1, 1, 0, checked, applied, 0, 0, session)
    return data


class FakeEngine:
    def __init__(self):
        self.address = 0x81000040
        self.data = mailbox()
        self.writes = []

    def is_hooked(self):
        return True

    def read_bytes(self, address, size):
        if address == 0x80000000 and size == 6:
            return b"SMNP01"
        if self.address <= address and address + size <= self.address + 128:
            offset = address - self.address
            return self.data[offset:offset + size]
        result = bytearray(size)
        if address <= self.address and self.address + 128 <= address + size:
            offset = self.address - address
            result[offset:offset + 128] = self.data
        return result

    def write_bytes(self, address, data):
        offset = address - self.address
        assert 96 <= offset and offset + len(data) <= 108
        self.writes.append((offset, bytes(data)))
        self.data[offset:offset + len(data)] = data


class ProtocolTest(unittest.TestCase):
    def test_stale_hook_is_released_and_recovered_without_writes(self):
        class RestartedEngine(FakeEngine):
            hooked = True
            stale = False
            releases = 0
            attaches = 0

            def is_hooked(self):
                return self.hooked

            def un_hook(self):
                self.hooked = False
                self.releases += 1

            def hook(self):
                self.hooked = True
                self.stale = False
                self.attaches += 1

            def read_bytes(self, address, size):
                if self.stale and address == self.failure_address:
                    raise RuntimeError('Could not read memory')
                return super().read_bytes(address, size)

        for fail_header in (True, False):
            with self.subTest(fail_header=fail_header):
                engine = RestartedEngine()
                memory = GameMemory(game_manifest(), engine)
                memory.poll()
                memory.unlock_session = 17
                memory.unlock_mask = 123
                memory.progression_request = (1, 2, 3, 4)
                engine.failure_address = 0x80000000 if fail_header else engine.address
                engine.stale = True
                with self.assertRaisesRegex(ValueError, 'reconnecting automatically'):
                    memory.poll()
                self.assertIsNone(memory.address)
                self.assertIsNone(memory.unlock_session)
                self.assertIsNone(memory.unlock_mask)
                self.assertIsNone(memory.progression_request)
                self.assertEqual(engine.releases, 1)
                self.assertTrue(memory.poll()['live'])
                self.assertEqual(engine.attaches, 1)
                self.assertEqual(engine.writes, [])

    def test_layout_and_reject_wrong_identity(self):
        manifest = game_manifest()
        self.assertEqual(len(config_bytes(manifest)), 64)
        self.assertEqual(config_bytes(manifest)[36:52], build_id())
        self.assertEqual(decode_snapshot(mailbox(), manifest)["checked"], 1)
        with self.assertRaisesRegex(ValueError, "seed"):
            decode_snapshot(mailbox(), game_manifest("Different"))
        with self.assertRaisesRegex(ValueError, "slot"):
            decode_snapshot(mailbox(), game_manifest(slot=2))
        data = mailbox()
        struct.pack_into(">I", data, 52, 3)
        with self.assertRaisesRegex(ValueError, "changed"):
            decode_snapshot(data, manifest)

    def test_discovery_and_only_owned_inbox_writes(self):
        engine = FakeEngine()
        memory = GameMemory(game_manifest(), engine)
        snapshot = memory.poll()
        self.assertEqual(memory.address, engine.address)
        memory.deliver({"index": 1, "item": EXTRA_LIFE_ID, "session": snapshot["session"]}, snapshot)
        self.assertEqual([offset for offset, _data in engine.writes], [100, 96])
        self.assertEqual(struct.unpack_from(">III", engine.data, 96), (1, 1, EXTRA_LIFE_ID))

    def test_wrong_seed_never_writes(self):
        engine = FakeEngine()
        memory = GameMemory(game_manifest("Other"), engine)
        with self.assertRaises(ValueError):
            memory.poll()
        self.assertEqual(engine.writes, [])

    def test_journal_requires_game_ack_and_survives_client_restart(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            snapshot = decode_snapshot(mailbox(), game_manifest())
            journal = Journal(path, game_manifest())
            journal.observe(snapshot)
            journal.intent(1, EXTRA_LIFE_ID, snapshot)
            self.assertEqual(journal.data["cursor"], 0)
            resumed = Journal(path, game_manifest())
            self.assertIsNotNone(resumed.data["pending"])
            resumed.observe(decode_snapshot(mailbox(applied=1), game_manifest()))
            self.assertEqual(resumed.data["cursor"], 1)
            self.assertIsNone(resumed.data["pending"])
            self.assertEqual(resumed.data["checked"], 1)
            self.assertTrue(resumed.observe(snapshot))
            self.assertEqual(resumed.data['cursor'], 0)
            self.assertEqual(resumed.data['checked'], 1)

    def test_interrupted_consumable_rebinds_without_blocking_checks(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            snapshot = decode_snapshot(mailbox(), game_manifest())
            journal = Journal(path, game_manifest())
            journal.intent(1, EXTRA_LIFE_ID, snapshot)
            restarted = Journal(path, game_manifest())
            restarted.observe(decode_snapshot(mailbox(session=18), game_manifest()))
            self.assertEqual(restarted.data['pending']['session'], '0000000000000012')
            restarted.discard_pending()
            self.assertEqual(restarted.data["cursor"], 1)
