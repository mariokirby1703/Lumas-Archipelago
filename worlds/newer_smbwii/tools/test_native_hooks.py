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

    # A coin setter reports a collected coin, never the uncollected/player-count sentinel 4.
    native.call("APStarCoin", 1, 4)
    assert not checked(1)
    native.call("APStarCoin", 1, 0)
    assert checked(1)
    assert native.read(native.address("APCollectionCoins") + 4) == 0
    cases += 2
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
    # Execute the real compiled warp connector search on a junction with a secret branch.
    heap = [0x81200000]

    def allocate():
        value = heap[0]
        heap[0] += (native.cpu.reg_read(reg.UC_PPC_REG_3) + 31) & ~31
        return value

    native.intercepts[native.address("__nwa__FUl")] = allocate
    native.intercepts[native.address("__dla__FPv")] = lambda: None

    def cstring(address):
        value = bytearray()
        while len(value) < 256:
            byte = bytes(native.cpu.mem_read(address + len(value), 1))
            if byte == b"\0":
                return bytes(value)
            value.extend(byte)
        raise AssertionError("Unterminated test string")

    native.intercepts[native.address("strcmp")] = lambda: int(
        cstring(native.cpu.reg_read(reg.UC_PPC_REG_3)) != cstring(native.cpu.reg_read(reg.UC_PPC_REG_4)))
    layer, node_array, path_array, availability = 0x81100000, 0x81101000, 0x81102000, 0x81103000
    nodes = [0x81104000 + i * 0x80 for i in range(5)]
    paths = [0x81105000 + i * 0x40 for i in range(4)]
    for i, kind in enumerate((3, 1, 2, 2, 3)):  # CHANGE, STOP, LEVEL, secret LEVEL, other CHANGE
        native.cpu.mem_write(nodes[i], b"\0" * 64)
        native.cpu.mem_write(nodes[i] + 31, bytes([kind]))
        native.write(node_array + i * 4, nodes[i])
    native.cpu.mem_write(0x81106000, b"/Maps/WSEL.kpbin\0")
    native.cpu.mem_write(0x81106100, b"/Maps/Bonus.kpbin\0")
    native.write(nodes[0] + 40, 0x81106000)
    native.write(nodes[4] + 40, 0x81106100)
    for i, (start, end) in enumerate(((0, 1), (1, 2), (1, 3), (1, 4))):
        native.cpu.mem_write(paths[i], b"\0" * 32)
        native.write(paths[i], nodes[start])
        native.write(paths[i] + 4, nodes[end])
        native.write(path_array + i * 4, paths[i])
    native.cpu.mem_write(layer, struct.pack(">6I", 2, 0, len(nodes), node_array, len(paths), path_array))
    native.call("APOpenWarpPaths__FP10dKPLayer_sPUcb", layer, availability, 0)
    assert bytes(native.cpu.mem_read(availability, 4)) == b"\x03\x03\0\0"
    assert bytes(native.cpu.mem_read(paths[2] + 16, 1)) == b"\0"
    assert bytes(native.cpu.mem_read(paths[3] + 16, 1)) == b"\0"
    cases += 3
    result = {"build_id": json.loads((ROOT / "data/game_build.json").read_text())["build_id"],
              "ppc_cases_passed": cases, "scope": "compiled PAL2 hooks with explicit engine test doubles; not a full Dolphin playtest"}
    (ROOT / "local/unlocks/native-tests.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
