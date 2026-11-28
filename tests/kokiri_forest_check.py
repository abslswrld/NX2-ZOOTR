"""Kokiri Forest closed out (phase 2, part 4): every spot, the exit setting, the cutscenes.

    python tests/kokiri_forest_check.py "<romfs>"

What it checks:
- **The exit setting (decision 14; decision 53: "open" is the exit and Mido).** From the game's files: the
  wall at the bridge to Hyrule Field and the wall by Mido are there while KokiriForest_Npc_Kokiri_007_Child_Blocker_00
  and KokiriForest_Npc_Kokiri_Mido_Child_Blocker hold, both true on a new file; the bridge Kokiri's flow sets
  his false and his schedule goes by it (IsReverseCondition); Mido's flow sets his false, his area of blocking
  reactions is deleted by it, and his place goes by the quest step Meet_DekuTree_IsAfter_Step02_Exp. A build
  with --fix open_forest: a new file starts with both flags false, Mido's schedule after that step (its talk)
  is his default, and nothing else of his schedule changed. The logic's open_forest opens both ways.
- **The cutscenes (decision 48).** The cutscene list has 43 scenes for Kokiri Forest (22 story scenes); only
  the opening has the "no skip" setting, and --fix skippable_opening removes it.
- **Every spot (decision 27: "a build script for every spot").** One build puts an item on all 112 item checks
  of the Kokiri Forest map (its 4 gossip stones give no item; the 4 adult corner rocks of the circle are never
  used, CLAUDE.md), and each is read back from the mod folder: a chest holds its item, a rock, bush or pot drops
  the one-time version of its item, a Gold Skulltula its token-built version, a loose item is the item's
  ground version, a shelf sells a shop version of the item, the two gifts' flows give it and the scrub sells
  it. Unique items are never on two checks; loose rupees and Pieces of Heart repeat, as in the game.
  Every new actor has its pack and table row, every file its size entry.

Only reads the game; builds go to a temporary folder that is removed again.
"""
import collections
import contextlib
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import build_mod  # noqa: E402
import dungeon_items  # noqa: E402
import dungeon_keys  # noqa: E402
import ground_items  # noqa: E402
import once_items  # noqa: E402
import shop_items  # noqa: E402
import start_state  # noqa: E402
import turn_items  # noqa: E402
from formats import zstd, byml, sarc, evfl, restbl, ainb  # noqa: E402
from logic.world import World  # noqa: E402

