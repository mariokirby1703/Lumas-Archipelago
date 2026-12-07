import hashlib
import json
from pathlib import Path
import zipfile
from importlib.resources import files
from functools import lru_cache
from worlds.Files import APAutoPatchInterface,AutoPatchRegister,InvalidDataError
from .world_constants import GAME
from .client.native_dol import ABI,PAL_DOL_SHA256,plan
from .client.asset_patch import PAL_CPK_SHA256

FORMAT=1
UPGRADABLE_RING_COMPONENT='d37b812a9e186695a45db4519ebada0f557e4523dc26dcea5098d95c6ddadc47'
# This released component has the same seed/resource contract. Rebuilding
# from it installs the corrected wrapper traversal, never its old machine code.
UPGRADABLE_NATIVE_COMPONENTS={'85eebb98e87ebd22a6fcf7a99e0ae838c91514235a5c9ce73012bf785e1c813f',
    'cdb8612396f295a4a9b95bd3f26dd7f26bc5b47b396ff081036885807d8c3262',
    '91d374df5fd79a0a2459bbe39e6539bdf5737cf52053b37b1649a36006e3cb02',
    '1fd791633bbe3ed0255a254551d6d02e1dbd657673819e42a9a9f8ab4bbd2f07',
    '8bed5b046d3edf7b512e72136ea25e44be93a3e351058ef087ef2fe89ebc9781',
    'f9a6fdc380f0bbaa8272d7fb2f90b0f7a2306635f768ea2a9cbbe059aeb88ba3',
                             '131e58fb3e7f593daa983f66d61251ee417080c88dfe5646f7e7aa04514642b5',
                             '032d23d9e9395d2fe9e53e3c9139bc0fd8c42e2cf71adc124088f78969240081',
                             '4fb7b39e6a3006585da629615d7aff634ba5fe2c633cc6d4ca58bd2611dbbb1b',
                             '0c27cd93a3589a8dad2a1a3debfb85495e4aa75ef61f0474352496bdac1976d3',
                             '41b26cdb1c4f8af9f862f3cb4c6a226a003d9e6ec7e3cd97c119190224fea816',
                             '61f7a1e4cea3cfba60700465647311f882ca98ddcad56ed507d9c46b6ea39a8d',
                             'ddbb9ab5e96a36deb330ba58d2773d093a032982a2b52809e9116b7126f30fd1',
                             '84207fd5a41582c96a49d1a89396be331f74aa0de2046725a389d119cf028fe4',
                             '6988a734ac3f5e8776d0a461d4f229967382886958c8cbe2412c267411eb8929',
                             '79fe3ce64a1bbce739ceaabc86486b72988b589aaeb1093318f5be277efc009d'}
