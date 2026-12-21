from pathlib import Path
import struct

import pytest

from ..client import hud_language, ap_hud_connected
from ..client.ap_hud_ticker import CHARSET
from ..world_constants import load_data


@pytest.mark.parametrize('code',hud_language.LANGUAGES)
def test_language_marker_roundtrip_and_supported_labels(code):
    word=90|hud_language.LANGUAGES.index(code)<<16
    assert hud_language.from_header(word)==code
    assert all(set(value)<=CHARSET for value in hud_language.labels(code).values())


@pytest.mark.parametrize('word',[0,89,91,90|(6<<16),0xffffffff])
def test_unknown_language_header_is_rejected(word):
    with pytest.raises(ValueError):hud_language.from_header(word)


def test_english_only_player_patches_can_be_upgraded(tmp_path):
    import json,zipfile
    from .test_seed_patch import make_patch
    from ..patch import load_patch,resource_component_id,EQUIVALENT_RESOURCE_TARGET
    old='52549d4df2e6753ec35cf66cb2e2ed5a7f4b2b3e3b767b91359fd4fb95499c01'
    path=tmp_path/'existing-seed.apsoniccolours'
    original=make_patch(path)
    with zipfile.ZipFile(path) as z:contents={name:z.read(name) for name in z.namelist()}
    manifest=json.loads(contents['archipelago.json'])
    manifest['resource_component_sha256']=old
    contents['archipelago.json']=json.dumps(manifest).encode()
    with zipfile.ZipFile(path,'w') as z:
        for name,blob in contents.items():z.writestr(name,blob)
    assert load_patch(path).slot_data==original.slot_data
    assert resource_component_id() not in (old,EQUIVALENT_RESOURCE_TARGET)


@pytest.mark.parametrize('code',hud_language.LANGUAGES)
@pytest.mark.parametrize('kind,own',[('Received',False),('Sent',False),('Received',True)])
def test_item_and_music_text_follow_resource_language(code,kind,own):
    boxes={name:(i*256,i*256) for i,name in enumerate(
        ('ap_prefix0','ap_title','ap_subtitle','ap_music_heading','ap_music_title'),1)}
    owner={'handle':0x90001000,'boxes':boxes,'language':code}
    event=dict(kind=kind,item='Cyan Laser Wisp',player='PlayerName',flags=1,own=own)
    music=dict(title='Reach for the Stars',alpha=255)
    result=ap_hud_connected.payloads(owner,[event],load_data('hud_glyph_metrics.json'),music)
    def text(name):return result[boxes[name][1]+16].split(b'\0')[0].decode('ascii')
    expected={
        'e':('Received Cyan Laser Wisp','Sent Cyan Laser Wisp','Found your own','Cyan Laser Wisp'),
        'g':('Cyan Laser Wisp erhalten','Cyan Laser Wisp gesendet','Dein eigenes Cyan Laser Wisp','gefunden'),
        'f':('Recu : Cyan Laser Wisp','Envoye : Cyan Laser Wisp','Vous avez trouve votre objet :','Cyan Laser Wisp'),
        'i':('Ricevuto: Cyan Laser Wisp','Inviato: Cyan Laser Wisp','Hai trovato il tuo oggetto:','Cyan Laser Wisp'),
        's':('Recibido: Cyan Laser Wisp','Enviado: Cyan Laser Wisp','Encontraste tu objeto:','Cyan Laser Wisp'),
        'j':('Cyan Laser Wisp o uketotta','Cyan Laser Wisp o okutta','Jibun no Cyan Laser Wisp','o mitsuketa'),
    }[code]
    def position(name):return struct.unpack('>If',result[boxes[name][1]+144])[1]
    first=''.join(text(name) for name in sorted(('ap_prefix0','ap_title'),key=position) if text(name).strip())
    assert first==expected[2 if own else int(kind=='Sent')]
    assert text('ap_subtitle')==(expected[3] if own else hud_language.player_line(code,kind,'PlayerName'))
    assert text('ap_music_heading')==hud_language.labels(code)['music']
    assert text('ap_music_title')=='Reach for the Stars'
    if not own or code in ('g','j'):assert text('ap_title')=='Cyan Laser Wisp'
    # Only the item name changes colour, wherever the language places it.
    coloured_box='ap_title' if not own or code in ('g','j') else 'ap_subtitle'
    white_box='ap_subtitle' if coloured_box=='ap_title' else 'ap_prefix0'
    assert struct.unpack('>I',result[boxes[coloured_box][1]+144][:4])[0]!=0xffffffff
    assert struct.unpack('>I',result[boxes[white_box][1]+144][:4])[0]==0xffffffff


def test_german_music_heading_preserves_current_uppercase_style():
    assert hud_language.labels('g')['music']=='AKTUELLER SONG:'