AREA = 'KokiriForest'
CORNERS = tuple('KF_CIRCLE_ADULT_ROCK_%02d' % n for n in (3, 6, 9, 12))   # never used (CLAUDE.md)
FIXES = ['--fix', 'kokiri_shop_full_stock', '--fix', 'kokiri_circle_after_dungeons']
FT = 'ForestTemple'
# check -> item. Chests, Gold Skulltulas, gifts, the scrub and the 16 shelves (at most one level of a family in
# the shop, decision 51; nothing the shop's buy code refuses) get fixed items
FIXED = {
    'KF_KOKIRI_SWORD_CHEST': 'Item_Hookshot', 'KF_MIDO_CHEST_01': 'Item_Hammer', 'KF_MIDO_CHEST_02': 'Item_HoverBoot',
    'KF_MIDO_CHEST_03': 'Item_HeavyBoot', 'KF_MIDO_CHEST_04': 'Item_Shield_Mirror',
    'KF_STORMS_GROTTO_CHEST': 'Item_Melody_ZeldaLullaby', 'LW_BRIDGE_CHEST': 'Item_Melody_EponaSong',
    'KF_BEAN_PATCH_GS': 'Item_DinFire', 'KF_HOUSE_OF_TWINS_GS': 'Item_FaroreWind',
    'KF_KNOW_IT_ALL_HOUSE_GS': 'Item_NayruLove',
    'KF_CIRCLE_KOKIRI_GIFT': 'Item_GlassTruth', 'LW_SARIA_GIFT': 'Item_Boomerang', 'LW_NEAR_BRIDGE_SCRUB': 'Item_Bottle',
    'KF_KOKIRI_CHILD_SHOP_01': 'Item_Scale_Silver', 'KF_KOKIRI_CHILD_SHOP_02': 'Item_Range_Bow',
    'KF_KOKIRI_CHILD_SHOP_03': 'Item_BombBag_Small', 'KF_KOKIRI_CHILD_SHOP_04': 'Item_Token_Gerudo',
    'KF_KOKIRI_CHILD_SHOP_05': 'Item_FairyBless_MP', 'KF_KOKIRI_CHILD_SHOP_06': 'Item_Stone_Fire',
    'KF_KOKIRI_CHILD_SHOP_07': 'Item_Stone_Water', 'KF_KOKIRI_CHILD_SHOP_08': 'Item_Medal_Fire',
    'KF_KOKIRI_ADULT_SHOP_01': 'Item_Medal_Water', 'KF_KOKIRI_ADULT_SHOP_02': 'Item_Arrow_Fire',
    'KF_KOKIRI_ADULT_SHOP_03': 'Item_Arrow_Ice', 'KF_KOKIRI_ADULT_SHOP_04': 'Item_Dungeon_SmallKey@' + FT,
    'KF_KOKIRI_ADULT_SHOP_05': 'Item_Dungeon_Map@' + FT, 'KF_KOKIRI_ADULT_SHOP_06': 'Item_Dungeon_Compass@' + FT,
    'KF_KOKIRI_ADULT_SHOP_07': 'Item_Dungeon_BossKey@' + FT, 'KF_KOKIRI_ADULT_SHOP_08': 'Item_Gauntlet_Goron',
}
# the rocks, bushes, pots and loose items, in the order of their check IDs: these first, one each ...
UNIQUE = ['Item_Stone_Forest', 'Item_Medal_Light', 'Item_Medal_Forest', 'Item_Medal_Shadow', 'Item_Medal_Spirit',
          'Item_AgonyStone', 'Item_Wallet_Medium', 'Item_Bottle_Letter', 'Item_Range_SlingShot',
          'Item_StickBag_Medium', 'Item_NutBag_Medium', 'Item_Sword_Kokiri', 'Item_BombchuBundle_Small',
          'Item_FairyBless_DefenseDouble', 'Item_Arrow_Light', 'Item_MagicBean', 'Item_Ocarina_Fairy',
          'Item_Melody_TimeSong', 'Item_Melody_StormSong', 'Item_Melody_SunSong', 'Item_Melody_SariaSong',
          'Item_Melody_ForestMinuet', 'Item_Melody_FireBolero', 'Item_Melody_WaterSerenade',
          'Item_Melody_SpiritRequiem', 'Item_Melody_ShadowNocturne', 'Item_Melody_LightPrelude',
          'Obj_Shield_Hylian', 'Obj_Shield_Deku', 'Obj_Heart_Container']
UNIQUE += ['Item_Dungeon_SmallKey@' + d for d in ('FireTemple', 'WaterTemple', 'ShadowTemple', 'SpiritTemple',
                                                  'BottomOfTheWell', 'GerudoTrainingGround')]
for _d in ('FireTemple', 'WaterTemple', 'ShadowTemple', 'SpiritTemple'):
    UNIQUE += ['Item_Dungeon_BossKey@' + _d, 'Item_Dungeon_Map@' + _d, 'Item_Dungeon_Compass@' + _d]
# ... then these in turn (the game has many of each)
REPEAT = ['Obj_Heart_Piece', 'Obj_Rupee_Gold', 'Obj_Rupee_Purple', 'Obj_Rupee_Red', 'Obj_Rupee_Blue']

