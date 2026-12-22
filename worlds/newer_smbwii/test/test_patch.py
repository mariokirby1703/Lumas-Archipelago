import json
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from ..Items import GAME
from ..Patch import read_patch, write_patch
from ..Installer import install
from ..build_apworld import build, FILES


class PatchTest(unittest.TestCase):
    def test_webhost_download_without_custom_game_registered(self):
        from WebHostLib import downloads
        from worlds.Files import AutoPatchRegister
        self.assertNotIn(GAME, AutoPatchRegister.patch_types)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.apnewersmbw"
            slot = {"mode": "diagnostic", "protocol_version": 0, "player": 1,
                    "seed_name": "Test", "diagnostic_checks": 3}
            write_patch(path, slot, "Luma")
            player = SimpleNamespace(data=path.read_bytes(), player_id=1, player_name="Luma", game=GAME)
            with patch.object(downloads, "Slot", SimpleNamespace(get=lambda **kwargs: player)), \
                    patch.object(downloads, "Room", SimpleNamespace(get=lambda **kwargs: SimpleNamespace(last_port=38281))), \
                    patch.dict(downloads.app.config, {"HOST_ADDRESS": "archipelago.gg"}), \
                    patch.dict(downloads.app.jinja_env.filters, {"suuid": lambda value: "test-room"}), \
                    downloads.app.test_request_context("/"):
                response = downloads.download_patch(uuid4(), 1)
                self.assertEqual(response.status_code, 200)
                self.assertIn(".apnewersmbw", response.headers["Content-Disposition"])
                response.direct_passthrough = False
                with zipfile.ZipFile(io.BytesIO(response.get_data())) as archive:
                    manifest = json.loads(archive.read("archipelago.json"))
                self.assertEqual(manifest["server"], "archipelago.gg:38281")
                self.assertEqual(manifest["slot_data"], slot)
                response.close()

    def test_roundtrip_and_reject_traversal(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.apnewersmbw"
            slot = {"mode": "diagnostic", "protocol_version": 0, "player": 1,
                    "seed_name": "Test", "diagnostic_checks": 3}
            write_patch(path, slot, "Luma")
            self.assertEqual(read_patch(path)["slot_data"], slot)
            manifest = read_patch(path)
            self.assertEqual(manifest["patch_file_ending"], ".apnewersmbw")
            from worlds.Files import APPlayerContainer
            player_container = APPlayerContainer(str(path))
            player_container.read()
            self.assertEqual(player_container.player_name, "Luma")
            with zipfile.ZipFile(path, "a") as archive:
                archive.writestr("../outside.txt", "no")
            with self.assertRaises(ValueError):
                read_patch(path)
            self.assertFalse((Path(directory).parent / "outside.txt").exists())

    def test_future_protocol_is_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "future.apnewersmbw"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("archipelago.json", json.dumps({"game": GAME, "format_version": 100}))
            with self.assertRaises(ValueError):
                read_patch(path)

    def test_installer_requires_explicit_inputs(self):
        with self.assertRaises(TypeError):
            install()

    def test_release_contains_only_allowlisted_files(self):
        with TemporaryDirectory() as directory:
            first, second = (Path(directory) / name for name in ("one.apworld", "two.apworld"))
            build(first)
            build(second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            from worlds.Files import APWorldContainer
            container = APWorldContainer(str(first))
            container.read()
            self.assertEqual(container.game, GAME)
            self.assertEqual(tuple(container.minimum_ap_version), (0, 6, 8))
            with zipfile.ZipFile(first) as archive:
                self.assertEqual(set(archive.namelist()), {"newer_smbwii/" + name for name in FILES})
                self.assertTrue(all(not name.endswith((".bin", ".dol", ".exe")) for name in archive.namelist()))
