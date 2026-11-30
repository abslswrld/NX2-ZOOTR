"""Cutscenes skipped automatically (decision 54), phase 2, part 5: a new file loads straight into play.

    python tests/cutscene_skip_check.py "<romfs>"

What it checks (tools/cutscene_skip.py):
- **From the game's files, what the fix rests on.** The new-file opening (OpeningEvent) plays Dm_Kokiri_0000 and
  Dm_Kokiri_0030 with EventTransition; Link's house door (Obj_Kokiri_Door_A_01) names Dm_Kokiri_0045 as its
  opening event; the house's logic deletes that door when Dm_Kokiri_0050 is played or the door flag holds;
  Saria's stop outside (KokiriForest_StopInFrontOfLinkHouse) is gone once Dm_Kokiri_0060 is played; the basic
  controls guide by the house is deleted by KokiriForest_Tutorial_BasicGuide; the Kokiri in front of the shop
  starts only while his event is not played. Every flag a new file starts with is a saved one of the save slot,
  with no other reset. The training Kokiri's lessons need a "ready" flag that is false on a new file, not
  saved, and set only by his talk's lectures (so they never stop Link by themselves).
- **A build with --fix skip_cutscenes.** Read back from the mod folder:
  - the opening plays no scene any more; each scene is marked played instead, with the game's own step
    (GameDataActor.EventTriggerSetGameDataBool HavePlayedEvent.<scene> = true);
  - every step the opening had still runs, but the scenes, "was it skipped?", the steps only the scene needs
    (terrain pinned, camera, wait) and the skipped side's Navi warp; the time, the quest step, the autosave,
    the music and Navi "talked to" are kept, and a fade-in follows the played step;
  - "is the map loaded?" has its "loaded" case as before and a "not yet" case that waits one frame and asks
    again;
  - a new file starts with every flag of cutscene_skip.START_FLAGS, and not the flag that starts Saria's speech
    balloon;
  - nothing else is written (but part 6's files, read back by tests/item_scenes_check.py); a --start-flag that
    clashes with the fix is refused.

Only reads the game; builds go to a temporary folder that is removed again.
"""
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
import cutscene_list  # noqa: E402
import cutscene_skip as cs  # noqa: E402
import start_state  # noqa: E402
from formats import zstd, byml, evfl, ainb  # noqa: E402

START = start_state.MODULE
HOUSE_LOGIC = 'Logic/Land_Kokiri_House_A_Prefab_5d58.logic.module.ainb'
SARIA_LOGIC = 'Logic/KokiriForest_Child_Level_Npc_Kokiri_Saria_Child_a766.logic.module.ainb'
GUIDE_LOGIC = 'Logic/KokiriForest_Child_Level_All_02_c9a8.logic.module.ainb'
TRAINING_FLOW = 'Event/EventFlow/Npc_Kokiri_006_Child.bfevfl'
TRAINING_READY = ['KokiriForest_Npc_Kokiri_006_Child_ActionType%s_Ready' % x for x in ('Zero', 'A', 'B', 'D')]
SHOP_KOKIRI = 'KokiriForest_Kokiri_011_StopInFrontOfShop_00'
# what may be gone from the opening (besides the two scenes): (actor, action or query)
MAY_GO = {cs.TRANSITION, cs.SKIPPED_QUERY, ('Npc_Navi', 'EventTriggerNaviWarpToTargetPosAndRot')} | cs.SCENE_ONLY
FADE_IN = ('UISystemActor', 'EventEventFadeIn')
SET_BOOL = ('GameDataActor', 'EventTriggerSetGameDataBool')


def check(name, ok, detail=''):
    print('%-104s %s' % (name, 'OK' if ok else 'FAILED %s' % (detail,)))
    return ok


def name_of(fc, e):
    a = fc.actors[e.actor]
    return (a.name, a.actions[e.action]) if e.type == 'action' else \
        (a.name, a.queries[e.query]) if e.type == 'switch' else (e.type, '')