# the exit setting (tools/build_mod.py: OPEN_FOREST_FLAGS, mido_moved_aside)
GAME_DATA = 'GameData/GameDataList.Product.110.byml'
CHILD_DYNAMIC = 'Banc/KokiriForest/KokiriForest_Child_Dynamic.bcett.byml'
WALL = 'FldObj_AirWall_Player_GenerateNavMesh'
BRIDGE_FLAG, MIDO_FLAG = (f for f, _ in build_mod.OPEN_FOREST_FLAGS)
BRIDGE_FLOW, MIDO_FLOW = 'Event/EventFlow/Npc_Kokiri_007_Child.bfevfl', 'Event/EventFlow/Npc_Kokiri_Mido_Child.bfevfl'
BRIDGE_SCHEDULE = 'Component/AIScheduleParam/Npc_Kokiri_007_Child.game__component__AIScheduleParam.bgyml'
MIDO_AREA_LOGIC = 'Logic/KokiriForest_Child_Level_All_02_35ae.logic.module.ainb'
START = 'Sequence/SetPouchAndStatusForGameStart.module.ainb'

# the cutscenes
OPENING = 'Dm_Kokiri_0000'


def check(name, ok, detail=''):
    print('%-104s %s' % (name, 'OK' if ok else 'FAILED %s' % (detail,)))
    return ok


def dyn(actor):
    return dict(actor.get('Dynamic') or {})


def plan_items(kinds):
    """check -> item for every item check of the area"""
    plan = dict(FIXED)
    rest = sorted(c for c in kinds if c not in FIXED)
    u = list(UNIQUE)
    for i, c in enumerate(rest):
        plan[c] = u.pop(0) if u else REPEAT[i % len(REPEAT)]
    return plan


def flow_sets(fc, flag, value):
    return [e for e in fc.events if e.type == 'action' and isinstance(e.params, dict)
            and fc.actors[e.actor].actions[e.action] == 'EventTriggerSetGameDataBool'
            and e.params.get('GameDataName') == flag and e.params.get('Value') == value]


