import hashlib
import io
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

from ..Installer import cache_newer, install, safe_zip_entries, cache_game_code
from ..Items import GAME
from ..protocol import build_id, config_bytes


def game_manifest(seed="Seed", slot=1):
    return {"game": GAME, "format_version": 1, "player": slot, "player_name": "Tester",
            "slot_data": {"world_version": "0.1.0", "mode": "star_coins", "protocol_version": 1,
                          "seed_name": seed, "player": slot, "diagnostic_checks": 3,
                          "game_build": build_id().hex(), "native_save_slot": 0}}


class InstallerTest(unittest.TestCase):
    def test_extended_maps_are_wired_into_ap_overlay(self):
        data = game_manifest()
        data['slot_data']['extended_hub'] = True
        generated = self.cache / 'generated/WSEL.kpbin.LZ'
        generated.parent.mkdir(parents=True)
        generated.write_bytes(b'generated map fixture')
        rules = json.loads((Path(__file__).parents[1] / 'data/extended_hub.json').read_text())
        with patch('worlds.newer_smbwii.map_patch.prepare_maps',
                   return_value=([('/Maps/WSEL.kpbin.LZ', generated)], rules)) as prepare:
            result = install(data, self.game, self.zip_path, cache_root=self.cache)
        prepare.assert_called_once()
        root = ET.parse(Path(result['seed_directory']) / 'NewerAP.xml').getroot()
        override = root.find("patch[@id='newerap']/file[@disc='/Maps/WSEL.kpbin.LZ']")
        self.assertIsNotNone(override)
        self.assertEqual(override.get('external'), '/generated/WSEL.kpbin.LZ')
        self.assertEqual(generated.read_bytes(), b'generated map fixture')

    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.cache = self.root / "Cache with spaces ü"
        xml = (b'<wiidisc version="1" root="/NewerSMBW"><options><section name="Newer SMBW">'
               b'<option id="newercore"><choice name="Enabled"><patch id="newercore"/></choice></option>'
               b'</section></options><patch id="newercore"><folder external="NewerRes" disc="/NewerRes"/>'
               b'<memory offset="0x80001800" valuefile="Loader.bin"/></patch></wiidisc>')
        self.inputs = {"NewerSMBW/VERSION.txt": b"VERSION: 1.30\n", "riivolution/NewerSMBW.xml": xml,
                       "NewerSMBW/Loader.bin": b"original loader", "NewerSMBW/NewerRes/LevelInfo.bin": b"original resource"}
        self.fingerprints = {name: hashlib.sha256(data).hexdigest() for name, data in self.inputs.items()}
        self.zip_path = self.root / "Newer.zip"
        with zipfile.ZipFile(self.zip_path, "w") as archive:
            for name, data in self.inputs.items():
                archive.writestr("nested/" + name, data)
        self.game = self.root / "game.iso"
        header = bytearray(32)
        header[:6] = b"SMNP01"
        header[7] = 2
        header[24:28] = bytes.fromhex("5d1c9ea3")
        self.game.write_bytes(header)
        mock = patch("worlds.newer_smbwii.Installer.resource_fingerprints", return_value=self.fingerprints)
        mock.start()
        self.addCleanup(mock.stop)

    def test_compatible_upgrade_keeps_seed_save_and_journal_paths(self):
        data = game_manifest()
        data["slot_data"].update(world_version="0.3.0", game_build="d11b2f9261138471ed05e9a441e08619",
                                 mode="gameplay", gameplay_unlocks=1, location_schema=2, diagnostic_checks=788)
        first = install(data, self.game, self.zip_path, cache_root=self.cache)
        directory = Path(first["seed_directory"])
        self.assertTrue(directory.name.endswith("-d11b2f92"))
        journal = Path(first["journal"])
        journal.write_text("existing journal")
        save = self.cache / "saves" / directory.name / "progress.bin"
        save.write_bytes(b"existing native save")
        second = install(data, self.game, cache_root=self.cache, cached_resources=first["resources"])
        self.assertEqual(first["seed_directory"], second["seed_directory"])
        self.assertEqual(journal.read_text(), "existing journal")
        self.assertEqual(save.read_bytes(), b"existing native save")
        self.assertEqual((directory / "overlay/NewerRes/APConfig.bin").read_bytes()[36:52], build_id())

    def test_import_install_reuse_and_seed_isolation(self):
        original_zip = self.zip_path.read_bytes()
        first = install(game_manifest(), self.game, self.zip_path, cache_root=self.cache)
        self.assertEqual(self.zip_path.read_bytes(), original_zip)
        config = Path(first["seed_directory"]) / "overlay/NewerRes/APConfig.bin"
        self.assertEqual(config.read_bytes(), config_bytes(game_manifest()))
        root = ET.parse(Path(first["seed_directory"]) / "NewerAP.xml").getroot()
        self.assertEqual(root.find("patch[@id='newercore']/memory").get("valuefile"), "Loader.bin")
        choice = root.find("options/section/option/choice")
        self.assertEqual([node.get("id") for node in choice], ["newercore", "newerap"])
        redirect = root.find("patch[@id='newerap']/savegame")
        self.assertEqual(redirect.get("clone"), "false")
        descriptor = json.loads(Path(first["descriptor"]).read_text())
        self.assertEqual(descriptor["base-file"], str(self.game.resolve()))
        self.zip_path.unlink()
        second = install(game_manifest("Another", 2), self.game, cache_root=self.cache, cached_resources=first["resources"])
        self.assertNotEqual(first["seed_directory"], second["seed_directory"])
        self.assertEqual(first["resources"], second["resources"])
        self.assertEqual(len(list((self.cache / "code").iterdir())), 1)
        self.assertEqual(len(list((self.cache / "resources").iterdir())), 1)

    def test_corrupt_resources_are_rejected(self):
        cached = cache_newer(self.zip_path, self.cache)
        (cached / "NewerSMBW/Loader.bin").write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "changed Newer"):
            cache_newer(self.zip_path, self.cache)

    def test_cached_code_hashes_are_checked(self):
        code = cache_game_code(self.cache)
        binary = code / "NewerRes/DLCodeEU_1.bin"
        binary.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "code changed"):
            cache_game_code(self.cache)

    def test_wrong_game_is_rejected(self):
        self.game.write_bytes(b"wrong game" * 4)
        with self.assertRaisesRegex(ValueError, "not a supported"):
            install(game_manifest(), self.game, self.zip_path, cache_root=self.cache)

    def test_unsafe_zip_names_and_symlinks(self):
        for name in ("../escape", "/absolute", "C:/outside", "a\\escape", "a/../escape", "AUX.txt", "a./x"):
            with self.subTest(name=name):
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, "w") as archive:
                    info = zipfile.ZipInfo("placeholder")
                    info.filename = info.orig_filename = name
                    archive.writestr(info, b"bad")
                with zipfile.ZipFile(buffer) as archive, self.assertRaises(ValueError):
                    safe_zip_entries(archive)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            info = zipfile.ZipInfo("link")
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, "outside")
        with zipfile.ZipFile(buffer) as archive, self.assertRaises(ValueError):
            safe_zip_entries(archive)

    def test_duplicate_windows_paths_rejected(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("File", "1")
            archive.writestr("file", "2")
        with zipfile.ZipFile(buffer) as archive, self.assertRaises(ValueError):
            safe_zip_entries(archive)
