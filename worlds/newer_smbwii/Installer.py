"""Local, seed-isolated Riivolution installation using a shared validated resource cache."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from .Patch import validate_manifest
from .protocol import resource_bytes, build_id, config_bytes, seed_digest

MAX_FILES = 20000
MAX_BYTES = 4 * 1024**3


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".newer-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(data)
    return digest.hexdigest()


def safe_zip_entries(archive):
    entries = archive.infolist()
    if len(entries) > MAX_FILES or sum(info.file_size for info in entries) > MAX_BYTES:
        raise ValueError("ZIP exceeds the installation size/file limit.")
    seen = set()
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}
    for info in entries:
        name = info.orig_filename
        parts = PurePosixPath(name).parts
        if (not name or name.startswith(("/", "\\")) or "\\" in name or ":" in name
                or ".." in parts or not parts or any(part.rstrip(" .") != part for part in parts)
                or any(part.split(".")[0].upper() in reserved for part in parts)
                or stat.S_ISLNK(info.external_attr >> 16) or info.flag_bits & 1
                or info.file_size > 1024**3):
            raise ValueError(f"Unsafe or unsupported ZIP entry: {name!r}")
        key = name.rstrip("/").casefold()
        if key in seen:
            raise ValueError(f"Duplicate ZIP path: {name!r}")
        seen.add(key)
    return entries


def remove_temporary(path, parent, prefix):
    path, parent = Path(path), Path(parent)
    if path.exists():
        if path.is_symlink() or path.resolve().parent != parent.resolve() or not path.name.startswith(prefix):
            raise RuntimeError("Refusing to remove an unexpected temporary path.")
        shutil.rmtree(path)


def resource_fingerprints():
    return json.loads(resource_bytes("data/newer130_files.json"))["files"]


def validate_resources(directory, expected=None):
    directory = Path(directory)
    for name, digest in (expected or resource_fingerprints()).items():
        path = directory / name
        if not path.is_file() or path.is_symlink() or file_hash(path) != digest:
            raise ValueError(f"Missing or changed Newer v1.30 resource: {name}. Select a supported clean Newer ZIP.")
    return directory


def cache_newer(newer_zip, cache_root):
    newer_zip, cache_root = Path(newer_zip), Path(cache_root).resolve()
    identity = file_hash(newer_zip)
    target = cache_root / "resources" / identity
    if target.exists():
        return validate_resources(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".import-", dir=target.parent))
    try:
        with zipfile.ZipFile(newer_zip) as archive:
            entries = safe_zip_entries(archive)
            version_names = [entry.filename for entry in entries if entry.filename.endswith("NewerSMBW/VERSION.txt")]
            if len(version_names) != 1:
                raise ValueError("ZIP must contain exactly one NewerSMBW/VERSION.txt.")
            prefix = version_names[0][:-len("NewerSMBW/VERSION.txt")]
            expected = resource_fingerprints()
            by_name = {entry.filename: entry for entry in entries}
            for name in expected:
                entry = by_name.get(prefix + name)
                if entry is None or entry.is_dir():
                    raise ValueError(f"Newer ZIP is missing {name}.")
                destination = staging / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as source, destination.open("xb") as output:
                    shutil.copyfileobj(source, output, 1024 * 1024)
            validate_resources(staging, expected)
        os.replace(staging, target)
        return target
    finally:
        remove_temporary(staging, target.parent, ".import-")


def validate_game(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError("Select your original NSMBW disc image (ISO/RVZ/WBFS/WIA) or extracted sys/main.dol.")
    boot = path.parent / "boot.bin" if path.name.lower() == "main.dol" else path
    with boot.open("rb") as stream:
        header = stream.read(0x20)
    if len(header) < 0x20:
        raise ValueError("Game image is truncated.")
    if header[:3] in (b"RVZ", b"WIA") or header[:4] in (b"WBFS", b"CISO"):
        return {"path": str(path), "container": "compressed", "disc_identity": "validated at runtime"}
    if header[0x18:0x1C] != bytes.fromhex("5d1c9ea3") or header[:6] not in (
            b"SMNP01", b"SMNE01", b"SMNJ01", b"SMNK01", b"SMNW01"):
        raise ValueError("This is not a supported New Super Mario Bros. Wii disc.")
    return {"path": str(path), "game_id": header[:6].decode(), "revision": header[7]}


def cache_game_code(cache_root):
    cache_root = Path(cache_root).resolve()
    target = cache_root / "code" / build_id().hex()
    expected = json.loads(resource_bytes("data/game_build.json"))
    if target.exists():
        for name, digest in expected["files"].items():
            if file_hash(target / "NewerRes" / name) != digest:
                raise ValueError("Cached AP code changed. Remove this cache entry and reinstall.")
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".code-", dir=target.parent))
    try:
        with zipfile.ZipFile(io.BytesIO(resource_bytes("game_patch/newer_ap_code.zip"))) as archive:
            safe_zip_entries(archive)
            allowed = set(expected["files"]) | {"manifest.json", "LICENSE-Newer.txt"}
            if set(archive.namelist()) != allowed or json.loads(archive.read("manifest.json")) != expected:
                raise ValueError("Invalid combined AP game code bundle.")
            (temporary / "NewerRes").mkdir()
            for name, digest in expected["files"].items():
                data = archive.read(name)
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError(f"Damaged AP binary: {name}")
                (temporary / "NewerRes" / name).write_bytes(data)
            (temporary / "LICENSE-Newer.txt").write_bytes(archive.read("LICENSE-Newer.txt"))
        os.replace(temporary, target)
    finally:
        remove_temporary(temporary, target.parent, ".code-")
    return target


def install(manifest, game_file, newer_zip=None, *, cache_root, cached_resources=None):
    manifest = validate_manifest(manifest)
    if manifest["slot_data"]["mode"] not in ("star_coins", "gameplay"):
        raise ValueError("Diagnostic seeds do not need a game installation.")
    cache_root = Path(cache_root).resolve()
    game = validate_game(game_file)
    if newer_zip:
        resources = cache_newer(newer_zip, cache_root)
    else:
        resources = Path(cached_resources or "").resolve()
        if not resources.is_relative_to(cache_root / "resources"):
            raise ValueError("Select the Newer v1.30 ZIP for the first installation.")
        validate_resources(resources)
    code = cache_game_code(cache_root)
    # Compatible code upgrades retain this seed's native save and durable journal.
    seed_build = manifest["slot_data"]["game_build"]
    key = f"{seed_digest(manifest['slot_data']['seed_name']).hex()}-p{manifest['player']}-{seed_build[:8]}"
    directory = cache_root / "seeds" / key
    overlay = directory / "overlay/NewerRes"
    overlay.mkdir(parents=True, exist_ok=True)
    (overlay / "APConfig.bin").write_bytes(config_bytes(manifest))
    from .protocol import settings_bytes, level_mapping_bytes
    (overlay / "APSettings.bin").write_bytes(settings_bytes(manifest))
    (overlay / "APLevels.bin").write_bytes(level_mapping_bytes(manifest))
    root = ET.fromstring((resources / "riivolution/NewerSMBW.xml").read_bytes())
    root.set("root", "/" + resources.relative_to(cache_root).as_posix() + "/NewerSMBW")
    choice = root.find("options/section/option[@id='newercore']/choice")
    if choice is None or root.find("patch[@id='newercore']") is None:
        raise ValueError("Unsupported original Newer Riivolution XML.")
    # A later RESOURCE patch replaces the code from the ONE Newer loader.
    # Dolphin applies files before folders within a patch, so the overrides
    # cannot be ordinary file children of the original newercore patch.
    ET.SubElement(choice, "patch", {"id": "newerap"})
    ap = ET.SubElement(root, "patch", {"id": "newerap"})
    for folder in (code / "NewerRes", overlay):
        ET.SubElement(ap, "folder", {"external": "/" + folder.relative_to(cache_root).as_posix(),
                                     "disc": "/NewerRes", "create": "true"})
    if manifest['slot_data'].get('extended_hub'):
        from .map_patch import prepare_maps
        from .Items import MAP_DATA
        maps, rules = prepare_maps(resources, directory, MAP_DATA)
        if rules != json.loads(resource_bytes('data/extended_hub.json')):
            raise ValueError('Extended world-map layout does not match the game code.')
        for disc, external in maps:
            ET.SubElement(ap, 'file', {'external': '/' + external.relative_to(cache_root).as_posix(),
                                      'disc': disc, 'create': 'true'})
    if manifest["slot_data"].get("music_shuffle"):
        from .music import prepare_music
        for disc, external in prepare_music(resources, directory, manifest["slot_data"]["seed_name"]):
            ET.SubElement(ap, "file", {"external": "/" + external.relative_to(cache_root).as_posix(),
                                      "disc": disc, "create": "true"})
    (cache_root / "saves" / key).mkdir(parents=True, exist_ok=True)
    ET.SubElement(ap, "savegame", {"external": f"/saves/{key}", "clone": "false"})
    ET.indent(root)
    xml_path = directory / "NewerAP.xml"
    ET.ElementTree(root).write(xml_path, encoding="utf-8", xml_declaration=True)
    descriptor = {"type": "dolphin-game-mod-descriptor", "version": 1,
                  "base-file": game["path"], "display-name": f"Newer AP - {manifest['player_name']} (Prototype)",
                  "maker": "Newer Team / Archipelago",
                  "riivolution": {"patches": [{"xml": str(xml_path), "root": str(cache_root),
                      "options": [{"section-name": "Newer SMBW", "option-id": "newercore", "choice": 1}]}]}}
    descriptor_path = directory / "NewerAP.json"
    atomic_json(descriptor_path, descriptor)
    atomic_json(directory / "seed.json", manifest)
    return {"descriptor": str(descriptor_path), "resources": str(resources), "game": game["path"],
            "journal": str(directory / "client-journal.json"), "seed_directory": str(directory)}


def launch_dolphin(executable, descriptor):
    executable, descriptor = Path(executable).resolve(), Path(descriptor).resolve()
    if not executable.is_file() or not descriptor.is_file():
        raise ValueError("Select a valid Dolphin executable and prepare the seed first.")
    return subprocess.Popen([str(executable), "--exec", str(descriptor)], cwd=executable.parent)
