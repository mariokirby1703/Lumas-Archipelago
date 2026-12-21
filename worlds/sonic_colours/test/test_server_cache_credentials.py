import json
from types import SimpleNamespace
import pytest
from ..client import generated_iso as registry
from ..client.launch import patch_server_address,connection_credentials


@pytest.fixture
def patch():
    return SimpleNamespace(game='Sonic Colours (Wii)',player=1,player_name='Test',
                           slot_data={'seed_name':'credentials-test'},initial_items=[],server=None)


def cache_path(patch):
    return registry.root()/'servers'/(registry.seed_identity(registry.seed_data(patch))+'.json')


@pytest.mark.parametrize('address,expected',[
    ('wss://Player:p%40ss%3Aword@room.example:443','wss://room.example:443'),
    ('ws://Player:secret@127.0.0.1:38281','ws://127.0.0.1:38281'),
    ('Player:secret@room.example:38281','room.example:38281'),
    ('archipelago://Player:secret@room.example:38281','archipelago://room.example:38281'),
    ('wss://Player:secret@[::1]:443','wss://[::1]:443'),
    ('wss://Player@room.example:443','wss://room.example:443'),
    ('wss://:secret@room.example:443','wss://room.example:443'),
])
def test_server_cache_never_publishes_url_credentials(patch,monkeypatch,address,expected):
    published=[]
    original=registry.write
    def write(path,record):
        published.append(json.dumps(record))
        return original(path,record)
    monkeypatch.setattr(registry,'write',write)
    assert registry.server(patch,address)==expected
    assert registry.server(patch)==expected
    assert published and all('Player' not in text and 'secret' not in text and 'p%40ss' not in text for text in published)
    assert json.loads(cache_path(patch).read_text())=={'server':expected,'override':True}
    assert not list(registry.root().rglob('.publish-*'))


def test_legacy_record_is_cleaned_and_only_public_fields_remain(patch):
    path=cache_path(patch)
    registry.write(path,{'server':'wss://Player:secret@room.example:443','override':False,
                         'password':'another-secret','username':'Player'})
    expected={'server':'wss://room.example:443','override':False}
    assert registry.server(patch,metadata=True)==expected
    assert json.loads(path.read_text())==expected
    assert 'secret' not in path.read_text()


def test_malformed_legacy_record_is_replaced_with_a_clean_record(patch):
    path=cache_path(patch);path.parent.mkdir(parents=True)
    path.write_text('broken cache with secret')
    assert registry.server(patch) is None
    assert json.loads(path.read_text())=={'server':None,'override':True}


@pytest.mark.parametrize('address',[
    'wss://Player:secret@room.example:443/?password=secret',
    'wss://Player:secret@room.example:443/#secret',
    'wss://Player:secret@[broken',
    'wss://Player:secret@room.example:99999',
    'wss://Player:secret@room.example:443/secret',
    'wss://Player:secret@room.example:443\n',
])
def test_unsupported_legacy_endpoint_is_removed_without_retaining_password(patch,address):
    path=cache_path(patch);registry.write(path,{'server':address})
    assert registry.server(patch) in (None,'wss://room.example:443')
    assert 'secret' not in path.read_text() and 'Player' not in path.read_text()


def test_explicit_credentials_work_once_but_are_not_remembered(patch):
    url='wss://Player:secret@room.example:443'
    selected=patch_server_address(patch,url,gui=False)
    args=SimpleNamespace(connect=selected,name=None,password=None)
    connection_credentials(args)
    assert (args.name,args.password,args.connect)==('Player','secret','wss://room.example:443')
    assert registry.server(patch)=='wss://room.example:443'
    restarted=SimpleNamespace(connect=patch_server_address(patch,gui=False),name=None,password=None)
    connection_credentials(restarted)
    assert restarted.password is None


def test_embedded_patch_password_still_works_without_being_copied_to_cache(patch):
    patch.server='wss://Player:secret@room.example:443'
    assert patch_server_address(patch,gui=False)==patch.server
    assert patch_server_address(patch,gui=False)==patch.server
    assert json.loads(cache_path(patch).read_text())=={'server':'wss://room.example:443','override':False}
