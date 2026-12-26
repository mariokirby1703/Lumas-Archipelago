"""Generate ordinary entry trampolines, plus three documented pickup/event hooks."""
import json


def generate(root):
    rows = json.loads((root / "game_patch/hooks.json").read_text())
    asm = [".text", "#ifndef __MWERKS__"]
    asm += [f".set r{i},{i}" for i in range(32)]
    asm += [f".set f{i},{i}" for i in range(9)]
    asm += ["#endif", ".extern APGate", ".extern APPickupLocked", ".extern APStarCoin"]
    hooks = []
    symbols = {}

    def save():
        # 16-byte aligned, space for the ABI linkage/argument area and volatile FPR/GPRs.
        return (["stwu r1,-160(r1)", "mflr r0", "stw r0,164(r1)"]
                + [f"stw r{i},{24 + (i - 3) * 4}(r1)" for i in range(3, 11)]
                + [f"stfd f{i},{64 + (i - 1) * 8}(r1)" for i in range(1, 9)])

    def restore():
        return ([f"lfd f{i},{64 + (i - 1) * 8}(r1)" for i in range(1, 9)]
                + [f"lwz r{i},{24 + (i - 3) * 4}(r1)" for i in range(3, 11)]
                + ["lwz r0,164(r1)", "mtlr r0", "addi r1,r1,160"])

    def hook(name, address, target):
        hooks.append(dict(name="AP" + name, type="branch_insn", branch_type="b",
                          src_addr_pal=address, target_func=target))

    for row in rows:
        name = "APHook" + row["name"]
        original = int(row["original"], 16)
        # Only non-branch, non-PC-relative load/prologue instructions are displaced.
        if original >> 26 not in (37, 40, 34, 32):
            raise ValueError(f"Unsupported displaced instruction: {row}")
        continuation = name + "Continue"
        symbols[continuation] = row["address"] + 4
        asm += [f".global {name}", f".extern {continuation}", name + ":"] + save()
        asm += ["mr r4,r3", f"li r3,{row['gate']}", "bl APGate", "cmpwi r3,0", f"beq {name}Blocked"]
        if row.get("after"):
            asm += [f"lwz r{i},{24 + (i - 3) * 4}(r1)" for i in range(3, 11)]
            asm += [f"bl {name}Original"]
            asm += [f"lwz r{i},{24 + (i - 3) * 4}(r1)" for i in range(3, 11)]
            asm += [f".extern {row['after']}", f"bl {row['after']}"] + restore() + ["blr"]
            asm += [name + "Original:", f".long 0x{original:08x}", f"b {continuation}", name + "Blocked:"]
        else:
            if row.get('before'):
                asm += [f'lwz r{i},{24+(i-3)*4}(r1)' for i in range(3,11)]
                asm += [f".extern {row['before']}", f"bl {row['before']}"]
            asm += restore() + [f".long 0x{original:08x}", f"b {continuation}", name + "Blocked:"]
        blocked = (["li r0,0", "stb r0,0(r5)", "mr r3,r4"] if row.get("blocked") == "current_powerup" else ["li r3,0"])
        asm += restore() + blocked + ["blr"]
        hook(row["name"], row["address"], name)

    # Tile-info returns a 64-bit type/kind pair in r3/r4. Preserve that pair and
    # all input registers while adding locked foreground collision.
    symbols['APTileInfoContinue'] = 0x80077654
    asm += ['.global APHookHiddenWalls', '.extern APTileInfoContinue', '.extern APHiddenWallTile', 'APHookHiddenWalls:'] + save()
    asm += ['bl APTileInfoOriginal', 'mr r7,r3', 'mr r8,r4']
    asm += [f'lwz r{i},{24+(i-3)*4}(r1)' for i in range(3,7)]
    asm += ['bl APHiddenWallTile', 'stw r3,24(r1)', 'stw r4,28(r1)'] + restore() + ['blr']
    asm += ['.global APTileInfoOriginal', 'APTileInfoOriginal:', 'stwu r1,-48(r1)', 'b APTileInfoContinue']
    hook('HiddenWalls', 0x80077650, 'APHookHiddenWalls')

    # Native red-ring contact has just returned its hit-test result. Reject a
    # locked ring before sound/state/event changes; permanent event rings never
    # reach the timed-event routine or the eighth-red-coin branch.
    symbols['APRingTouchContinue'] = 0x80A9321C
    asm += ['.global APHookRingTouch', '.extern APRingTouchContinue', '.extern APRedRingTouch', 'APHookRingTouch:'] + save()
    asm += ['lwz r3,24(r1)', 'cmpwi r3,0', 'beq APRingTouchDone', 'mr r3,r27', 'bl APRedRingTouch', 'stw r3,24(r1)', 'APRingTouchDone:']
    asm += restore() + ['cmpwi r3,0', 'b APRingTouchContinue']
    hook('RingTouch', 0x80A93218, 'APHookRingTouch')

    # Capture the requested zone's entry ID before the native music-byte load.
    # Do not use the player's previous zone during a transition, or clobber r0
    # containing the native caller's pending LR restore.
    symbols['APMusicZoneContinue']=0x8008E5DC
    asm += ['.global APHookMusicZone', '.extern APMusicZoneContinue', 'APHookMusicZone:',
            'mr r4,r3', 'lbz r3,22(r3)', 'b APMusicZoneContinue']
    hook('MusicZone',0x8008E5D8,'APHookMusicZone')

    asm += ['.global APHookStableScroll', '.extern APApplyTrapCamera', '.extern AutoScrollInjector', 'APHookStableScroll:'] + save()
    asm += ['bl APApplyTrapCamera', 'cmpwi r3,0', 'beq APStableScrollNative']
    asm += restore() + ['blr', 'APStableScrollNative:'] + restore() + ['b AutoScrollInjector']

    # Native calcScroll receives BG, player-position reference and camera index.
    # Keep the substituted vector alive on our stack across the original call.
    symbols['APNativeScrollContinue'] = 0x8007A6C4
    asm += ['.global APHookTrapScroll', '.extern APNativeScrollContinue', '.extern APTrapScrollTarget', 'APHookTrapScroll:'] + save()
    asm += ['addi r5,r1,136', 'bl APTrapScrollTarget', 'cmpwi r3,0', 'beq APTrapScrollFallback']
    asm += [f'lwz r{i},{24+(i-3)*4}(r1)' for i in range(3,11)]
    asm += ['addi r4,r1,136', 'bl APTrapScrollOriginal', 'bl APApplyTrapCamera'] + restore() + ['blr']
    asm += ['APTrapScrollFallback:'] + restore() + ['stwu r1,-176(r1)', 'b APNativeScrollContinue']
    asm += ['.global APTrapScrollOriginal', 'APTrapScrollOriginal:', 'stwu r1,-176(r1)', 'b APNativeScrollContinue']
    hook('TrapScroll', 0x8007A6C0, 'APHookTrapScroll')

    # setDamage2 receives player, source actor and damage kind in r3-r5. Intercept
    # only a successful Extra Hit; preserve native checks and return otherwise.
    symbols['APHitContinue'] = 0x801463E4
    asm += ['.global APHookExtraHit', '.extern APHitContinue', '.extern APInterceptHit',
            'APHookExtraHit:'] + save()
    asm += ['bl APInterceptHit', 'cmpwi r3,0', 'bne APHitAbsorbed']
    asm += restore() + ['stwu r1,-32(r1)', 'b APHitContinue', 'APHitAbsorbed:']
    asm += restore() + ['li r3,1', 'blr']
    hook('ExtraHit', 0x801463E0, 'APHookExtraHit')

    # This five-instruction setter only stores player into the engine's three-coin array.
    # Its data symbol is mapped separately for each disc variant.
    hook("StarCoin", 0x801020E0, "APStarCoin")

    # Native pause-menu exit eligibility: bypass only the completed-course test.
    hooks.append(dict(name='APDamagePowerdown', type='branch_insn', branch_type='bl',
                      src_addr_pal=0x8014663C, target_func='APDamagePowerdown'))
    for name, address in (('Fire', 0x80A2BF20), ('Ice', 0x80A2BF58),
                          ('Propeller', 0x80A2BF90), ('Penguin', 0x80A2BFC8)):
        hooks.append(dict(name='APProgressiveBlock' + name, type='branch_insn', branch_type='bl',
                          src_addr_pal=address, target_func='APBlock' + name + 'Stage'))

    # Keep normal pause/demo/transition safety checks and the native exit path.
    hooks.append(dict(name="APExitCourseAnytime", type="patch", addr_pal=0x800B4EA8, data="38600301"))

    # Item pickup: before the star branch and before all transformation branches.
    # Locked powerups use the very same duplicate score/sound/delete tail as native duplicates.
    symbols.update(APPickupContinue=0x80A28404, APPickupDuplicate=0x80A28604)
    asm += [".global APHookPowerupPickup", ".extern APPickupContinue", ".extern APPickupDuplicate", "APHookPowerupPickup:"] + save()
    asm += ["mr r3,r31", "bl APPickupLocked", "cmpwi r3,0", "bne APPickupIsLocked"]
    asm += restore() + ["lhz r3,0xDCA(r31)", "b APPickupContinue", "APPickupIsLocked:"]
    asm += restore() + ["li r29,2", "li r28,0", "b APPickupDuplicate"]
    hook("PowerupPickup", 0x80A28400, "APHookPowerupPickup")

    # The eighth red coin branch, before the native counter is reset.
    symbols["APRedCoinContinue"] = 0x80A9401C
    asm += [".global APHookRedCoin", ".extern APRedCoinContinue", "APHookRedCoin:"] + save()
    asm += ["mr r4,r29", "li r3,105", "bl APGate"] + restore()
    asm += ["li r4,0", "b APRedCoinContinue"]
    hook("RedCoinComplete", 0x80A94018, "APHookRedCoin")

    # Only the flutter input call is replaced, keeping Yoshi's normal jump untouched.
    hooks.append(dict(name="APYoshiFlutter", type="branch_insn", branch_type="bl",
                      src_addr_pal=0x8014D2A0, target_func="APFlutterInput"))
    asm += [".global APFlutterInput", "APFlutterInput:"] + save()
    asm += ["mr r4,r3", "li r3,103", "bl APGate", "cmpwi r3,0", "beq APFlutterBlocked"]
    asm += restore() + ["lhz r0,4(r3)", "andi. r3,r0,0x100", "blr", "APFlutterBlocked:"]
    asm += restore() + ["li r3,0", "blr"]
    return "\n".join(asm) + "\n", hooks, symbols