def main(romfs):
    d = zstd.Dictionaries.from_pack(open(os.path.join(romfs, 'Pack', 'ZsDic.pack.zs'), 'rb').read())

    def plain(path, root=romfs):
        p = os.path.join(root, *path.split('/'))
        if os.path.exists(p):
            return open(p, 'rb').read()
        return zstd.decompress(open(p + '.zs', 'rb').read(), d) if os.path.exists(p + '.zs') else None

    good = True
    w = World()

    # ================================================================== the exit setting
    gd = start_state.GameData(plain(GAME_DATA))
    defaults = {f: (gd.find(f) or (None, {}))[1].get('DefaultValue') for f in (BRIDGE_FLAG, MIDO_FLAG)}
    walls = [a for a in byml.loads(plain(CHILD_DYNAMIC)).root['Actors'] if a['Gyaml'] == WALL
             and (a.get('Presence') or {}).get('FlagName') in (BRIDGE_FLAG, MIDO_FLAG)]
    good &= check('the bridge to Hyrule Field and the way past Mido each have a wall (%s) that is there while its '
                  'flag holds; both flags are true on a new file' % WALL,
                  sorted(a['Presence']['FlagName'] for a in walls) == sorted((BRIDGE_FLAG, MIDO_FLAG))
                  and all(not a['Presence'].get('IsNegation') for a in walls)
                  and defaults == {BRIDGE_FLAG: True, MIDO_FLAG: True}, (defaults, len(walls)))
    bridge = evfl.loads(plain(BRIDGE_FLOW)).flowchart
    mido = evfl.loads(plain(MIDO_FLOW)).flowchart
    sched = byml.loads(plain(BRIDGE_SCHEDULE)).root
    stepped = [c for c in sched['ConditionalSchedule'] if c.get('ConditionFlag') == BRIDGE_FLAG]
    good &= check('  the bridge Kokiri\'s flow sets his flag false (after the Deku Tree), and his schedule has a part '
                  'for it being false (IsReverseCondition): where he stands once he stepped aside',
                  len(flow_sets(bridge, BRIDGE_FLAG, False)) == 1 and len(stepped) == 1
                  and stepped[0].get('IsReverseCondition') is True)
    area = ainb.Ainb.read(plain(MIDO_AREA_LOGIC))
    reads = [i for i, n in enumerate(area.nodes) if n.name == 'HoldGameDataGetBoolSimple'
             and n.inputs['string'] and n.inputs['string'][0].value == MIDO_FLAG]
    good &= check('  Mido\'s flow sets his flag false (sword and shield shown), his area of blocking reactions (%s) '
                  'reads it; his place goes by the quest step %s'
                  % (MIDO_AREA_LOGIC.split('/')[-1], build_mod.MIDO_AFTER_FLAG),
                  len(flow_sets(mido, MIDO_FLAG, False)) >= 1 and len(reads) == 1
                  and any(c.get('ConditionFlag') == build_mod.MIDO_AFTER_FLAG
                          for c in byml.loads(plain(build_mod.MIDO_SCHEDULE)).root['ConditionalSchedule']))
    rules = {r.name: r for r in w.regions.values()}
    good &= check('  the logic\'s open_forest opens both: the way to the Deku Tree and leaving the forest',
                  'open_forest' in rules['KF Main'].exits['KF Outside Deku Tree'][0]
                  and 'open_forest' in json.load(open(os.path.join(ROOT, 'data', 'helpers.json'),
                                                      encoding='utf-8'))['can_leave_forest']['rule'])

    with tempfile.TemporaryDirectory() as tmp:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            build_mod.main(['--romfs', romfs, '--out', tmp, '--name', 'open', '--fix', 'open_forest'])
        folder = os.path.join(tmp, 'open', 'romfs')
        flags = dict(start_state.read(plain(START, folder))[1])
        good &= check('a build with --fix open_forest: a new file starts with both flags false',
                      flags.get(BRIDGE_FLAG) is False and flags.get(MIDO_FLAG) is False, flags)
        game_s = byml.loads(plain(build_mod.MIDO_SCHEDULE)).root
        new_s = byml.loads(plain(build_mod.MIDO_SCHEDULE, folder)).root
        after = [c for c in game_s['ConditionalSchedule'] if c.get('ConditionFlag') == build_mod.MIDO_AFTER_FLAG][0]
        good &= check('  Mido\'s default schedule is his schedule after he let Link pass (its talk only); the rest '
                      'of his schedule is as the game has it',
                      new_s['ConditionalSchedule'] == game_s['ConditionalSchedule']
                      and new_s['DefaultSchedule']['ActionSchedule'] == after['ActionSchedule']
                      and new_s['DefaultSchedule']['EventEntry'] == [e for e in after['EventEntry']
                                                                    if e.get('$type') == build_mod.MIDO_TALK_TYPE]
                      and len(new_s['DefaultSchedule']['EventEntry']) == 1)
        written = sorted(os.path.relpath(os.path.join(dp, f), folder).replace(os.sep, '/')
                         for dp, _, fn in os.walk(folder) for f in fn)
        good &= check('  nothing else is written (%s)' % ', '.join(written),
                      sorted(x[:-3] if x.endswith('.zs') else x for x in written)
                      == sorted([START, build_mod.MIDO_SCHEDULE, build_mod.RESTBL_PATH.replace(os.sep, '/')[:-3]]),
                      written)

    # ================================================================== the cutscenes
    listed = json.load(open(os.path.join(ROOT, 'data', 'cutscenes.json'), encoding='utf-8'))['cutscenes']
    scenes = [c for c in listed if c.get('area') == AREA]
    event_rows = {r['__RowId']: r for r in byml.loads(plain('RSDB/EventSetting.Product.111.rstbl.byml')).root}
    lists = 'Event/EventSetting/EventSettingComponentList'
    files = {fn.split('.')[0]: fn for fn in os.listdir(os.path.join(romfs, *lists.split('/')))}

    def components(name, root=romfs, depth=0):
        fn = files[name]
        path = lists + '/' + (fn[:-3] if fn.endswith('.zs') else fn)
        doc = byml.loads(plain(path, root) or plain(path)).root
        out = components(str(doc['$parent']).split('/')[-1].split('.')[0], root, depth + 1) \
            if doc.get('$parent') and depth < 8 else {}
        out.update(doc.get('Components') or {})
        return out

    def list_of(name):
        return str(event_rows[name]['EventSettingComponentList']).split('/')[-1].split('.')[0]

    no_skip = sorted(c['name'] for c in scenes if 'SkipSetting' in components(list_of(c['name'])))
    classes = collections.Counter(c['class'] for c in scenes)
    good &= check('Kokiri Forest has %d scenes in the cutscene list (%s); only the opening (%s) has the "no skip" '
                  'setting' % (len(scenes), ', '.join('%d %s' % (n, k) for k, n in sorted(classes.items())), OPENING),
                  len(scenes) == 43 and classes['story'] == 22 and no_skip == [OPENING]
                  and sorted(c['name'] for c in scenes if not c['can_skip']) == [OPENING], no_skip)
    with tempfile.TemporaryDirectory() as tmp:
        with contextlib.redirect_stdout(io.StringIO()):
            build_mod.main(['--romfs', romfs, '--out', tmp, '--name', 'skip', '--fix', 'skippable_opening'])
        folder = os.path.join(tmp, 'skip', 'romfs')
        good &= check('  with --fix skippable_opening the opening has it no longer: every scene of Kokiri Forest can be '
                      'skipped', 'SkipSetting' not in components(list_of(OPENING), folder))

    # ================================================================== every spot
    db = json.load(open(os.path.join(ROOT, 'data', 'db', AREA + '.json'), encoding='utf-8'))
    all_kinds = {r['unique_check_id']: r['check_type'] for r in db}
    kinds = {c: k for c, k in all_kinds.items() if k != 'gossip' and c not in CORNERS}
    plan = plan_items(kinds)
    count = {k: sum(1 for v in kinds.values() if v == k) for k in sorted(set(kinds.values()))}
    good &= check('the plan has an item for every item check of the map: %d (%s); not the %d gossip stones, not the '
                  '4 adult corner rocks' % (len(kinds), ', '.join('%d %s' % (n, k) for k, n in count.items()),
                                            sum(1 for k in all_kinds.values() if k == 'gossip')),
                  sorted(plan) == sorted(kinds) and len(kinds) == 112 and not set(CORNERS) & set(plan))
    later = {x for lv in build_mod.FAMILIES.values() for x in lv[1:]}
    unique = [v for v in plan.values() if v not in REPEAT]
    good &= check('  a unique item on two checks never; none that is never placed; of a family only its first level',
                  len(set(unique)) == len(unique) and not set(plan.values()) & set(build_mod.NEVER_GIVEN)
                  and not set(plan.values()) & later)
    places = {}
    for cid in kinds:
        reg, _, loc = build_mod.find_check(w, cid)
        places[cid] = [('Banc/%s/%s' % (scene, fn[:-3]), p['hash'], p)
                       for scene, _, p in w.placements_of(reg, loc) for fn in p['files']]
    maps = sorted({m for v in places.values() for m, _, _ in v})
    with tempfile.TemporaryDirectory() as tmp:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            build_mod.main(['--romfs', romfs, '--out', tmp, '--name', 'every'] + FIXES
                           + ['%s=%s' % x for x in sorted(plan.items())])
        said, folder = out.getvalue(), os.path.join(tmp, 'every', 'romfs')
        files = sorted(os.path.relpath(os.path.join(dp, f), folder).replace(os.sep, '/')
                       for dp, _, fn in os.walk(folder) for f in fn)
        good &= check('one build takes all %d (%d files written, %d maps)' % (len(plan), len(files), len(maps)),
                      all(m + '.zs' in files for m in maps), [m for m in maps if m + '.zs' not in files])
        back = {m: {str(int(a['Hash'])): a for a in byml.loads(plain(m, folder)).root['Actors']} for m in maps}
        info = {str(r['__RowId']): r for r in byml.loads(plain(build_mod.ACTOR_INFO, folder)).root}
        game_info = {str(r['__RowId']) for r in byml.loads(plain(build_mod.ACTOR_INFO)).root}

        def dungeon_version(item, kind):
            base, dungeon = item.split('@')
            if base == dungeon_keys.KEY_ITEM:
                return dungeon_keys.name(dungeon, kind, True)
            return dungeon_items.name(base, dungeon, kind)

        def want(cid, item):
            """what the check's object should name (map placements)"""
            kind = kinds[cid]
            if '@' in item:
                return dungeon_version(item, {'chest': 'chest', 'skulltula': 'token'}.get(kind, 'once'))
            what = ground_items.kind_of(plain, item)
            if item in build_mod.SCRUB_COMPANIONS and kind in build_mod.LONE_WEAPON_KINDS:
                # a first weapon alone: its turning item of one level, which gives its bag; lying loose the
                # plain turning item, dropped by a rock, a bush or a pot the one-time one
                return turn_items.turn_name(item) if kind == 'freestanding' else once_items.once_name(item)
            if kind == 'chest':
                return ground_items.ground_name(item, 'held') if what == 'equipment' else item
            if kind == 'skulltula':
                return ground_items.ground_name(item, 'token')
            if kind in ('pot', 'rock', 'bush'):
                return once_items.plain_name(item) if what in ('item', 'equipment') \
                    else ground_items.ground_name(item, 'token')
            return item if what == 'ground' else ground_items.ground_name(item)        # a loose item

        held, wrong = {}, []
        for cid, item in sorted(plan.items()):
            if kinds[cid] in ('gift', 'scrub', 'shop'):
                continue
            got = []
            for m, h, _ in places[cid]:
                a = back[m].get(h)
                got.append(None if a is None else str(a['Gyaml']) if kinds[cid] == 'freestanding'
                           else dyn(a).get('Drop__DropActor'))
            held[cid] = got[0] if len(set(got)) == 1 else got
            if set(got) != {want(cid, item)}:
                wrong.append((cid, got, want(cid, item)))
        for kind, n in (('chest', 7), ('rock', 33), ('bush', 18), ('pot', 8), ('skulltula', 3),
                        ('freestanding', 24)):
            good &= check('read back, the %d %s%s: each holds what it should, on every placement it has'
                          % (n, kind, 'es' if kind == 'bush' else 's'),
                          sum(1 for c in plan if kinds[c] == kind) == n
                          and not [x for x in wrong if kinds[x[0]] == kind], [x for x in wrong if kinds[x[0]] == kind])

        # the shelves: the shopkeeper's list (in his pack) names a shop version of the item for that shelf
        def goods(keeper):
            pack = sarc.Sarc.read(plain('Pack/Actor/%s.pack' % keeper, folder)).files
            path = [p for p in pack if p.startswith('Component/ShopParam/')][0]
            return [str(e['Actor']).split('/')[-1].split('.')[0] for e in byml.loads(pack[path]).root['GoodsList']]
        lists_of = {'child': goods('Npc_Kokiri_001_Shop_Child'), 'adult': goods('Npc_Kokiri_001_Shop_Adult')}
        bad = []
        for cid, item in sorted(plan.items()):
            if kinds[cid] != 'shop':
                continue
            _, _, loc = build_mod.find_check(w, cid)
            spot = loc['spot'].split('#')[1]
            index = 0 if spot == 'Shop_Heart' else int(spot)
            name = lists_of[loc['age']][index]
            row = info.get(name, {})
            made_of = item.split('@')[0]
            model = (info.get(made_of) or {}).get('ModelProjectName')
            if not (name.startswith(shop_items.PREFIX) and name.endswith('_Once') and row.get('ModelProjectName') == model
                    and ground_items.pack_path(name) + '.zs' in files):
                bad.append((cid, name, row.get('ModelProjectName'), model))
        good &= check('read back, the 16 shelves: the shopkeeper\'s list names, for each, a shop version sold once '
                      'with the item\'s model, written with its pack and row', not bad, bad)

        # the gifts and the scrub
        def flow(name):
            return evfl.loads(plain('Event/EventFlow/%s.bfevfl' % name, folder)).flowchart

        _, _, kokiri = build_mod.find_check(w, 'KF_CIRCLE_KOKIRI_GIFT')
        ev = [e for e in flow(kokiri['gift']['flow']).events if e.name == kokiri['gift']['event']][0]
        _, _, saria = build_mod.find_check(w, 'LW_SARIA_GIFT')
        sc = flow(saria['cutscene']['flow'])
        add = [e for e in sc.events if e.name == saria['cutscene']['add']][0]
        good &= check('read back, the 2 gifts: the circle Kokiri\'s %s gives %s; Saria\'s cutscene %s adds %s'
                      % (ev.name, plan['KF_CIRCLE_KOKIRI_GIFT'], add.name, plan['LW_SARIA_GIFT']),
                      plan['KF_CIRCLE_KOKIRI_GIFT'] in dict(ev.params).values()
                      and dict(add.params).get('Actor') == plan['LW_SARIA_GIFT'], (dict(ev.params), dict(add.params)))
        sells = [dyn(back[m][h]).get('ScrubBusiness_ShopItemActorName0') if h in back.get(m, {}) else
                 dyn({str(int(a['Hash'])): a for a in byml.loads(plain(m, folder)).root['Actors']}[h]).get(
                     'ScrubBusiness_ShopItemActorName0') for m, h, _ in places['LW_NEAR_BRIDGE_SCRUB']]
        good &= check('read back, the scrub: on its %d placements (both ages, Kokiri Forest\'s map and the Lost Woods\') '
                      'it sells %s' % (len(sells), plan['LW_NEAR_BRIDGE_SCRUB']),
                      sells and set(sells) == {plan['LW_NEAR_BRIDGE_SCRUB']}, sells)

        flat = [v for v in held.values() if isinstance(v, str)]
        ours = sorted({v for v in flat if v not in game_info})
        missing = [v for v in ours if v not in info or ground_items.pack_path(v) + '.zs' not in files]
        good &= check('every actor the map placements name exists: %d are the game\'s own, %d are new, each written '
                      'as a pack with its row in the actor table' % (len(set(flat)) - len(ours), len(ours)),
                      not missing, missing)
        table = restbl.Restbl.read(zstd.decompress(open(os.path.join(folder, build_mod.RESTBL_PATH), 'rb').read(), d))
        rest = build_mod.RESTBL_PATH.replace(os.sep, '/')
        short = []
        for f in files:
            if f == rest:
                continue
            path = f[:-3] if f.endswith('.zs') else f
            size = len(plain(path, folder))
            if table.get(path) is None or table.get(path) < size:
                short.append((path, table.get(path), size))
        good &= check('every file of the build has an entry in the resource size table, at least its own size '
                      '(%d files)' % (len(files) - 1), not short, short[:5])
        good &= check('  the build said it changed every one of the %d checks' % len(plan),
                      all(('\n' + c + ' ') in ('\n' + said) for c in plan),
                      [c for c in plan if ('\n' + c + ' ') not in ('\n' + said)])

    print()
    print('ALL OK' if good else 'SOMETHING FAILED')
    return 0 if good else 1


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
