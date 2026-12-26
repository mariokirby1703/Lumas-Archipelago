"""Replay the user's PAL cannon entry bytes through the emitted AP hooks.

Optional original assets are read locally, never bundled. Geometry/engine state
and scene transitions are explicit doubles; key handling and AP entry are real.
"""
import json
import struct
from test_native_hooks import Native, ROOT
from build_gameplay_data import decompress
from unicorn import ppc_const as reg


def main():
    original = ROOT / 'notes/Vanilla New Super Mario Bros Wii Game Files/DATA'
    dol = (original / 'sys/main.dol').read_bytes()
    rel = bytearray(decompress((original / 'files/rels/d_basesNP.rel.LZ').read_bytes()))
    base = 0x8076D680
    section_table = struct.unpack_from('>I', rel, 0x10)[0]
    sections = [struct.unpack_from('>I', rel, section_table+i*8)[0] & ~3 for i in range(7)]
    imports, size = struct.unpack_from('>II', rel, 0x28)
    for pos in range(imports, imports+size, 8):
        module, cursor = struct.unpack_from('>II', rel, pos)
        target = 0
        while True:
            delta, kind, section, addend = struct.unpack_from('>HBBI', rel, cursor); cursor += 8
            if kind == 203: break
            if kind == 202:
                target = sections[section]
                continue
            target += delta
            if kind in (0, 201, 204) or module not in (0, 2): continue
            value = addend if module == 0 else base + sections[section] + addend
            if kind == 1: struct.pack_into('>I', rel, target, value)
            elif kind in (4,5,6):
                value = value if kind == 4 else value >> 16 if kind == 5 else (value+0x8000) >> 16
                struct.pack_into('>H', rel, target, value & 65535)
            elif kind == 10:
                word = struct.unpack_from('>I', rel, target)[0]
                struct.pack_into('>I', rel, target, (word & ~0x3FFFFFC) | ((value-base-target) & 0x3FFFFFC))

    def dol_bytes(address, size):
        for i in range(18):
            offset, start, length = (struct.unpack_from('>I', dol, index+i*4)[0] for index in (0,0x48,0x90))
            if start <= address and address+size <= start+length:
                return dol[offset+address-start:offset+address-start+size]
        raise ValueError('Address outside PAL DOL')

    n = Native()
    assert dol_bytes(0x8013FB20,4) == bytes.fromhex('9421ffe0')
    assert rel[0x807D7410-base:0x807D7414-base] == bytes.fromhex('9421ffd0')
    n.cpu.mem_write(0x807D7414, bytes(rel[0x807D7414-base:0x807D7520-base]))
    n.cpu.mem_write(0x807D6A20, bytes(rel[0x807D6A20-base:0x807D6A38-base]))
    n.cpu.mem_write(0x8013FB24, dol_bytes(0x8013FB24, 0xBC))
    n.cpu.mem_write(0x8005E500, dol_bytes(0x8005E500, 12))
    # Route the contact routine's real initDemoDokanCannon call through AP.
    n.write(0x8013FB20, 0x48000000 | ((n.address('APHookPipeCannon')-0x8013FB20) & 0x3FFFFFC))
    cannon, player, vtable, player_no = 0x81300000, 0x81310000, 0x81320000, 0x81321000
    get_no, can_enter, change_state = 0x81322000, 0x81322010, 0x81322020
    n.write(player+0x60,vtable); n.write(vtable+0x6C,get_no)
    n.write(vtable+0x128,can_enter);n.write(vtable+0x294,change_state)
    n.cpu.mem_write(player+0x38C,b'\x01'); n.cpu.mem_write(0x80429F88,b'\x01')
    n.intercepts[get_no] = lambda: player_no
    n.intercepts[can_enter] = lambda: 1
    n.intercepts[0x807D6900] = lambda: 1  # Cannon ready and player's X overlaps the mouth.
    calls = []
    n.intercepts[change_state] = lambda: calls.append('state')
    n.intercepts[0x8004E290] = lambda: calls.append('demo')
    cases = 0
    for mask, raw, inverse, expected in ((0,1,False,False),(1<<33,1,False,True),
                                        (1<<33,2,False,False),(1<<33,2,True,True),
                                        (1<<33,1,True,False)):
        calls.clear();n.mask(mask);n.cpu.mem_write(cannon+0x766,b'\xFF')
        n.cpu.mem_write(player+0xEA4,b'\0'*64)
        n.cpu.mem_write(player+0xEA8,struct.pack('>2H',raw,raw))
        n.write(n.address('events')+4140,1800 if inverse else 0)
        n.call('APAfterKeyUpdate',player+0xEA4)
        n.call('APHookCannonPipeContact',cannon,player)
        assert calls == (['demo','state'] if expected else []), (mask,raw,inverse,calls)
        assert bytes(n.cpu.mem_read(cannon+0x766,1)) == (b'\0' if expected else b'\xFF')
        cases += 2
    print(json.dumps(dict(cannon_entry_cases_passed=cases, scope='local original PAL entry bytes plus emitted AP hooks; engine/geometry doubles')))


if __name__ == '__main__': main()
