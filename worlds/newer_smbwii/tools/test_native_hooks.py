"""Run compiled PAL2 PowerPC hooks in Unicorn. Engine calls are explicit test doubles.

This verifies the actual emitted PPC, not Dolphin's complete game behaviour.
Requires the local combined build, pyelftools and unicorn; no proprietary bytes needed.
"""
import json
from pathlib import Path
import struct

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn import ppc_const as reg

ROOT = Path(__file__).resolve().parents[1]
BASE = 0x80C00000
STACK = 0x81700000
STOP = 0x817F0000


class Native:
    def __init__(self):
        build = json.loads((ROOT / "data/game_build.json").read_text())["build_id"]
        work = ROOT / "local" / ("ap-build-" + build) / "Kamek"
        with (work / "NewerASM/n_pal2_object.plf").open("rb") as stream:
            elf = ELFFile(stream)
            self.symbols = {s.name: s["st_value"] if s["st_value"] & 0x80000000 else BASE + s["st_value"]
                            for s in elf.get_section_by_name(".symtab").iter_symbols()
                            if s["st_shndx"] in (1, "SHN_ABS")}
        self.cpu = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN)
        self.cpu.mem_map(0x80000000, 0x1800000)
        self.cpu.mem_write(BASE, (work / "Build_NewerProject/DLCodeEU_2.bin").read_bytes())
        rel = (work / "Build_NewerProject/DLRelocsEU_2.bin").read_bytes()
        assert rel[:8] == b"NewerREL"
        end, = struct.unpack_from(">I", rel, 8)
        targets = struct.unpack_from(f">{(len(rel) - end) // 4}I", rel, end)
        for offset in range(12, end, 8):
            kind_target, address = struct.unpack_from(">II", rel, offset)
            kind, target = kind_target >> 24, targets[kind_target & 0xFFFFFF]
            address = address if address & 0x80000000 else address + BASE
            target = target if target & 0x80000000 else target + BASE
            if kind == 1:
                self.write(address, target)
            elif kind in (4, 5, 6):
                value = target if kind == 4 else target >> 16 if kind == 5 else (target + 0x8000) >> 16
                self.cpu.mem_write(address, struct.pack(">H", value & 0xFFFF))
            elif kind == 10:
                self.write(address, self.read(address) | ((target - address) & 0x3FFFFFC))
            else:
                raise ValueError(f"Unsupported relocation: {kind}")
        # Engine FPR save/restore stubs are outside the injected payload.
        for prefix, opcode in (("_savefpr_", 54), ("_restfpr_", 50)):
            for register in range(14, 32):
                self.write(self.address(prefix + str(register)), (opcode << 26) | (register << 21)
                           | (11 << 16) | ((-8 * (32 - register)) & 65535))
            self.write(self.address(prefix + "31") + 4, 0x4E800020)
        self.cpu.reg_write(reg.UC_PPC_REG_MSR, 0x2000)  # Enable floating point for ABI saves.
        self.intercepts = {}
        self.stops = {STOP}
        self.cpu.hook_add(UC_HOOK_CODE, self.hook)
        self.configure_course()

    def address(self, name):
        return self.symbols[name]

    def write(self, address, value):
        self.cpu.mem_write(address, struct.pack(">I", value & 0xFFFFFFFF))

    def read(self, address):
        return struct.unpack(">I", bytes(self.cpu.mem_read(address, 4)))[0]

    def byte(self, name, value):
        self.cpu.mem_write(self.address(name), bytes([value]))

    def mask(self, value):
        self.write(self.address("unlocks"), value & 0xFFFFFFFF)
        self.write(self.address("unlocks") + 4, value >> 32)

    def hook(self, cpu, address, size, _):
        if address in self.stops:
            self.stopped = address
            cpu.emu_stop()
        elif address in self.intercepts:
            result = self.intercepts[address]()
            if result is not None:
                cpu.reg_write(reg.UC_PPC_REG_3, result)
            cpu.reg_write(reg.UC_PPC_REG_PC, cpu.reg_read(reg.UC_PPC_REG_LR))

    def configure_course(self):
        self.byte("configured", 1)
        self.byte("gameplay", 1)
        self.mask(0)
        self.write(self.address("StagePtr"), 0x81010000)
        self.cpu.mem_write(self.address("APStartInfo"), b"\0" * 16)
        self.cpu.mem_write(self.address("APStageFlags"), b"\0" * 32)
        self.write(self.address("SaveFileInstance"), 0x81008000)
        self.intercepts[self.address("APPlayerIsStatus")] = lambda: 0
        self.intercepts[self.address("APPlayerInDemo")] = lambda: 0

    def call(self, name, *args, stops=(), max_instructions=1000000):
        self.stops = {STOP, *stops}
        self.stopped = None
        self.cpu.reg_write(reg.UC_PPC_REG_1, STACK)
        self.cpu.reg_write(reg.UC_PPC_REG_LR, STOP)
        for i in range(3, 11):
            self.cpu.reg_write(getattr(reg, f"UC_PPC_REG_{i}"), args[i - 3] if i - 3 < len(args) else 0x12340000 + i)
        try:
            self.cpu.emu_start(self.address(name), STOP, count=max_instructions)
        except Exception as error:
            pc = self.cpu.reg_read(reg.UC_PPC_REG_PC)
            raise RuntimeError(f'{name} failed at PC {pc:#x}') from error
        assert self.stopped is not None or self.cpu.reg_read(reg.UC_PPC_REG_PC) == STOP, f"{name} did not return"
        return self.cpu.reg_read(reg.UC_PPC_REG_3)


