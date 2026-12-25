"""Verify emitted path gates against all regular routes without a playable seed."""
import json
import struct
from test_native_hooks import Native, ROOT


def main():
    n = Native()
    data = json.loads((ROOT/'data/map_catalogue.json').read_text(encoding='utf-8'))
    regular = json.loads((ROOT/'data/legacy_regular_paths.json').read_text(encoding='utf-8'))
    base = len(data['rights'])
    events = n.address('events')
    layer, pointers, available = 0x81400000, 0x81401000, 0x81402000
    n.intercepts[n.address('GetBlock__8SaveFileFi')] = lambda: 0x81300000
    n.intercepts[n.address('GetLevelCondition__9SaveBlockFii')] = lambda: 0x30
    cases = 0

    def mask(value):
        n.write(events + 4112, value & 0xFFFFFFFF)
        n.write(events + 4116, (value >> 32) & 0xFFFFFFFF)
        for word in range(16):
            n.write(events + 4168 + word*4, (value >> (64 + word*32)) & 0xFFFFFFFF)
        n.call('APExpansionSync__Fv')

    for bit in range(base + len(regular)):
        mask(1 << bit)
        assert n.call('APPathAllowed__Fi', bit) == 1
        assert n.call('APPathAllowed__Fi', (bit + 1) % (base + len(regular))) == 0
        cases += 2
    assert not n.call('APPathAllowed__Fi', 0xFFFFFFFF)
    assert not n.call('APPathAllowed__Fi', base + len(regular))
    cases += 2

    for mid in sorted({row['map'] for row in regular}):
        free = {r['path'] for r in data['blue_routes'] if r['map'] == mid}
        routes = [(base + i, row) for i, row in enumerate(regular) if row['map'] == mid]
        count = max([p['path'] for p in data['paths'] if p['map'] == mid]
                    + [p for _, row in routes for p in row['paths']]) + 1
        n.cpu.mem_write(layer, struct.pack('>6I', 2, 0, 0, 0, count, pointers))
        for i in range(count):
            path = 0x81410000 + i * 32
            n.write(pointers + i * 4, path)
            n.cpu.mem_write(path, b'\0' * 32)
        def all_available():
            n.cpu.mem_write(available, b'\x03' * count)
            for i in range(count):
                path = 0x81410000 + i*32
                n.cpu.mem_write(path + 16, b'\x03')
        def apply():
            n.call('APApplyMapRights__FP10dKPLayer_sPUci', layer, available, mid)
        # Native clear facts are deliberately all set. Even Open mode must not
        # open a new route without its own item when the option is enabled.
        n.write(n.address('apSettings') + 16, 4096 | 256)
        mask((1 << base) - 1)
        all_available(); apply()
        for _, row in routes:
            for path in row['paths']:
                assert bytes(n.cpu.mem_read(available + path, 1)) == bytes([3 if path in free else 0]), (mid, path)
                cases += 1
        for bit, route in routes:
            mask(((1 << base) - 1) | (1 << bit))
            all_available(); apply()
            for other_bit, other in routes:
                for path in other['paths']:
                    expected = 3 if bit == other_bit or path in free else 0
                    assert bytes(n.cpu.mem_read(available + path, 1)) == bytes([expected]), (route, other)
            cases += 1
        # With the toggle off, regular-route item masks do not replace native
        # progression. A previously available ordinary path remains available.
        n.write(n.address('apSettings') + 16, 0)
        mask(0); all_available(); apply()
        for _, row in routes:
            for path in row['paths']:
                assert bytes(n.cpu.mem_read(available + path, 1)) == bytes([0 if (mid,path) in ((6,6),(9,16)) else 3])
                cases += 1
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          path_cases_passed=cases, routes=len(regular),
                          scope='emitted PAL2 gates with engine doubles; not a Dolphin playthrough')))


if __name__ == '__main__':
    main()
