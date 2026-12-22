import struct
import unittest
from ..tools.inspect_installation import extract_levels


class LevelDataTest(unittest.TestCase):
    def test_known_layout_and_flags(self):
        name = bytes((value + 0xD0) & 255 for value in b"Test\0")
        data = struct.pack(">IIII6BHI", 0x4C65766C, 1, 12, 1, 0, 0, 1, 1, 4, 0, 0x32, 28) + name
        entry, = extract_levels(data)["entries"]
        self.assertEqual(entry["name"], "Test")
        self.assertTrue(entry["normal_exit"] and entry["secret_exit"])

    def test_truncated_input(self):
        with self.assertRaises(ValueError):
            extract_levels(b"\0" * 4)

    def test_malicious_offsets(self):
        with self.assertRaises(ValueError):
            extract_levels(struct.pack(">III", 0, 1, 0xFFFFFFFF))
