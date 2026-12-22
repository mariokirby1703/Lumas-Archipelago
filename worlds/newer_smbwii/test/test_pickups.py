import struct
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from ..client.pickups import SETTER, pickup_mask
from ..client.memory import GameMemory
from ..client.journal import Journal
from .test_protocol import FakeEngine
from .test_installer import game_manifest


class StageEngine(FakeEngine):
    def __init__(self):
        super().__init__()
        flags = bytearray(32)
        struct.pack_into(">I", flags, 0, 100)
        flags[28] = 1  # Live normal-stage m_isCourseIn; not an exit/loading guard.
        self.fields = {
            0x80000000: b"SMNP01\x00\x02", 0x800CF6CC: bytes.fromhex("40820038"),
            0x801020E0: SETTER, 0x8042A4A8: struct.pack(">I", 0x815E63D0),
            0x80315E90: b"\0" * 16, 0x8042A4E0: bytes(flags),
            0x8042A320: struct.pack(">I", 0x81002000), 0x81002026: b"\0",
            0x803744B0: struct.pack(">3I", 0, 4, 4)}

    def read_bytes(self, address, size):
        if address in self.fields and len(self.fields[address]) == size:
            return self.fields[address]
        return super().read_bytes(address, size)


class PickupTest(unittest.TestCase):
    def test_collected_player_indices_and_uncollected_sentinel(self):
        engine = StageEngine()
        self.assertEqual(pickup_mask(engine), 1)
        for values, expected in (((4, 4, 4), 0), ((0, 1, 4), 3), ((0, 2, 3), 7)):
            engine.fields[0x803744B0] = struct.pack(">3I", *values)
            self.assertEqual(pickup_mask(engine), expected)
        self.assertEqual(engine.writes, [])

    def test_rejects_replay_transition_wrong_level_slot_or_code(self):
        for address, replacement in (
            (0x80000000, b"SMNP01\x00\x01"), (0x801020E0, b"\0" * 20),
            (0x8042A4A8, b"\0" * 4), (0x81002026, b"\x01"),
            (0x803744B0, struct.pack(">3I", 0, 5, 4))):
            engine = StageEngine()
            engine.fields[address] = replacement
            self.assertIsNone(pickup_mask(engine))
        for offset, value in ((4, 1), (7, 1), (11, 2), (13, 1)):
            engine = StageEngine()
            info = bytearray(engine.fields[0x80315E90])
            info[offset] = value
            engine.fields[0x80315E90] = bytes(info)
            self.assertIsNone(pickup_mask(engine))
        for offset in (7, 29, 30, 31):
            engine = StageEngine()
            flags = bytearray(engine.fields[0x8042A4E0])
            flags[offset] = 1
            engine.fields[0x8042A4E0] = bytes(flags)
            self.assertIsNone(pickup_mask(engine))

    def test_observed_live_normal_course_flag_does_not_block_coin_one(self):
        engine = StageEngine()
        engine.fields[0x80315E90] = bytes.fromhex("803e480000ff00000000000000000000")
        engine.fields[0x8042A4E0] = bytes.fromhex("00000ae100000000000000000000000c0000002a000000080000000001000000")
        self.assertEqual(pickup_mask(engine), 1)

    def test_pickup_is_journaled_without_level_completion_or_item_write(self):
        engine = StageEngine()
        struct.pack_into(">I", engine.data, 68, 0)  # Native map has not recorded a clear.
        memory = GameMemory(game_manifest(), engine)
        snapshot = memory.poll()
        self.assertEqual(snapshot["checked"], 1)
        self.assertTrue(snapshot["in_level"])
        self.assertFalse(snapshot["live"])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = Journal(path, game_manifest())
            journal.observe(snapshot)
            self.assertEqual(Journal(path, game_manifest()).data["checked"], 1)
            self.assertEqual(journal.data["cursor"], 0)
        self.assertEqual(engine.writes, [])
