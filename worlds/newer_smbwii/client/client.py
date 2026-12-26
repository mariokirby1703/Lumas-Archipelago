"""Newer SMBW CommonClient, installation UI and versioned Dolphin mailbox transport."""
import argparse
import asyncio
import json
import logging
from pathlib import Path
import shutil
from collections import deque

from CommonClient import CommonContext, ClientCommandProcessor, server_loop, gui_enabled
from MultiServer import mark_raw
from NetUtils import ClientStatus
from ..Items import GAME, ITEM_ID, EXTRA_LIFE_ID, UNLOCKS, UNLOCK_BITS, unlock_mask, PATH_BITS, STAR_COIN_ID, CONSUMABLE_IDS, MAP_ITEMS, progression_snapshot, PROGRESSIVE_CODES
from ..Locations import LOCATION_BASE, STAR_COIN_BASE
from ..Patch import read_patch, validate_manifest
from ..Installer import install, atomic_json, launch_dolphin
from .journal import Journal, RecoveryRequired
from .memory import GameNotReady

logger = logging.getLogger("Client")


def default_cache():
    from Utils import user_path
    return Path(user_path(".cache", "newer_smbwii"))


def find_dolphin():
    found = shutil.which("Dolphin.exe") or shutil.which("dolphin-emu")
    if found:
        return found
    for path in sorted((Path.home() / "Downloads").glob("dolphin*/Dolphin-x64/Dolphin.exe"), reverse=True):
        return str(path)
    return ""


def patch_server(manifest):
    value = manifest.get("server") if manifest else None
    if isinstance(value, str) and len(value) <= 512 and not any(ord(char) < 32 for char in value):
        return value.strip() or None
    return None


class NewerCommandProcessor(ClientCommandProcessor):
    def _local_unlock_override(self, text, enabled):
        if self.ctx.mode != "gameplay" or self.ctx.journal is None:
            self.output("Prepare a gameplay seed first. Local overrides are bound to that seed/slot.")
            return
        from .unlocks import parse_overrides
        try:
            mask, paths, label = parse_overrides(text)
            self.ctx.journal.override_unlocks(mask, enabled)
            self.ctx.journal.override_paths(paths, enabled)
        except ValueError as error:
            self.output(str(error))
            return
        self.ctx.unlocks_acknowledged = False
        self.output(f"Local {'give' if enabled else 'remove'}: {label}. Applies on the next game tick; AP item history is unchanged.")

    @mark_raw
    def _cmd_give(self, unlock: str = ""):
        """/give NAME, powerups, movements, worlds, paths or all: locally enable an unlock, without receiving an AP item."""
        self._local_unlock_override(unlock, True)

    @mark_raw
    def _cmd_remove(self, unlock: str = ""):
        """/remove NAME, powerups, movements, worlds, paths or all: locally disable an unlock, including AP-owned unlocks."""
        self._local_unlock_override(unlock, False)

    @mark_raw
    def _cmd_set(self, powerup: str = ""):
        """Set Mario's current form: small, mushroom, fire, ice, mini, propeller, penguin, hammer or star."""
        if self.ctx.mode != "gameplay" or not self.ctx.manifest:
            self.output("Select and prepare a gameplay seed first.")
            return
        from .unlocks import parse_powerup
        try:
            self.ctx.local_powerup_request = {"value": parse_powerup(powerup)}
        except ValueError as error:
            self.output(str(error))
            return
        self.output(f"Local /set {powerup.strip().lower()} queued for Mario's next active level tick.")

    def _cmd_unlock_reset(self):
        """Clear local give/remove overrides and restore the AP-owned unlock state."""
        if self.ctx.mode == "gameplay" and self.ctx.journal:
            self.ctx.journal.clear_overrides()
            self.ctx.unlocks_acknowledged = False
            self.output("Local overrides cleared. AP-owned unlocks will be restored.")
        else:
            self.output("Prepare a gameplay seed first.")

    def _cmd_unlocks(self):
        """List effective unlocks and their local override status."""
        if self.ctx.mode != "gameplay" or not self.ctx.journal:
            self.output("Available unlocks: " + ", ".join(name.removesuffix(" Unlock") for name in UNLOCKS))
            return
        data = self.ctx.journal.data
        effective = self.ctx.journal.effective_unlocks()
        for name, code in UNLOCKS.items():
            bit = 1 << UNLOCK_BITS[code]
            source = ("local give" if data["local_grants"] & bit else "local remove" if data["local_removals"] & bit
                      else "AP" if data["unlocks"] & bit else "locked")
            self.output(f"{'ON' if effective & bit else 'OFF'}: {name.removesuffix(' Unlock')} ({source})")

    def _cmd_status(self):
        """Show AP, installation, game and item delivery status."""
        ctx = self.ctx
        self.output(f"AP slot: {ctx.slot}; received: {len(ctx.items_received)}; {ctx.game_status}")
        if ctx.journal:
            self.output(f"Applied item cursor: {ctx.journal.data['cursor']}; pending: {ctx.journal.data['pending']}")

    def _cmd_rehook(self):
        """Reconnect the Dolphin memory reader without restarting the game or AP connection."""
        if not self.ctx.manifest:
            self.output('Select a seed patch first.')
            return
        if self.ctx.memory is None:
            from .memory import GameMemory
            self.ctx.memory = GameMemory(self.ctx.manifest)
        self.ctx.memory.reset_hook()
        self.ctx.unlocks_acknowledged = False
        self.output('Dolphin memory hook reset. Reconnecting on the next game poll.')

    def _cmd_check(self, number: str):
        """/check N: send a manual check in diagnostic mode only."""
        try:
            number = int(number)
        except ValueError:
            self.output("Use /check N with a diagnostic check number.")
            return
        ctx = self.ctx
        if (ctx.mode != "diagnostic" or not ctx.binding_valid or not ctx.slot or not 1 <= number <= ctx.check_count):
            self.output("Manual checks are available only in the matching diagnostic seed.")
            return
        asyncio.create_task(ctx.send_msgs([{"cmd": "LocationChecks", "locations": [LOCATION_BASE + number]}]))

    def _cmd_prepare(self):
        """Prepare this seed using the selected or cached original game and Newer ZIP."""
        asyncio.create_task(self.ctx.prepare_installation())

    def _cmd_dolphin(self):
        """Start the prepared seed in the selected Dolphin executable."""
        self.ctx.start_dolphin()

    def _cmd_discard_pending(self):
        """Resolve an interrupted delivery by permanently skipping that one life (never re-granting it)."""
        if self.ctx.journal:
            self.ctx.journal.discard_pending()
            self.output("Pending life skipped. No life was re-granted.")