def test_all_original_language_resources_can_be_patched_and_relocated():
    from ..tools.private_assets import reference_root
    from ..tools.hud_cpk import CPK
    from ..tools.build_hud_overlay import build_ui_overlays
    from ..tools.hud_original_assets import u8_members,scene_by_name,u32,pointer
    source=reference_root()/'memdumps_and_more/sonic2010_0.cpk'
    if not source.is_file():pytest.skip('Private original CPK not supplied')
    cpk=CPK(source,cache_bytes=32*1024*1024)
    changes,_=build_ui_overlays(cpk,include_maps=True,ap_connected=True)
    covered=set()
    for index,blob in changes.items():
        name=cpk.toc.rows[index]['FileName'];code=name[-5]
        covered.add((name[:-6],code))
        for member,gncp in u8_members(blob):
            if member not in ('ui_gameplay.gncp','ui_gameplay_multi.gncp','ui_title_multi.gncp',
                              'ui_file_select.gncp','ui_result.gncp','ui_worldmap.gncp'):continue
            # The language is in the same resource-owned controller as the AP casts.
            marker=struct.pack('>4I',0x41504845,0,128,90|hud_language.LANGUAGES.index(code)<<16)
            assert marker in gncp
            for scene in ('info_2','info_1','multi_frame','Scene_GameData','result'):
                try:location=scene_by_name(gncp,scene)
                except ValueError:continue
                count=u32(gncp,location+44)
                if count>=90:
                    assert count in (96,103,104,111,350,95)
    for code in hud_language.LANGUAGES:
        for stem in ('ui_cockpit','ui_cockpit_multi','ui_title_multi','ui_file_select','ui_result','ui_worldmap'):
            assert (stem,code) in covered


def test_every_language_is_patched_without_replacing_vanilla_ui(monkeypatch):
    from types import SimpleNamespace
    from ..tools import build_hud_overlay as builder
    layouts=(('cockpit','gameplay'),('cockpit_multi','gameplay_multi'),
             ('title_multi','title_multi'),('file_select','file_select'),
             ('result','result'),('worldmap','worldmap'))
    assets={};rows=[];calls=[]
    for language in hud_language.LANGUAGES:
        for archive,stem in layouts:
            name=f'ui_{archive}_{language}.arc';key=name.encode()
            assets[key]={f'ui_{stem}.gncp':language.encode()+b' original GNCP',
                         f'ui_{stem}.tls':b'original textures','other.bin':language.encode()}
            rows.append(dict(DirName='ui',FileName=name,key=key))
    cpk=SimpleNamespace(toc=SimpleNamespace(rows=rows),read=lambda row:row['key'])
    monkeypatch.setattr(builder,'find_asset',lambda *args:b'keyboard')
    monkeypatch.setattr(builder,'u8_members',lambda arc:assets[arc].items())
    monkeypatch.setattr(builder,'textures',lambda blob:[None]*12)
    def overlay(original,keyboard,**kwargs):
        assert original[:1]==kwargs['language'].encode()
        calls.append(kwargs)
        return original+b' appended overlay'
    monkeypatch.setattr(builder,'overlay',overlay)
    monkeypatch.setattr(builder,'append_texture',lambda original,*args:original+b' appended font')
    def replace(original,replacements):
        key=b'patched-'+original
        assets[key]={**assets[original],**replacements}
        return key
    monkeypatch.setattr(builder,'replace_u8',replace)
    changes,_=builder.build_ui_overlays(cpk,include_maps=True,ap_connected=True)
    assert len(changes)==36 and len(calls)==36
    for index,modified in changes.items():
        assert assets[modified]['other.bin']==assets[rows[index]['key']]['other.bin']
    assert {call['language'] for call in calls}==set(hud_language.LANGUAGES)



def test_german_suffix_stays_after_fitted_long_item_without_exceeding_bounds():
    boxes={name:(i*256,i*256) for i,name in enumerate(('ap_prefix0','ap_title','ap_subtitle'),1)}
    owner={'handle':0x90001000,'boxes':boxes,'language':'g'}
    metrics=load_data('hud_glyph_metrics.json')
    event=dict(kind='Received',item='Very Long Item Name '*20,player='Player',flags=1)
    output=ap_hud_connected.payloads(owner,[event],metrics)
    def text(name):return output[boxes[name][1]+16].split(b'\0')[0].decode('ascii')
    title_width=sum(metrics[c] for c in text('ap_title'))
    suffix_x=struct.unpack('>If',output[boxes['ap_prefix0'][1]+144])[1]
    assert suffix_x==pytest.approx(50.+title_width)
    assert title_width+sum(metrics[c] for c in text('ap_prefix0'))<=580.
    assert text('ap_prefix0')==' erhalten'