UPGRADABLE_NATIVE_COMPONENTS.add(UPGRADABLE_RING_COMPONENT)
UPGRADABLE_NATIVE_COMPONENTS.add('764482868d5f318544187b1b1e921358b7d43adaf65f80b9fe63895c6205db4f')
UPGRADABLE_NATIVE_COMPONENTS.add('7116322cb03cd9dd3ecd9e118a824cd791160113a056965b9120efb5fa8bbdc7')
UPGRADABLE_NATIVE_COMPONENTS.add('b06bf00e44c7d8c8036dedd99a920638e941a1fb05d86d828743c7793d1b8a39')
UPGRADABLE_RESOURCES={'f0fd05d4057dee524a98f169bec10dd75a5541e1f652db0903d6917acd1bd02d','f42313794c7059f88137fa6901a10c5517465012169b30a180f7fe2e5183ff79','1b9e9fa6c94d3559b0d0d791fd7471d4e6b9658bd7f445f92ab341644a380b51','9281b474c4023c15944860247c65a4de6adc79a1282b8eb02862603dc91d9a20'}
# Same resource contract, with the Game Land overlay formerly behind the frame.
UPGRADABLE_RESOURCES.add('d8f49fe95368298932065e51d507bae00afdb50823fffd5ccf9b6efc01c20fd2')
UPGRADABLE_RESOURCES.add('c0b53f72da43de419d12151554433a5850cdadc851309fda11c3d9df37b9f0aa')
UPGRADABLE_RESOURCES.add('31fc40bf9b2c89a924b8b9863e7903b2562d84e2d95a3e5669a34dbc10b4b095')
# Same built assets; audition now preserves original finite destinations.
UPGRADABLE_RESOURCES.add('10e74fe2d77c0940bf2d348c66f7ffe4e8c6dbe56f63416467676157aed32c92')
# Registry v2 assets; only optional host-side finite-song audition was added.
UPGRADABLE_RESOURCES.add('bb6538ce29d3a0b70f47814f9ede3fa45a496b1908b58bd0e41c1d03ea7adce1')
UPGRADABLE_NATIVE_COMPONENTS.update({'c3bfebc29447406ee3fad98473c140496c8a0870ed0c2101897b28e7bbc77ff4', 'f3155c39f82e1b8e8708f9ea1bfb993bb349d8d4bd40f6a8ffa5cf5a1d59fde4'})
UPGRADABLE_NATIVE_COMPONENTS.add('fc6c95ea6b774d3a505aa0072c33d573334046443721cacf0cb4ce435884114c')
UPGRADABLE_NATIVE_COMPONENTS.add('945a8dde0979b26d1b64f5991109314a547c21fe70f09375b06f4454c0ef6f01')
UPGRADABLE_NATIVE_COMPONENTS.add('68e3c2cdafcc6b6cd0dfd169855439dca1a529d65537bbc7940804ac4b83aa73')
UPGRADABLE_NATIVE_COMPONENTS.add('52419f0721d82270bec7b40ef0933800a5bf870c0e715ded70e055205b59e11d')
UPGRADABLE_NATIVE_COMPONENTS.add('756d7367e0cc7d13d2f9f1c24ca830c33e28d0cdad55559391b4277a17122d20')
UPGRADABLE_NATIVE_COMPONENTS.add('2ef39b2a044181c64cf5781620e6b733c07e12230654a8f977990b5fc6fd4d91')
UPGRADABLE_NATIVE_COMPONENTS.add('82950ff6e5bf13786284d54effbd910a0b53fdec4d45cc498ca5795eab6b86c3')
UPGRADABLE_NATIVE_COMPONENTS.add('9956ab920740dbf7bf211703c52f762e17df18ccd1749a2255518e52b953916f')
UPGRADABLE_NATIVE_COMPONENTS.add('ffec7ad5bfcee4c469a06adb86ca4eff8099ba9a5e17c781854510553115a1e4')
UPGRADABLE_NATIVE_COMPONENTS.add('e0dfda06f09d2efc9a687d978f725babc3755871b839148571913db6e4c75c60')
UPGRADABLE_RESOURCES.update({'d6500135d5b7a36c618d00961974c223b5d5ef9dff8488751693330c11aa0a08', 'ab0276016b694b38761ecc47aab8c2506086d2c7e9dd5bebff8ba0a3dbeeb0e9', 'a72d8cd9d9f2226092a3ce4cee0944e97cde8585bb6c2f0c57e5566778739521'})
# Released 0.2.0 builder with CRLF source files; transforms are unchanged.
UPGRADABLE_RESOURCES.add('c69e73601f7ebcec748133f004563da3d7e359b0f51b044eed331a5cd156b0f2')
# Same resource layout; copy/hash publication is now combined into one pass.
EQUIVALENT_RESOURCES={'26af2d039cd4a0fcb5e6c23a1021202afa31f1658371322f2fe2e4267fc49108',
                      'afc2af7ace43c78c67adb41bcdd4213c4ba144d7e391ca94e874c7e947e4ad07',
                      'd88e4ec37ec25fa65e281bd748eec1b7618479eba5d1094d42fd52441a0ee023',
                      '94ee60aa1755218c297443fa8a91461dfd250c1f7987a94c03e9fc04dcda0e1d'}
# Limit reuse to this exact implementation. Future asset changes must rebuild,
# even if this historical alias remains in the migration allowlist.
EQUIVALENT_RESOURCE_TARGET='826162aa211395096b02b3444867c0b506859d802ee86e9a52c0664365ebf19d'
# Legacy slots have no music_seed and still produce byte-identical banks.
# New player-scoped slots have a different full slot identity, so cannot reuse
# an old shared-music ISO through this equivalence allowance.
UPGRADABLE_RESOURCES.update(EQUIVALENT_RESOURCES)
# English-only overlays can be rebuilt for every native UI language.
UPGRADABLE_RESOURCES.add('52549d4df2e6753ec35cf66cb2e2ed5a7f4b2b3e3b767b91359fd4fb95499c01')