class NewerContext(CommonContext):
    game = GAME
    items_handling = 0b111
    command_processor = NewerCommandProcessor

    def __init__(self, server_address=None, password=None, manifest=None, cache_root=None):
        super().__init__(server_address, password)
        self.manifest = manifest
        self.mode = manifest["slot_data"]["mode"] if manifest else None
        self.binding_valid = False
        self.room_seed = None
        self.check_count = 0
        self.cache_root = Path(cache_root) if cache_root else default_cache()
        self.setup = {}
        settings = self.cache_root / "setup.json"
        if settings.is_file():
            try:
                self.setup = json.loads(settings.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                logger.warning("Cached setup could not be read; select the files again.")
        if not isinstance(self.setup, dict):
            self.setup = {}
        self.setup.setdefault("dolphin", find_dolphin())
        self.setup.setdefault("auto_start", False)
        self.installation = None
        self.journal = None
        self.memory = None
        self.preparing = False
        self.game_status = "Select a seed patch on the Newer Setup tab."
        self._last_status = None
        self._dolphin_process = None
        self._game_connect_session = None
        self.deathlink_pending = False
        self.deathlink_inflight = None
        self.deathlink_seen = deque(maxlen=64)
        self.local_powerup_request = None
        if manifest is None and self.setup.get("patch") and Path(self.setup["patch"]).is_file():
            try:
                self.manifest = manifest = read_patch(self.setup["patch"])
                self.mode = manifest["slot_data"]["mode"]
            except (OSError, ValueError):
                logger.warning("The cached seed patch no longer matches this client; select a fresh seed.")
        if manifest:
            if manifest['slot_data'].get('death_link'):
                self.tags.add('DeathLink')
            self.auth = manifest["player_name"]
            self.username = self.auth
            # CommonClient must reject a different RoomInfo before it can
            # authenticate and automatically resend cached checks/goal state.
            self.seed_name = manifest["slot_data"]["seed_name"]
            if not server_address and patch_server(manifest):
                self.server_address = patch_server(manifest)

    def save_setup(self):
        atomic_json(self.cache_root / "setup.json", self.setup)

    def set_patch(self, path):
        if self.server or self.slot or self.preparing:
            raise ValueError("Disconnect before switching seed files.")
        manifest = read_patch(path)
        self.manifest = manifest
        self.mode = manifest["slot_data"]["mode"]
        self.auth = self.username = manifest["player_name"]
        self.seed_name = manifest["slot_data"]["seed_name"]
        server = patch_server(manifest)
        if server:
            self.server_address = server
            if self.ui and hasattr(self.ui, "update_address_bar"):
                self.ui.update_address_bar(server)
        self.setup["patch"] = str(Path(path).resolve())
        self._game_connect_session = None
        self.installation = self.journal = self.memory = None
        self.items_received = []
        self.local_powerup_request = None
        self.locations_checked.clear()
        self.locations_scouted.clear()
        self.finished_game = False
        self.deathlink_pending = False
        self.deathlink_inflight = None
        self.save_setup()
        self.deathlink_seen.clear()
        if manifest['slot_data'].get('death_link'):
            self.tags.add('DeathLink')
        else:
            self.tags.discard('DeathLink')
        self.set_status("Seed loaded. Prepare the game, then click Connect" + (f" ({server})." if server else " for your AP room."))

    def set_status(self, message, *, error=False):
        self.game_status = message
        if error and message != getattr(self, '_last_error', None):
            logger.error(message)
        self._last_error = message if error else None
        self._last_status = message
        if self.ui and hasattr(self.ui, "refresh_setup"):
            self.ui.refresh_setup()

    async def prepare_installation(self, start=False):
        if self.preparing:
            return
        if not self.manifest:
            self.set_status("Select the .apnewersmbw seed patch first.")
            return
        if self.manifest["slot_data"]["mode"] == "diagnostic":
            self.set_status("Diagnostic seed: no game installation required. Connect and use /check N.")
            return
        self.preparing = True
        try:
            self.set_status("Validating Newer resources and preparing the seed. Please wait…")
            zip_path = self.setup.get("newer_zip")
            if zip_path and not Path(zip_path).is_file() and self.setup.get("resources"):
                zip_path = None
            installation = await asyncio.to_thread(
                install, self.manifest, self.setup.get("game", ""), zip_path,
                cache_root=self.cache_root, cached_resources=self.setup.get("resources"))
            journal = Journal(installation["journal"], self.manifest)
            self.installation = installation
            self.journal = journal
            self.memory = None
            self.setup.update(resources=installation["resources"], game=installation["game"])
            self.save_setup()
            self.set_status("Seed prepared. Start Dolphin and load AP save slot 1. "
                            + ("Gameplay test: connect to receive unlocks." if self.mode == "gameplay" else "Palm Beach Star Coins."))
            if start:
                self.start_dolphin()
        except Exception as error:
            logger.exception("Newer setup failed")
            self.set_status(f"Setup failed: {error}")
        finally:
            self.preparing = False

    def start_dolphin(self):
        try:
            if not self.installation:
                raise ValueError("Prepare this seed first.")
            if self._dolphin_process is not None and self._dolphin_process.poll() is None:
                raise ValueError("The Dolphin instance started by this client is still running.")
            self._dolphin_process = launch_dolphin(self.setup.get("dolphin", ""), self.installation["descriptor"])
            self.set_status("Dolphin started. Load save slot 1, then enter Palm Beach.")
        except (OSError, ValueError) as error:
            self.set_status(str(error), error=True)

    async def server_auth(self, password_requested=False):
        await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()

    def on_deathlink(self, data):
        if not self.binding_valid or not self.manifest or not self.manifest['slot_data'].get('death_link'):
            return
        key = (data.get('source'), data.get('time'))
        if not isinstance(key[0], str) or type(key[1]) not in (int, float) or key in self.deathlink_seen:
            return
        self.deathlink_seen.append(key)
        super().on_deathlink(data)
        self.deathlink_pending = True

    async def sync_deathlink(self, snapshot):
        deaths = self.journal.observe_deaths(snapshot)
        if not self.binding_valid or not self.manifest['slot_data'].get('death_link'):
            return
        if deaths:
            await self.send_death(f"{self.auth or 'Mario'} died in Newer Super Mario Bros. Wii.")
        if self.deathlink_inflight:
            session, token = self.deathlink_inflight
            if session != snapshot['session']:
                self.deathlink_inflight = None
            elif snapshot.get('death_ack') == token:
                self.deathlink_pending = False
                self.deathlink_inflight = None
        if self.deathlink_pending and self.deathlink_inflight is None:
            self.deathlink_inflight = self.memory.request_death_link(snapshot)

    def maybe_goal(self):
        if not self.binding_valid or not self.slot or self.finished_game:
            return
        if self.mode == "gameplay":
            from ..Locations import BOWSER_LOCATION
            if not self.journal or BOWSER_LOCATION not in self.journal.data["locations"]:
                return
            # Confirm the real native defeat/clear check reached the bound server.
            if BOWSER_LOCATION not in self.checked_locations:
                return
            self.finished_game = True
            asyncio.create_task(self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}]))
            return
        item_id = ITEM_ID if self.mode == "diagnostic" else EXTRA_LIFE_ID
        receipts = sum(item.item == item_id for item in self.items_received)
        applied = self.mode == "diagnostic" or (self.journal and self.journal.data["cursor"] >= len(self.items_received))
        if receipts >= self.check_count and applied:
            self.finished_game = True
            asyncio.create_task(self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}]))

    def on_package(self, cmd, args):
        if cmd == "RoomInfo":
            self.room_seed = args.get("seed_name")
        elif cmd == "Connected":
            slot = args.get("slot_data", {})
            candidate = {"game": GAME, "format_version": 1, "player": self.slot,
                         "player_name": self.username or self.auth, "slot_data": slot}
            try:
                validate_manifest(candidate)
                valid = slot.get("seed_name") == self.room_seed
            except (ValueError, TypeError):
                valid = False
            if self.manifest:
                valid = valid and self.slot == self.manifest["player"] and slot == self.manifest["slot_data"]
            self.binding_valid = bool(valid)
            if not valid:
                logger.error("Incorrect seed, slot or protocol. Open the matching .apnewersmbw file.")
                asyncio.create_task(self.disconnect())
                return
            self.mode = slot["mode"]
            asyncio.create_task(self.update_death_link(bool(slot.get('death_link'))))
            self.check_count = slot["diagnostic_checks"]
            if self.manifest is None:
                self.manifest = candidate
                self.seed_name = slot["seed_name"]
        self.maybe_goal()

    def reset_server_state(self):
        super().reset_server_state()
        self.binding_valid = False
        self.check_count = 0
        self.finished_game = False

    async def connect_for_game(self, snapshot):
        """Join the selected patch's room once per validated live game session."""
        if not snapshot.get("live") or not self.manifest:
            return
        address = patch_server(self.manifest)
        if not address or snapshot["session"] == self._game_connect_session:
            return
        self._game_connect_session = snapshot["session"]
        # Respect an existing/manual connection and a deliberate disconnect in
        # this game session. CommonClient handles retries after our first attempt.
        if self.server or self.slot or (self.server_task and not self.server_task.done()):
            return
        await self.connect(address)

    async def game_watcher(self):
        while not self.exit_event.is_set():
            if self.installation and self.manifest and self.mode in ("star_coins", "gameplay") and not self.preparing:
                try:
                    from .memory import GameMemory
                    if self.memory is None:
                        self.memory = GameMemory(self.manifest)
                    snapshot = self.memory.poll()
                    if snapshot["error"]:
                        raise ValueError(f"Game patch error {snapshot['error']}; restart with the matching seed installation.")
                    if snapshot["save_slot"] != 0:
                        raise ValueError("Use native AP save slot 1 for this prototype.")
                    await self.connect_for_game(snapshot)
                    if self.journal.observe(snapshot):
                        self.memory.invalidate_sync()
                        self.deathlink_inflight = None
                    gameplay = self.mode == "gameplay"
                    synchronized_items = len(self.items_received)
                    if gameplay:
                        await self.sync_deathlink(snapshot)
                        if self.binding_valid and self.slot:
                            self.journal.remember_unlocks(unlock_mask(self.items_received))
                            self.journal.remember_progression(*progression_snapshot(self.items_received))
                        from ..Locations import GAMEPLAY_BASE
                        purchases = sum(1 << (code - GAMEPLAY_BASE - 30000)
                                        for code in set(self.journal.data["locations"]) | self.checked_locations
                                        if 30000 <= code - GAMEPLAY_BASE < 30060)
                        self.unlocks_acknowledged = self.memory.sync_unlocks(
                            self.journal.effective_unlocks(), snapshot,
                            self.journal.effective_paths(),
                            self.journal.data["stars"], purchases)
                    if self.binding_valid and self.slot:
                        checks = (self.journal.data["locations"] if gameplay else
                                  [STAR_COIN_BASE + i + 1 for i in range(3) if self.journal.data["checked"] & (1 << i)])
                        if set(checks) - self.checked_locations:
                            await self.check_locations(checks)
                        cursor = self.journal.data["cursor"]
                        if cursor > len(self.items_received):
                            raise RecoveryRequired("Server item history is shorter than the journal. Check the seed/slot; do not replay lives.")
                        if cursor < len(self.items_received):
                            item = self.items_received[cursor]
                            if gameplay and (item.item in UNLOCK_BITS or item.item in PATH_BITS or item.item in PROGRESSIVE_CODES or item.item == STAR_COIN_ID):
                                if self.unlocks_acknowledged:
                                    end = cursor + 1
                                    while end < min(synchronized_items, len(self.items_received)):
                                        code = self.items_received[end].item
                                        if code not in UNLOCK_BITS and code not in PATH_BITS and code not in PROGRESSIVE_CODES and code != STAR_COIN_ID:
                                            break
                                        end += 1
                                    self.journal.acknowledge_progression(end, snapshot)
                            elif item.item in CONSUMABLE_IDS:
                                if snapshot["live"] and (snapshot["state"] == 2 or (snapshot["state"] == 1 and item.item in MAP_ITEMS)):
                                    pending = self.journal.intent(cursor + 1, item.item, snapshot)
                                    self.memory.deliver(pending, snapshot)
                            else:
                                raise ValueError("Unsupported received item for this game patch.")
                        self.maybe_goal()
                    if gameplay and self.local_powerup_request:
                        if not snapshot.get('debug_supported'):
                            logger.error('/set requires the updated game code. Prepare Seed and restart Dolphin once; check sync still works in older savestates.')
                            self.local_powerup_request = None
                        elif self.memory.set_powerup(self.local_powerup_request, snapshot):
                            self.local_powerup_request = None
                    self.set_status(("In level; pickups synchronized" if snapshot.get("in_level") or snapshot["state"] == 2 else
                                     "Connected to game" if snapshot["live"] else "Waiting for return to the world map")
                                    + (f"; checks: {len(self.journal.data['locations'])}; unlocks: {self.journal.effective_unlocks().bit_count()}/{len(UNLOCKS)}; "
                                       if gameplay else f"; Star Coins: {self.journal.data['checked'].bit_count()}/3; ")
                                    +
                                      f"applied items: {self.journal.data['cursor']}.")
                except GameNotReady as error:
                    self.set_status(str(error))
                except (ValueError, RuntimeError, OSError) as error:
                    self.set_status(str(error), error=True)
            await asyncio.sleep(0.25)

    def make_gui(self):
        from .gui import NewerManager
        return NewerManager


