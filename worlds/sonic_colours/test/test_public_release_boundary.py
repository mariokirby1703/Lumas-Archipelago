from pathlib import Path
import pytest
from ..build_apworld import public_content

ROOT=Path(__file__).parents[1]

def test_public_options_remove_checkpoint_fields_for_lf_and_crlf():
    import ast
    for newline in (b'\n',b'\r\n'):
        raw=(ROOT/'Options.py').read_bytes().replace(b'\r\n',b'\n').replace(b'\n',newline)
        text=public_content(Path('Options.py'),raw).decode()
        tree=ast.parse(text)
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='SonicColoursOptions')
        assert not any(isinstance(n,ast.AnnAssign) and n.target.id.startswith('checkpoint_') for n in cls.body)

def test_public_world_hides_experimental_catalog_entries():
    text=public_content(Path('world.py'),(ROOT/'world.py').read_bytes()).decode()
    assert "if n not in Items.CHECKPOINT_ITEMS" in text
    assert "d.kind not in ('checkpoint','capsule')" in text

def test_public_game_guide_removes_checkpoint_section_without_losing_credits():
    text=public_content(Path('docs/sonic_colours.md'),(ROOT/'docs/sonic_colours.md').read_bytes().replace(b'\r\n',b'\n')).decode()
    assert '### Checkpoints' not in text and 'Checkpoint Unlocks' not in text
    assert '## Credits' in text and 'MysticPika' in text


def test_public_binary_assets_are_unchanged():
    raw=b'\x89PNG\r\n\x1a\n\0\xff'
    assert public_content(Path('assets/logo.png'),raw)==raw


def test_public_archive_generation_and_legacy_slot_validation(tmp_path):
    import os
    import subprocess
    import sys
    import zipfile
    from ..build_apworld import build
    from ..patch import resource_component_id
    artifact=build(tmp_path/'sonic_colours_wii.apworld',True)
    with zipfile.ZipFile(artifact) as archive:
        archive.extractall(tmp_path)
        for path in (ROOT/'assets').rglob('*.png'):
            name='sonic_colours_wii/'+path.relative_to(ROOT).as_posix()
            assert archive.read(name)==path.read_bytes()
    script=r'''
import sys
from pathlib import Path
from argparse import Namespace
from BaseClasses import MultiWorld,CollectionState
from worlds.AutoWorld import AutoWorldRegister,call_all
from test.general import gen_steps
from Fill import distribute_items_restrictive
import worlds
worlds.__path__.insert(0,sys.argv[1])
AutoWorldRegister.world_types.pop('Sonic Colours (Wii)',None)
from worlds.sonic_colours_wii.world import SonicColoursWorld as W
from worlds.sonic_colours_wii.client.runtime import validate_slot
from worlds.sonic_colours_wii.client.native_dol import plan,plan_for_digest
from worlds.sonic_colours_wii.client.checkpoint_capture import MARKER_HOOK
from worlds.sonic_colours_wii.patch import resource_component_id,load_patch,canonical
assert resource_component_id()==sys.argv[2]
import json,zipfile
fixture=json.loads(Path(sys.argv[3]).read_text())
legacy=Path(sys.argv[1])/'legacy.apsoniccolours'
with zipfile.ZipFile(legacy,'w') as archive:
 for name,data in fixture.items():archive.writestr(name,canonical(data))
loaded=load_patch(legacy)
assert loaded.player_name=='LegacyPlayer'
assert loaded.slot_data['locations']==fixture['seed.json']['slot_data']['locations']
assert not any(n.startswith('checkpoint_') for n in W.options_dataclass.type_hints)
from Options import generate_yaml_templates
target=Path(sys.argv[1])/'templates'
generate_yaml_templates(target,generate_hidden=False)
template=(target/'Sonic Colours (Wii).yaml').read_text(encoding='utf-8-sig')
assert not any(n in template for n in ('checkpoint_checks:','checkpoint_unlocks:','checkpoint_check_lock:'))
m=MultiWorld(1);m.set_seed(234);m.seed_name='PublicAudit';m.game[1]=W.game;m.player_name={1:'ReleaseTest'}
args=Namespace()
for name,c in W.options_dataclass.type_hints.items():setattr(args,name,{1:c.from_any(c.default)})
m.set_options(args);m.state=CollectionState(m)
for step in gen_steps:call_all(m,step)
distribute_items_restrictive(m)
assert m.can_beat_game() and not m.get_unfilled_locations()
slot=m.worlds[1].fill_slot_data();validate_slot(slot)
old={**slot,'options_revision':16,'options':{n:v for n,v in slot['options'].items() if not n.startswith('checkpoint_')}}
validate_slot(old)
try:validate_slot({**slot,'options':{**slot['options'],'checkpoint_checks':1}})
except ValueError as e:assert 'development APWorld' in str(e)
else:raise AssertionError('experimental seed accepted')
for fps in (False,True):
 p=plan(include_sixty_fps=fps,ring_pickup_latch=True,early_ring_restore=True,terminal_map_refresh=True)
 assert all(a!=MARKER_HOOK for a,_,_ in p[0])
 assert plan_for_digest(p[2].hex())==p
try:plan(checkpoints=True)
except ValueError:pass
else:raise AssertionError('checkpoint hooks accepted')
'''
    env={**os.environ,'AP_TEST_WORLDS':'sonic_colours_wii','SKIP_REQUIREMENTS_UPDATE':'1'}
    result=subprocess.run([sys.executable,'-B','-c',script,str(tmp_path),resource_component_id(),
                           str(ROOT/'test/fixtures/release_020_player_patch.json')],cwd=ROOT.parents[1],env=env,
                          capture_output=True,text=True,timeout=120)
    assert result.returncode==0,result.stdout+result.stderr
