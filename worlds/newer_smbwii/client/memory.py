"""Bounded discovery and writes to our own mailbox, never internal engine memory."""
import struct
import time

from ..protocol import MAGIC, SIZE, decode_snapshot


class GameMemory:
    def __init__(self, manifest, engine=None):
        if engine is None:
            try:
                import dolphin_memory_engine as engine
            except ImportError as error:
                raise RuntimeError("Install dolphin-memory-engine using this world's requirements.txt.") from error
        self.engine = engine
        self.manifest = manifest
        self.address = None
        self.last_scan = 0
        self.last_heartbeat = None
        self.heartbeat_time = 0
        self.session = None
        self.unlock_mask = None
        self.unlock_session = None
        self.unlock_commit = 0

    def read_at(self, address):
        first = bytes(self.engine.read_bytes(address, SIZE))
        snapshot = decode_snapshot(first, self.manifest)
        sequence = bytes(self.engine.read_bytes(address + 52, 4))
        if sequence != first[52:56]:
            raise ValueError("Game snapshot changed while reading; retrying.")
        if self.manifest["slot_data"]["mode"] == "gameplay":
            pointer, size = snapshot["events_address"], snapshot["events_size"]
            if size != 4112 or not (0x80000000 <= pointer <= 0x81800000 - size
                                    or 0x90000000 <= pointer <= 0x94000000 - size) or pointer & 3:
                raise ValueError("Invalid gameplay event mailbox.")
            events = bytes(self.engine.read_bytes(pointer, size))
            if events[:16] != struct.pack(">8sII", b"NSMWAPE1", 1, size):
                raise ValueError("Invalid gameplay event header.")
            from ..Locations import GAMEPLAY_BASE, LOCATION_INDEX
            words = struct.unpack_from(">1024I", events, 16)
            snapshot["locations"] = [GAMEPLAY_BASE + index for index in LOCATION_INDEX
                                     if words[index >> 5] & 1 << (index & 31)]
            if bytes(self.engine.read_bytes(address + 52, 4)) != sequence:
                raise ValueError("Game events changed while reading; retrying.")
        return snapshot

    def poll(self):
        if not self.engine.is_hooked():
            self.address = None
            self.engine.hook()
            if not self.engine.is_hooked():
                raise ValueError("Waiting for Dolphin.")
        game_id = bytes(self.engine.read_bytes(0x80000000, 6))
        if game_id not in (b"SMNP01", b"SMNE01", b"SMNJ01", b"SMNK01", b"SMNW01"):
            self.address = None
            raise ValueError("Waiting for New Super Mario Bros. Wii.")
        if self.address is None:
            now = time.monotonic()
            if now - self.last_scan < 3:
                raise ValueError("Waiting for the AP world map. Load save slot 1.")
            self.last_scan = now
            candidates = []
            mismatch = None
            chunk_size = 1024 * 1024
            for start, end in ((0x80000000, 0x81800000), (0x90000000, 0x94000000)):
                for address in range(start, end, chunk_size):
                    try:
                        block = bytes(self.engine.read_bytes(address, min(chunk_size + SIZE, end - address)))
                    except (RuntimeError, ValueError):
                        continue
                    offset = block.find(MAGIC)
                    while offset >= 0:
                        if offset < chunk_size and address + offset + SIZE <= end:
                            # The module has an unconfigured signature before reaching the map.
                            if block[offset + 16:offset + 32] != b"\0" * 16:
                                try:
                                    self.read_at(address + offset)
                                    candidates.append(address + offset)
                                except ValueError as error:
                                    mismatch = str(error)
                        offset = block.find(MAGIC, offset + 1)
            candidates = list(set(candidates))
            if len(candidates) != 1:
                raise ValueError("Ambiguous AP mailbox; restart Dolphin." if len(candidates) > 1
                                 else mismatch or "Waiting for the AP world map. Load save slot 1.")
            self.address = candidates[0]
        try:
            snapshot = self.read_at(self.address)
        except (ValueError, RuntimeError):
            self.address = None
            raise
        now = time.monotonic()
        if snapshot["session"] != self.session or snapshot["heartbeat"] != self.last_heartbeat:
            self.heartbeat_time = now
        self.session = snapshot["session"]
        self.last_heartbeat = snapshot["heartbeat"]
        snapshot["live"] = now - self.heartbeat_time < 2
        from .pickups import pickup_mask
        mask = pickup_mask(self.engine) if self.manifest["slot_data"]["mode"] != "gameplay" else None
        if mask is not None:
            current = self.read_at(self.address)
            if current["session"] != snapshot["session"] or current["save_slot"] != 0:
                raise ValueError("Game session/save changed during pickup observation.")
            snapshot["checked"] |= mask
            snapshot["in_level"] = True
            snapshot["live"] = False  # Item application remains native/map-only.
        return snapshot

    def sync_unlocks(self, mask, snapshot):
        if type(mask) is not int or mask < 0 or mask >> 36:
            raise ValueError("Invalid unlock mask")
        if self.manifest["slot_data"]["mode"] != "gameplay" or not snapshot["live"]:
            return False
        if self.unlock_mask != mask or self.unlock_session != snapshot["session"]:
            current = self.read_at(self.address)
            if current["session"] != snapshot["session"] or current["save_slot"] != 0:
                raise ValueError("Game session changed before unlock delivery.")
            self.unlock_commit = (max(self.unlock_commit, current["unlock_ack"]) + 1) & 0xFFFFFFFF or 1
            self.engine.write_bytes(self.address + 116, b"\0" * 4)
            self.engine.write_bytes(self.address + 108, struct.pack(">II", mask & 0xFFFFFFFF, mask >> 32))
            self.engine.write_bytes(self.address + 116, struct.pack(">I", self.unlock_commit))
            self.unlock_mask, self.unlock_session = mask, snapshot["session"]
            return False
        return bool(snapshot["unlock_ready"] and snapshot["unlock_ack"] == self.unlock_commit)

    def deliver(self, pending, snapshot):
        if self.address is None or not snapshot["live"] or snapshot["state"] != 1 or snapshot["save_slot"] != 0:
            return
        current = self.read_at(self.address)
        if current["session"] != pending["session"] or current["state"] != 1 or current["save_slot"] != 0:
            raise ValueError("Game session/save changed before item delivery.")
        # Payload first, commit last. These are the only Dolphin writes.
        self.engine.write_bytes(self.address + 100, struct.pack(">II", pending["index"], pending["item"]))
        self.engine.write_bytes(self.address + 96, struct.pack(">I", pending["index"]))
