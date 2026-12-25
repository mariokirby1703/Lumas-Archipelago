"""Emitted local form commands: no synthetic AP receipts, unlocks or checks."""
import json
from test_native_hooks import Native, ROOT
from unicorn import ppc_const as reg


def main():
    n=Native();actor=0x81300000;events=n.address('events');control=events+4296;calls=[];cases=0
    n.intercepts[n.address('GetSpecificPlayerActor')]=lambda:actor
    n.intercepts[n.address('APPlayerInDemo')]=lambda:0
    n.intercepts[n.address('APPlayerIsStatus')]=lambda:0
    n.intercepts[n.address('APEndStar')]=lambda:calls.append(('end',))
    n.intercepts[n.address('APSetStar')]=lambda:calls.append(('star',n.cpu.reg_read(reg.UC_PPC_REG_5)))
    change=n.address('dAcPy_c__ChangePowerupWithAnimation')
    def apply():
        value=n.cpu.reg_read(reg.UC_PPC_REG_4);calls.append(('power',value))
        n.write(actor+0x1090,value);n.write(actor+0x14E0,value)
        return actor
    n.intercepts[change]=apply
    mailbox=n.address('gAPMailbox');n.write(mailbox+72,73);n.mask(0)
    before=bytes(n.cpu.mem_read(events+16,4096))
    assert n.read(events+8)==5 and n.read(events+12)==4312
    for power in range(9):
        current=(power+1)%8;n.write(actor+0x1090,current);n.write(actor+0x14E0,current)
        n.write(control,power+1);n.write(control+4,power)
        n.call('APHandleLocalPowerup',1)
        assert n.read(control+8)==power+1 and n.read(control+12)==1
        assert calls[-1]==(('star',660) if power==8 else ('power',power))
        count=len(calls);n.call('APHandleLocalPowerup',1);assert len(calls)==count
        assert n.read(mailbox+72)==73 and n.read(n.address('unlocks'))==0
        assert bytes(n.cpu.mem_read(events+16,4096))==before
        cases+=5
    n.write(control,20);n.write(control+4,99);n.call('APHandleLocalPowerup',1)
    assert n.read(control+8)==20 and n.read(control+12)==2;cases+=1
    n.write(control,21);n.write(control+4,4)
    n.call('APHandleLocalPowerup',0);assert n.read(control+8)==20;cases+=1
    n.intercepts[n.address('APPlayerInDemo')]=lambda:1
    n.call('APHandleLocalPowerup',1);assert n.read(control+8)==20;cases+=1
    n.intercepts[n.address('APPlayerInDemo')]=lambda:0
    n.call('APHandleLocalPowerup',1);assert n.read(control+8)==21;cases+=1
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],set_powerup_cases_passed=cases,scope='emitted PAL2 with engine doubles; not a Dolphin playtest')))


if __name__=='__main__':main()
