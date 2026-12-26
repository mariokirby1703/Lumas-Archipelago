"""Compiled per-zone music table validation, lookup and stream reuse."""
import json
import struct
from test_native_hooks import Native, ROOT
from unicorn import ppc_const as reg


def main():
    n=Native();cases=0;buffer=0x81300000;loader=n.address('musicUsesLoader')
    n.write(n.address('apSettings')+16,65536)
    n.intercepts[n.address('load__12dDvdLoader_cFPCcUcPv')]=lambda:buffer
    def compare():
        a,b,count=(n.cpu.reg_read(getattr(reg,f'UC_PPC_REG_{i}'))for i in(3,4,5))
        return int(bytes(n.cpu.mem_read(a,count))!=bytes(n.cpu.mem_read(b,count)))
    n.intercepts[n.address('strncmp')]=compare
    def compare_names():
        a,b=(n.cpu.reg_read(getattr(reg,f'UC_PPC_REG_{i}'))for i in(3,4))
        return int(bytes(n.cpu.mem_read(a,20)).split(b'\0')[0]!=bytes(n.cpu.mem_read(b,20)).split(b'\0')[0])
    n.intercepts[n.address('strcmp')]=compare_names
    rows=[struct.pack('>I20s',key,f'APU{0 if i==1 else i:06d}'.encode())for i,key in enumerate((0,1,3,64))]
    valid=struct.pack('>8sII',b'APMUS001',1,4)+b''.join(rows)
    for data,size,expected in ((valid,len(valid),1),(valid,128,1),(valid,16,0),(valid,160,0),
                               (b'BADMAGIC'+valid[8:],len(valid),0),(valid,4,0),
                               (valid[:12]+struct.pack('>I',8193)+valid[16:],len(valid),0),
                               (valid[:16]+rows[1]+rows[0]+rows[2]+rows[3],len(valid),0),
                               (valid[:-1]+b'x',len(valid),0)):
        n.write(n.address('musicUses'),0);n.write(n.address('musicUseCount'),0)
        n.cpu.mem_write(buffer,data);n.write(loader+4,size)
        assert n.call('APPrepareMusicUses__Fv')==expected
        cases+=1
    n.cpu.mem_write(buffer,valid);n.write(loader+4,len(valid));n.write(n.address('musicUses'),0)
    assert n.call('APPrepareMusicUses__Fv')==1
    course,zone0,zone1=0x81410000,0x81420000,0x81421000
    n.write(n.address('instance__13dCourseFull_c'),course)
    n.write(course+44,zone0);n.write(course+156,4)
    n.write(course+944+44,zone1);n.write(course+944+156,1)
    for i in range(4):n.cpu.mem_write(zone0+i*24+12,bytes([i]))
    n.cpu.mem_write(zone1+12,b'\0')
    for theme in (0,1,101,134,156):
        for zone in (0,1,2,3,64):
            result=n.call('APMusicForUse',theme,zone0+zone*24)
            eligible=theme not in(0,134) and zone in(0,1,3)
            assert bool(result)==eligible
            if eligible:assert bytes(n.cpu.mem_read(result,3))==b'APU'
            cases+=1
    zone=zone0+3*24;n.cpu.mem_write(zone+22,b'\x65')
    n.cpu.reg_write(reg.UC_PPC_REG_0,0xDEADBEEF)
    n.call('APHookMusicZone',zone,stops=(n.address('APMusicZoneContinue'),))
    assert n.cpu.reg_read(reg.UC_PPC_REG_3)==101 and n.cpu.reg_read(reg.UC_PPC_REG_4)==zone
    assert n.cpu.reg_read(reg.UC_PPC_REG_0)==0xDEADBEEF;cases+=3
    calls=[];hijackers=n.address('Hijackers')
    def hijack():
        args=tuple(n.cpu.reg_read(getattr(reg,f'UC_PPC_REG_{i}'))for i in range(3,8))
        calls.append((args,bytes(n.cpu.mem_read(hijackers+41,1))[0]))
        n.cpu.mem_write(hijackers+41,b'\xFE');return 4
    n.intercepts[n.address('hijackMusicWithSongName__FPCcibiiPi')]=hijack
    for entry in(zone0,zone0,zone0+24,zone0+24,zone0+72,zone1,zone0):assert n.call('after_course_getMusicForZone',101,entry)==4
    assert [state for _,state in calls]==[0,254,254,254,0,0,0], calls
    assert all(args[1:]==(254,1,2,1)for args,_ in calls)
    assert calls[0][0][0]==calls[1][0][0] and calls[1][0][0]!=calls[2][0][0];assert calls[0][0][0]==calls[-1][0][0] and calls[-2][0][0]!=calls[-1][0][0]
    # Destination-area queries must work before the stage area's update.
    assert bytes(n.cpu.mem_read(0x81010000+0x120E,1))==b'\0'
    assert n.call('APMusicForUse',101,zone1)==buffer+16+3*24+4
    assert n.call('APMusicForUse',101,zone1+1)==0
    cases+=12
    # Checkpoint startup can ask for music before the stage actor is assigned.
    stage=n.read(n.address('StagePtr'));n.write(n.address('StagePtr'),0)
    assert n.call('APMusicForUse',101,zone1)==buffer+16+3*24+4
    n.write(n.address('StagePtr'),stage)
    # Re-entering the same course after map return reinstalls its aliases.
    n.call('APRememberLevelOrigin__Fii',0,0);n.call('APCourseReturned',0)
    assert n.call('after_course_getMusicForZone',101,zone0)==4
    assert calls[-1][1]==0
    cases+=3
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          music_use_cases_passed=cases,scope='emitted PAL2 with engine doubles; actual audio/Dolphin not established')))


if __name__=='__main__':main()