def location_header(root):
    levels = json.loads((root / "data/level_catalogue.json").read_text(encoding="utf-8"))
    rings = json.loads((root / "data/red_rings.json").read_text())
    secret_courses = {(p['world'], p['level']) for p in json.loads((root / 'data/flagpoles.json').read_text()) if 'secret_index' in p}
    levels = [row for row in levels if row["level_slot"] < 42]
    text = "struct APLevel { int world, level, flags, house; };\nstatic const APLevel apLevels[] = {\n"
    text += "".join("{%d,%d,%d,%d},\n" % (r["world_slot"], r["level_slot"],
        r["flags"] | (32 if (r['world_slot'], r['level_slot']) in secret_courses else 0), (1 if r["display_level"] == 38 else 2 if r["display_level"] == 36 else 0)) for r in levels)
    text += f"}};\n#define AP_LEVEL_COUNT {len(levels)}\n"
    text += "struct APRing { int world, level, area, x, y, set, index, event; };\nstatic const APRing apRings[] = {\n"
    text += "".join("{%d,%d,%d,%d,%d,%d,%d,%d},\n" % tuple(r[k] for k in ("world", "level", "area", "x", "y", "set", "index", "event")) for r in rings)
    bowser = next(row for row in levels if row["display_world"] == 8 and row["name"] == "Bowser's Keep")
    w, level = bowser["world_slot"], bowser["level_slot"]
    return (text + f"}};\n#define AP_RING_COUNT {len(rings)}\n"
            + f"#define AP_BOWSER_WORLD {w}\n#define AP_BOWSER_LEVEL {level}\n"
            + f"#define AP_BOWSER_CLEAR_INDEX {(w * 42 + level) * 64 + 3}\n")


