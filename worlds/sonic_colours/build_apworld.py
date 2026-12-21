"""Build a deterministic Sonic Colours APWorld without notes, binaries or RAM dumps."""
import argparse
import ast
import hashlib
import json
import subprocess
from pathlib import Path
import zipfile

CANONICAL_DOCS = {'sonic_colours.md', 'setup.md'}
# WebHostLib.misc.game_info uses secure_filename(game), regardless of Tutorials.
WEB_GAME_INFO = 'en_Sonic_Colours_Wii.md'
PATCH_TOOLS = {'__init__.py','build_hud_overlay.py','hud_cpk.py','hud_gncp.py',
               'hud_original_assets.py','hud_preflight.py','hud_tpl.py'}
PUBLIC_EXAMPLES = {'SonicColours.yaml', 'SonicColours_Template.yaml'}
PUBLIC_SOURCES = {'world.py','Options.py','client/client.py','client/runtime.py','client/native_dol.py',
                  'docs/sonic_colours.md','docs/setup.md',
                  *(f'examples/{name}' for name in PUBLIC_EXAMPLES)}
EXCLUDED_PARTS = {'notes','test','__pycache__','.pytest_cache','.mypy_cache',
                  '.ruff_cache','build','.git'}


def release_file(relative):
    """Explicit release boundary; preserve all runtime/data files locally."""
    if any(part in EXCLUDED_PARTS for part in relative.parts):
        return False
    if relative.suffix not in {'.py','.json','.md','.yaml','.txt','.csv','.png'}:
        return False
    if len(relative.parts)==1:
        return (relative.suffix=='.py' and relative.name!='build_apworld.py'
                or relative.name in {'archipelago.json','README.md','requirements.txt'})
    directory=relative.parts[0]
    if directory=='docs':
        return len(relative.parts)==2 and relative.name in CANONICAL_DOCS
    if directory=='tools':
        return len(relative.parts)==2 and relative.name in PATCH_TOOLS
    if directory=='examples':
        return len(relative.parts)==2 and relative.name in PUBLIC_EXAMPLES
    return directory in {'client','data','assets'}


class PublicBuildError(ValueError):
    pass


def required_replace(text, before, after, source, expected=1):
    count=text.count(before)
    if count!=expected:
        anchor=before.strip().splitlines()[0][:100]
        raise PublicBuildError(f'{source}: expected {expected} public-build match(es) for {anchor!r}, found {count}')
    return text.replace(before,after)


def required_sub(text, pattern, after, source, expected=1):
    import re
    changed,count=re.subn(pattern,after,text)
    if count!=expected:
        raise PublicBuildError(f'{source}: expected {expected} public-build match(es) for {pattern!r}, found {count}')
    return changed


def required_class(tree, name, source):
    matches=[node for node in tree.body if isinstance(node,ast.ClassDef) and node.name==name]
    if len(matches)!=1:
        raise PublicBuildError(f'{source}: expected exactly one class {name}, found {len(matches)}')
    return matches[0]