def main():
    native = Native()
    cases = 0
    # Actual pickup selector and actual ASM branch: all eight powerups, all existing player modes.
    kinds = (0, 1, 4, 14, 11, 13, 2, 5)
    item, player = 0x81020000, 0x81030000
    for bit, kind in enumerate(kinds):
        for current in range(8):
            for enabled in (False, True):
                native.mask(1 << bit if enabled else 0)
                native.cpu.mem_write(item + 0xDCA, struct.pack(">H", kind))
                native.write(player + 0x14E0, current)
                native.cpu.reg_write(reg.UC_PPC_REG_31, item)
                native.cpu.reg_write(reg.UC_PPC_REG_30, player)
                native.call("APHookPowerupPickup", stops=(native.address("APPickupContinue"), native.address("APPickupDuplicate")))
                assert native.stopped == native.address("APPickupContinue" if enabled else "APPickupDuplicate")
                assert native.read(player + 0x14E0) == current
                assert native.cpu.reg_read(reg.UC_PPC_REG_1) == STACK
                if not enabled:
                    assert native.cpu.reg_read(reg.UC_PPC_REG_29) == 2
                    assert native.cpu.reg_read(reg.UC_PPC_REG_28) == 0
                cases += 1
    # Eight distinct stock indices; a locked stock selection keeps the original mode and clears the star flag.
    stock_bits = (0, 1, 4, 2, 3, 5, 6, 7)
    for stock, bit in enumerate(stock_bits):
        native.mask(0)
        native.cpu.mem_write(item, b"\x01")
        assert native.call("APHookStockPowerup", stock, 5, item) == 5
        assert bytes(native.cpu.mem_read(item, 1)) == b"\0"
        native.mask(1 << bit)
        native.call("APHookStockPowerup", stock, 5, item, stops=(native.address("APHookStockPowerupContinue"),))
        assert native.stopped == native.address("APHookStockPowerupContinue")
        cases += 2
    # Direct movement gates, shared native functions and independent spin contexts.
    for bit in (8, 13, 14, 15, 16, 17, 18, 19, 20, 22, 24, 32, 33, 34):
        native.mask(0)
        assert native.call("APGate", bit, player) == 0
        native.mask(1 << bit)
        assert native.call("APGate", bit, player) == 1
        cases += 2
    for ground, bit in ((1, 11), (0, 12)):
        native.write(player + 0x1090, 1)
        native.write(player + 0x10D4, ground)
        native.mask(1 << (12 if ground else 11))
        assert native.call("APGate", 100, player) == 0
        native.mask(1 << bit)
        assert native.call("APGate", 100, player) == 1
        cases += 2
    # Pickup alone grants the held propeller box's flight, independently of
    # Mario's own power-up and ground/midair spin. Other held objects do not.
    native.intercepts[native.address('search__7fBase_cFUi')] = lambda: item if native.cpu.reg_read(reg.UC_PPC_REG_3) == 123 else 0
    native.write(player + 0x2A78, 123)
    native.cpu.mem_write(item + 8, struct.pack('>H', 413))
    for mode in (0, 1, 4, 5):
        for ground in (0, 1):
            native.mask(1 << 19)
            native.write(player + 0x1090, mode)
            native.write(player + 0x10D4, ground)
            assert native.call('APGate', 100, player) == 1
            native.mask(0)
            assert native.call('APGate', 100, player) == 0
            cases += 2
    native.mask(1 << 19)
    native.cpu.mem_write(item + 8, struct.pack('>H', 1))
    assert native.call('APGate', 100, player) == 0
    native.cpu.mem_write(item + 8, struct.pack('>H', 413))
    native.write(player + 0x2A78, 124)  # Stale/unknown actor ID.
    assert native.call('APGate', 100, player) == 0
    native.write(player + 0x2A78, 0)
    assert native.call('APGate', 100, player) == 0
    cases += 3
    # Consecutive jump tiers: no unlock -> single; double only -> single after double; triple independent.
    for counter, mask, result in ((0, 0, 0), (0, 1 << 9, 1), (1, 1 << 9, 0), (1, 1 << 10, 2)):
        native.mask(mask)
        native.write(player + 0x1564, counter)
        native.call("APGate", 101, player)
        assert native.read(player + 0x1564) == result & 0xFFFFFFFF
        cases += 1
    # Check commit -> native OR mask -> acknowledgement, including high-word Doors/Red Rings.
    mailbox = native.address("gAPMailbox")
    native.write(mailbox + 108, 0xA5A5A5A5)
    native.write(mailbox + 112, 15)
    native.write(mailbox + 116, 71)
    native.write(native.address("GameMgrP"), 0)
    native.call("APReadUnlocks__Fv")
    assert native.read(mailbox + 120) == 71
    assert native.read(mailbox + 124) == 1
    assert native.read(native.address("unlocks")) & 0xA5A5A5A5 == 0xA5A5A5A5
    cases += 1
    native.write(mailbox + 108, 0)
    native.write(mailbox + 112, 0)
    native.write(mailbox + 116, 72)
    native.call("APReadUnlocks__Fv")
    assert native.read(native.address("unlocks")) == 0
    assert native.read(native.address("unlocks") + 4) == 0
    assert native.read(mailbox + 120) == 72
    cases += 3
    # Shells call carry_check (pickup initiation), not PlayerCarryCheck (an existing-carrier getter).
    native.cpu.mem_write(item + 8, struct.pack('>H', 106))  # Shell, not the preceding propeller-box fixture.
    assert native.address("APHookGrabContinue") == 0x80096334
    assert native.call("APHookGrab", item, player) == 0
    native.mask(1 << 18)
    native.call("APHookGrab", item, player, stops=(native.address("APHookGrabContinue"),))
    assert native.stopped == native.address("APHookGrabContinue")
    cases += 3
    # Fresh-save opening enters the map directly using Newer's usual save/transition APIs.
    opening_calls = []
    native.intercepts[native.address("SaveGame__FPvb")] = lambda: opening_calls.append(
        ("save", native.cpu.reg_read(reg.UC_PPC_REG_3), native.cpu.reg_read(reg.UC_PPC_REG_4)))
    native.intercepts[native.address("DoSceneChange__FUsUiUi")] = lambda: opening_calls.append(
        ("scene", native.cpu.reg_read(reg.UC_PPC_REG_3), native.cpu.reg_read(reg.UC_PPC_REG_4),
         native.cpu.reg_read(reg.UC_PPC_REG_5)))
    native.call("EnterOpeningLevel")
    assert opening_calls == [("save", 0, 0), ("scene", 3, 0x80000000, 0)]
    cases += 1
    native.call("APInitGameplay__Fv")
    events = native.address("events")

    def checked(index):
        return bool(native.read(events + 16 + (index >> 5) * 4) & 1 << (index & 31))

    # Explicit native save doubles: record flags and asynchronous save scheduling.
    coin_flags = {}
    coin_saves = []
    save_busy = [False]
    native.intercepts[native.address("GetBlock__8SaveFileFi")] = lambda: 0x81310000
    native.intercepts[native.address("CheckIfWriting__8SaveFileFv")] = lambda: int(save_busy[0])
    native.intercepts[native.address("GetLevelCondition__9SaveBlockFii")] = lambda: coin_flags.get(
        (native.cpu.reg_read(reg.UC_PPC_REG_4), native.cpu.reg_read(reg.UC_PPC_REG_5)), 0)
    def set_coin_condition():
        key = (native.cpu.reg_read(reg.UC_PPC_REG_4), native.cpu.reg_read(reg.UC_PPC_REG_5))
        coin_flags[key] = coin_flags.get(key, 0) | native.cpu.reg_read(reg.UC_PPC_REG_6)
    native.intercepts[native.address("SetLevelCondition__9SaveBlockFiii")] = set_coin_condition
    native.intercepts[native.address("SaveGame__FPvb")] = lambda: coin_saves.append(dict(coin_flags))
    # A coin setter reports a collected coin, never the uncollected/player-count sentinel 4.
    native.call("APStarCoin", 1, 4)
    assert not checked(1)
    native.call("APStarCoin", 1, 0)
    assert checked(1)
    assert native.read(native.address("APCollectionCoins") + 4) == 0
    cases += 2
    assert coin_flags == {(0, 0): 2} and coin_saves == [{(0, 0): 2}]
    native.call("APStarCoin", 1, 0)
    assert len(coin_saves) == 1  # Already persisted; no redundant NAND write.
    save_busy[0] = True
    native.call("APStarCoin", 0, 0)
    assert coin_flags == {(0, 0): 3} and len(coin_saves) == 1
    native.call("APFlushCoinSave__Fv")
    assert len(coin_saves) == 1
    save_busy[0] = False
    native.call("APFlushCoinSave__Fv")
    assert coin_saves[-1] == {(0, 0): 3} and len(coin_saves) == 2
    native.call("APFlushCoinSave__Fv")
    assert len(coin_saves) == 2
    cases += 6
    # Start vs completion: the same ring activation creates no check until coin eight.
    native.mask(1 << 35)
    native.write(item + 4, 1)
    native.cpu.mem_write(item + 0xAC, struct.pack(">3f", 4752.0, -328.0, 0.0))
    native.call("APHookRedRingStart", item, stops=(native.address("APHookRedRingStartContinue"),))
    assert not checked(6)
    native.write(player + 0x668, 1)
    native.cpu.reg_write(reg.UC_PPC_REG_29, player)
    native.call("APHookRedCoin", stops=(native.address("APRedCoinContinue"),))
    assert checked(6)
    cases += 2
    # Distinct profile gates cover the plate/block variants; unrelated actors still execute.
    for profile, bit in ((72, 31), (73, 29), (74, 30), (77, 31), (78, 29), (79, 30), (498, 31)):
        native.cpu.mem_write(item + 8, struct.pack(">H", profile))
        native.mask(0)
        assert native.call("APHookSwitchActorPreExecute", item) == 0
        native.mask(1 << bit)
        native.call("APHookSwitchActorPreExecute", item, stops=(native.address("APHookSwitchActorPreExecuteContinue"),))
        assert native.stopped == native.address("APHookSwitchActorPreExecuteContinue")
        cases += 2
    native.cpu.mem_write(item + 8, struct.pack(">H", 100))
    native.mask(0)
    native.call("APHookSwitchActorPreExecute", item, stops=(native.address("APHookSwitchActorPreExecuteContinue"),))
    assert native.stopped == native.address("APHookSwitchActorPreExecuteContinue")
    cases += 1
    # AP palace unlocks select the existing Newer colour bits and update its cached tile behaviour.
    manager, background = 0x81040000, 0x81050000
    native.write(native.address("GameMgrP"), manager)
    native.write(native.address("BG_GM_ptr"), background)
    for bit, colour in ((25, 1), (26, 8), (27, 4), (28, 2)):
        native.mask(0)
        native.write(mailbox + 108, 1 << bit)
        native.write(mailbox + 112, 0)
        native.write(mailbox + 116, bit + 100)
        native.call("APReadUnlocks__Fv")
        assert bytes(native.cpu.mem_read(manager + 0x380, 1)) == bytes([colour])
        assert bytes(native.cpu.mem_read(background + 0x90AA8, 1)) == bytes([colour])
        cases += 1
    # Real catalogue filters plus a test double for the native SaveBlock condition getter.
    conditions = {(0, 0): 0x11, (0, 1): 0x20}
    native.intercepts[native.address("GetLevelCondition__9SaveBlockFii")] = lambda: conditions.get(
        (native.cpu.reg_read(reg.UC_PPC_REG_4), native.cpu.reg_read(reg.UC_PPC_REG_5)), 0)
    native.call("APObserveSave__FP9SaveBlock", 0x81100000)
    assert checked(0) and checked(3)
    # Palm Beach has no secret exit in LevelInfo. A forged secret bit cannot invent a location.
    assert not checked(4)
    cases += 3
    # Apply the real extracted path rules, rather than forcing every warp connector open.
    data = json.loads((ROOT / "data/map_catalogue.json").read_text(encoding="utf-8"))
    rules = [row for row in data["paths"] if row["map"] == 0]
    path_count = max(row["path"] for row in rules) + 1
    layer, pointers, availability = 0x81100000, 0x81101000, 0x81103000
    for i in range(path_count):
        path = 0x81104000 + i * 32
        native.cpu.mem_write(path, b"\0" * 32)
        native.write(pointers + i * 4, path)
    native.cpu.mem_write(layer, struct.pack(">6I", 2, 0, 0, 0, path_count, pointers))
    selected = rules[0]["bit"]
    native.write(events + 4144, (1 << selected) & 0xFFFFFFFF)
    native.write(events + 4148, (1 << selected) >> 32)
    native.call("APApplyMapRights__FP10dKPLayer_sPUci", layer, availability, 0)
    for rule in rules:
        assert bytes(native.cpu.mem_read(availability + rule["path"], 1)) == bytes([3 if rule["bit"] == selected or any(b["map"] == 0 and b["path"] == rule["path"] and b["world"] == 0 and b["level"] == 0 for b in data["blue_routes"]) else 0])
        cases += 1
    # Currency uses AP-owned Star Coin receipts and known purchases, never raw native pickups.
    native.write(native.address("apSettings") + 16, 3)
    native.write(events + 4120, 20)
    native.write(events + 4124, 1)
    native.call("APExpansionSync__Fv")
    assert native.call("APShopCurrency__Fv") == 19
    assert native.call("APShopCanBuy__Fii", 0, 0) == 0
    assert native.call("APShopCanBuy__Fii", 0, 1) == 1
    cases += 3
    # Native item execution: stage-only traps wait on the map, then acknowledge actual application.
    actor, save, timer = 0x81300000, 0x81310000, 0x81320000
    native.write(native.address("Player_ID"), 0)
    native.write(native.address("Player_Lives"), 5)
    native.write(native.address("GameTimer"), timer)
    native.intercepts[native.address("GetBlock__8SaveFileFi")] = lambda: save
    native.intercepts[native.address("GetSpecificPlayerActor")] = lambda: actor
    timer_values = []
    native.intercepts[native.address("APSetTimer")] = lambda: timer_values.append(native.cpu.reg_read(reg.UC_PPC_REG_4))
    native.write(mailbox + 96, 1); native.write(mailbox + 100, 1); native.write(mailbox + 104, 0x4E530010)
    native.call("APHandleInbox__Fbb", 1, 0)
    assert native.read(mailbox + 72) == 0
    native.call("APHandleInbox__Fbb", 1, 1)
    assert timer_values == [100] and native.read(mailbox + 72) == 1
    native.call("APHandleInbox__Fbb", 1, 1)
    assert timer_values == [100]
    cases += 3
    native.write(mailbox + 96, 2); native.write(mailbox + 100, 2); native.write(mailbox + 104, 0x4E530011)
    native.call("APHandleInbox__Fbb", 1, 1)
    assert native.read(events + 4140) == 1800
    key = 0x81330000
    native.cpu.mem_write(key, b"\0" * 64)
    native.cpu.mem_write(key + 4, struct.pack(">HH", 0x108, 1))
    native.call("APAfterKeyUpdate", key)
    assert bytes(native.cpu.mem_read(key + 4, 4)) == struct.pack(">HH", 0x104, 2)
    cases += 2
    powers = []
    def power_change():
        power = native.cpu.reg_read(reg.UC_PPC_REG_4)
        native.write(actor + 0x1090, power); powers.append(power)
        return 1
    native.intercepts[native.address("dAcPy_c__ChangePowerupWithAnimation")] = power_change
    native.intercepts[native.address("APEndStar")] = lambda: None
    native.write(actor + 0x1090, 7)
    native.write(actor + 0x14E0, 7)
    native.write(mailbox + 96, 3); native.write(mailbox + 100, 3); native.write(mailbox + 104, 0x4E530012)
    native.call("APHandleInbox__Fbb", 1, 1)
    assert powers == [0] and native.read(actor + 0x1090) == 0
    cases += 1
    coins = [10]
    native.intercepts[native.address("APIncCoin")] = lambda: coins.__setitem__(0, coins[0] + 1)
    native.write(mailbox + 96, 4); native.write(mailbox + 100, 4); native.write(mailbox + 104, 0x4E530003)
    native.call("APHandleInbox__Fbb", 1, 1)
    assert 11 <= coins[0] <= 109
    count = coins[0]
    native.call("APHandleInbox__Fbb", 1, 1)
    assert coins[0] == count
    cases += 2
    # Touch the actual Palm Beach checkpoint; reject an unrelated actor and locked ability.
    physics, other = 0x81340000, 0x81340100
    native.cpu.mem_write(physics + 4, struct.pack(">I", item))
    native.cpu.mem_write(other + 4, struct.pack(">I", actor))
    native.cpu.mem_write(item + 0xAC, struct.pack(">3f", 3416.0, -624.0, 0.0))
    native.cpu.mem_write(native.address("APStartInfo"), b"\0" * 16)
    native.mask(0)
    native.call("APAfterCheckpoint", physics, other)
    assert not checked(28000)
    native.mask(1 << 34)
    native.call("APAfterCheckpoint", physics, other)
    assert checked(28000)
    cases += 2
    # Checkpoint activation and growth are separate rights.
    for mask, grows in ((0, 0), (1 << 34, 0), (1, 1), ((1 << 34) | 1, 1)):
        native.mask(mask)
        assert native.call('APGate', 111, actor) == grows
        cases += 1
    # Touch/shallow flags preserve jumping; only head-submerged water invokes forced lava damage.
    hazards = []
    native.intercepts[native.address("APForcedDamage")] = lambda: hazards.append(
        (native.cpu.reg_read(reg.UC_PPC_REG_3), native.cpu.reg_read(reg.UC_PPC_REG_4),
         native.cpu.reg_read(reg.UC_PPC_REG_5))) or 1
    for water, mask, fatal in ((0, 0, False), (0x8000, 0, False), (0xC000, 0, False),
                                (0x10000, 0, True), (0x1C000, 0, True), (0x10000, 1 << 21, False)):
        native.mask(mask)
        native.write(actor + 0x10D4, water)
        before = len(hazards)
        native.call("APCheckSwimHazard", actor)
        assert len(hazards) == before + int(fatal)
        if fatal: assert hazards[-1] == (actor, 0, 7)
        cases += 1
    # Global jump entry points are no longer patched by Swim.
    hook_rows = json.loads((ROOT / "game_patch/hooks.json").read_text())
    assert not any(row["name"] in ("SwimButton", "SwimTrigger") for row in hook_rows)
    cases += 1
    # All eight inventory receipts use Newer's stock slots, even before unlocking.
    stock = save + 9
    native.cpu.mem_write(stock, b"\0" * 8 + b"\xA5")
    native.write(actor + 0x1090, 5)
    native.mask(0)
    inventory_saves = []
    native.intercepts[native.address("SaveGame__FPvb")] = lambda: inventory_saves.append(bytes(native.cpu.mem_read(stock, 8)))
    for slot, bit in enumerate((0, 1, 4, 2, 3, 5, 6, 7)):
        index = 10 + slot
        native.write(mailbox + 96, index); native.write(mailbox + 100, index)
        native.write(mailbox + 104, 0x4E530020 + slot)
        native.call("APHandleInbox__Fbb", 1, slot % 2)  # Map and course receipts.
        expected = b"\x01" * (slot + 1) + b"\0" * (7 - slot)
        assert bytes(native.cpu.mem_read(stock, 8)) == expected
        assert native.read(mailbox + 72) == index and native.read(actor + 0x1090) == 5
        native.call("APHandleInbox__Fbb", 1, slot % 2)
        assert bytes(native.cpu.mem_read(stock, 8)) == expected
        native.cpu.mem_write(item, b"\x01")
        assert native.call("APHookStockPowerup", slot, 5, item) == 5
        assert bytes(native.cpu.mem_read(item, 1)) == b"\0"
        assert bytes(native.cpu.mem_read(stock, 8)) == expected  # Rejection cannot consume the stock.
        native.mask(1 << bit)
        assert native.call("APGate", 108, slot) == 1
        native.mask(0)
        cases += 5
    assert len(inventory_saves) == 8 and inventory_saves[-1] == b"\x01" * 8
    assert bytes(native.cpu.mem_read(stock + 8, 1)) == b"\xA5"
    native.cpu.mem_write(stock + 4, b"\x63")
    native.write(mailbox + 96, 20); native.write(mailbox + 100, 20); native.write(mailbox + 104, 0x4E530024)
    save_busy[0] = True
    native.call("APHandleInbox__Fbb", 1, 0)
    assert bytes(native.cpu.mem_read(stock + 4, 1)) == b"\x63" and native.read(mailbox + 72) == 20
    assert len(inventory_saves) == 8
    save_busy[0] = False
    native.call("APFlushCoinSave__Fv")
    assert len(inventory_saves) == 9
    native.call("APFlushCoinSave__Fv")
    assert len(inventory_saves) == 9
    cases += 5
    # Actual compiled System patch enables native exit eligibility without touching a clear flag.
    import yaml
    build = json.loads((ROOT / "data/game_build.json").read_text())["build_id"]
    work = ROOT / "local" / ("ap-build-" + build) / "Kamek"
    patch_data = (work / "Build_NewerProject/SystemEU_2.bin").read_bytes()
    position, patches = 0, {}
    while True:
        control, = struct.unpack_from(">I", patch_data, position); position += 4
        if control == 0xFFFFFFFF: break
        if control & 0x80000000:
            address, length = control, 4
        else:
            address, = struct.unpack_from(">I", patch_data, position); position += 4
            length = control * 4
        assert position + length <= len(patch_data)
        patches[address] = patch_data[position:position + length]; position += length
    processed = yaml.safe_load((work / "processed/archipelago.yaml").read_text())
    exit_hook = next(h for h in processed["hooks"] if h["name"] == "APExitCourseAnytime")
    exit_address = exit_hook["addr_pal2"]
    assert patches[exit_address] == bytes.fromhex("38600301")
    native.cpu.mem_write(exit_address, patches[exit_address] + bytes.fromhex("4e800020"))
    native.symbols["APTestPauseExitEligibility"] = exit_address
    assert native.call("APTestPauseExitEligibility") == 0x301
    cases += 2
    # The real compiled final-Bowser Outro invokes the event before the cinematic engine calls.
    outro = next(n for n in native.symbols if n.startswith("beginState_Outro__") and "CaptainBowser" in n)
    native.call(outro, item, stops=(native.address("APRecordBowserDefeated"),))
    assert native.stopped == native.address("APRecordBowserDefeated")
    goal_index = (7 * 42 + 23) * 64 + 3
    assert not checked(goal_index)
    native.intercepts[native.address("GetLevelCondition__9SaveBlockFii")] = lambda: coin_flags.get(
        (native.cpu.reg_read(reg.UC_PPC_REG_4), native.cpu.reg_read(reg.UC_PPC_REG_5)), 0)
    for world, level, replay in ((6, 24, 0), (7, 24, 0), (7, 23, 1)):
        info = bytearray(16); info[12] = world; info[13] = level; info[7] = replay
        native.cpu.mem_write(native.address("APStartInfo"), bytes(info))
        native.call("APRecordBowserDefeated")
        assert not checked(goal_index)
        cases += 1
    info[7] = 0
    native.cpu.mem_write(native.address("APStartInfo"), bytes(info))
    native.call("APRecordBowserDefeated")
    assert checked(goal_index) and coin_flags[(7, 23)] == 0x10
    saved = len(inventory_saves)
    native.call("APRecordBowserDefeated")
    assert len(inventory_saves) == saved
    cases += 3
    # Each AP slot debits once immediately; restored purchase history remains sold out.
    for index in range(30000, 30060):
        ptr = events + 16 + (index >> 5) * 4
        native.write(ptr, native.read(ptr) & ~(1 << (index & 31)))
    native.write(events + 4120, 210)
    native.write(events + 4124, 0); native.write(events + 4128, 0)
    native.call("APExpansionSync__Fv")
    expected_cash = 210
    for i in range(60):
        shop, purchase = divmod(i, 6)
        assert native.call("APShopCanBuy__Fii", shop, purchase) == 1
        native.call("APRecordShop__Fii", shop, purchase)
        expected_cash -= (1, 2, 2, 3, 5, 8)[purchase]
        assert native.call("APShopCurrency__Fv") == expected_cash
        assert native.call("APShopCanBuy__Fii", shop, purchase) == 0
        native.call("APRecordShop__Fii", shop, purchase)
        assert native.call("APShopCurrency__Fv") == expected_cash
        native.call("APExpansionSync__Fv")
        assert native.call("APShopCurrency__Fv") == expected_cash
        cases += 5
    for index in range(30000, 30060):
        ptr = events + 16 + (index >> 5) * 4
        native.write(ptr, native.read(ptr) & ~(1 << (index & 31)))
    native.write(events + 4124, 0xFFFFFFFF); native.write(events + 4128, 0xFFFFFFF)
    native.call("APExpansionSync__Fv")
    assert native.call("APShopCurrency__Fv") == 0
    assert all(native.call("APShopCanBuy__Fii", i // 6, i % 6) == 0 for i in range(60))
    for shop, purchase in ((-1, 0), (10, 0), (0, -1), (0, 6)):
        assert native.call("APShopCanBuy__Fii", shop, purchase) == 0
        cases += 1
    cases += 2
    # DeathLink: one common native death hook, pending requests, acknowledgements and echo suppression.
    assert native.read(events + 8) == 5 and native.read(events + 12) == 4312
    assert native.read(mailbox + 92) == 4312
    native.write(native.address("apSettings") + 16, 16)
    native.cpu.mem_write(native.address("APStartInfo"), b"\0" * 16)
    dead = [False]
    native.intercepts[native.address("APPlayerIsStatus")] = lambda: int(dead[0]) if native.cpu.reg_read(reg.UC_PPC_REG_4) == 4 else 0
    native.call("APRecordPlayerDeath__FPv", actor)
    assert native.read(events + 4160) == 1
    dead[0] = True
    native.call("APRecordPlayerDeath__FPv", actor)
    assert native.read(events + 4160) == 1
    dead[0] = False
    native.call("APRecordPlayerDeath__FPv", item)
    assert native.read(events + 4160) == 1
    native.call("APHookPlayerDeath", actor, stops=(native.address("APHookPlayerDeathContinue"),))
    assert native.read(events + 4160) == 2
    native.write(events + 4152, 1)
    forced = []
    def reject_death():
        forced.append(native.cpu.reg_read(reg.UC_PPC_REG_5)); return 0
    native.intercepts[native.address("APForcedDamage")] = reject_death
    native.write(native.address("StagePtr"), 0)
    native.call("APDeathLinkTick")
    assert not forced and native.read(events + 4156) == 0
    native.write(native.address("StagePtr"), 0x81010000)
    native.call("APDeathLinkTick")
    assert forced == [10] and native.read(events + 4156) == 0
    native.call("APRecordPlayerDeath__FPv", actor)
    assert native.read(events + 4160) == 3  # Failed forced damage cannot suppress a later natural death.
    def accept_death():
        forced.append(native.cpu.reg_read(reg.UC_PPC_REG_5)); return 1
    native.intercepts[native.address("APForcedDamage")] = accept_death
    native.call("APDeathLinkTick")
    assert native.read(events + 4156) == 1
    native.call("APHookPlayerDeath", actor, stops=(native.address("APHookPlayerDeathContinue"),))
    assert native.read(events + 4164) == 1 and native.read(events + 4160) == 3
    native.call("APDeathLinkTick")
    assert forced == [10, 10]
    dead[0] = True
    native.write(events + 4152, 2)
    native.call("APDeathLinkTick")
    assert native.read(events + 4156) == 2 and forced == [10, 10]
    dead[0] = False
    native.write(native.address("apSettings") + 16, 0)
    native.write(events + 4152, 3)
    native.call("APDeathLinkTick")
    native.call("APRecordPlayerDeath__FPv", actor)
    assert native.read(events + 4156) == 2 and native.read(events + 4160) == 3
    native.write(native.address("apSettings") + 16, 16)
    native.write(mailbox + 52, 1)
    native.call("APRecordPlayerDeath__FPv", actor)
    assert native.read(mailbox + 52) == 1 and native.read(events + 4160) == 4
    native.write(mailbox + 52, 2)
    native.call("APRecordPlayerDeath__FPv", actor)
    assert native.read(mailbox + 52) == 4 and native.read(events + 4160) == 5
    cases += 16
    # A seed start node is selectable even with no open incoming path. Other
    # nodes still use Newer's native path-based availability and clear flags.
    layer, pointers = 0x81370000, 0x81371000
    nodes = [0x81372000 + i * 64 for i in range(3)]
    native.cpu.mem_write(layer, struct.pack(">4I", 2, 0, len(nodes), pointers))
    for i, node in enumerate(nodes):
        native.write(pointers + i * 4, node)
        native.cpu.mem_write(node, b"\0" * 64)
    native.byte("settingsReady", 1)
    native.write(native.address("apSettings") + 24, 1)
    native.write(native.address("apSettings") + 28, 1)
    before_flags = dict(coin_flags)
    assert native.call("APSeedStartNode", layer, nodes[1], 1) == 1
    assert native.call("APSeedStartNode", layer, nodes[0], 1) == 0
    assert native.call("APSeedStartNode", layer, nodes[1], 0) == 0
    native.write(native.address("apSettings") + 28, 3)
    assert native.call("APSeedStartNode", layer, nodes[1], 1) == 0
    native.write(native.address("apSettings") + 28, 1)
    native.byte("settingsReady", 0)
    assert native.call("APSeedStartNode", layer, nodes[1], 1) == 0
    native.byte("settingsReady", 1)
    native.byte("gameplay", 0)
    assert native.call("APSeedStartNode", layer, nodes[1], 1) == 0
    native.byte("gameplay", 1)
    file_pointer = native.read(native.address("SaveFileInstance"))
    native.cpu.mem_write(file_pointer + 0x26, b"\x01")
    assert native.call("APSeedStartNode", layer, nodes[1], 1) == 0
    native.cpu.mem_write(file_pointer + 0x26, b"\0")
    native.write(layer + 12, 0)
    assert native.call("APSeedStartNode", layer, nodes[1], 1) == 0
    native.write(layer + 12, pointers)
    wrapper = next(n for n in native.symbols if n.startswith("APStartingNodeUnlocked__"))
    native.intercepts[native.address("APNodeAvailability")] = lambda: 1 if native.cpu.reg_read(reg.UC_PPC_REG_3) == nodes[1] else -1
    method = next(n for n in native.symbols if n.startswith("isUnlocked__9dKPNode_s"))
    assert native.call(method, nodes[1]) == 1
    assert native.call(method, nodes[0]) == 0
    path = 0x81373000
    native.cpu.mem_write(path, b"\0" * 32)
    native.cpu.mem_write(path + 16, b"\x03")
    native.write(nodes[0] + 4, path)
    assert native.call(method, nodes[0]) == 1
    assert coin_flags == before_flags
    cases += 12
    # Specific goal-score 1-Up: no generic life pickups, wrong player, disabled option or replay.
    native.configure_course()
    native.cpu.mem_write(events + 16, b'\0' * 4096)
    pole = json.loads((ROOT / 'data/flagpoles.json').read_text())[0]
    native.cpu.mem_write(native.address('APStartInfo') + 12, bytes([pole['world'], pole['level']]))
    for popup, player_id, enabled, replay in ((15, 0, 32, 0), (16, 4, 32, 0), (16, 0, 0, 0), (16, 0, 32, 1)):
        native.write(native.address('apSettings') + 16, enabled)
        native.cpu.mem_write(native.address('APStartInfo') + 7, bytes([replay]))
        native.call('APAfterGoalScore', item, player, popup, player_id)
        assert not checked(pole['index'])
        cases += 1
    native.write(native.address('apSettings') + 16, 32)
    native.cpu.mem_write(native.address('APStartInfo') + 7, b'\0')
    def goal_original():
        assert [native.cpu.reg_read(getattr(reg, f'UC_PPC_REG_{i}')) for i in range(3, 7)] == [item, player, 16, 0]
        native.cpu.reg_write(reg.UC_PPC_REG_1, native.cpu.reg_read(reg.UC_PPC_REG_1) + 32)
        return 0
    native.intercepts[native.address('APHookGoalScoreContinue')] = goal_original
    native.call('APHookGoalScore', item, player, 16, 0)
    assert checked(pole['index']) and native.cpu.reg_read(reg.UC_PPC_REG_1) == STACK
    snapshot = bytes(native.cpu.mem_read(events + 16, 4096))
    native.call('APAfterGoalScore', item, player, 16, 0)
    assert bytes(native.cpu.mem_read(events + 16, 4096)) == snapshot
    cases += 2
    # Exercise emitted map mutation and normal/secret unlock bytecode, not just Python permutation.
    native.byte('courseMapReady', 1)
    mapping = list(range(420))
    mapping[0], mapping[42] = 42, 0
    native.cpu.mem_write(native.address('apCourseMap'), struct.pack('>420H', *mapping))
    native.write(native.address('apSettings') + 16, 64)
    mapped = next(n for n in native.symbols if n.startswith('APMappedCourse__'))
    assert native.call(mapped, 0) == 42 and native.call(mapped, 42) == 0
    assert native.call(mapped, 318) == 318
    native.cpu.mem_write(layer, struct.pack('>6I', 2, 0, 2, pointers, 0, 0))
    for i, node in enumerate(nodes[:2]):
        native.write(pointers + i * 4, node)
        native.cpu.mem_write(node, b'\0' * 64)
        native.cpu.mem_write(node + 31, b'\x02')
        native.cpu.mem_write(node + 40, bytes([i + 1, 1, 0]))
    lookup = next(n for n in native.symbols if n.startswith('searchBySlot__12dLevelInfo_c'))
    native.intercepts[native.address(lookup)] = lambda: 0
    conditions_address = 0x81378000
    native.cpu.mem_write(conditions_address, bytes([0x81, 0x40, 0, 0x51, 0, 1, 0, 4, 0]))
    shuffle_map = next(n for n in native.symbols if n.startswith('APShuffleMap__'))
    native.call(shuffle_map, layer, conditions_address)
    assert bytes(native.cpu.mem_read(nodes[0] + 40, 2)) == bytes([2, 1])
    assert bytes(native.cpu.mem_read(nodes[1] + 40, 2)) == bytes([1, 1])
    assert bytes(native.cpu.mem_read(conditions_address, 9)) == bytes([0x81, 0x41, 0, 0x50, 0, 1, 0, 4, 0])
    cases += 6
    # Starless switch palaces can occupy ordinary slots and vice versa. Their
    # native clear facts still belong to the palace, not its new map position.
    for palace in (30, 3 * 42 + 30, 6 * 42 + 30, 9 * 42 + 30):
        palace_mapping = list(range(420))
        palace_mapping[0], palace_mapping[palace] = palace, 0
        native.cpu.mem_write(native.address('apCourseMap'), struct.pack('>420H', *palace_mapping))
        native.cpu.mem_write(nodes[0] + 40, bytes([1, 1, 0]))
        native.cpu.mem_write(nodes[1] + 40, bytes([palace // 42 + 1, palace % 42 + 1, 0]))
        native.cpu.mem_write(conditions_address, bytes([0x40, 0, 1, 0, 4, 0]))
        native.call(shuffle_map, layer, conditions_address)
        assert bytes(native.cpu.mem_read(nodes[0] + 40, 2)) == bytes([palace // 42 + 1, palace % 42 + 1])
        assert bytes(native.cpu.mem_read(nodes[1] + 40, 2)) == bytes([1, 1])
        assert bytes(native.cpu.mem_read(conditions_address, 2)) == bytes([0x40 | (palace // 42), palace % 42])
        native.cpu.mem_write(events + 16, b'\0' * 4096)
        native.intercepts[native.address('GetLevelCondition__9SaveBlockFii')] = lambda: 0x10 if (
            native.cpu.reg_read(reg.UC_PPC_REG_4) * 42 + native.cpu.reg_read(reg.UC_PPC_REG_5) == palace) else 0
        native.call('APObserveSave__FP9SaveBlock', save)
        assert checked(palace * 64 + 3) and not checked(3)
        cases += 4
    native.cpu.mem_write(native.address('apCourseMap'), struct.pack('>420H', *mapping))
    # All eight first physical courses reveal their blue connector, including a shuffled first course.
    native.write(events + 4144, 0)
    native.write(events + 4148, 0)
    for bit in range(8):
        routes = [r for r in data['blue_routes'] if r['bit'] == bit]
        content = mapping[routes[0]['world'] * 42 + routes[0]['level']]
        native.intercepts[native.address('GetLevelCondition__9SaveBlockFii')] = lambda: 0x10 if (
            native.cpu.reg_read(reg.UC_PPC_REG_4) * 42 + native.cpu.reg_read(reg.UC_PPC_REG_5) == content) else 0
        for map_id in {r['map'] for r in routes}:
            count = max(r['path'] for r in routes if r['map'] == map_id) + 1
            native.cpu.mem_write(layer, struct.pack('>6I', 2, 0, 0, 0, count, pointers))
            native.cpu.mem_write(availability, b'\0' * count)
            for i in range(count):
                path = 0x81400000 + i * 32
                native.cpu.mem_write(path, b'\0' * 32)
                native.write(pointers + i * 4, path)
            native.call('APApplyMapRights__FP10dKPLayer_sPUci', layer, availability, map_id)
            for row in routes:
                if row['map'] == map_id:
                    assert bytes(native.cpu.mem_read(availability + row['path'], 1)) == b'\x03', row
                    cases += 1
    # Each hub world owns its whole five-path approach, including the stop point
    # outside the pipe. Other world's branches stay closed even with vanilla clears.
    hub_rules = [r for r in data['paths'] if r['map'] == 13]
    count = 73
    native.cpu.mem_write(layer, struct.pack('>6I', 2, 0, 0, 0, count, pointers))
    for i in range(count):
        path = 0x81400000 + i * 32
        native.cpu.mem_write(path, b'\0' * 32)
        native.write(pointers + i * 4, path)
    base_tiles = 0x81540000
    native.cpu.mem_write(base_tiles, b'\0' * 64)
    native.write(0x81400000 + 72 * 32 + 8, base_tiles)
    for bit in range(8):
        native.write(events + 4144, 1 << bit)
        native.write(events + 4148, 0)
        native.call('APApplyMapRights__FP10dKPLayer_sPUci', layer, availability, 13)
        owned = [r for r in hub_rules if r['bit'] == bit]
        assert len(owned) == 5
        for rule in hub_rules:
            expected = 3 if rule['bit'] == bit else 0
            assert bytes(native.cpu.mem_read(availability + rule['path'], 1)) == bytes([expected])
            assert bytes(native.cpu.mem_read(0x81400000 + rule['path'] * 32 + 16, 1)) == bytes([expected])
            cases += 1
    native.write(events + 4144, 0)
    native.call('APApplyMapRights__FP10dKPLayer_sPUci', layer, availability, 13)
    assert all(bytes(native.cpu.mem_read(availability + r['path'], 1)) == b'\0' for r in hub_rules)
    assert bytes(native.cpu.mem_read(availability + 72, 1)) == b'\x03'
    assert bytes(native.cpu.mem_read(base_tiles + 4, 1)) == b'\xff'
    cases += 2
    helper = next(n for n in native.symbols if n.startswith('APUseWorldAccess__'))
    assert native.call(helper) == 1
    native.byte('gameplay', 0)
    assert native.call(helper) == 0
    native.byte('gameplay', 1)
    cases += 3
    # Roulette payout hook: only a real block in the original course/area can
    # award its own stable check. Run the actual post-original trampoline too.
    native.configure_course()
    native.cpu.mem_write(events + 16, b'\0' * 4096)
    roulettes = json.loads((ROOT / 'data/roulette_blocks.json').read_text())
    for row in roulettes:
        native.cpu.mem_write(native.address('APStartInfo') + 12, bytes([row['world'], row['level']]))
        native.cpu.mem_write(item + 0xAC, struct.pack('>3f', row['x'] + 8, -row['y'] - 16, 0))
        for enabled, profile, area in ((0, 505, row['area']), (128, 1, row['area']),
                                       (128, 505, (row['area'] + 1) % 4)):
            native.write(native.address('apSettings') + 16, enabled)
            native.cpu.mem_write(item + 8, struct.pack('>H', profile))
            native.cpu.mem_write(0x81010000 + 0x120E, bytes([area]))
            native.call('APAfterRoulettePrize', item)
            assert not checked(row['index'])
            cases += 1
        native.write(native.address('apSettings') + 16, 128)
        native.cpu.mem_write(item + 8, struct.pack('>H', 505))
        native.cpu.mem_write(0x81010000 + 0x120E, bytes([row['area']]))
        native.cpu.mem_write(native.address('APStartInfo') + 7, b'\x01')
        native.call('APAfterRoulettePrize', item)
        assert not checked(row['index'])
        native.cpu.mem_write(native.address('APStartInfo') + 7, b'\0')
        def prize_original():
            assert native.cpu.reg_read(reg.UC_PPC_REG_3) == item
            native.cpu.reg_write(reg.UC_PPC_REG_1, native.cpu.reg_read(reg.UC_PPC_REG_1) + 64)
            return 0
        native.intercepts[native.address('APHookRoulettePrizeContinue')] = prize_original
        native.call('APHookRoulettePrize', item)
        assert checked(row['index']) and native.cpu.reg_read(reg.UC_PPC_REG_1) == STACK
        snapshot = bytes(native.cpu.mem_read(events + 16, 4096))
        native.call('APAfterRoulettePrize', item)
        assert bytes(native.cpu.mem_read(events + 16, 4096)) == snapshot
        cases += 3
    native.cpu.mem_write(0x81010000 + 0x120E, b'\0')
    # Real loader reports a 32-byte-aligned DVD transfer size, not logical file length.
    # Reproduce the post-file-select blackscreen with the actual emitted initializer.
    initializer = next(n for n in native.symbols if n.startswith('APPrepareLevelShuffle__'))
    loader = native.address('courseMapLoader')
    buffer = 0x81500000
    native.intercepts[native.address('load__12dDvdLoader_cFPCcUcPv')] = lambda: buffer
    def compare_strings():
        left, right, count = [native.cpu.reg_read(getattr(reg, f'UC_PPC_REG_{i}')) for i in (3, 4, 5)]
        return int(bytes(native.cpu.mem_read(left, count)) != bytes(native.cpu.mem_read(right, count)))
    native.intercepts[native.address('strncmp')] = compare_strings
    valid = struct.pack('>8sII420H', b'APLVL001', 1, 856, *mapping)
    for transfer_size, contents, expected in (
            (856, valid, True), (864, valid + b'\0' * 8, True),
            (832, valid, False), (896, valid + b'\0' * 40, False),
            (864, b'BADMAGIC' + valid[8:] + b'\0' * 8, False),
            (864, valid[:12] + struct.pack('>I', 864) + valid[16:] + b'\0' * 8, False),
            (864, valid[:16] + b'\0' * 840 + b'\0' * 8, False)):
        native.byte('courseMapReady', 0)
        native.write(native.address('originMap'), 0xFFFFFFFF)
        native.write(native.address('apSettings') + 16, 64)
        native.write(loader + 4, transfer_size)
        native.cpu.mem_write(buffer, contents)
        assert bool(native.call(initializer, 0x81510000)) == expected, transfer_size
        assert bool(bytes(native.cpu.mem_read(native.address('courseMapReady'), 1))[0]) == expected
        cases += 1
    # Live rights refresh: defer during movement/animations, rebuild only changed
    # course markers (freeing the old model), then reveal instantly without the hub camera pan.
    manager, layer, pointers = 0x81550000, 0x81551000, 0x81552000
    live_nodes = [0x81553000 + i * 64 for i in range(3)]
    extra, vtable, remove_fn = 0x81554000, 0x81555000, 0x81556000
    native.write(manager, layer)
    native.cpu.mem_write(layer, struct.pack('>4I', 2, 0, 3, pointers))
    for i, node in enumerate(live_nodes):
        native.cpu.mem_write(node, b'\0' * 64)
        native.write(pointers + i * 4, node)
        native.cpu.mem_write(node + 31, bytes([2 if i < 2 else 1]))
        native.cpu.mem_write(node + 32, b'\x01')
        native.write(node + 36, extra)
    native.write(extra + 0x4C, vtable)
    native.write(extra + 0x50, 0x81558000)  # Existing scene model; null models must not be removed.
    native.write(vtable + 16, remove_fn)
    availability_state = {live_nodes[0]: 0, live_nodes[1]: 1, live_nodes[2]: 1}
    busy, desired = [True], [1]
    updates = []
    native.intercepts[native.address('isUnlocked__9dKPNode_sFv')] = lambda: availability_state[native.cpu.reg_read(reg.UC_PPC_REG_3)]
    native.intercepts[native.address('doingThings__16dWMPathManager_cFv')] = lambda: int(busy[0])
    native.intercepts[native.address('__nwa__FUl')] = lambda: 0x81557000
    def recalculate_paths():
        assert all(bytes(native.cpu.mem_read(node + 32, 1)) == b'\0' for node in live_nodes)
        updates.append('unlock')
        availability_state[live_nodes[0]] = desired[0]
        native.cpu.mem_write(live_nodes[0] + 32, bytes([desired[0]]))
    native.intercepts[native.address('unlockPaths__16dWMPathManager_cFv')] = recalculate_paths
    def remove_model():
        assert native.cpu.reg_read(reg.UC_PPC_REG_3) == extra + 0x4C
        updates.append('remove')
    native.intercepts[remove_fn] = remove_model
    def replace_marker():
        assert native.cpu.reg_read(reg.UC_PPC_REG_3) == live_nodes[0]
        updates.append('model')
    native.intercepts[native.address('setupNodeExtra__9dKPNode_sFv')] = replace_marker
    native.intercepts[native.address('__dla__FPv')] = lambda: updates.append('free')
    native.intercepts[native.address('finalisePathUnlocks__16dWMPathManager_cFv')] = lambda: updates.append('fade')
    native.write(native.address('lastMapPaths'), 0)
    native.write(native.address('lastMapPaths') + 4, 0)
    native.write(events + 4144, 1)
    native.write(events + 4148, 0)
    native.call('APRefreshMapState', manager)
    assert updates == [] and native.read(native.address('lastMapPaths')) == 0
    busy[0] = False
    native.call('APRefreshMapState', manager)
    assert updates == ['unlock', 'remove', 'model', 'free']
    assert native.read(native.address('lastMapPaths')) == 1
    native.call('APRefreshMapState', manager)
    assert len(updates) == 4
    desired[0] = 0
    native.write(events + 4144, 0)
    native.call('APRefreshMapState', manager)
    assert updates == ['unlock', 'remove', 'model', 'free'] * 2
    assert native.read(native.address('lastMapPaths')) == 0
    # High-word path items must trigger the same refresh.
    native.write(events + 4148, 1)
    native.call('APRefreshMapState', manager)
    assert updates[-2:] == ['unlock', 'free']
    assert native.read(native.address('lastMapPaths') + 4) == 1
    cases += 5
    # Appended mask words refresh visuals just like the original 64 path bits.
    for word in range(16):
        before = len(updates)
        native.write(events + 4232 + word * 4, 1)
        native.call('APRefreshMapState', manager)
        assert updates[before:] == ['unlock', 'free']
        assert native.read(native.address('lastExtraMapPaths') + word * 4) == 1
        native.call('APRefreshMapState', manager)
        assert len(updates) == before + 2
        cases += 2
    # Native state transitions bypass the old input checks after a ground pound
    # or via the alternate slope entry. Check base and Mario state IDs separately.
    # An uninitialised scene model can occur while returning to a newly unlocked
    # map. Rebuild it without calling remove on a null scnObj.
    before = len(updates)
    native.write(extra + 0x50, 0)
    desired[0] = 1
    native.write(events + 4144, 1)
    native.call('APRefreshMapState', manager)
    assert updates[before:] == ['unlock', 'model', 'free']
    cases += 1
    native.configure_course()
    player, state_ptr, argument_ptr = 0x81570000, 0x81574000, 0x81574004
    native.cpu.mem_write(player + 8, struct.pack('>H', 13))
    walk = native.address('APBaseWalkState')
    states = [('APBaseCrouchState', 13), ('APMarioCrouchState', 13),
              ('APBaseSlipState', 14), ('APMarioSlipState', 14), ('APBaseWalkState', None)]
    for symbol, bit in states:
        state = native.address(symbol)
        for mask in (0, 1 << 13, 1 << 14, (1 << 13) | (1 << 14)):
            for argument in (0, 1, 2):
                native.mask(mask)
                native.write(state_ptr, state)
                native.write(argument_ptr, argument)
                native.cpu.mem_write(player + 0x10C, struct.pack('>f', 3.0))
                native.call('APFilterPlayerState', player, state_ptr, argument_ptr)
                blocked = bit is not None and not mask & (1 << bit)
                assert native.read(state_ptr) == (walk if blocked else state)
                assert native.read(argument_ptr) == (0 if blocked else argument)
                speed = struct.unpack('>f', bytes(native.cpu.mem_read(player + 0x10C, 4)))[0]
                assert speed == (0.0 if blocked and bit == 14 else 3.0)
                cases += 1
    native.mask(0)
    native.write(state_ptr, native.address('APBaseCrouchState'))
    native.write(argument_ptr, 1)
    native.cpu.mem_write(native.address('APStartInfo') + 7, b'\x01')
    native.call('APFilterPlayerState', player, state_ptr, argument_ptr)
    assert native.read(state_ptr) == native.address('APBaseCrouchState')
    native.cpu.mem_write(native.address('APStartInfo') + 7, b'\0')
    native.call('APHookSlopeSlideFromLanding', player)
    assert native.cpu.reg_read(reg.UC_PPC_REG_3) == 0
    native.mask(1 << 14)
    native.call('APHookSlopeSlideFromLanding', player, stops=(native.address('APHookSlopeSlideFromLandingContinue'),))
    assert native.stopped == native.address('APHookSlopeSlideFromLandingContinue')
    cases += 3
    # Exercise Newer's existing MarioStateChanger with the integrated filter;
    # the original state manager must receive the substituted state AND arg 0.
    state_vtable, get_name, name_text = 0x81575000, 0x81576000, 0x81577000
    native.write(state_vtable + 0x20, get_name)
    for symbol, _ in states:
        native.write(native.address(symbol), state_vtable)
    native.cpu.mem_write(name_text, b'dAcPy_c::StateID_Walk\0')
    native.intercepts[get_name] = lambda: name_text
    native.intercepts[native.address('strcmp')] = lambda: 1
    transitions = []
    native.intercepts[native.address('dAcPy_vf294')] = lambda: transitions.append(tuple(
        native.cpu.reg_read(getattr(reg, f'UC_PPC_REG_{i}')) for i in (3, 4, 5)))
    changer = next(n for n in native.symbols if n.startswith('MarioStateChanger__'))
    native.mask(0)
    native.call(changer, player, native.address('APBaseCrouchState'), 1)
    assert transitions[-1] == (player, walk, 0)
    native.mask(1 << 14)
    native.call(changer, player, native.address('APMarioSlipState'), 2)
    assert transitions[-1] == (player, native.address('APMarioSlipState'), 2)
    cases += 2
    # Random filler must never select a locked form for ANY ownership subset.
    native.configure_course()
    modes = (1, 2, 6, 5, 4, 3, 8, 7)
    for mask in range(256):
        native.mask(mask)
        allowed = {modes[bit] for bit in range(8) if mask & (1 << bit)}
        for index in range(8):
            power = native.call('APRandomUnlockedPowerup', index)
            assert power in allowed if allowed else power == 0
            cases += 1
    native.mask(255)
    assert {native.call('APRandomUnlockedPowerup', i) for i in range(64)} == set(modes)
    cases += 1
    # Both damage and progressive items restore native mushroom-first behavior
    # immediately when Super Mushroom is owned.
    actor, item, save = 0x81570000, 0x81578000, 0x81580000
    native.intercepts[native.address('GetSpecificPlayerActor')] = lambda: actor
    native.intercepts[native.address('GetBlock__8SaveFileFi')] = lambda: save
    changes, stars = [], []
    def apply_form():
        mode = native.cpu.reg_read(reg.UC_PPC_REG_4)
        changes.append(mode)
        native.write(actor + 0x1090, mode)
        return 1
    native.intercepts[native.address('dAcPy_c__ChangePowerupWithAnimation')] = apply_form
    for mushroom in (False, True):
        native.mask(int(mushroom))
        for requested in (0, 1, 2):
            native.call('APDamagePowerdown', actor, requested)
            assert changes[-1] == (0 if requested == 1 and not mushroom else requested)
            cases += 1
    native.write(item + 0xD90, 0)
    def native_item_stage():
        mode = native.read(actor + 0x1090)
        return 0 if mode == 0 else 2 if mode == 3 else 1
    native.intercepts[native.address('daEnItem_c__GetWhetherPlayerCanGetPowerupOrNot')] = native_item_stage
    for kind, bit in (('Fire', 1), ('Ice', 2), ('Propeller', 4), ('Penguin', 3), ('Hammer', 7)):
        for mushroom in (False, True):
            for owned in (False, True):
                # Another unlocked form cannot upgrade this block's contents.
                native.mask(int(mushroom) | (1 << bit if owned else 0) | (1 << 6))
                for current in (0, 1, 3, 4):
                    native.write(actor + 0x1090, current)
                    expected = 1 if current == 0 and not mushroom and owned else native_item_stage()
                    assert native.call('APBlock' + kind + 'Stage', item) == expected
                    cases += 1
    # Actual filler receipts: no ownership adds ONE inventory unit, keeps Mario
    # small, persists it and acknowledges once. Repeating the commit adds nothing.
    native.mask(0)
    native.write(actor + 0x1090, 0)
    native.cpu.mem_write(save + 9, b'\0' * 8)
    native.write(mailbox + 72, 0)
    native.write(native.address('handledCommit'), 0)
    native.intercepts[native.address('CheckIfWriting__8SaveFileFv')] = lambda: 0
    saved_stock = []
    native.intercepts[native.address('SaveGame__FPvb')] = lambda: saved_stock.append(bytes(native.cpu.mem_read(save + 9, 8)))
    native.intercepts[native.address('APSetStar')] = lambda: stars.append(True)
    changes.clear()
    for index in range(100, 116):
        native.write(mailbox + 96, index); native.write(mailbox + 100, index)
        native.write(mailbox + 104, 0x4E530004)
        native.call('APHandleInbox__Fbb', 1, 1)
        stock = bytes(native.cpu.mem_read(save + 9, 8))
        assert sum(stock) == index - 99 and native.read(mailbox + 72) == index
        assert native.read(actor + 0x1090) == 0 and not changes and not stars
        native.call('APHandleInbox__Fbb', 1, 1)
        assert bytes(native.cpu.mem_read(save + 9, 8)) == stock
        cases += 2
    assert len(saved_stock) == 16
    for bit, expected in enumerate(modes):
        native.mask(1 << bit)
        native.write(actor + 0x1090, 0)
        index = 200 + bit
        native.write(mailbox + 96, index); native.write(mailbox + 100, index)
        native.call('APHandleInbox__Fbb', 1, 1)
        assert native.read(mailbox + 72) == index
        if expected == 8: assert stars == [True] and native.read(actor + 0x1090) == 0
        else: assert changes[-1] == expected and native.read(actor + 0x1090) == expected
        cases += 1
    # Correct PAL2 roulette entry, not an instruction inside its payout body.
    assert native.address('APHookRoulettePrizeContinue') == 0x80A9AD14
    cases += 1
    # Space gravity is a requested native level effect, gated by the new high bit.
    native.configure_course()
    native.write(native.address('apSettings')+16,2048)
    def gravity():
        return tuple(struct.unpack('>f',bytes(native.cpu.mem_read(native.address(n),4)))[0]
                     for n in ('MarioDescentRate','MarioJumpArc','MiniMarioJumpArc','MarioJumpMax'))
    native.mask(0);native.call('APSetSpaceGravity',1)
    assert gravity()[:3]==(-4.0,2.5,2.5)
    native.mask(1<<36);native.call('APRefreshSpaceGravity__Fv')
    assert gravity()==(-2.0,0.5,0.5,4.5)
    native.mask(0);native.call('APRefreshSpaceGravity__Fv')
    assert gravity()[:3]==(-4.0,2.5,2.5)
    native.call('APSetSpaceGravity',0)
    native.cpu.mem_write(native.address('MarioDescentRate'),struct.pack('>f',0.5))
    native.call('APRefreshSpaceGravity__Fv')
    assert gravity()[0]==0.5  # Don't overwrite unrelated native anti-gravity.
    native.write(mailbox+108,0);native.write(mailbox+112,16);native.write(mailbox+116,1000)
    native.call('APReadUnlocks__Fv')
    assert native.read(mailbox+120)==1000 and native.read(native.address('unlocks')+4)==16
    native.write(mailbox+112,1024);native.write(mailbox+116,1001);native.call('APReadUnlocks__Fv')
    assert native.read(mailbox+120)==1000
    native.write(native.address('apSettings')+16,0);native.mask(0);native.call('APSetSpaceGravity',1)
    assert gravity()==(-2.0,0.5,0.5,4.5)  # Legacy seeds retain native gravity.
    native.call('APSetSpaceGravity',0)
    cases+=7
    native.call('APHookCheckpointGrowth',item,actor)
    assert native.cpu.reg_read(reg.UC_PPC_REG_3)==0 and native.cpu.reg_read(reg.UC_PPC_REG_1)==STACK
    native.byte('gameplay',0)
    native.call('APHookCheckpointGrowth',item,actor,stops=(native.address('APHookCheckpointGrowthContinue'),))
    assert native.stopped==native.address('APHookCheckpointGrowthContinue')
    assert native.address('APHookCheckpointGrowthContinue')==0x807E2CB4
    native.byte('gameplay',1);cases+=2
    # Normal and secret flagpole tips must be independent, including alternate
    # physical poles that share an exit's single check.
    native.configure_course();native.write(native.address('apSettings')+16,32|512)
    position=0x815B0000
    flagpoles=json.loads((ROOT/'data/flagpoles.json').read_text())
    for row in flagpoles:
        for pole in row['poles']:
            native.cpu.mem_write(events+16,b'\0'*4096)
            native.cpu.mem_write(native.address('APStartInfo')+12,bytes([row['world'],row['level']]))
            native.cpu.mem_write(0x81010000+0x120E,bytes([pole['area']]))
            native.cpu.mem_write(position,struct.pack('>3f',pole['x']+8,0,0))
            native.call('APAfterGoalScore',item,position,16,0)
            index=row['secret_index'] if pole['secret'] else row['index']
            assert checked(index),(row,pole)
            other=row['index'] if pole['secret'] else row.get('secret_index')
            if other is not None and other!=index:assert not checked(other)
            native.call('APAfterGoalScore',item,position,16,0)
            assert checked(index)
            cases+=1
    native.cpu.mem_write(events+16,b'\0'*4096)
    secrets={(r['world'],r['level']) for r in flagpoles if 'secret_index'in r}
    native.intercepts[native.address('GetLevelCondition__9SaveBlockFii')]=lambda:32 if (
        native.cpu.reg_read(reg.UC_PPC_REG_4),native.cpu.reg_read(reg.UC_PPC_REG_5))in secrets else 0
    native.call('APObserveSave__FP9SaveBlock',save)
    for world,level in secrets:
        assert checked((world*42+level)*64+4)
        cases+=1
    # All fourteen hub entrance branches update from their own rights, including
    # bonus-world bits in the high word. The shared visual route stays visible.
    ext=json.loads((ROOT/'data/extended_hub.json').read_text())
    hub_rules=[r for r in data['paths']+ext if r['map']==13]
    layer,pointers,availability=0x815B1000,0x815B2000,0x815B3000
    count=121
    native.cpu.mem_write(layer,struct.pack('>6I',2,0,0,0,count,pointers))
    for i in range(count):
        path=0x815B4000+i*32;native.cpu.mem_write(path,b'\0'*32);native.write(pointers+i*4,path)
    for world in range(1,15):
        bit=next(i for i,r in enumerate(data['rights']) if r['kind']=='world'and r['world']==world)
        mask=1<<bit;native.write(events+4144,mask&0xffffffff);native.write(events+4148,mask>>32)
        native.call('APApplyMapRights__FP10dKPLayer_sPUci',layer,availability,13)
        for rule in hub_rules:
            assert bytes(native.cpu.mem_read(availability+rule['path'],1))==bytes([3 if rule['bit']==bit else 0])
            cases+=1
        assert bytes(native.cpu.mem_read(availability+72,1))==b'\x03'
    # Full-world mode opens only regular owned-world routes. Secret paths remain
    # controlled by their individual item even when all regular routes open.
    native.write(native.address('apSettings')+16,256)
    mask=(1<<3)|sum(1<<i for i,r in enumerate(data['rights']) if r['kind']=='tower')
    native.write(events+4144,mask&0xffffffff);native.write(events+4148,mask>>32)
    mid=3;count=max(r['path'] for r in data['open_routes']+data['paths'] if r['map']==mid)+1
    native.cpu.mem_write(layer,struct.pack('>6I',2,0,0,0,count,pointers))
    native.cpu.mem_write(availability,b'\0'*count)
    for i in range(count):
        path=0x815B4000+i*32;native.cpu.mem_write(path,b'\0'*32);native.write(pointers+i*4,path)
    native.call('APApplyMapRights__FP10dKPLayer_sPUci',layer,availability,mid)
    secret_paths={r['path'] for r in data['paths'] if r['map']==mid and data['rights'][r['bit']]['kind']=='secret'}
    for path in secret_paths:
        assert bytes(native.cpu.mem_read(availability+path,1))==b'\0'
        cases+=1
    for route in data['open_routes']:
        if route['map']==mid and route['mask']&mask==route['mask']:
            assert bytes(native.cpu.mem_read(availability+route['path'],1))==b'\x03'
            cases+=1
    result = {"build_id": json.loads((ROOT / "data/game_build.json").read_text())["build_id"],
              "ppc_cases_passed": cases, "scope": "compiled PAL2 hooks with explicit engine test doubles; not a full Dolphin playtest"}
    (ROOT / "local/unlocks/native-tests.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
