"""Real PAL2 contact trampoline: 30 event rings versus eight-coin challenges."""
import json
import struct
from test_native_hooks import Native, ROOT
from unicorn import ppc_const as reg


def main():
    n=Native();actor=0x81300000;events=n.address('events');cases=0
    rings=json.loads((ROOT/'data/red_rings.json').read_text())
    special=[r for r in rings if(r['world'],r['level'])==(7,7)]
    def checked(index):return bool(n.read(events+16+(index>>5)*4)&(1<<(index&31)))
    n.cpu.mem_write(n.address('APStartInfo')+12,b'\x07\x07')
    for ring in special:
        n.write(actor+4,0x10000000|ring['set'])
        n.cpu.mem_write(actor+0xAC,struct.pack('>3f',ring['x'], -ring['y'],0))
        n.mask(0);n.cpu.reg_write(reg.UC_PPC_REG_27,actor)
        assert n.call('APRedRingTouch',actor)==0 and not checked(ring['index'])
        n.mask(1<<35)
        # A failed native hit test cannot award checks, even with ownership.
        n.call('APHookRingTouch',0,stops=(n.address('APRingTouchContinue'),))
        assert not checked(ring['index'])
        n.call('APHookRingTouch',1,stops=(n.address('APRingTouchContinue'),))
        assert checked(ring['index']) and n.cpu.reg_read(reg.UC_PPC_REG_3)==1
        n.call('APHookRingTouch',1,stops=(n.address('APRingTouchContinue'),))
        assert checked(ring['index'])
        cases+=4
    normal=next(r for r in rings if(r['world'],r['level'])==(0,0))
    n.cpu.mem_write(n.address('APStartInfo')+12,b'\0\0');n.write(actor+4,normal['set'])
    n.cpu.mem_write(actor+0xAC,struct.pack('>3f',normal['x'],-normal['y'],0))
    assert n.call('APRedRingTouch',actor)==1 and not checked(normal['index'])
    coin=0x81310000;n.write(coin+0x668,normal['set'])
    n.call('APGate',105,coin);assert checked(normal['index']);cases+=2
    # Pyramid Castle's event-spawned set can finish without a retained ring actor.
    castle=next(r for r in rings if (r['world'],r['level'])==(1,24))
    n.cpu.mem_write(n.address('APStartInfo')+12,b'\x01\x18')
    active=n.address('activeRings');n.write(active,0xFFFFFFFF)
    n.write(coin+0x668,castle['set']);n.cpu.mem_write(coin+0x355,bytes([castle['event']+1]))
    n.cpu.reg_write(reg.UC_PPC_REG_29,coin)
    n.call('APHookRedCoin',stops=(n.address('APRedCoinContinue'),))
    assert checked(castle['index']);cases+=1
    # Event identity also survives a displaced ring position during its animation.
    n.write(actor+4,castle['set']);n.cpu.mem_write(actor+0x355,bytes([castle['event']]))
    n.cpu.mem_write(actor+0xAC,struct.pack('>3f',9999.,-9999.,0))
    n.call('APRedRingTouch',actor)
    assert n.read(active)==castle['index'];cases+=1
    assert len(special)==30
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          red_ring_cases_passed=cases,scope='emitted PAL2 code with engine doubles; not a Dolphin playtest')))


if __name__=='__main__':main()