def public_content(relative, content):
    name=relative.as_posix()
    if (name in {'world.py','Options.py','client/client.py','client/runtime.py','client/native_dol.py'}
            or name.startswith(('docs/','examples/'))):
        content=content.replace(b'\r\n',b'\n')
    def replace(text,before,after,expected=1):
        return required_replace(text,before,after,name,expected)
    if name=='world.py':
        text=content.decode()
        text=replace(text,'item_name_to_id = Items.ITEM_TABLE\n',
                     'item_name_to_id = {n: code for n, code in Items.ITEM_TABLE.items() if n not in Items.CHECKPOINT_ITEMS}\n')
        text=replace(text,'location_name_to_id = {n: d.code for n, d in Locations.LOCATION_TABLE.items()}\n',
                     "location_name_to_id = {n: d.code for n, d in Locations.LOCATION_TABLE.items() if d.kind not in ('checkpoint','capsule')}\n")
        needle='        validate_for_generation(self.options)\n'
        text=replace(text,needle,"        if any(int(getattr(self.options,n)) for n in ('checkpoint_checks','checkpoint_unlocks','checkpoint_check_lock','wisp_capsules')):\n            raise ValueError('Checkpoint and capsule checks are not available in this release.')\n"+needle)
        text=replace(text,"'options': self.options.as_dict(*OPTION_NAMES)}\n",
                     "'options': {**self.options.as_dict(*[n for n in OPTION_NAMES if n in SonicColoursOptions.type_hints]), 'checkpoint_checks': 0, 'checkpoint_unlocks': 0, 'checkpoint_check_lock': 0}}\n")
        return text.encode()
    if name=='client/runtime.py':
        text=replace(content.decode(),'from ..Options import SonicColoursOptions, OPTION_NAMES\n',
                     'from ..Options import SonicColoursOptions, OPTION_NAMES, CheckpointChecks, CheckpointUnlocks, CheckpointCheckLock\n')
        text=replace(text,'cls = SonicColoursOptions.type_hints[name]\n',
                     "cls = {**SonicColoursOptions.type_hints, 'checkpoint_checks': CheckpointChecks, 'checkpoint_unlocks': CheckpointUnlocks, 'checkpoint_check_lock': CheckpointCheckLock}[name]\n")
        text=replace(text,'    resolved = {}\n',
                     "    if any(options[n] for n in ('checkpoint_checks','checkpoint_unlocks','checkpoint_check_lock')):\n        raise ValueError('Experimental checkpoint seeds require the development APWorld.')\n    resolved = {}\n")
        return text.encode()
    if name=='client/native_dol.py':
        text=replace(content.decode(),'    include_score_reset=bool(include_score_reset and include_physical_restore)\n',
                     "    if checkpoints or checkpoint_check_lock:\n        raise ValueError('Experimental checkpoint hooks are not available in the public build.')\n    include_score_reset=bool(include_score_reset and include_physical_restore)\n")
        text=replace(text,'for checkpoint,lock in ((False,False),(True,False),(True,True)):\n',
                     'for checkpoint,lock in ((False,False),):\n',expected=3)
        block=("    for lock in (False,True):\n"
               "        for fps,luma in ((False,False),(False,True),(True,False),(True,True)):\n"
               "            candidate=plan(include_sixty_fps=fps,include_luma_colors=luma,checkpoints=True,checkpoint_check_lock=lock)\n"
               "            if candidate[2].hex()==digest:return candidate\n")
        return replace(text,block,'').encode()
    if name=='client/client.py':
        tree=ast.parse(content);lines=content.decode().splitlines(keepends=True)
        commands=required_class(tree,'SonicCommands',name)
        methods=[]
        for command in ('_cmd_give','_cmd_remove'):
            matches=[node for node in commands.body if isinstance(node,ast.FunctionDef) and node.name==command]
            if len(matches)!=1:
                raise PublicBuildError(f'{name}: expected exactly one {command} method, found {len(matches)}')
            methods.extend(matches)
        for node in sorted(methods,key=lambda node:node.lineno,reverse=True):
            start=min([node.lineno]+[decorator.lineno for decorator in node.decorator_list])-1
            del lines[start:node.end_lineno]
        return ''.join(lines).encode()
    if name=='Options.py':
        text=content.decode()
        for cls in ('CheckpointChecks','CheckpointCheckLock','CheckpointUnlocks'):
            node=required_class(ast.parse(text),cls,name)
            lines=text.splitlines(keepends=True);lines.insert(node.end_lineno,'    visibility = Visibility.none\n');text=''.join(lines)
        for field in ('checkpoint_checks: CheckpointChecks','checkpoint_unlocks: CheckpointUnlocks','checkpoint_check_lock: CheckpointCheckLock'):
            text=replace(text,'    '+field+'\n','')
        text=replace(text,'OPTION_NAMES = tuple(SonicColoursOptions.__annotations__)\n',
                     "SonicColoursOptions.checkpoint_checks = 0\nSonicColoursOptions.checkpoint_unlocks = 0\nSonicColoursOptions.checkpoint_check_lock = 0\n\nOPTION_NAMES = tuple(SonicColoursOptions.__annotations__) + ('checkpoint_checks','checkpoint_unlocks','checkpoint_check_lock')\n")
        text=replace(text,"    OptionGroup('Checkpoints', [CheckpointChecks, CheckpointUnlocks, CheckpointCheckLock]),\n",'')
        return text.encode()
    if name.startswith('examples/'):
        text=content.decode()
        for field in ('checkpoint_checks','checkpoint_unlocks','checkpoint_check_lock'):
            text=required_sub(text,rf'(?ms)^  {field}:.*?(?=^  [a-z_]+:|\Z)','',name)
        text=replace(text,"  # Checkpoints use their stage's Clear requirements.\n",'')
        return text.encode()
    if name.startswith('docs/'):
        text=required_sub(content.decode(),r'(?ms)^###? Checkpoints\b.*?(?=^## |\Z)','',name,
                          expected=1 if name=='docs/sonic_colours.md' else 0)
        return text.encode()
    return content


