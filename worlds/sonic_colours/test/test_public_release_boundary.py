from pathlib import Path
import pytest
from ..build_apworld import public_content

ROOT=Path(__file__).parents[1]


@pytest.mark.parametrize('name,before,after',[
    ('world.py','item_name_to_id = Items.ITEM_TABLE','item_name_to_id = dict(Items.ITEM_TABLE)'),
    ('world.py','location_name_to_id = {n: d.code for n, d in Locations.LOCATION_TABLE.items()}',
     'location_name_to_id = dict()'),
    ('world.py','validate_for_generation(self.options)','validate_checkpoint_options(self.options)'),
    ('world.py','self.options.as_dict(*OPTION_NAMES)','self.options.as_dict(*list(OPTION_NAMES))'),
    ('client/runtime.py','SonicColoursOptions, OPTION_NAMES','SonicColoursOptions, OPTION_NAMES as SLOT_OPTIONS'),
    ('client/runtime.py','cls = SonicColoursOptions.type_hints[name]','cls = SonicColoursOptions.type_hints.get(name)'),
    ('client/runtime.py','    resolved = {}','    resolved = dict()'),
    ('client/native_dol.py','include_score_reset=bool(','include_score_reset = bool('),
    ('client/native_dol.py','((False,False),(True,False),(True,True))','((False,False), (True,False),(True,True))'),
    ('client/native_dol.py','for lock in (False,True):','for lock in (False, True):'),
    ('client/client.py','class SonicCommands(','class RenamedCommands('),
    ('client/client.py','def _cmd_give(','def _cmd_grant('),
    ('client/client.py','def _cmd_remove(','def _cmd_revoke('),
    ('Options.py','class CheckpointChecks(','class RenamedCheckpointChecks('),
    ('Options.py','checkpoint_checks: CheckpointChecks','checkpoint_checks:  CheckpointChecks'),
    ('Options.py','checkpoint_unlocks: CheckpointUnlocks','checkpoint_unlocks:  CheckpointUnlocks'),
    ('Options.py','checkpoint_check_lock: CheckpointCheckLock','checkpoint_check_lock:  CheckpointCheckLock'),
    ('Options.py','OPTION_NAMES = tuple(SonicColoursOptions.__annotations__)','OPTION_NAMES = tuple([])'),
    ('Options.py',"OptionGroup('Checkpoints'","OptionGroup('Experimental Checkpoints'"),
    ('examples/SonicColours.yaml','checkpoint_unlocks:','renamed_checkpoint_unlocks:'),
    ('examples/SonicColours_Template.yaml','checkpoint_check_lock:','renamed_checkpoint_check_lock:'),
    ('docs/sonic_colours.md','### Checkpoints','### Experimental Checkpoints'),
])
def test_public_transform_refuses_source_drift(name,before,after):
    from ..build_apworld import PublicBuildError
    raw=(ROOT/name).read_text(encoding='utf-8')
    assert before in raw
    with pytest.raises(PublicBuildError,match=name):
        public_content(Path(name),raw.replace(before,after,1).encode())


def test_public_transform_refuses_duplicate_matches():
    from ..build_apworld import PublicBuildError
    raw=(ROOT/'world.py').read_text(encoding='utf-8')
    raw+='\nitem_name_to_id = Items.ITEM_TABLE\n'
    with pytest.raises(PublicBuildError,match='found 2'):
        public_content(Path('world.py'),raw.encode())


@pytest.mark.parametrize('missing_file',[False,True])
def test_failed_public_build_preserves_existing_artifact(tmp_path,monkeypatch,missing_file):
    from .. import build_apworld as builder
    target=tmp_path/'sonic_colours_wii.apworld';target.write_bytes(b'previous verified artifact')
    if missing_file:
        original=builder.release_file
        monkeypatch.setattr(builder,'release_file',lambda path:path.as_posix()!='world.py' and original(path))
    else:
        original=builder.public_content
        def changed(path,content):
            if path.as_posix()=='world.py':
                content=content.replace(b'item_name_to_id = Items.ITEM_TABLE',b'item_name_to_id = dict(Items.ITEM_TABLE)')
            return original(path,content)
        monkeypatch.setattr(builder,'public_content',changed)
    with pytest.raises(builder.PublicBuildError):
        builder.build(target,public_release=True)
    assert target.read_bytes()==b'previous verified artifact'
    assert not target.with_suffix('.tmp').exists()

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


@pytest.mark.parametrize('bootstrap_module',['BaseClasses','worlds.AutoWorld','worlds.Files'])
def test_public_archive_generation_and_legacy_slot_validation(tmp_path,bootstrap_module):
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
import unittest
import importlib
import sys
from pathlib import Path
from argparse import Namespace
import Utils
# worlds reads AP_TEST_WORLDS only in test mode. Isolate installed APWorlds
# before any framework import can initialize either registration table.
user=Path(sys.argv[1])/'user'
Utils.user_path=lambda *parts:str(user.joinpath(*parts))
importlib.import_module(sys.argv[4])
from BaseClasses import MultiWorld,CollectionState
from worlds.AutoWorld import AutoWorldRegister,call_all
from worlds.Files import AutoPatchRegister
from test.general import gen_steps
from Fill import distribute_items_restrictive
import worlds
assert 'sonic_colours_wii' in worlds.test_worlds_filter
assert 'sonic_colours' not in worlds.test_worlds_filter
assert not any(n=='worlds.sonic_colours' or n.startswith('worlds.sonic_colours.') for n in sys.modules)
assert 'Sonic Colours (Wii)' not in AutoWorldRegister.world_types
assert 'Sonic Colours (Wii)' not in AutoPatchRegister.patch_types
assert AutoPatchRegister.get_handler('player.apsoniccolours') is None
assert AutoPatchRegister.get_handler('player.apsonic') is None
worlds.__path__.insert(0,sys.argv[1])
from worlds.sonic_colours_wii.world import SonicColoursWorld as W
from worlds.sonic_colours_wii.client.runtime import validate_slot
from worlds.sonic_colours_wii.client.native_dol import plan,plan_for_digest
from worlds.sonic_colours_wii.client.checkpoint_capture import MARKER_HOOK
from worlds.sonic_colours_wii.patch import SonicColoursPatch,LegacySonicPatch,resource_component_id,load_patch,canonical
assert AutoWorldRegister.world_types[W.game] is W
assert AutoPatchRegister.patch_types[W.game] is SonicColoursPatch
assert AutoPatchRegister.get_handler('player.apsoniccolours') is SonicColoursPatch
assert AutoPatchRegister.get_handler('player.apsonic') is LegacySonicPatch
assert Path(sys.modules[W.__module__].__file__).resolve().is_relative_to(Path(sys.argv[1]).resolve())
assert not any(n=='worlds.sonic_colours' or n.startswith('worlds.sonic_colours.') for n in sys.modules)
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
                           str(ROOT/'test/fixtures/release_020_player_patch.json'),bootstrap_module],cwd=ROOT.parents[1],env=env,
                          capture_output=True,text=True,timeout=120)
    assert result.returncode==0,result.stdout+result.stderr
