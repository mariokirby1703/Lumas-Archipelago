"""Emitted PAL2 foreground collision and added-pipe jump depth regressions."""
import json
import struct
from test_native_hooks import Native, ROOT
from unicorn import ppc_const as reg


def main():
    n=Native();cases=0
    for prefix,opcode in (('_savefpr_',54),('_restfpr_',50)):
        for register in range(14,32):
            n.write(n.address(prefix+str(register)),(opcode<<26)|(register<<21)|(11<<16)|((-8*(32-register))&65535))
        n.write(n.address(prefix+'31')+4,0x4e800020)
    settings=n.address('apSettings');global_bg=0x81320000
    n.write(n.address('BGDatClass'),global_bg)
    cave=[True];foreground=[1];calls=[]
    n.intercepts[n.address('APCaveMask')]=lambda:int(cave[0])
    def foreground_tile():
        args=tuple(n.cpu.reg_read(getattr(reg,f'UC_PPC_REG_{i}')) for i in range(3,7))
        calls.append(args);assert args==(0x81000000,320,480,2)
        n.cpu.mem_write(0x81340000,struct.pack('>H',foreground[0]&65535))
        return 0x81340000
    n.intercepts[n.address('APForegroundTile')]=foreground_tile
    def foreground_info():
        n.cpu.reg_write(reg.UC_PPC_REG_4, 0x999)
        return int((foreground[0] & 65535) != 0x8000)  # Decoration under the switch has no solid behaviour.
    n.intercepts[n.address('APTileInfoOriginal')]=foreground_info
    for enabled in (False,True):
        for owned in (False,True):
            for masked in (False,True):
                for layer in (0,1,2):
                    for exists in (False,True):
                        for tile in (0,1,0x10001,0x8000,0xFFFF):
                            n.write(settings+16,32768 if enabled else 0);n.mask((1<<39)if owned else 0)
                            cave[0]=masked;foreground[0]=tile
                            n.write(global_bg+0x3C,0x81330000 if exists else 0)
                            calls.clear()
                            result=n.call('APHiddenWallTile',0x81000000,320,480,layer,0x400,0x123)
                            queried=enabled and not owned and masked and layer==0 and exists
                            assert result==(0x401 if queried and tile&65535 not in (0,65535,0x8000) else 0x400)
                            assert n.cpu.reg_read(reg.UC_PPC_REG_4)==0x123
                            assert len(calls)==int(queried)
                            cases+=3
    for enabled,owned,masked in ((1,0,1),(1,1,1),(1,0,0),(0,0,1)):
        n.write(settings+16,32768 if enabled else 0);n.mask((1<<39)if owned else 0);cave[0]=masked
        assert bool(n.call('APGate',112,0))==bool(not enabled or owned or not masked)
        cases+=1
    # Actual trampoline keeps the u64 return and uses original input coordinates.
    n.write(settings+16,32768);n.mask(0);cave[0]=True;foreground[0]=1
    n.write(global_bg+0x3C,0x81330000)
    def hook_original():
        layer=n.cpu.reg_read(reg.UC_PPC_REG_6)
        assert layer in (0,2)
        assert n.cpu.reg_read(reg.UC_PPC_REG_4)==320 and n.cpu.reg_read(reg.UC_PPC_REG_5)==480
        n.cpu.reg_write(reg.UC_PPC_REG_4,0x123 if layer==0 else 0x999)
        return 0x400 if layer==0 else 1
    n.intercepts[n.address('APTileInfoOriginal')]=hook_original
    assert n.call('APHookHiddenWalls',0x81000000,320,480,0)==0x401
    assert n.cpu.reg_read(reg.UC_PPC_REG_4)==0x123
    cases+=2
    # Only the authored jump immediately adjoining one of our added portals is
    # lifted in front of the pipe. Walking/descent keep normal occlusion.
    manager,jump,rim,pipe,portal=(0x81400000+i*0x100 for i in range(5))
    n.write(manager+0x68,jump);n.write(jump,rim);n.write(rim+4,pipe)
    n.write(pipe,rim);n.write(pipe+4,portal);n.write(pipe+24,14)
    n.cpu.mem_write(portal+31,b'\x03')
    for native in (0,1):
        for moving in (0,1):
            for animation in (0,4,14):
                for identity in (1,208,209,214,215):
                    n.cpu.mem_write(manager+5,bytes([moving]));n.write(jump+24,animation)
                    n.cpu.mem_write(portal+44,bytes([identity]))
                    result=n.call('APMapJumpInFront__FbP16dWMPathManager_c',native,manager)
                    assert bool(result)==bool(native or moving and animation==4 and 209<=identity<=214)
                    cases+=1
    # Freeze Sky City's added connector at the original platform, including a
    # spawn at its pipe, but resume native follow/pan for ordinary paths.
    layer,pointers=0x81500000,0x81501000
    coords=0x81502000;nodes=[0x81503000+i*64 for i in range(4)]
    rules=[r for r in json.loads((ROOT/'data/extended_hub.json').read_text()) if r['map']==11]
    n.write(manager,layer);n.write(layer+16,max(r['path']for r in rules)+1);n.write(layer+20,pointers)
    for i,node in enumerate(nodes):
        n.cpu.mem_write(node,b'\0'*48)
        n.cpu.mem_write(node,struct.pack('>2h',1656-i*48,3240))
        n.cpu.mem_write(node+31,bytes([2 if i==0 else 0]))
    paths=[]
    for i,row in enumerate(rules):
        path=0x81504000+i*32;paths.append(path)
        n.write(pointers+row['path']*4,path);n.write(path,nodes[i]);n.write(path+4,nodes[i+1])
    for map_id in (11,8,13):
        for moving in (0,1):
            for path in (*paths,0):
                for node in (*nodes,0):
                    n.cpu.mem_write(manager+5,bytes([moving]));n.write(manager+0x68,path);n.write(manager+8,node)
                    n.cpu.mem_write(coords,struct.pack('>2f',123.,456.))
                    result=n.call('APAddedPipeCameraPosition',manager,map_id,coords,coords+4)
                    expected=map_id==11 and (bool(path) if moving else node in nodes[1:])
                    assert bool(result)==expected
                    assert struct.unpack('>2f',bytes(n.cpu.mem_read(coords,8)))==((1656.,-3240.)if expected else(123.,456.))
                    cases+=2
    print(json.dumps(dict(build_id=json.loads((ROOT/'data/game_build.json').read_text())['build_id'],
                          hidden_wall_pipe_cases_passed=cases,scope='emitted PAL2 with engine doubles; not a Dolphin playtest')))


if __name__=='__main__':main()