def build(destination, public_release=False):
    root = Path(__file__).resolve().parent
    destination = Path(destination).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix('.tmp')
    contents = {}
    try:
        with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(root.rglob('*')):
                relative = path.relative_to(root)
                if not path.is_file() or not release_file(relative):
                    continue
                content = path.read_bytes()
                if public_release:content=public_content(relative,content)
                if path.suffix == '.py':
                    ast.parse(content, filename=str(relative))
                if relative.as_posix() == 'archipelago.json':
                    content = json.dumps({**json.loads(content), 'version': 2, 'compatible_version': 2}).encode()
                info = zipfile.ZipInfo(f'sonic_colours_wii/{relative.as_posix()}', (2026, 10, 9, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                archive.writestr(info, content)
                contents[relative.as_posix()] = hashlib.sha256(content).hexdigest()
            if public_release and PUBLIC_SOURCES-contents.keys():
                missing=', '.join(sorted(PUBLIC_SOURCES-contents.keys()))
                raise PublicBuildError('Public build is missing required sources: '+missing)
            # Source has two maintained guides. Stock WebHost requires this
            # third filename for /games/Sonic Colours (Wii)/info/en.
            overview=(root/'docs/sonic_colours.md').read_bytes()
            if public_release:overview=public_content(Path('docs/sonic_colours.md'),overview)
            alias='docs/'+WEB_GAME_INFO
            info=zipfile.ZipInfo('sonic_colours_wii/'+alias,(2026,10,9,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o644<<16
            archive.writestr(info,overview)
            contents[alias]=hashlib.sha256(overview).hexdigest()
            # Include provenance in the artifact itself. Dirty builds are explicit
            # and receive a content ID; HEAD alone must never imply identical code.
            try:
                commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root,
                                                 text=True, stderr=subprocess.DEVNULL).strip()
                dirty = bool(subprocess.check_output(['git', 'status', '--porcelain', '--', '.'],
                                                     cwd=root, text=True, stderr=subprocess.DEVNULL).strip())
            except (OSError, subprocess.CalledProcessError):
                commit, dirty = None, None
            manifest = {'commit': commit, 'dirty': dirty, 'files': contents,
                        'build_id': hashlib.sha256(json.dumps(contents, sort_keys=True).encode()).hexdigest()}
            info = zipfile.ZipInfo('sonic_colours_wii/build_manifest.json', (2026, 10, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, json.dumps(manifest, sort_keys=True))
        with zipfile.ZipFile(temporary) as archive:
            if archive.testzip():
                raise ValueError('archive integrity failure')
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[2] /
                        'build/apworlds/sonic_colours_wii.apworld')
    parser.add_argument('--public-release',action='store_true')
    args = parser.parse_args()
    path = build(args.output,args.public_release)
    print(f'{path}\nSHA256: {hashlib.sha256(path.read_bytes()).hexdigest()}')
