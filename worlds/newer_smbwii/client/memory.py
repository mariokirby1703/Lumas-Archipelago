"""Bounded discovery and writes to our own mailbox, never internal engine memory."""
import struct
import time

from ..protocol import MAGIC, SIZE, decode_snapshot, EVENT_SIZE, EXTENDED_EVENT_SIZE, DEBUG_EVENT_SIZE, EXTRA_PATH_WORDS, path_locks_enabled


class GameNotReady(ValueError):
    """Expected waiting/race state; retry quietly without an error log."""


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

    def reset_hook(self):
        """Discard stale process/RAM pointers without modifying emulated memory."""
        release = getattr(self.engine, 'un_hook', None)
        if release:
            try:
                release()
            except (RuntimeError, OSError):
                pass  # The old process may already have exited.
        self.address = None
        self.last_scan = 0
        self.session = self.last_heartbeat = self.unlock_session = None
        self.heartbeat_time = 0
        self.unlock_mask = None
        self.progression_request = None

    def invalidate_sync(self):
        self.progression_request = None
        self.unlock_session = None

    def read_at(self, address):
        first = bytes(self.engine.read_bytes(address, SIZE))
        if len(first) == SIZE and first[:8] == MAGIC and struct.unpack_from('>I', first, 52)[0] & 1:
            raise GameNotReady('Game snapshot changed while reading; retrying.')
        snapshot = decode_snapshot(first, self.manifest)
        sequence = bytes(self.engine.read_bytes(address + 52, 4))
        if sequence != first[52:56]:
            raise GameNotReady("Game snapshot changed while reading; retrying.")
        if self.manifest["slot_data"]["mode"] == "gameplay":
            pointer, size = snapshot["events_address"], snapshot["events_size"]
            if size not in (EVENT_SIZE, EXTENDED_EVENT_SIZE, DEBUG_EVENT_SIZE) or not (0x80000000 <= pointer <= 0x81800000 - size
                                    or 0x90000000 <= pointer <= 0x94000000 - size) or pointer & 3:
                raise ValueError("Invalid gameplay event mailbox.")
            events = bytes(self.engine.read_bytes(pointer, size))
            if events[:16] != struct.pack(">8sII", b"NSMWAPE1", {EVENT_SIZE: 3, EXTENDED_EVENT_SIZE: 4, DEBUG_EVENT_SIZE: 5}[size], size):
                raise ValueError("Invalid gameplay event header.")
            from ..Locations import GAMEPLAY_BASE, LOCATION_INDEX, locations_for_slot
            words = struct.unpack_from(">1024I", events, 16)
            enabled = set(locations_for_slot(self.manifest["slot_data"]).values())
            snapshot["locations"] = [GAMEPLAY_BASE + index for index in LOCATION_INDEX
                                     if GAMEPLAY_BASE + index in enabled and words[index >> 5] & 1 << (index & 31)]
            stars, spent, inverse, paths_low, paths_high = struct.unpack_from(">5I", events, 4132)
            snapshot.update(star_coins=stars, spent_star_coins=spent, inverse_frames=inverse,
                            path_unlocks=paths_low | paths_high << 32)
            snapshot['extended_paths'] = size >= EXTENDED_EVENT_SIZE
            snapshot['debug_supported'] = size == DEBUG_EVENT_SIZE
            if snapshot['debug_supported']:
                values = struct.unpack_from('>4I', events, EXTENDED_EVENT_SIZE)
                snapshot.update(set_commit=values[0], set_value=values[1], set_ack=values[2], set_result=values[3])
            if snapshot['extended_paths']:
                extra = struct.unpack_from('>' + 'I' * EXTRA_PATH_WORDS, events, 4232)
                snapshot['path_unlocks'] |= sum(word << (64 + i * 32) for i, word in enumerate(extra))
            elif path_locks_enabled(self.manifest['slot_data']):
                raise ValueError('Lock All Paths requires updated game code; use Prepare Seed.')
            request, ack, deaths, linked = struct.unpack_from(">4I", events, 4152)
            snapshot.update(death_request=request, death_ack=ack, natural_deaths=deaths, linked_deaths=linked)
            if bytes(self.engine.read_bytes(address + 52, 4)) != sequence:
                raise GameNotReady("Game events changed while reading; retrying.")
        return snapshot

    def poll(self):
        if not self.engine.is_hooked():
            self.address = None
            self.engine.hook()
            if not self.engine.is_hooked():
                raise GameNotReady("Waiting for Dolphin.")
        try:
            game_id = bytes(self.engine.read_bytes(0x80000000, 6))
        except (RuntimeError, OSError) as error:
            self.reset_hook()
            raise GameNotReady('Dolphin memory changed; reconnecting automatically.') from error
        if game_id not in (b"SMNP01", b"SMNE01", b"SMNJ01", b"SMNK01", b"SMNW01"):
            self.reset_hook()
            raise GameNotReady("Waiting for New Super Mario Bros. Wii.")
        if self.address is None:
            now = time.monotonic()
            if now - self.last_scan < 3:
                raise GameNotReady("Waiting for the AP world map. Load save slot 1.")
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
                                except GameNotReady:
                                    pass
                                except ValueError as error:
                                    mismatch = str(error)
                        offset = block.find(MAGIC, offset + 1)
            candidates = list(set(candidates))
            if len(candidates) != 1:
                if len(candidates) > 1:
                    raise ValueError("Ambiguous AP mailbox; restart Dolphin.")
                if mismatch:
                    raise ValueError(mismatch)
                raise GameNotReady("Waiting for the AP world map. Load save slot 1.")
            self.address = candidates[0]
        try:
            snapshot = self.read_at(self.address)
        except (RuntimeError, OSError) as error:
            self.reset_hook()
            raise GameNotReady('Dolphin memory changed; reconnecting automatically.') from error
        except GameNotReady:
            raise  # A frame/savestate race does not invalidate the known mailbox.
        except ValueError:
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
                raise GameNotReady("Game session/save changed during pickup observation.")
            snapshot["checked"] |= mask
            snapshot["in_level"] = True
            snapshot["live"] = False  # Item application remains native/map-only.
        return snapshot

    def sync_unlocks(self, mask, snapshot, paths=0, stars=0, purchases=0):
        from ..Items import UNLOCKS, PATH_BIT_COUNT
        if type(mask) is not int or mask < 0 or mask >> len(UNLOCKS):
            raise ValueError("Invalid unlock mask")
        if self.manifest["slot_data"]["mode"] != "gameplay" or not snapshot["live"]:
            return False
        # Older savestates cannot acknowledge the two newly appended rights.
        # Preserve their supported mask so rewind recovery continues to work.
        mask &= (1 << snapshot.get('unlock_width', len(UNLOCKS))) - 1
        request = (mask, paths, stars, purchases)
        if paths < 0 or paths >> PATH_BIT_COUNT or not 0 <= stars <= 100000 or purchases < 0 or purchases >> 60:
            raise ValueError("Invalid progression snapshot")
        if (getattr(self, "progression_request", None) != request or self.unlock_session != snapshot["session"]
                or snapshot.get('unlock_commit', self.unlock_commit) != self.unlock_commit):
            current = self.read_at(self.address)
            if current["session"] != snapshot["session"] or current["save_slot"] != 0:
                raise GameNotReady("Game session changed before unlock delivery.")
            if paths >> 64 and not current.get('extended_paths'):
                raise ValueError('Extended path items require updated game code; use Prepare Seed.')
            self.unlock_commit = (max(self.unlock_commit, current["unlock_ack"]) + 1) & 0xFFFFFFFF or 1
            self.engine.write_bytes(self.address + 116, b"\0" * 4)
            pointer = current["events_address"]
            self.engine.write_bytes(pointer + 4112, struct.pack(">5I", paths & 0xFFFFFFFF, (paths >> 32) & 0xFFFFFFFF, stars,
                                                                 purchases & 0xFFFFFFFF, purchases >> 32))
            if current.get('extended_paths'):
                extra = [(paths >> (64 + i * 32)) & 0xFFFFFFFF for i in range(EXTRA_PATH_WORDS)]
                self.engine.write_bytes(pointer + 4168, struct.pack('>' + 'I' * EXTRA_PATH_WORDS, *extra))
            self.engine.write_bytes(self.address + 108, struct.pack(">II", mask & 0xFFFFFFFF, mask >> 32))
            self.engine.write_bytes(self.address + 116, struct.pack(">I", self.unlock_commit))
            self.unlock_mask, self.unlock_session = mask, snapshot["session"]
            self.progression_request = request
            return False
        return bool(snapshot["unlock_ready"] and snapshot["unlock_ack"] == self.unlock_commit)

    def set_powerup(self, request, snapshot):
        if not snapshot.get('debug_supported'):
            raise GameNotReady('/set needs updated game code: Prepare Seed and restart Dolphin once. Older savestates still support check sync.')
        value = request['value']
        if type(value) is not int or not 0 <= value <= 8:
            raise ValueError('Invalid local power-up')
        if self.address is None or not snapshot['live'] or snapshot['state'] != 2:
            return False
        current = self.read_at(self.address)
        if current['session'] != snapshot['session'] or current['save_slot'] != 0:
            raise GameNotReady('Game changed before local power-up delivery; retrying.')
        if not current.get('debug_supported'):
            raise GameNotReady('The loaded savestate contains older code; /set needs a state made after the game-code update.')
        if current['state'] != 2:
            return False
        token = request.get('token') if request.get('session') == current['session'] else None
        if token and current['set_ack'] == token and current['set_value'] == value:
            if current['set_result'] != 1:
                raise ValueError('Game rejected the local power-up command')
            return True
        if token and current['set_commit'] == token and current['set_value'] == value:
            return False
        token = (max(current['set_commit'], current['set_ack'], request.get('token', 0)) + 1) & 0xFFFFFFFF or 1
        pointer = current['events_address'] + EXTENDED_EVENT_SIZE
        self.engine.write_bytes(pointer, b'\0' * 4)
        self.engine.write_bytes(pointer + 4, struct.pack('>I', value))
        self.engine.write_bytes(pointer, struct.pack('>I', token))
        request.update(token=token, session=current['session'])
        return False

    def request_death_link(self, snapshot):
        if not snapshot["live"] or not self.manifest["slot_data"].get("death_link") or self.address is None:
            return None
        current = self.read_at(self.address)
        if current["session"] != snapshot["session"] or current["save_slot"] != 0:
            raise GameNotReady("Game session changed before DeathLink delivery.")
        if current['death_request'] != current['death_ack']:
            return current['session'], current['death_request']
        token = (current['death_ack'] + 1) & 0xFFFFFFFF or 1
        self.engine.write_bytes(current['events_address'] + 4152, struct.pack('>I', token))
        return current['session'], token

    def deliver(self, pending, snapshot):
        from ..Items import MAP_ITEMS
        allowed = (1, 2) if pending["item"] in MAP_ITEMS else (2,)
        if self.address is None or not snapshot["live"] or snapshot["state"] not in allowed or snapshot["save_slot"] != 0:
            return
        current = self.read_at(self.address)
        if current["session"] != pending["session"] or current["state"] not in allowed or current["save_slot"] != 0:
            raise GameNotReady("Game session/save changed before item delivery.")
        rewound = current['applied'] < snapshot['applied']
        for field in ('heartbeat', 'sequence'):
            if field in snapshot and 0 < snapshot[field] - current[field] < 0x80000000:
                rewound = True
        if rewound:
            raise GameNotReady('Savestate changed during item delivery; reconciling on the next poll.')
        # Payload first, commit last. These are the only Dolphin writes.
        self.engine.write_bytes(self.address + 100, struct.pack(">II", pending["index"], pending["item"]))
        self.engine.write_bytes(self.address + 96, struct.pack(">I", pending["index"]))
