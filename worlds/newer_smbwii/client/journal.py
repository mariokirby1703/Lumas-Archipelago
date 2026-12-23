"""Durable intent/ack journal: ambiguous consumable deliveries are never silently replayed."""
import json
from pathlib import Path
from ..Installer import atomic_json
from ..Items import UNLOCKS, PATH_BIT_COUNT


class RecoveryRequired(RuntimeError):
    pass


class Journal:
    def __init__(self, path, manifest):
        self.path = Path(path)
        self.baseline = manifest["slot_data"].get("always_unlocked", 0)
        self.identity = {"seed": manifest["slot_data"]["seed_name"], "player": manifest["player"],
                         "build": manifest["slot_data"]["game_build"]}
        self.data = {"identity": self.identity, "cursor": 0, "checked": 0, "pending": None,
                     "session": None, "native_applied": 0, "locations": [], "unlocks": 0,
                     "local_grants": 0, "local_removals": 0, "paths": 0, "stars": 0}
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if (data.get("identity") != self.identity or type(data.get("cursor")) is not int
                    or data["cursor"] < 0 or type(data.get("checked")) is not int or data["checked"] & ~7
                    or type(data.get("native_applied")) is not int or data["native_applied"] < 0):
                raise RecoveryRequired("Invalid or mismatched journal. Keep the file for recovery; do not delete it to replay lives.")
            pending = data.get("pending")
            from ..Locations import GAMEPLAY_LOCATIONS
            locations = data.setdefault("locations", [])
            unlocks = data.setdefault("unlocks", 0)
            paths = data.setdefault("paths", 0)
            stars = data.setdefault("stars", 0)
            grants = data.setdefault("local_grants", 0)
            removals = data.setdefault("local_removals", 0)
            death_session = data.setdefault('death_session', None)
            death_counter = data.setdefault('death_counter', 0)
            if (not isinstance(locations, list) or len(locations) > len(GAMEPLAY_LOCATIONS)
                    or any(type(code) is not int or code not in GAMEPLAY_LOCATIONS.values() for code in locations)
                    or any(type(mask) is not int or mask < 0 or mask >> len(UNLOCKS) for mask in (unlocks, grants, removals))
                    or grants & removals or type(paths) is not int or paths < 0 or paths >> PATH_BIT_COUNT
                    or type(stars) is not int or not 0 <= stars <= 100000
                    or death_session is not None and not isinstance(death_session, str)
                    or type(death_counter) is not int or not 0 <= death_counter <= 0xFFFFFFFF):
                raise RecoveryRequired("Invalid gameplay journal.")
            if pending is not None and (not isinstance(pending, dict) or type(pending.get("index")) is not int
                                        or pending["index"] != data["cursor"] + 1
                                        or type(pending.get("item")) is not int or not isinstance(pending.get("session"), str)):
                raise RecoveryRequired("Invalid pending item journal.")
            self.data = data

    def save(self):
        atomic_json(self.path, self.data)

    def observe_deaths(self, snapshot):
        session, counter = snapshot['session'], snapshot.get('natural_deaths', 0)
        previous = self.data.get('death_counter', 0)
        same = self.data.get('death_session') == session
        delta = max(0, counter - previous) if same else 0
        if not same or counter != previous:
            self.data.update(death_session=session, death_counter=counter)
            self.save()
        return delta

    def observe(self, snapshot):
        pending = self.data["pending"]
        if pending and pending["session"] != snapshot["session"]:
            raise RecoveryRequired("An item delivery was interrupted by a game restart. Use /discard_pending only if you accept losing that item.")
        if self.data["session"] == snapshot["session"] and snapshot["applied"] < self.data["native_applied"]:
            raise RecoveryRequired("Game state moved behind the journal (possibly a savestate). Restart Dolphin and load the native AP save.")
        changed = False
        locations = sorted(set(self.data["locations"]) | set(snapshot.get("locations", [])))
        if locations != self.data["locations"]:
            self.data["locations"] = locations
            changed = True
        checked = self.data["checked"] | snapshot["checked"]
        if checked != self.data["checked"]:
            self.data["checked"] = checked
            changed = True
        if pending and snapshot["applied"] >= pending["index"]:
            self.data.update(cursor=pending["index"], pending=None, session=snapshot["session"],
                             native_applied=snapshot["applied"])
            changed = True
        elif not pending and self.data["session"] == snapshot["session"] and snapshot["applied"] > self.data["cursor"]:
            raise RecoveryRequired("Game acknowledgement is ahead of the journal; refusing to guess consumable history.")
        if changed:
            self.save()

    def intent(self, index, item, snapshot):
        if self.data["pending"] is None:
            if index != self.data["cursor"] + 1:
                raise RecoveryRequired("Item history is not contiguous.")
            self.data.update(pending={"index": index, "item": item, "session": snapshot["session"]},
                             session=snapshot["session"], native_applied=snapshot["applied"])
            self.save()  # Must finish before writing the game inbox.
        return self.data["pending"]

    def remember_unlocks(self, mask):
        if mask | self.data["unlocks"] != self.data["unlocks"]:
            self.data["unlocks"] |= mask
            self.save()

    def remember_progression(self, paths, stars):
        if paths | self.data["paths"] != self.data["paths"] or stars > self.data["stars"]:
            self.data["paths"] |= paths
            self.data["stars"] = max(stars, self.data["stars"])
            self.save()

    def effective_unlocks(self):
        return (self.baseline | self.data["unlocks"] | self.data["local_grants"]) & ~self.data["local_removals"]

    def override_unlocks(self, mask, enabled):
        if type(mask) is not int or mask < 0 or mask >> len(UNLOCKS):
            raise ValueError("Invalid unlock override mask")
        if enabled:
            self.data["local_grants"] |= mask
            self.data["local_removals"] &= ~mask
        else:
            self.data["local_removals"] |= mask
            self.data["local_grants"] &= ~mask
        self.save()

    def clear_overrides(self):
        self.data.update(local_grants=0, local_removals=0)
        self.save()

    def acknowledge_unlock(self, index, snapshot):
        if self.data["pending"] or index != self.data["cursor"] + 1:
            raise RecoveryRequired("Cannot advance past a pending consumable.")
        self.data.update(cursor=index, session=snapshot["session"], native_applied=snapshot["applied"])
        self.save()

    def discard_pending(self):
        pending = self.data["pending"]
        if pending:
            self.data.update(cursor=pending["index"], pending=None, session=None, native_applied=0)
            self.save()
