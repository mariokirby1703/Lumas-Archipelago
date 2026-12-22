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

    def call(self, name, *args, stops=()):
        self.stops = {STOP, *stops}
        self.stopped = None
        self.cpu.reg_write(reg.UC_PPC_REG_1, STACK)
        self.cpu.reg_write(reg.UC_PPC_REG_LR, STOP)
        for i in range(3, 11):
            self.cpu.reg_write(getattr(reg, f"UC_PPC_REG_{i}"), args[i - 3] if i - 3 < len(args) else 0x12340000 + i)
        self.cpu.emu_start(self.address(name), STOP, count=200000)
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
    for profile, bit in ((72, 30), (73, 29), (74, 31), (77, 30), (78, 29), (79, 31), (498, 30)):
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
        assert bytes(native.cpu.mem_read(availability + rule["path"], 1)) == bytes([3 if rule["bit"] == selected else 0])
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
    goal_index = (7 * 42 + 24) * 64 + 3
    assert not checked(goal_index)
    native.intercepts[native.address("GetLevelCondition__9SaveBlockFii")] = lambda: coin_flags.get(
        (native.cpu.reg_read(reg.UC_PPC_REG_4), native.cpu.reg_read(reg.UC_PPC_REG_5)), 0)
    for world, level, replay in ((6, 24, 0), (7, 23, 0), (7, 24, 1)):
        info = bytearray(16); info[12] = world; info[13] = level; info[7] = replay
        native.cpu.mem_write(native.address("APStartInfo"), bytes(info))
        native.call("APRecordBowserDefeated")
        assert not checked(goal_index)
        cases += 1
    info[7] = 0
    native.cpu.mem_write(native.address("APStartInfo"), bytes(info))
    native.call("APRecordBowserDefeated")
    assert checked(goal_index) and coin_flags[(7, 24)] == 0x10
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
    result = {"build_id": json.loads((ROOT / "data/game_build.json").read_text())["build_id"],
              "ppc_cases_passed": cases, "scope": "compiled PAL2 hooks with explicit engine test doubles; not a full Dolphin playtest"}
    (ROOT / "local/unlocks/native-tests.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
