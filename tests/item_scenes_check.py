"""Cutscenes skipped automatically (decision 54), phase 2, part 6: item scenes, starting with Saria's gift; the
item tutorial screens.

    python tests/item_scenes_check.py "<romfs>"

What it checks (tools/cutscene_skip.py, bridge_edit, guides_edit, guide_call_edit, sword_edit):
- **From the game's files, what the fix rests on.** Walking onto the bridge (Goto_HyruleCastle<
  KokiriForest_ArriveLostWood>) plays Saria's goodbye and then Saria handing over the ocarina (Dm_Kokiri_0155,
  which adds the Fairy Ocarina: LW_SARIA_GIFT's data); the event's row in GameAnalyzedEventInfo names no flow
  files. Every item get (Dm_SY_GetInEvent<GetInEvent>, the chests, Dm_SY_Get) calls ActionGuide<ActionGuide>, the
  shops (DisplayShop) ActionGuide<ActionGuideForShop>; those two entries set nothing but the UI_IsNeedOpen*
  flags to false (and the menu's tab). The three gets that open a screen themselves call it once each. The flow
  files a gift runs are among those the game's events that call Dm_SY_GetInEvent name. The Kokiri Sword's chest
  (Get_StoneOfForest<GetSword>) plays the chest's opening, then Dm_Kokiri_0063, which has one fade-in; any other
  item in that chest removes the event (build_mod.CHEST_EVENTS).
- **A build with --fix skip_cutscenes, nothing placed.** Read back from the mod folder:
  - on the bridge no scene is played; both are marked played; in order: the goodbye's mark, the step after it
    as before, the hand-over's mark, a fade-in, the event NX2_SariaGift giving the Fairy Ocarina with the get
    window (Link can't hold it up) and the ocarina's sync steps, a fade-out, then on to Hyrule Field as before;
    gone are only the two scenes, "was it skipped?" and its extra fade-out;
  - the bridge's row names the flow files the gift may run; no other row changed;
  - ActionGuide<ActionGuide> and <ActionGuideForShop> open no screen; they still set the same flags; the other
    entry points of ActionGuide are as they were;
  - in each of the three gets the screen's call is no longer reached and whatever led to it goes where it went;
    nothing else in those flows changed;
  - the Kokiri Sword's chest still plays the chest's opening but not Dm_Kokiri_0063: its "played" mark, the
    scene's own fade-in, then the step after it as before; nothing else in the flow changed.
- **LW_SARIA_GIFT=Item_Boomerang with the fix:** the event NX2_SariaGift is the hold-up call with the boomerang,
  then the fade-out. **Without the fix:** the check is still the cutscene's (Dm_Kokiri_0155 edited), the bridge
  flow and the sword's chest flow not written.

Only reads the game; builds go to a temporary folder that is removed again.
"""
import contextlib
import io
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
from formats import zstd, byml, evfl  # noqa: E402

SET_BOOL = ('GameDataActor', 'EventTriggerSetGameDataBool')
SCREEN = ('UISystemActor', 'EventOpenActionGuideScreen')
SHOP_FLOW = 'Event/EventFlow/DisplayShop.bfevfl'
GET_FLOW = 'Event/EventFlow/Dm_SY_GetInEvent.bfevfl'
CHEST_FLOW = 'Event/EventFlow/Dm_SY_Treasurebox.bfevfl'


def check(name, ok, detail=''):
    print('%-104s %s' % (name, 'OK' if ok else 'FAILED %s' % (detail,)))
    return ok


def name_of(fc, e):
    a = fc.actors[e.actor]
    return (a.name, a.actions[e.action]) if e.type == 'action' else \
        (a.name, a.queries[e.query]) if e.type == 'switch' else (e.type, '')


def calls_to(fc, start, flowchart, entries):
    return [i for i in fc.reachable(start) if fc.events[i].type == 'subflow' and fc.events[i].flowchart == flowchart
            and fc.events[i].entry in entries]


def sets_of(fc, start):
    return sorted((str(fc.events[i].params.get('GameDataName')), fc.events[i].params.get('Value'))
                  for i in fc.reachable(start) if fc.events[i].type == 'action'
                  and name_of(fc, fc.events[i]) == SET_BOOL)


