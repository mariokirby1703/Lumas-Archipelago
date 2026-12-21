from types import SimpleNamespace
import pytest
from ..client.launch import select_player_patch
from ..client.launch import patch_server_address


def args(**kw):
    return SimpleNamespace(**(dict(patch_file=None,url=None,connect=None,nogui=False,
                                  no_start_dolphin=False)|kw))


def test_launcher_asks_for_patch_and_cancellation_stops(monkeypatch):
    import Utils
    selected=args()
    monkeypatch.setattr(Utils,'open_filename',lambda *a:'player.apsoniccolours')
    assert select_player_patch(selected)
    assert selected.patch_file=='player.apsoniccolours'
    monkeypatch.setattr(Utils,'open_filename',lambda *a:None)
    assert not select_player_patch(args())


def test_launcher_parser_without_nogui_still_selects_patch(monkeypatch):
    import Utils
    from CommonClient import get_base_parser
    parsed=get_base_parser().parse_args([])
    parsed.patch_file=None
    parsed.url=None
    parsed.no_start_dolphin=False
    monkeypatch.setattr(Utils,'open_filename',lambda *a:'player.apsoniccolours')
    assert select_player_patch(parsed)
    assert parsed.patch_file=='player.apsoniccolours'


@pytest.mark.parametrize('kw',[dict(patch_file='existing.apsoniccolours'),
    dict(url='archipelago://server'),dict(connect='localhost:38281'),
    dict(nogui=True),dict(no_start_dolphin=True)])
def test_explicit_client_invocations_do_not_open_picker(monkeypatch,kw):
    import Utils
    def unexpected(*a):pytest.fail('unexpected patch selection')
    monkeypatch.setattr(Utils,'open_filename',unexpected)
    assert select_player_patch(args(**kw))


def test_patch_endpoint_is_used_and_missing_address_never_reuses_last_room():
    patch=SimpleNamespace(server='archipelago.gg:38281',game='Sonic Colours (Wii)',player=1,
                          player_name='Test',slot_data={'seed_name':'first'})
    assert patch_server_address(patch,gui=False)=='archipelago.gg:38281'
    assert patch_server_address(patch,'localhost:12345',gui=False)=='localhost:12345'
    with pytest.raises(ValueError,match='no server address'):
        patch_server_address(SimpleNamespace(server=None,game=patch.game,player=1,
            player_name='Test',slot_data={'seed_name':'different-room'}),gui=False)


@pytest.mark.parametrize('address',['archipelago.gg','http://example.org:80','host:0/no','ws://host:70000'])
def test_patch_requires_an_explicit_room_endpoint(address):
    patch=SimpleNamespace(server=address,game='Sonic Colours (Wii)',player=1,
                          player_name='Test',slot_data={'seed_name':'invalid-endpoint'})
    with pytest.raises(ValueError):patch_server_address(patch,gui=False)


@pytest.mark.parametrize('address',[
    'wss://Player:test-password@custom.example:55218',
    'ws://Player:test-password@127.0.0.1:38281',
    'Player:test-password@custom.example:55218',
    'wss://Player:test-password@[::1]:55218',
    'archipelago://Player:test-password@custom.example:55218',
])
def test_custom_servers_accept_embedded_credentials(monkeypatch,address):
    from ..client import generated_iso
    from ..client.launch import connection_credentials
    monkeypatch.setattr(generated_iso,'server',lambda *args,**kwargs:None)
    endpoint=patch_server_address(SimpleNamespace(server=address),gui=False)
    parsed=SimpleNamespace(connect=endpoint,name=None,password=None)
    connection_credentials(parsed)
    assert parsed.name=='Player' and parsed.password=='test-password'
    assert '@' not in parsed.connect and 'test-password' not in parsed.connect
    assert parsed.connect.startswith(('ws://','wss://'))


def test_encoded_url_credentials_and_explicit_cli_overrides():
    from ..client.launch import connection_credentials
    parsed=SimpleNamespace(connect='wss://Test%20Player:p%40ss%3Aword@custom.example:1234',name=None,password=None)
    connection_credentials(parsed)
    assert (parsed.name,parsed.password,parsed.connect)==('Test Player','p@ss:word','wss://custom.example:1234')
    parsed=SimpleNamespace(connect='wss://URL:secret@custom.example:1234',name='Explicit',password='chosen')
    connection_credentials(parsed)
    assert (parsed.name,parsed.password)==('Explicit','chosen')


@pytest.mark.parametrize('nogui',[False,True])
def test_invalid_patch_reports_failure_before_patcher_start(monkeypatch,nogui,caplog):
    import Utils
    from .. import patch
    from ..client.launch import launch_client
    messages=[]
    monkeypatch.setattr(Utils,'messagebox',lambda *a,**kw:messages.append((a,kw)))
    def fail(path):raise ValueError('incompatible test patch')
    monkeypatch.setattr(patch,'load_patch',fail)
    arguments=['broken.apsoniccolours']
    if nogui:arguments.append('--nogui')
    launch_client(*arguments)
    assert 'Could not open Sonic Colours player patch' in caplog.text
    assert 'incompatible test patch' in caplog.text
    assert bool(messages)==(not nogui)

def test_saved_room_override_wins_over_embedded_download(monkeypatch):
    from ..client import generated_iso
    monkeypatch.setattr(generated_iso,'server',lambda patch,value=None,**kwargs:{'server':'wss://changed.example:54321','override':True} if kwargs.get('metadata') else None)
    patch=SimpleNamespace(server='wss://original.example:12345')
    assert patch_server_address(patch,gui=False)=='wss://changed.example:54321'
    assert patch_server_address(patch,'ws://explicit.example:2222',gui=False)=='ws://explicit.example:2222'


def test_direct_client_and_reconnect_strip_url_credentials(monkeypatch,tmp_path):
    import asyncio
    from CommonClient import CommonContext
    from ..client.client import SonicContext
    captured=[]
    async def connect(ctx,address=None):captured.append(address)
    monkeypatch.setattr(CommonContext,'connect',connect)
    async def scenario():
        ctx=SonicContext('wss://Player:first-secret@room.example:443',journal_directory=tmp_path)
        try:
            assert ctx.server_address=='wss://room.example:443'
            assert ctx.username=='Player' and ctx.password=='first-secret'
            await ctx.connect('wss://Player:next%40secret@other.example:443')
            assert captured==['wss://other.example:443']
            assert ctx.password=='next@secret'
        finally:
            ctx.keep_alive_task.cancel()
            await asyncio.gather(ctx.keep_alive_task,return_exceptions=True)
    asyncio.run(scenario())


def test_new_download_address_wins_over_automatically_saved_address(monkeypatch):
    from ..client import generated_iso
    saved={'server':'ws://old.example:1234','override':False}
    def server(patch,value=None,**kwargs):
        if value is not None:saved.update(server=value,override=kwargs['override'])
        return dict(saved) if kwargs.get('metadata') else saved['server']
    monkeypatch.setattr(generated_iso,'server',server)
    assert patch_server_address(SimpleNamespace(server='wss://new.example:443'),gui=False)=='wss://new.example:443'
    assert saved=={'server':'wss://new.example:443','override':False}
    assert patch_server_address(SimpleNamespace(server=None),gui=False)=='wss://new.example:443'