def expansion_header(root):
    points = json.loads((root / "data/checkpoints.json").read_text())
    maps = json.loads((root / "data/map_catalogue.json").read_text(encoding="utf-8"))
    extra = json.loads((root / 'data/extended_hub.json').read_text())
    paths = maps['paths'] + extra
    text = "struct APCheckpoint { int world, level, area, x, y, index; };\nstatic const APCheckpoint apCheckpoints[] = {\n"
    text += "".join("{%d,%d,%d,%d,%d,%d},\n" % tuple(p[k] for k in ("world", "level", "area", "x", "y", "index")) for p in points)
    text += f"}};\n#define AP_CHECKPOINT_COUNT {len(points)}\n"
    text += "struct APPathRule { int map, path, bit; };\nstatic const APPathRule apPathRules[] = {\n"
    text += "".join("{%d,%d,%d},\n" % (p["map"], p["path"], p["bit"]) for p in paths)
    regular = json.loads((root / 'data/legacy_regular_paths.json').read_text(encoding='utf-8'))
    text += f"}};\n#define AP_PATH_RULE_COUNT {len(paths)}\n#define AP_PATH_RIGHT_COUNT {max(324, len(maps['rights']) + len(regular))}\n"
    text += 'static const APPathRule apRegularPathRules[] = {\n'
    rules = [(row['map'], path, len(maps['rights']) + i) for i, row in enumerate(regular) for path in row['paths']]
    text += ''.join('{%d,%d,%d},\n' % rule for rule in rules)
    text += f'}};\n#define AP_REGULAR_PATH_RULE_COUNT {len(rules)}\n'
    clear_rules = json.loads((root / 'data/regular_path_rules.json').read_text())
    expressions, offsets, conditions = [], {}, []
    def encode(expr):
        if 'bit' in expr:return [expr['bit']]
        return [(0x8000 if expr['kind']=='and' else 0x4000) | len(expr['terms'])] + [v for term in expr['terms'] for v in encode(term)]
    for row in clear_rules:
        values=tuple(encode(row['expression']))
        if values not in offsets:
            offsets[values]=len(expressions);expressions.extend(values)
        conditions.extend((row['map'],path,offsets[values]) for path in row['paths'])
    bonus_rules=[]
    for row in json.loads((root/'data/bonus_path_rules.json').read_text()):
        values=tuple(encode(row['expression']))
        if values not in offsets:
            offsets[values]=len(expressions);expressions.extend(values)
        bonus_rules.extend((row['map'],path,offsets[values]) for path in row['paths'])
    text += 'static const unsigned short apClearExpressions[] = {' + ','.join(map(str,expressions)) + '};\n'
    text += 'static const APPathRule apClearPathRules[] = {\n' + ''.join('{%d,%d,%d},\n'%r for r in conditions)
    text += f'}};\n#define AP_CLEAR_PATH_RULE_COUNT {len(conditions)}\n'
    routes = json.loads((root/'data/regular_paths.json').read_text())
    bonus_bits = {17, *(len(maps['rights'])+i for i,r in enumerate(routes) if tuple(r['source']) in ((9,4),(9,9),(9,14)))}
    text += 'static const int apBonusPathBits[] = {'+','.join(map(str,sorted(bonus_bits)))+'};\n'
    text += f'#define AP_BONUS_PATH_BIT_COUNT {len(bonus_bits)}\n'
    text += 'static const APPathRule apBonusPathRules[] = {\n'+''.join('{%d,%d,%d},\n'%r for r in bonus_rules)
    text += f'}};\n#define AP_BONUS_PATH_RULE_COUNT {len(bonus_rules)}\n'

    text += 'struct APOpenRoute { int map, path; unsigned int low, high; };\nstatic const APOpenRoute apOpenRoutes[] = {\n'
    text += ''.join('{%d,%d,%dU,%dU},\n' % (p['map'],p['path'],p['mask']&0xffffffff,p['mask']>>32) for p in maps['open_routes'])
    text += f'}};\n#define AP_OPEN_ROUTE_COUNT {len(maps["open_routes"])}\n'
    dependencies=json.loads((root/'data/open_dependencies.json').read_text())
    terms=[mask for row in dependencies for mask in row['terms']]
    text += 'struct APOpenTerm { unsigned int low,high; };\nstatic const APOpenTerm apOpenTerms[] = {\n'
    text += ''.join('{%dU,%dU},\n'%(mask&0xffffffff,mask>>32) for mask in terms)+'};\n'
    text += 'struct APOpenDependency { int map,path,first,count; };\nstatic const APOpenDependency apOpenDependencies[] = {\n'
    offset=0
    for row in dependencies:
        text += '{%d,%d,%d,%d},\n'%(row['map'],row['path'],offset,len(row['terms']))
        offset+=len(row['terms'])
    text += f'}};\n#define AP_OPEN_DEPENDENCY_COUNT {len(dependencies)}\n'
    text += "struct APBlueRoute { int map, path, world, level, bit; };\nstatic const APBlueRoute apBlueRoutes[] = {\n"
    text += "".join("{%d,%d,%d,%d,%d},\n" % tuple(p[k] for k in ('map','path','world','level','bit')) for p in maps['blue_routes'])
    text += f"}};\n#define AP_BLUE_ROUTE_COUNT {len(maps['blue_routes'])}\n"
    free_blue = [r for r in extra if r['map'] != 13]
    text += 'static const APPathRule apExtraBlueRoutes[] = {\n' + ''.join('{%d,%d,%d},\n'%(r['map'],r['path'],r['bit']) for r in free_blue)
    text += f'}};\n#define AP_EXTRA_BLUE_ROUTE_COUNT {len(free_blue)}\n'
    flags = json.loads((root / 'data/flagpoles.json').read_text())
    roulette = json.loads((root / 'data/roulette_blocks.json').read_text())
    text += 'struct APRoulette { int world, level, area, x, y, index; };\nstatic const APRoulette apRoulettes[] = {\n'
    text += ''.join('{%d,%d,%d,%d,%d,%d},\n' % tuple(p[k] for k in ('world','level','area','x','y','index')) for p in roulette)
    text += f'}};\n#define AP_ROULETTE_COUNT {len(roulette)}\n'
    text += "struct APFlagpole { int world, level, index, legacy, area, x; };\nstatic const APFlagpole apFlagpoles[] = {\n"
    poles = [(r, p) for r in flags for p in r['poles']]
    text += ''.join('{%d,%d,%d,%d,%d,%d},\n' % (r['world'], r['level'],
        r.get('secret_index', r['index']) if p['secret'] else r['index'], r['index'], p['area'], p['x']) for r, p in poles)
    return text + f"}};\n#define AP_FLAGPOLE_COUNT {len(poles)}\n"