def nodes_with(doc, name, key, value):
    return [i for i, n in enumerate(doc.nodes) if n.name == name
            and any(x.value == value for t in ('string',) for x in n.inputs[t])]


def main(romfs):
    d = zstd.Dictionaries.from_pack(open(os.path.join(romfs, 'Pack', 'ZsDic.pack.zs'), 'rb').read())

    def plain(path, root=romfs):
        p = os.path.join(root, *path.split('/'))
        if os.path.exists(p):
            return open(p, 'rb').read()
        return zstd.decompress(open(p + '.zs', 'rb').read(), d) if os.path.exists(p + '.zs') else None

    good = True
    listed = {c['name']: c for c in json.load(open(os.path.join(ROOT, 'data', 'cutscenes.json'),
                                                   encoding='utf-8'))['cutscenes']}

    # ================================================================== what the fix rests on
    game = evfl.loads(plain(cs.OPENING_FLOW)).flowchart
    plays = {}
    for entry, scene in ((cs.LOADING_ENTRY, cs.LOADING_SCENE), (cs.INTRO_ENTRY, cs.INTRO_SCENE)):
        plays[entry] = cutscene_list.flow_facts(game, game.entry_point(entry).main)['next']
    good &= check('the new-file opening plays the opening movie (%s) and the Deku Tree sending Navi (%s), each with '
                  'one EventTransition' % (cs.LOADING_SCENE, cs.INTRO_SCENE),
                  plays == {cs.LOADING_ENTRY: [cs.LOADING_SCENE], cs.INTRO_ENTRY: [cs.INTRO_SCENE]}, plays)
    door = listed['Dm_Kokiri_0045'].get('started_by') or []
    good &= check('  Link\'s house door (Obj_Kokiri_Door_A_01) names Dm_Kokiri_0045 as its opening event, which plays '
                  'Dm_Kokiri_0050 and sets the door flag, the title and the balloon\'s flag',
                  door == [{'file': 'BlackboardParamTable', 'param': 'OpenEventName', 'actors': ['Obj_Kokiri_Door_A_01'],
                            'how': 'actor'}]
                  and listed['Dm_Kokiri_0045'].get('next') == ['Dm_Kokiri_0050']
                  and [s.get('flag') or s.get('location_title') for s in listed['Dm_Kokiri_0045']['sets']]
                  == ['KokiriForest_LinkHouseDoor_Open', 'KokiriForest'] + list(cs.NOT_STARTED), door)
    house = ainb.Ainb.read(plain(HOUSE_LOGIC))
    played_50 = nodes_with(house, 'HoldGameDataHavePlayedEvent', 'EventName', 'Dm_Kokiri_0050')
    door_flag = nodes_with(house, 'HoldGameDataGetBoolSimple', 'GameDataNameBool', 'KokiriForest_LinkHouseDoor_Open')
    doors = {n.immediates['string'][0].value: n for n in house.nodes if n.name in ('ActorLogicEventDoor',
                                                                                    'ActorLogicSimpleActor')}
    good &= check('  the house\'s logic (%s): the event door and the plain door, Dm_Kokiri_0050 played and the door '
                  'flag are asked' % HOUSE_LOGIC.split('/')[-1],
                  len(played_50) == 1 and len(door_flag) == 1
                  and sorted(k.rsplit('_', 1)[0] for k in doors) == ['Obj_Kokiri_Door_A_01', 'Obj_Kokiri_Door_A_04'],
                  (played_50, door_flag, sorted(doors)))
    saria = ainb.Ainb.read(plain(SARIA_LOGIC))
    good &= check('  Saria\'s stop outside the house: her logic asks whether Dm_Kokiri_0060 and Dm_Kokiri_0045 are '
                  'played', bool(nodes_with(saria, 'HoldGameDataHavePlayedEvent', 'EventName', 'Dm_Kokiri_0060'))
                  and bool(nodes_with(saria, 'HoldGameDataHavePlayedEvent', 'EventName', 'Dm_Kokiri_0045'))
                  and 'Dm_Kokiri_0060 not played' in (listed['KokiriForest_StopInFrontOfLinkHouse']['started_by'][0]
                                                      .get('when') or ''))
    guide = ainb.Ainb.read(plain(GUIDE_LOGIC))
    good &= check('  the basic controls guide by the house (%s) sets and reads KokiriForest_Tutorial_BasicGuide'
                  % GUIDE_LOGIC.split('/')[-1],
                  any(n.name == 'HoldSensorHitInfoSendFirstCtrlGuide' for n in guide.nodes)
                  and bool(nodes_with(guide, 'TriggerGameDataSetBoolTrue', 'GameDataNameBool',
                                      'KokiriForest_Tutorial_BasicGuide'))
                  and bool(nodes_with(guide, 'HoldGameDataGetBoolSimple', 'GameDataNameBool',
                                      'KokiriForest_Tutorial_BasicGuide')))
    shop = listed[SHOP_KOKIRI]
    good &= check('  the Kokiri in front of the shop starts while his event is not played and sets his flag and '
                  'Area_InterestDisplay_01',
                  'NOT %s played' % SHOP_KOKIRI in (shop['started_by'][0].get('when') or '')
                  and [s['flag'] for s in shop['sets']] == [SHOP_KOKIRI, 'Area_InterestDisplay_01'])
    gd = start_state.GameData(plain(start_state.GAME_DATA))
    checked = start_state.check_flags(list(cs.START_FLAGS), gd)
    good &= check('  every flag a new file starts with (%d) is saved in the save slot, set only on a new game'
                  % len(cs.START_FLAGS),
                  len(checked) == len(cs.START_FLAGS) and all(note is None and value is True
                                                              for _, _, value, note in checked), checked)
    ready = {f: gd.find(f) for f in TRAINING_READY}
    training = evfl.loads(plain(TRAINING_FLOW)).flowchart
    setters = sorted({ep.name for ep in training.entry_points for i in training.reachable(ep.main)
                      if training.events[i].type == 'action'
                      and name_of(training, training.events[i])[1] == 'EventTriggerSetGameDataBool'
                      and training.events[i].params.get('GameDataName') in TRAINING_READY
                      and training.events[i].params.get('Value') is True})
    good &= check('  the training Kokiri\'s lessons: his "ready" flags are false on a new file and not saved, and only '
                  'his talk\'s lectures set them (%s)' % ', '.join(setters),
                  all(r and r[0] == 'Bool' and not r[1].get('DefaultValue') and int(r[1]['SaveFileIndex']) == -1
                      for r in ready.values())
                  and bool(setters) and all(s.endswith(('_LectureTalk', '_LectureTalk_IsFirst')) for s in setters), setters)

    # ================================================================== a build with the fix
    with tempfile.TemporaryDirectory() as tmp:
        with contextlib.redirect_stdout(io.StringIO()):
            build_mod.main(['--romfs', romfs, '--out', tmp, '--name', 'skip', '--fix', 'skip_cutscenes'])
        folder = os.path.join(tmp, 'skip', 'romfs')
        new = evfl.loads(plain(cs.OPENING_FLOW, folder)).flowchart
        for entry, scene in ((cs.LOADING_ENTRY, cs.LOADING_SCENE), (cs.INTRO_ENTRY, cs.INTRO_SCENE)):
            before = cutscene_list.flow_facts(game, game.entry_point(entry).main)
            after = cutscene_list.flow_facts(new, new.entry_point(entry).main)
            marks = [i for i in new.reachable(new.entry_point(entry).main) if new.events[i].type == 'action'
                     and name_of(new, new.events[i]) == SET_BOOL]
            good &= check('read back, %s: no scene is played; %s is marked played with the game\'s own step; every '
                          'flag, quest step, time and autosave it set is still set' % (entry, scene),
                          not after['next'] and len(marks) == 1
                          and dict(new.events[marks[0]].params) == {'GameDataName': cs.PLAYED + scene, 'Value': True,
                                                                     'Index': -1}
                          and [s for s in after['sets'] if s != {'flag': cs.PLAYED + scene, 'value': True}]
                          == before['sets'] and len(after['sets']) == len(before['sets']) + 1
                          and after['gives'] == before['gives'] and after['warps'] == before['warps'],
                          (after['next'], after['sets']))
            old_steps = {game.events[i].name for i in game.reachable(game.entry_point(entry).main)}
            new_steps = {new.events[i].name for i in new.reachable(new.entry_point(entry).main)}
            gone = sorted(old_steps - new_steps)
            good &= check('  every other step still runs; gone are only: %s' % ', '.join(
                '%s %s' % (n, name_of(game, game.events[game.event_index(n)])[1]) for n in gone),
                all(name_of(game, game.events[game.event_index(n)]) in MAY_GO for n in gone)
                and any(game.events[game.event_index(n)].type == 'action'
                        and name_of(game, game.events[game.event_index(n)]) == cs.TRANSITION for n in gone),
                gone)
            if entry == cs.INTRO_ENTRY:
                fades = [i for i in new.reachable(marks[0]) if new.events[i].type == 'action'
                         and name_of(new, new.events[i]) == FADE_IN]
                good &= check('  a fade-in follows the played step (the "not skipped" side)', len(fades) >= 1)
            else:
                sw = new.events[marks[0]].next
                cases = dict(new.events[sw].cases)
                old_sw = game.events[game.event_index(new.events[sw].name)]
                w = new.events[cases.get(0)] if cases.get(0) is not None else None
                good &= check('  "is the map loaded?": "loaded" as before; "not yet" waits one frame and asks again',
                              name_of(new, new.events[sw]) == cs.LOADED_QUERY and cases.get(1) == dict(old_sw.cases)[1]
                              and w is not None and name_of(new, w) == cs.WAIT and w.params.get('Frames') == 1
                              and w.params.get('IsWaitEnd') is True and w.next == sw, cases)
        flags = dict(start_state.read(plain(START, folder))[1])
        good &= check('a new file starts with %s; not with %s (Saria\'s speech balloon)'
                      % (', '.join(n for n, _ in cs.START_FLAGS), ', '.join(cs.NOT_STARTED)),
                      all(flags.get(n) is True for n, _ in cs.START_FLAGS)
                      and not any(n in flags for n in cs.NOT_STARTED), flags)
        written = sorted(os.path.relpath(os.path.join(dp, f), folder).replace(os.sep, '/')
                         for dp, _, fn in os.walk(folder) for f in fn)
        good &= check('  nothing else is written (%s)' % ', '.join(written),
                      sorted(x[:-3] if x.endswith('.zs') else x for x in written)
                      == sorted([cs.OPENING_FLOW, START, build_mod.RESTBL_PATH.replace(os.sep, '/')[:-3],
                                 # part 6 (tests/item_scenes_check.py): Saria's gift, the tutorial screens,
                                 # the Kokiri Sword's chest
                                 cs.BRIDGE_FLOW, build_mod.EVENT_INFO, cs.GUIDE_FLOW, cs.SWORD_FLOW]
                                 + list(cs.GUIDE_CALLS)),
                      written)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                build_mod.main(['--romfs', romfs, '--out', tmp, '--name', 'clash', '--fix', 'skip_cutscenes',
                                '--start-flag', 'KokiriForest_LinkHouseDoor_Open=false'])
                refused = False
            except SystemExit as e:
                refused = e.code not in (0, None)
            with tempfile.TemporaryDirectory() as tmp2:
                build_mod.main(['--romfs', romfs, '--out', tmp2, '--name', 'both', '--fix', 'skip_cutscenes',
                                '--fix', 'skippable_opening'])
                both = start_state.read(plain(START, os.path.join(tmp2, 'both', 'romfs')))[1]
        good &= check('  a --start-flag that clashes with the fix is refused; with --fix skippable_opening too, the '
                      'map\'s mark is set once', refused and [v for n, v in both if n == 'IsVisitLocation.KokiriForest']
                      == [True], both)

    print()
    print('ALL OK' if good else 'SOMETHING FAILED')
    return 0 if good else 1


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
