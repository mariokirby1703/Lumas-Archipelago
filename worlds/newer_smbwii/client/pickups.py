"""Read-only PAL revision 2 pickup observer, gated behind the bound AP mailbox.

Addresses: pinned NSMBW reference externals/address-map, cross-checked against
Newer kamek_pal2.x and live PAL memory on 2026-12-22. No native save writes.
"""
import struct

SETTER = bytes.fromhex("3ca080375460103a38a544b07c85012e4e800020")


def pickup_mask(engine):
    read = lambda address, size: bytes(engine.read_bytes(address, size))
    if read(0x80000000, 8) != b"SMNP01\x00\x02":
        return None
    if read(0x800CF6CC, 4) != bytes.fromhex("40820038") or read(0x801020E0, 20) != SETTER:
        return None

    def context():
        stage, = struct.unpack(">I", read(0x8042A4A8, 4))
        if not (0x80000000 <= stage < 0x81800000 or 0x90000000 <= stage < 0x94000000) or stage & 3:
            return None
        info = read(0x80315E90, 16)
        flags = read(0x8042A4E0, 32)
        frame, mode = struct.unpack_from(">II", flags)
        # Normal Palm Beach gameplay, no replay, transition or credits.
        if (info[4] or info[7] or info[8:16] != b"\0" * 8 or mode or frame < 60
                or flags[29:32] != b"\0" * 3):
            return None
        save, = struct.unpack(">I", read(0x8042A320, 4))
        if not (0x80000000 <= save < 0x81800000 or 0x90000000 <= save < 0x94000000) or save & 3:
            return None
        # SaveFile::header (0x20), SaveFirstBlock::current_file (+6).
        if read(save + 0x26, 1) != b"\0":
            return None
        return stage, info, frame

    first = context()
    if first is None:
        return None
    coins = struct.unpack(">3I", read(0x803744B0, 12))
    second = context()
    if second is None or first[:2] != second[:2] or not first[2] <= second[2] <= first[2] + 2:
        return None
    if any(value > 4 for value in coins):
        return None
    # PLAYER_COUNT (4) = not collected; 0..3 identify the collecting player.
    return sum(1 << index for index, value in enumerate(coins) if value < 4)