def main(romfs):
    d = zstd.Dictionaries.from_pack(open(os.path.join(romfs, 'Pack', 'ZsDic.pack.zs'), 'rb').read())

    def plain(path, root=romfs):
        p = os.path.join(root, *path.split('/'))
        if os.path.exists(p):
            return open(p, 'rb').read()
        return zstd.decompress(open(p + '.zs', 'rb').read(), d) if os.path.exists(p + '.zs') else None

    def flow(path, root=romfs):
        return evfl.loads(plain(path, root)).flowchart

    good = True

    # ================================================================== what the fix rests on
    bridge = flow(cs.BRIDGE_FLOW)
    start = bridge.entry_point(cs.BRIDGE_ENTRY).main
    facts = cutscene_list.flow_facts(bridge, start)
    good &= check('walking onto the bridge (%s) plays %s, then %s' % (cs.BRIDGE_ENTRY, cs.BRIDGE_SCENES[0],
                                                                      cs.BRIDGE_SCENES[1]),
                  facts['next'] == list(cs.BRIDGE_SCENES), facts['next'])
    gift = build_mod.find_check(build_mod.World(), 'LW_SARIA_GIFT')[2]
    good &= check('  LW_SARIA_GIFT is the cutscene gift of %s, the Fairy Ocarina (what GIFT_MOVES moves)'
                  % cs.BRIDGE_SCENES[1],
                  gift.get('cutscene', {}).get('flow') == cs.GIFT_MOVES['LW_SARIA_GIFT'][0] == cs.BRIDGE_SCENES[1]
                  and gift['cutscene'].get('item') == cs.SARIA_ITEM and not gift.get('gift'), gift.get('cutscene'))
    rows = byml.loads(plain(build_mod.EVENT_INFO)).root
    row = [r for r in rows if r['__RowId'] == cs.BRIDGE_ENTRY]
    good &= check('  its row in GameAnalyzedEventInfo names no flow files', len(row) == 1 and 'SubFlowList' not in row[0])
    flows = cs.flows_run(lambda n: flow(build_mod.flow_path(n)), [cs.GIFT_CALL, cs.DIRECT_CALL])
    named = set()
    for r in rows:
        s = [str(x) for x in r.get('SubFlowList', [])]
        if cs.GIFT_CALL[0] in s:
            named |= set(s)
    good &= check('  the flow files a gift runs (%s) are among those the game\'s gift events name' % ', '.join(flows),
                  cs.GIFT_CALL[0] in flows and cs.DIRECT_CALL[0] in flows and set(flows) <= named,
                  sorted(set(flows) - named))
    get = flow(GET_FLOW)
    chest = flow(CHEST_FLOW)
    shop = flow(SHOP_FLOW)
    good &= check('  the item gets call ActionGuide<ActionGuide> (Dm_SY_GetInEvent<GetInEvent>, the chests), the '
                  'shops <ActionGuideForShop>',
                  bool(calls_to(get, get.entry_point('GetInEvent').main, 'ActionGuide', ('ActionGuide',)))
                  and any(e.type == 'subflow' and (e.flowchart, e.entry) == ('ActionGuide', 'ActionGuide')
                          for e in chest.events)
                  and any(e.type == 'subflow' and (e.flowchart, e.entry) == ('ActionGuide', 'ActionGuideForShop')
                          for e in shop.events))
    guide = flow(cs.GUIDE_FLOW)
    game_sets = {n: sets_of(guide, guide.entry_point(n).main) for n in cs.GUIDE_ENTRIES}
    good &= check('  those two entries set nothing but UI_IsNeedOpen*ActionGuide flags to false',
                  all(s and all(f.startswith('UI_IsNeedOpen') and v is False for f, v in s)
                      for s in game_sets.values()), game_sets)
    once = {p: len([e for e in flow(p).events if e.type == 'subflow' and e.flowchart == 'ActionGuide'
                    and e.entry == entry]) for p, entry in cs.GUIDE_CALLS.items()}
    good &= check('  the three gets that open a screen themselves call it once each (%s)'
                  % ', '.join('%s %s' % (p.split('/')[-1], cs.GUIDE_CALLS[p]) for p in sorted(once)),
                  all(n == 1 for n in once.values()), once)
    sword = flow(cs.SWORD_FLOW)
    s_start = sword.entry_point(cs.SWORD_ENTRY).main
    s_facts = cutscene_list.flow_facts(sword, s_start)
    good &= check('the Kokiri Sword\'s chest (%s<%s>) plays the chest\'s opening, then %s; another item removes '
                  'that event (CHEST_EVENTS)' % (cs.SWORD_FLOW.split('/')[-1], cs.SWORD_ENTRY, cs.SWORD_SCENE),
                  s_facts['next'] == ['Dm_SY_Treasurebox', cs.SWORD_SCENE]
                  and build_mod.CHEST_EVENTS['Get_StoneOfForest_GetSword'][0] == 'remove', s_facts['next'])
    scene = flow(cs.SWORD_SCENE_FLOW)
    scene_fades = [scene.events[k] for k in scene.reachable(scene.entry_point(cs.SWORD_SCENE_ENTRY).main)
                   if scene.events[k].type == 'action' and name_of(scene, scene.events[k]) == cs.FADE_IN]
    good &= check('  %s has one fade-in (it starts on a black screen)' % cs.SWORD_SCENE, len(scene_fades) == 1)

    # ================================================================== a build with the fix, nothing placed
    with tempfile.TemporaryDirectory() as tmp:
        with contextlib.redirect_stdout(io.StringIO()):
            build_mod.main(['--romfs', romfs, '--out', tmp, '--name', 'skip', '--fix', 'skip_cutscenes'])
        folder = os.path.join(tmp, 'skip', 'romfs')
        new = flow(cs.BRIDGE_FLOW, folder)
        s2 = new.entry_point(cs.BRIDGE_ENTRY).main
        after = cutscene_list.flow_facts(new, s2)
        marks = [i for i in new.reachable(s2) if new.events[i].type == 'action' and name_of(new, new.events[i]) == SET_BOOL
                 and str(new.events[i].params.get('GameDataName')).startswith(cs.PLAYED)]
        good &= check('read back, the bridge: no scene is played; both are marked played with the game\'s own step; '
                      'what it set before is still set',
                      not after['next'] and [str(new.events[i].params['GameDataName']) for i in marks]
                      == [cs.PLAYED + s for s in cs.BRIDGE_SCENES]
                      and [x for x in after['sets'] if not x.get('flag', '').startswith(cs.PLAYED)] == facts['sets'],
                      (after['next'], after['sets']))
        # the chain from the goodbye's mark
        chain, i = [], marks[0] if marks else None
        while i is not None and len(chain) < 20:
            chain.append(i)
            i = new.events[i].next if new.events[i].type in ('action', 'subflow') else None
        g = new.events[new.event_index(cs.GIFT_EVENT)] if any(e.name == cs.GIFT_EVENT for e in new.events) else None
        kinds = [name_of(new, new.events[k]) if new.events[k].type == 'action' else
                 (new.events[k].flowchart, new.events[k].entry) for k in chain]
        handover = [k for k in bridge.reachable(start) if bridge.events[k].type == 'action'
                    and name_of(bridge, bridge.events[k]) == cs.TRANSITION
                    and bridge.events[k].params.get('EventName') == cs.BRIDGE_SCENES[1]][0]
        then = bridge.events[bridge.events[handover].next].name
        fade_in = kinds.index(cs.FADE_IN) if cs.FADE_IN in kinds else -1
        fade_out = kinds.index(cs.FADE_OUT) if cs.FADE_OUT in kinds else -1
        good &= check('  in order: the goodbye\'s mark, the step after it as before, the hand-over\'s mark, fade in, '
                      '%s gives the Fairy Ocarina with the get window, the sync steps, fade out, on as before (%s)'
                      % (cs.GIFT_EVENT, then),
                      len(chain) > 6 and chain[2] == marks[1] and kinds[3] == cs.FADE_IN
                      and new.events[chain[4]].name == cs.GIFT_EVENT and g is not None
                      and (g.flowchart, g.entry) == cs.DIRECT_CALL and dict(g.params) == {'ActorName': cs.SARIA_ITEM}
                      and fade_in == 3 and fade_out > 4
                      and any(name_of(new, new.events[k])[1] == 'EventTriggerSyncPlayerEquipmentAndPouch'
                              for k in chain[5:fade_out] if new.events[k].type == 'action')
                      and new.events[chain[fade_out + 1]].name == then
                      and new.events[chain[1]].name == bridge.events[dict(bridge.events[bridge.events[
                          [k for k in bridge.reachable(start) if bridge.events[k].type == 'action'
                           and name_of(bridge, bridge.events[k]) == cs.TRANSITION
                           and bridge.events[k].params.get('EventName') == cs.BRIDGE_SCENES[0]][0]].next].cases)[1]].name,
                      [new.events[k].name for k in chain])
        old_steps = {bridge.events[k].name for k in bridge.reachable(start)}
        new_steps = {new.events[k].name for k in new.reachable(s2)}
        gone = sorted(old_steps - new_steps)
        kinds_gone = sorted(name_of(bridge, bridge.events[bridge.event_index(n)]) for n in gone)
        good &= check('  gone are only the two scenes, "was it skipped?" and its extra fade-out (%s)' % ', '.join(gone),
                      kinds_gone == sorted([cs.TRANSITION, cs.TRANSITION, cs.SKIPPED_QUERY, cs.FADE_OUT]), kinds_gone)
        back = byml.loads(plain(build_mod.EVENT_INFO, folder)).root
        good &= check('  the bridge\'s row names the flow files the gift may run; no other row changed',
                      [dict(r) for r in back if r['__RowId'] == cs.BRIDGE_ENTRY]
                      == [dict(r, SubFlowList=flows) for r in rows if r['__RowId'] == cs.BRIDGE_ENTRY]
                      and [r for r in back if r['__RowId'] != cs.BRIDGE_ENTRY]
                      == [r for r in rows if r['__RowId'] != cs.BRIDGE_ENTRY])
        nguide = flow(cs.GUIDE_FLOW, folder)
        screens = {n: calls_to(nguide, nguide.entry_point(n).main, '', cs.GUIDE_SCREENS)
                   + [k for k in nguide.reachable(nguide.entry_point(n).main) if nguide.events[k].type == 'action'
                      and name_of(nguide, nguide.events[k]) == SCREEN] for n in cs.GUIDE_ENTRIES}
        good &= check('  ActionGuide<ActionGuide> and <ActionGuideForShop> open no screen and still set the same flags',
                      not any(screens.values())
                      and {n: sets_of(nguide, nguide.entry_point(n).main) for n in cs.GUIDE_ENTRIES} == game_sets,
                      screens)
        same = all(vars(guide.events[k]) == vars(nguide.events[k]) for ep in guide.entry_points
                   if ep.name not in cs.GUIDE_ENTRIES for k in guide.reachable(ep.main)) \
            and [(ep.name, ep.main) for ep in guide.entry_points if ep.name not in cs.GUIDE_ENTRIES] \
            == [(ep.name, ep.main) for ep in nguide.entry_points if ep.name not in cs.GUIDE_ENTRIES]
        good &= check('  the other entry points of ActionGuide are as they were', same)
        for path, entry in sorted(cs.GUIDE_CALLS.items()):
            o, n = flow(path), flow(path, folder)
            call = [k for k, e in enumerate(o.events) if e.type == 'subflow' and e.flowchart == 'ActionGuide'
                    and e.entry == entry][0]
            nxt = o.events[call].next
            led = o.links_to(call)
            ok = not n.links_to(call) and len(o.events) == len(n.events)
            for k, (a, b) in enumerate(zip(o.events, n.events)):
                if k in led:
                    va, vb = dict(vars(a)), dict(vars(b))
                    va['next'] = nxt if va.get('next') == call else va.get('next')
                    va['cases'] = [(v, nxt if c == call else c) for v, c in (va.get('cases') or [])]
                    vb['cases'] = list(vb.get('cases') or [])
                    ok &= va == vb
                elif k != call:
                    ok &= vars(a) == vars(b)
            good &= check('  %s: ActionGuide<%s> (%s) no longer reached, %s goes on to %s; nothing else changed'
                          % (path.split('/')[-1], entry, o.events[call].name,
                             ', '.join(o.events[k].name for k in led), o.events[nxt].name if nxt is not None else '-'),
                          ok and bool(led))
        nsword = flow(cs.SWORD_FLOW, folder)
        t = [k for k in sword.reachable(s_start) if sword.events[k].type == 'action'
             and name_of(sword, sword.events[k]) == cs.TRANSITION
             and sword.events[k].params.get('EventName') == cs.SWORD_SCENE][0]
        led = sword.links_to(t)
        ns_start = nsword.entry_point(cs.SWORD_ENTRY).main
        n_facts = cutscene_list.flow_facts(nsword, ns_start)
        mark = [k for k in nsword.reachable(ns_start) if nsword.events[k].type == 'action'
                and name_of(nsword, nsword.events[k]) == SET_BOOL
                and str(nsword.events[k].params.get('GameDataName')) == cs.PLAYED + cs.SWORD_SCENE]
        fin = nsword.events[mark[0]].next if len(mark) == 1 else None
        ok = len(mark) == 1 and len(led) == 1 and nsword.events[led[0]].next == mark[0] \
            and fin is not None and name_of(nsword, nsword.events[fin]) == cs.FADE_IN \
            and dict(nsword.events[fin].params) == dict(scene_fades[0].params) \
            and nsword.events[fin].next == sword.events[t].next
        good &= check('read back, the Kokiri Sword\'s chest: the opening still played, %s not; marked played, then '
                      'the scene\'s own fade-in, then on as before (%s)'
                      % (cs.SWORD_SCENE, sword.events[sword.events[t].next].name),
                      ok and n_facts['next'] == ['Dm_SY_Treasurebox'], (n_facts['next'], mark))
        same = all(vars(a) == vars(b) for k, (a, b) in enumerate(zip(sword.events, nsword.events))
                   if k not in led and k != t) \
            and [(ep.name, ep.main) for ep in sword.entry_points] == [(ep.name, ep.main) for ep in nsword.entry_points] \
            and len(nsword.events) == len(sword.events) + 2
        good &= check('  nothing else in %s changed (two steps added)' % cs.SWORD_FLOW.split('/')[-1], same)

        # ============================================================== the boomerang on the bridge; no fix
        with contextlib.redirect_stdout(io.StringIO()):
            build_mod.main(['--romfs', romfs, '--out', tmp, '--name', 'boom', '--fix', 'skip_cutscenes',
                            'LW_SARIA_GIFT=Item_Boomerang'])
            build_mod.main(['--romfs', romfs, '--out', tmp, '--name', 'nofix', 'LW_SARIA_GIFT=Item_Boomerang'])
        b = flow(cs.BRIDGE_FLOW, os.path.join(tmp, 'boom', 'romfs'))
        g = b.events[b.event_index(cs.GIFT_EVENT)]
        good &= check('LW_SARIA_GIFT=Item_Boomerang with the fix: %s holds up the boomerang (%s<%s>), then the fade-out'
                      % (cs.GIFT_EVENT, cs.GIFT_CALL[0], cs.GIFT_CALL[1]),
                      (g.flowchart, g.entry) == cs.GIFT_CALL and dict(g.params) == {'ActorName': 'Item_Boomerang'}
                      and name_of(b, b.events[g.next]) == cs.FADE_OUT)
        nofix = os.path.join(tmp, 'nofix', 'romfs')
        good &= check('  without the fix: the cutscene %s gives it, the bridge flow is not written' % cs.BRIDGE_SCENES[1],
                      plain(cs.BRIDGE_FLOW, nofix) is None
                      and plain('Event/EventFlow/%s.bfevfl' % cs.BRIDGE_SCENES[1], nofix) is not None)
        good &= check('  without the fix: the Kokiri Sword\'s chest flow is not written',
                      plain(cs.SWORD_FLOW, nofix) is None)

    print()
    print('ALL OK' if good else 'SOMETHING FAILED')
    return 0 if good else 1


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