@lru_cache(maxsize=1)
def resource_component_id():
    root=files(__package__);digest=hashlib.sha256()
    for path in ('tools/build_hud_overlay.py','tools/hud_gncp.py','tools/hud_tpl.py',
                 'tools/hud_cpk.py','tools/hud_original_assets.py','tools/hud_preflight.py',
                 'client/music_bank.py','data/bgm_cues.json','data/bgm_graphs.json'):
        digest.update(path.encode());digest.update(root.joinpath(*path.split('/')).read_bytes())
    return digest.hexdigest()

def supported_native_component(digest):
    if not isinstance(digest,str):return False
    if digest in UPGRADABLE_NATIVE_COMPONENTS:return True
    from .client.native_dol import plan_for_digest
    try:plan_for_digest(digest)
    except ValueError:return False
    return True

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()

class SonicColoursPatch(APAutoPatchInterface):
    game=GAME
    patch_file_ending='.apsoniccolours'
    result_file_ending='.iso'
    procedure='custom'

    def __init__(self,*args,slot_data=None,ring_colors=None,initial_items=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.slot_data=slot_data
        self.ring_colors=ring_colors
        self.initial_items=[] if initial_items is None else list(initial_items)

    def seed_payload(self):
        data={'game':GAME,'player':self.player,'player_name':self.player_name,'slot_data':self.slot_data}
        if self.initial_items:
            from .client.boot_permissions import validate_items
            data['initial_items']=validate_items(self.initial_items)
        if self.ring_colors is not None:
            from .client.red_ring_spawn import validate_colors
            validate_colors(self.ring_colors,luma=bool(self.slot_data['options'].get('luma',0)))
            if not (self.slot_data['options'].get('red_ring_item_colors') or self.slot_data['options'].get('luma')):
                raise ValueError('Red Ring color prefill requires the color option')
            data['ring_colors']=self.ring_colors
        return data

    def get_manifest(self):
        manifest=super().get_manifest()
        if self.slot_data is None:raise ValueError('seed slot data missing')
        if type(self.player) is not int or self.player<1:raise ValueError('a positive AP player slot is required')
        seed=canonical(self.seed_payload())
        manifest.update(result_file_ending=self.result_file_ending,sonic_patch_format=FORMAT,native_abi=ABI,
                        seed_name=self.slot_data['seed_name'],disc_id='SNCP8P',revision=0,
                        source_hashes={'main.dol':PAL_DOL_SHA256,'sonic2010_0.cpk':PAL_CPK_SHA256},
                        components={'seed.json':hashlib.sha256(seed).hexdigest()},
                        native_component_sha256=plan(ring_pickup_latch=True,early_ring_restore=True,terminal_map_refresh=True,include_sixty_fps=bool(self.slot_data['options'].get('sixty_fps',0)),
                            include_luma_colors=bool(self.slot_data['options'].get('luma',0)),
                            checkpoints=bool(self.slot_data['options'].get('checkpoint_checks',0) or self.slot_data['options'].get('checkpoint_unlocks',0)),checkpoint_check_lock=bool(self.slot_data['options'].get('checkpoint_checks',0) and self.slot_data['options'].get('checkpoint_check_lock',0)))[2].hex(),resource_transform_version=1,
                        resource_component_sha256=resource_component_id())
        from .client.regions import DISC_IDS
        # Keep the legacy disc_id for older patch readers; both regions share
        # the verified source files and can use the same player patch.
        manifest['supported_disc_ids']=list(DISC_IDS)
        return manifest

    def write_contents(self,archive):
        manifest=self.get_manifest()
        files={'archipelago.json':canonical(manifest),
               'seed.json':canonical(self.seed_payload())}
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(name,(2026,10,14,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o644<<16;archive.writestr(info,data)

    def read_contents(self,archive):
        infos=archive.infolist();names=[i.filename for i in infos]
        if len(names)!=len(set(names)) or set(names)!={'archipelago.json','seed.json'}:raise InvalidDataError('invalid or duplicate patch components')
        if any(i.file_size>2*1024*1024 for i in infos):raise InvalidDataError('patch component too large')
        manifest=super().read_contents(archive)
        from .client.regions import DISC_IDS
        supported=manifest.get('supported_disc_ids',[manifest.get('disc_id')])
        if (not isinstance(supported,list) or not supported or any(type(disc) is not str for disc in supported)
                or len(supported)!=len(set(supported))
                or any(disc not in DISC_IDS for disc in supported) or manifest.get('disc_id') not in supported):
            raise InvalidDataError('unsupported Sonic Colours source regions')
        native_supported=supported_native_component(manifest.get('native_component_sha256'))
        legacy=(manifest.get('native_abi') in (1,2) and native_supported
                and manifest.get('resource_component_sha256') in UPGRADABLE_RESOURCES)
        if (manifest.get('game')!=GAME or manifest.get('sonic_patch_format')!=FORMAT
                or not (manifest.get('native_abi')==ABI or legacy) or manifest.get('disc_id') not in DISC_IDS or manifest.get('revision')!=0
                or not native_supported
                or manifest.get('resource_transform_version')!=1
                or not (manifest.get('resource_component_sha256')==resource_component_id() or legacy)
                or manifest.get('source_hashes')!={'main.dol':PAL_DOL_SHA256,'sonic2010_0.cpk':PAL_CPK_SHA256}):
            raise InvalidDataError('unsupported Sonic Colours patch/ABI; use the generating APWorld version')
        raw=archive.read('seed.json')
        if manifest.get('components')!={'seed.json':hashlib.sha256(raw).hexdigest()}:raise InvalidDataError('seed component integrity failure')
        data=json.loads(raw)
        if data.get('game')!=GAME or data.get('player')!=self.player or data.get('player_name')!=self.player_name:
            raise InvalidDataError('patch player identity differs')
        from .client.runtime import validate_slot
        self.slot_data=validate_slot(data['slot_data'])
        from .client.boot_permissions import validate_items
        self.initial_items=validate_items(data.get('initial_items',[]))
        from .client.red_ring_spawn import validate_colors
        self.ring_colors=validate_colors(data.get('ring_colors'),luma=bool(self.slot_data['options'].get('luma',0)))
        if self.ring_colors is not None and not (self.slot_data['options'].get('red_ring_item_colors') or self.slot_data['options'].get('luma')):
            raise InvalidDataError('Red Ring color prefill conflicts with slot options')
        if manifest.get('seed_name')!=self.slot_data['seed_name'] or type(self.player) is not int or self.player<1:
            raise InvalidDataError('patch seed/slot identity invalid')
        return manifest

    def patch(self,target):
        self.read()
        from .client.iso_patch import install
        install(self,target=target)

class LegacySonicPatch(SonicColoursPatch):
    game=GAME
    patch_file_ending='.apsonic'
    def read(self,file=None):
        path=Path(file or self.path)
        if zipfile.is_zipfile(path):raise InvalidDataError('legacy .apsonic must be JSON metadata; use .apsoniccolours for containers')
        if path.stat().st_size>2*1024*1024:raise InvalidDataError('legacy seed metadata too large')
        data=json.loads(path.read_text(encoding='utf-8'))
        from .client.runtime import validate_slot
        if data.get('game')!=GAME:raise InvalidDataError('wrong legacy patch game')
        self.slot_data=validate_slot(data['slot_data']);self.player_name=data['player_name']
        self.player=data.get('player') # legacy files did not carry a slot number
        self.server=data.get('server','')

def load_patch(path):
    path=Path(path)
    if path.suffix.lower()=='.apsonic':patch=LegacySonicPatch(str(path))
    elif path.suffix.lower()=='.apsoniccolours':patch=SonicColoursPatch(str(path))
    else:raise InvalidDataError('expected .apsoniccolours or legacy .apsonic')
    patch.read();return patch

def migrate_legacy(source,target,player):
    source=Path(source);target=Path(target)
    if source.suffix.lower()!='.apsonic' or target.suffix.lower()!='.apsoniccolours':
        raise ValueError('Migration requires .apsonic input and .apsoniccolours output')
    if type(player) is not int or player<1:raise ValueError('Specify the legacy seed AP player slot number')
    old=load_patch(source)
    patch=SonicColoursPatch(str(target),player,old.player_name,old.server,slot_data=old.slot_data)
    with target.open('xb') as f:patch.write(f)
    return target

# Keep game lookup on the production container, while recognizing legacy input.
AutoPatchRegister.patch_types[GAME]=SonicColoursPatch
