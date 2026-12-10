import pytest
from .test_access_commands import commands
from ..client.runtime import inventory
from ..Items import ITEM_TABLE
from ..checkpoints import permissions

@pytest.mark.parametrize('alias,item',[
    ('sweet checkpoints','Sweet Mountain Checkpoints'),
    ('Sweet Mountain Checkpoints','Sweet Mountain Checkpoints'),
    ('tropical checkpoints','Tropical Resort Checkpoints'),
    ('starlight checkpoints','Starlight Carnival Checkpoints'),
    ('planet checkpoints','Planet Wisp Checkpoints'),
    ('aquarium checkpoints','Aquarium Park Checkpoints'),
    ('asteroid checkpoints','Asteroid Coaster Checkpoints'),
    ('game land checkpoints','Game Land Checkpoints'),
    ('global checkpoints','Checkpoints'),
])
def test_world_checkpoint_alias_only_changes_requested_item(alias,item):
    command,overlay,ctx=commands()
    command._cmd_give(alias)
    assert {name:count for name,count in overlay.apply(inventory([]))['counts'].items() if count}=={item:1}
    assert ctx.sync_wakeup.is_set()
    command._cmd_remove(alias)
    assert not any(overlay.apply(inventory([]))['counts'].values())
    assert ctx.items_received==[] and ctx.runtime.journal.data=={'receipts':[]}

@pytest.mark.parametrize('mode',[1,2])
def test_all_checkpoints_grants_and_removes_permissions_for_both_modes(mode):
    command,overlay,ctx=commands()
    overlay.options={'checkpoint_unlocks':mode,'game_land_checks':True}
    command._cmd_give('checkpoints')
    assert permissions(overlay.options,overlay.apply(inventory([]))['counts'])==127
    command._cmd_remove('checkpoints')
    assert permissions(overlay.options,overlay.apply(inventory([]))['counts'])==0
    assert ctx.runtime.journal.data=={'receipts':[]}


def test_sweet_checkpoints_unblocks_only_sweet_mountain_and_reset_restores_ap_items():
    command,overlay,ctx=commands()
    overlay.options={'checkpoint_unlocks':2,'game_land_checks':True}
    command._cmd_give('sweet checkpoints')
    assert permissions(overlay.options,overlay.apply(inventory([]))['counts'])==2
    command._cmd_testitems('reset')
    ctx.history_ready=False
    ctx.runtime.journal.data['receipts']=[ITEM_TABLE['Sweet Mountain Checkpoints']]
    command._cmd_remove('sweet checkpoints')
    assert permissions(overlay.options,overlay.apply(inventory(ctx.runtime.journal.data['receipts']))['counts'])==0
    command._cmd_testitems('reset')
    assert permissions(overlay.options,overlay.apply(inventory(ctx.runtime.journal.data['receipts']))['counts'])==2
    assert ctx.runtime.journal.data['receipts']==[ITEM_TABLE['Sweet Mountain Checkpoints']]