async def main(args):
    manifest = read_patch(args.patch) if args.patch else None
    ctx = NewerContext(args.connect, args.password, manifest, args.cache_dir)
    if args.patch:
        ctx.setup["patch"] = str(Path(args.patch).resolve())
    for field in ("game", "newer_zip", "dolphin"):
        value = getattr(args, field)
        if value:
            ctx.setup[field] = value
    if args.name and not manifest:
        ctx.auth = args.name
    if args.prepare_only:
        try:
            await ctx.prepare_installation(start=args.autostart)
            if not ctx.installation:
                raise RuntimeError(ctx.game_status)
            print(json.dumps(ctx.installation, indent=2))
        finally:
            await ctx.shutdown()
        return
    # A cached/patch server is only an address suggestion. Opening the client
    # must not join that room until Connect or /connect is used. An explicit
    # command-line --connect remains an intentional connection request.
    if args.connect:
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="Newer AP server")
    watcher = asyncio.create_task(ctx.game_watcher(), name="Newer game watcher")
    if gui_enabled and not args.nogui:
        ctx.run_gui()
    ctx.run_cli()
    if args.patch and manifest["slot_data"]["mode"] in ("star_coins", "gameplay") and ctx.setup.get("game"):
        asyncio.create_task(ctx.prepare_installation(start=not args.attach and (args.autostart or ctx.setup.get("auto_start", False))))
    try:
        await ctx.exit_event.wait()
    finally:
        watcher.cancel()
        await asyncio.gather(watcher, return_exceptions=True)
        await ctx.shutdown()


def launch_client(*argv):
    from Utils import init_logging
    init_logging("NewerSMBWClient")
    parser = argparse.ArgumentParser(description="Newer SMBW experimental Archipelago client")
    parser.add_argument("patch", nargs="?")
    parser.add_argument("--connect")
    parser.add_argument("--password")
    parser.add_argument("--name")
    parser.add_argument("--game")
    parser.add_argument("--newer-zip", dest="newer_zip")
    parser.add_argument("--dolphin")
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--autostart", action="store_true")
    parser.add_argument("--attach", action="store_true", help="Attach without starting another Dolphin instance")
    parser.add_argument("--nogui", action="store_true")
    asyncio.run(main(parser.parse_args(list(argv) if argv else None)))


if __name__ == "__main__":
    launch_client()
