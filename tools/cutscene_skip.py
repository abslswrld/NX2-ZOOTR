"""Cutscenes and useless text skipped automatically (decision 54; --fix skip_cutscenes).

Decision 54 (the user, 2026-11-28): cutscenes are skipped automatically, always on; what a scene sets or gives
is kept; useless text (the talks a map starts when Link walks in, tutorials, Navi's balloon notes) is skipped;
"ideally the player should load in and not be stopped". The way (docs/RESEARCH_cutscene_autoskip.md):
- a timeline or movie scene is started by one step, EventSystemActor.EventTransition, in a "lead-in" flow, and
  a timeline cannot set flags or give items: that step becomes the game's own "this event has been played"
  step (GameDataActor.EventTriggerSetGameDataBool HavePlayedEvent.<scene> = true, the step the game's flows
  use 26 times: AllSage, Defeat_Ganon...). Everything after it still runs, and every "has it been played?"
  stays true;
- an event a map starts by itself runs only while it is not played (or while a flag of its own is false): a
  new file starts with it played and with what it sets (the start state, tools/start_state.py).

Phase 2, part 5: a new file loads straight into play. What runs on a new file (read from the game's files):
1. OpeningEvent<Opening_LoadingKokiriForest> (sequence Opening.module) plays Dm_Kokiri_0000, the opening movie
   (2 min 34 s), then waits for the map to be loaded (GameSystemActor.EventQueryBancChangeIsLoaded, a case for
   "loaded" only), fades the loading screen out and the game in. Here the movie's step is marked played, and
   the "loaded?" question gets a "not yet" case: wait one frame and ask again (the game's own loop in
   Dm_Kokiri_0045: Event81 waits 1 frame and asks again), so the flow cannot end before the map is loaded.
2. OpeningEvent<Opening_Introduction>: time 06:00, the music stopped, fade out, the quest step Meet_DekuTree
   Step01, then for the scene only: the terrain around the Deku Tree pinned, the camera moved there, 75 frames'
   wait; then Dm_Kokiri_0030 (the Deku Tree sends Navi, 3 min 29 s); then "was it skipped?": not skipped =
   Navi put by Link, the camera in Link's house, 60 frames, fade in, the music, Navi "talked to", autosave
   (skipped = the same without the fade-in). Here the challenge step goes straight to the scene's "played"
   step and on to the not-skipped side, which has the fade-in.
3. In Link's house, opening the door (Obj_Kokiri_Door_A_01, whose BlackboardParamTable names OpenEventName
   Dm_Kokiri_0045) plays Dm_Kokiri_0045: Link walks out, the door opens (KokiriForest_LinkHouseDoor_Open), the
   "Kokiri Forest" title (IsVisitLocation.KokiriForest), Dm_Kokiri_0050 (Saria waves, 19.6 s), Link put next
   to Saria, and Dm_Kokiri_0050_After_Near_End, which starts Saria's speech balloon
   (Dm_Kokiri_0050_After_Near) and is set false by it. The house's logic (Land_Kokiri_House_A_Prefab_5d58)
   deletes that door when Dm_Kokiri_0050 is played, or Link has the Kokiri Sword, or the door flag holds, and
   puts the plain door (Obj_Kokiri_Door_A_04) there when Dm_Kokiri_0050 is played. So a new file starts with
   both played and the door flag (and the title's mark); the balloon's flag is left false.
4. Outside, Saria stops Link (KokiriForest_StopInFrontOfLinkHouse -> Dm_Kokiri_0060, her talk) while
   Dm_Kokiri_0060 is not played and Dm_Kokiri_0045 is: it sets nothing but an autosave. Played from the start.
5. Walking near the house the first time shows the basic controls guide (KokiriForest_Child_Level_All_02_c9a8:
   once Dm_Kokiri_0030 and Dm_Kokiri_0050 are played, two areas send it and set KokiriForest_Tutorial_BasicGuide,
   which deletes them): the flag is set from the start.
6. The Kokiri who stops Link in front of the shop (KokiriForest_Kokiri_011_StopInFrontOfShop_00, two text
   windows; while it is not played, until Goto_HyruleCastle's Step01): played from the start, with the two
   flags it sets (its own, and Area_InterestDisplay_01).
Not changed, found here: the training Kokiri's lessons (KokiriForest_Kokiri_006_*,
Npc_Kokiri_006_Child_PlayingTutorial_OutsideArea*) only start once Link has talked to him: each needs one of
his "ready" flags (KokiriForest_Npc_Kokiri_006_Child_ActionType*_Ready, false on a new file and not saved),
which only his talk's lectures (Npc_Kokiri_006_Child<Talk> -> *_LectureTalk) set. They never stop Link by
themselves.

Phase 2, part 6: item scenes, starting with Saria's gift; the item tutorial screens.
1. Walking onto the bridge (Goto_HyruleCastle<KokiriForest_ArriveLostWood>): fade out, Saria, her fairy, Navi
   and Link warped in front of each other, Dm_Kokiri_0150 (Saria's goodbye, 1 min 42 s), "was it skipped?"
   (not skipped: one more fade-out), Dm_Kokiri_0155 (Saria hands over the Fairy Ocarina: the "You got" window
   and the item added inside the scene's own flow), HyruleField_ChangeENV, then the change of map to Hyrule
   Field. Here both scenes are marked played; after the first one's mark the flow goes straight on (the
   screen is still black from the first fade-out); in the second one's place: fade in (the flow's own
   fade-in's settings), Link holds up the item (Dm_SY_GetInEvent<GetInEvent>, the call every gift makes, as an
   event of its own name, GIFT_EVENT), fade out (the bridge's own fade-out's settings), and on as before. The
   check LW_SARIA_GIFT is that call (GIFT_MOVES: the builder's gifts code gives the check's item there, the
   ocarina itself with the get window, as an item Link can't hold up). The event's row in
   GameAnalyzedEventInfo gets the list of flow files the call runs (SubFlowList: a flow not listed there
   does not run, seen in game; the row had no list).
2. The tutorial screens after an item: every item get (Dm_SY_GetInEvent, Dm_SY_Get, the chests, the shops'
   DisplayShop) calls ActionGuide<ActionGuide> (shops: <ActionGuideForShop>), which opens the item's "how to
   use it" screens (ActionGuide's own entries OpenActionGuideSceen / OpenActionGuideSceenForce, 60 frames'
   wait in front of some in the shops) and clears their UI_IsNeedOpen*ActionGuide flags. In those two entries
   the screen calls and the waits in front of them are left out (a question with nothing left to ask goes
   too); the flags are still cleared, the menu tab still set. Three gets open a screen themselves: the Goron
   Bracelet (Dm_SY_GetInEvent<GetInEvent_Goron>), a dungeon map in a chest (Dm_SY_Treasurebox), and the
   ocarina when Link first comes into Hyrule Field (Dm_SY_BancChangeArrive<..._HyruleField>:
   OpenActionGuideSceenForOcarina, its screen and then the free ocarina playing, Dm_SY_Ocarina): those calls
   are left out (GUIDE_CALLS). Not changed: screens that come from a talk, a sign or Navi (a button press),
   and the one when Link first plays the ocarina (Dm_SY_Ocarina).
3. The Kokiri Sword's chest, while it holds the sword (its opening event Get_StoneOfForest_GetSword is kept
   then; build_mod.CHEST_EVENTS removes it with any other item): the chest's usual opening
   (Dm_SY_Treasurebox: Link holds up the sword, the "You got" window, the sword added; for the sword it ends
   with the screen faded out), then Dm_Kokiri_0063 (Link draws the sword and puts it on his back, 10 s; it
   starts with a fade-in), then Navi's balloon note about Mido. Seen in game (2026-11-29): the whole scene
   still played. Here it is marked played, then the scene's own fade-in, then the note as before. The scene
   also equipped the sword: whether the chest's get alone puts it on Link is to be seen in game.

Used by tools/build_mod.py; tests/cutscene_skip_check.py reads it all back.
"""
from formats import evfl

OPENING_FLOW = 'Event/EventFlow/OpeningEvent.bfevfl'
PLAYED = 'HavePlayedEvent.'                    # the game's "this event has been played" flags: PLAYED + event
TRANSITION = ('EventSystemActor', 'EventTransition')
LOADED_QUERY = ('GameSystemActor', 'EventQueryBancChangeIsLoaded')
WAIT = ('GameSystemActor', 'EventWait')
SKIPPED_QUERY = ('EventSystemActor', 'EventQueryIsEventSkipedMostRecent')
CHALLENGE_STEP = ('ChallengeSystemActor', 'EventExecuteProgressChallengeStep')
# the steps in front of Dm_Kokiri_0030 that only the scene needs (they are left out)
SCENE_ONLY = {('TerrainSystemActor', 'EventTerrainPinResource'), ('EventCamera', 'EventMoveToTargetPosCamera'),
              ('EventSystemActor', 'EventWait')}
LOADING_ENTRY, LOADING_SCENE = 'Opening_LoadingKokiriForest', 'Dm_Kokiri_0000'
INTRO_ENTRY, INTRO_SCENE = 'Opening_Introduction', 'Dm_Kokiri_0030'
# what a new file starts with (the start state): the events a map would start, as played, and what they set
START_FLAGS = (
    (PLAYED + 'Dm_Kokiri_0045', 'true'),        # Link walks out of his house (the door's event)
    (PLAYED + 'Dm_Kokiri_0050', 'true'),        # Saria waves (started by Dm_Kokiri_0045)
    ('KokiriForest_LinkHouseDoor_Open', 'true'),    # set by Dm_Kokiri_0045
    ('IsVisitLocation.KokiriForest', 'true'),   # the "Kokiri Forest" title in Dm_Kokiri_0045: the map is open
    (PLAYED + 'Dm_Kokiri_0060', 'true'),        # Saria stops Link outside his house
    ('KokiriForest_Tutorial_BasicGuide', 'true'),   # the basic controls guide by the house
    (PLAYED + 'KokiriForest_Kokiri_011_StopInFrontOfShop_00', 'true'),   # the Kokiri in front of the shop
    ('KokiriForest_Kokiri_011_StopInFrontOfShop_00', 'true'),           # ... and the two flags it sets
    ('Area_InterestDisplay_01', 'true'),
)
# left false on purpose: Dm_Kokiri_0050_After_Near_End would start Saria's speech balloon
NOT_STARTED = ('Dm_Kokiri_0050_After_Near_End',)


def _name(fc, e):
    a = fc.actors[e.actor]
    if e.type == 'action':
        return a.name, a.actions[e.action]
    if e.type == 'switch':
        return a.name, a.queries[e.query]
    return None


def _one(hits, what):
    if len(hits) != 1:
        raise SystemExit('%s: %s: found %d, expected 1 (game files differ from what this was made for)'
                         % (OPENING_FLOW, what, len(hits)))
    return hits[0]


def transition(fc, start, scene):
    """the step reachable from event `start` that plays `scene`"""
    return _one([i for i in fc.reachable(start) if fc.events[i].type == 'action'
                 and _name(fc, fc.events[i]) == TRANSITION
                 and (fc.events[i].params or {}).get('EventName') == scene], 'the step that plays %s' % scene)


def _actor(fc, actor):
    """index in `fc` of the plain actor of this name, added as the other flow has it when there is none"""
    for i, a in enumerate(fc.actors):
        if a.name == actor.name and not a.secondary:
            return i
    if actor.secondary or actor.argument or actor.entry_point is not None:
        raise SystemExit('actor %s of the flow copied from is not a plain one' % actor.name)
    return fc.add_actor(actor.name, params=evfl.Params(actor.params) if actor.params is not None else None,
                        cut=actor.cut)


def played_step(fc, set_template, scene, next):
    """the game's own step that marks `scene` played; set_template: (actor, action, parameters) of a step that
    sets a saved yes/no to yes (build_mod.key_set_template)"""
    actor, action, params = set_template
    p = evfl.Params(params)
    if p.get('Value') is not True or p.get('Index') != -1:
        raise SystemExit('the step copied to mark a scene played does not set a flag to yes')
    p['GameDataName'] = PLAYED + scene
    return fc.add_action(_actor(fc, actor), action, p, next=next)


def opening_edit(fc, set_template):
    """the new-file opening (OPENING_FLOW) with its two scenes marked played instead of played; returns lines
    saying what was changed"""
    said = []
    # 1. the opening movie, then "is the map loaded?" with a "not yet" case that waits a frame and asks again
    start = fc.entry_point(LOADING_ENTRY).main
    t = transition(fc, start, LOADING_SCENE)
    sw = fc.events[t].next
    if sw is None or fc.events[sw].type != 'switch' or _name(fc, fc.events[sw]) != LOADED_QUERY \
            or [v for v, _ in fc.events[sw].cases] != [1]:
        raise SystemExit('%s<%s>: the step after %s is not "is the map loaded?" with one case'
                         % (OPENING_FLOW, LOADING_ENTRY, LOADING_SCENE))
    s = played_step(fc, set_template, LOADING_SCENE, sw)
    if fc.repoint(t, s, keep=(s,)) != 1:
        raise SystemExit('%s<%s>: %s is not reached once' % (OPENING_FLOW, LOADING_ENTRY, LOADING_SCENE))
    tpl = fc.events[_one([i for i in fc.reachable(start) if fc.events[i].type == 'action'
                          and _name(fc, fc.events[i]) == WAIT], 'the wait after the loading screen')]
    p = evfl.Params(tpl.params)
    p['Frames'], p['IsWaitEnd'] = 1, True
    w = fc.add_action(tpl.actor, WAIT[1], p, next=sw)
    fc.events[sw].cases.append((0, w))
    said.append('%s: %s marked played (%s), "is the map loaded?" (%s) waits a frame (%s) and asks again '
                'until it is' % (LOADING_ENTRY, LOADING_SCENE, fc.events[s].name, fc.events[sw].name,
                                 fc.events[w].name))
    # 2. the Deku Tree sending Navi: the challenge step goes to the "played" step, then the not-skipped side
    start = fc.entry_point(INTRO_ENTRY).main
    t = transition(fc, start, INTRO_SCENE)
    sk = fc.events[t].next
    if sk is None or fc.events[sk].type != 'switch' or _name(fc, fc.events[sk]) != SKIPPED_QUERY \
            or sorted(v for v, _ in fc.events[sk].cases) != [0, 1]:
        raise SystemExit('%s<%s>: the step after %s is not "was it skipped?"' % (OPENING_FLOW, INTRO_ENTRY,
                                                                                INTRO_SCENE))
    not_skipped = dict(fc.events[sk].cases)[0]
    c = _one([i for i in fc.reachable(start) if fc.events[i].type == 'action'
              and _name(fc, fc.events[i]) == CHALLENGE_STEP], 'the quest step in front of %s' % INTRO_SCENE)
    dropped, prev, i = [], c, fc.events[c].next
    while i != t:
        if i is None or fc.events[i].type != 'action' or _name(fc, fc.events[i]) not in SCENE_ONLY \
                or fc.links_to(i) != [prev]:
            raise SystemExit('%s<%s>: a step between the quest step and %s that is not only for the scene'
                             % (OPENING_FLOW, INTRO_ENTRY, INTRO_SCENE))
        dropped.append(i)
        prev, i = i, fc.events[i].next
    s = played_step(fc, set_template, INTRO_SCENE, not_skipped)
    fc.events[c].next = s
    if t in fc.reachable(start) or sk in fc.reachable(start):
        raise SystemExit('%s<%s>: %s is still reached' % (OPENING_FLOW, INTRO_ENTRY, INTRO_SCENE))
    said.append('%s: %s marked played (%s) right after the quest step (%s), then its "not skipped" side (%s, '
                'which fades in); left out, only for the scene: %s' % (
                    INTRO_ENTRY, INTRO_SCENE, fc.events[s].name, fc.events[c].name,
                    fc.events[not_skipped].name,
                    ', '.join('%s %s' % (fc.events[x].name, _name(fc, fc.events[x])[1]) for x in dropped)))
    fc.update_entry_points()
    return said


# part 6: Saria's gift on the bridge
BRIDGE_FLOW = 'Event/EventFlow/Goto_HyruleCastle.bfevfl'
BRIDGE_ENTRY = 'KokiriForest_ArriveLostWood'       # also the event's row in GameAnalyzedEventInfo
BRIDGE_SCENES = ('Dm_Kokiri_0150', 'Dm_Kokiri_0155')   # Saria's goodbye, Saria handing over the ocarina
FADE_IN = ('UISystemActor', 'EventEventFadeIn')
FADE_OUT = ('UISystemActor', 'EventEventFadeOut')
GIFT_CALL = ('Dm_SY_GetInEvent', 'GetInEvent')     # Link holds up the item: the call every gift makes
DIRECT_CALL = ('GetPouchContent', 'GetPouchContentByActorName')   # an item he can't hold up: the window alone
GIFT_EVENT = 'NX2_SariaGift'                       # the name of the new call (the check's data names it)
SARIA_ITEM = 'Item_Ocarina_Fairy'
# checks whose cutscene gift becomes a gift (a call of GIFT_CALL): check id -> (the cutscene it was, its data
# as a gift: what build_mod.plan_gifts reads)
GIFT_MOVES = {'LW_SARIA_GIFT': ('Dm_Kokiri_0155', {'flow': 'Goto_HyruleCastle', 'event': GIFT_EVENT,
                                                   'item': SARIA_ITEM})}

# the item tutorial screens
GUIDE_FLOW = 'Event/EventFlow/ActionGuide.bfevfl'
GUIDE_ENTRIES = ('ActionGuide', 'ActionGuideForShop')     # what the item gets call
GUIDE_SCREENS = ('OpenActionGuideSceen', 'OpenActionGuideSceenForce')   # ActionGuide's entries that open one
WAITS = {('GameSystemActor', 'EventWait'), ('EventSystemActor', 'EventWait')}
# gets that open a screen themselves: flow -> the ActionGuide entry they call (once each)
GUIDE_CALLS = {
    'Event/EventFlow/Dm_SY_GetInEvent.bfevfl': 'OpenActionGuideSceen',          # the Goron Bracelet
    'Event/EventFlow/Dm_SY_Treasurebox.bfevfl': 'OpenActionGuideSceen',         # a dungeon map in a chest
    'Event/EventFlow/Dm_SY_BancChangeArrive.bfevfl': 'OpenActionGuideSceenForOcarina',   # first in Hyrule Field
}

# the Kokiri Sword's chest (its opening event Get_StoneOfForest_GetSword, kept while it holds the sword)
SWORD_FLOW = 'Event/EventFlow/Get_StoneOfForest.bfevfl'
SWORD_ENTRY = 'GetSword'
SWORD_SCENE = 'Dm_Kokiri_0063'                     # Link draws the sword and puts it on his back
SWORD_SCENE_FLOW = 'Event/EventFlow/Dm_Kokiri_0063.bfevfl'
SWORD_SCENE_ENTRY = 'C01'                          # what its EntryPoint0 calls: the scene itself


def _only(hits, where, what):
    if len(hits) != 1:
        raise SystemExit('%s: %s: found %d, expected 1 (game files differ from what this was made for)'
                         % (where, what, len(hits)))
    return hits[0]


def bridge_edit(fc, set_template):
    """Saria's goodbye on the bridge (BRIDGE_FLOW<BRIDGE_ENTRY>) marked played, and in place of her handing
    over the ocarina: fade in, Link holds up SARIA_ITEM (the event GIFT_EVENT), fade out; returns lines saying
    what was changed"""
    where = '%s<%s>' % (BRIDGE_FLOW, BRIDGE_ENTRY)
    start = fc.entry_point(BRIDGE_ENTRY).main
    goodbye, handover = (_only([i for i in fc.reachable(start) if fc.events[i].type == 'action'
                                and _name(fc, fc.events[i]) == TRANSITION
                                and (fc.events[i].params or {}).get('EventName') == s], where,
                               'the step that plays %s' % s) for s in BRIDGE_SCENES)
    sk = fc.events[goodbye].next
    if sk is None or fc.events[sk].type != 'switch' or _name(fc, fc.events[sk]) != SKIPPED_QUERY \
            or sorted(v for v, _ in fc.events[sk].cases) != [0, 1]:
        raise SystemExit('%s: the step after %s is not "was it skipped?"' % (where, BRIDGE_SCENES[0]))
    cases = dict(fc.events[sk].cases)
    on = cases[1]                                  # skipped: straight on
    fade_again = cases[0]                          # not skipped: one more fade-out, then the same
    if fc.events[fade_again].type != 'action' or _name(fc, fc.events[fade_again]) != FADE_OUT \
            or fc.events[fade_again].next != on:
        raise SystemExit('%s: "was it skipped?" is not "fade out or not, then on"' % where)
    if fc.events[on].type != 'action' or fc.events[on].next != handover:
        raise SystemExit('%s: %s does not follow one step after %s' % (where, BRIDGE_SCENES[1], BRIDGE_SCENES[0]))
    after = fc.events[handover].next
    first_fade = _only([i for i in fc.reachable(start) if fc.events[i].type == 'action'
                        and _name(fc, fc.events[i]) == FADE_OUT and i != fade_again], where, 'the first fade-out')
    # (it is one branch of a fork in front of the scene: the screen is black when the scene would start)
    fade_in = _only([i for i, e in enumerate(fc.events) if e.type == 'action' and _name(fc, e) == FADE_IN],
                    BRIDGE_FLOW, 'the fade-in')
    ui = fc.events[first_fade].actor
    out = fc.add_action(ui, FADE_OUT[1], evfl.Params(fc.events[first_fade].params), next=after)
    get = fc.add_subflow(GIFT_CALL[0], GIFT_CALL[1], evfl.Params(ActorName=SARIA_ITEM), next=out, name=GIFT_EVENT)
    fin = fc.add_action(ui, FADE_IN[1], evfl.Params(fc.events[fade_in].params), next=get)
    p2 = played_step(fc, set_template, BRIDGE_SCENES[1], fin)
    fc.events[on].next = p2
    p1 = played_step(fc, set_template, BRIDGE_SCENES[0], on)
    if fc.repoint(goodbye, p1, keep=(p1,)) != 1:
        raise SystemExit('%s: %s is not reached once' % (where, BRIDGE_SCENES[0]))
    gone = [i for i in (goodbye, sk, fade_again, handover) if i in fc.reachable(start)]
    if gone:
        raise SystemExit('%s: %s still reached' % (where, ', '.join(fc.events[i].name for i in gone)))
    fc.update_entry_points()
    return ['%s: %s marked played (%s), then straight on (%s); %s marked played (%s), then fade in (%s), Link '
            'holds up %s (%s, %s<%s>), fade out (%s), then on as before (%s)'
            % (BRIDGE_ENTRY, BRIDGE_SCENES[0], fc.events[p1].name, fc.events[on].name, BRIDGE_SCENES[1],
               fc.events[p2].name, fc.events[fin].name, SARIA_ITEM, GIFT_EVENT, GIFT_CALL[0], GIFT_CALL[1],
               fc.events[out].name, fc.events[after].name)]


def sword_edit(fc, scene_fc, set_template):
    """the Kokiri Sword's chest (SWORD_FLOW<SWORD_ENTRY>): SWORD_SCENE marked played instead of played, then the
    scene's own fade-in (scene_fc: the scene's flow); returns lines saying what was changed"""
    where = '%s<%s>' % (SWORD_FLOW, SWORD_ENTRY)
    start = fc.entry_point(SWORD_ENTRY).main
    t = _only([i for i in fc.reachable(start) if fc.events[i].type == 'action'
               and _name(fc, fc.events[i]) == TRANSITION
               and (fc.events[i].params or {}).get('EventName') == SWORD_SCENE], where,
              'the step that plays %s' % SWORD_SCENE)
    after = fc.events[t].next
    fade = _only([i for i in scene_fc.reachable(scene_fc.entry_point(SWORD_SCENE_ENTRY).main)
                  if scene_fc.events[i].type == 'action' and _name(scene_fc, scene_fc.events[i]) == FADE_IN],
                 SWORD_SCENE_FLOW, 'the fade-in')
    ui =_actor(fc, scene_fc.actors[scene_fc.events[fade].actor])
    fin = fc.add_action(ui, FADE_IN[1], evfl.Params(scene_fc.events[fade].params), next=after)
    p = played_step(fc, set_template, SWORD_SCENE, fin)
    if fc.repoint(t, p, keep=(p,)) != 1:
        raise SystemExit('%s: %s is not reached once' % (where, SWORD_SCENE))
    if t in fc.reachable(start):
        raise SystemExit('%s: %s still reached' % (where, SWORD_SCENE))
    fc.update_entry_points()
    return ['%s: %s marked played (%s), then the scene\'s own fade-in (%s), then on as before (%s)'
            % (SWORD_ENTRY, SWORD_SCENE, fc.events[p].name, fc.events[fin].name,
               fc.events[after].name if after is not None else 'the end')]


def flows_run(read_flow, calls):
    """the flow files that can run from the calls [(flow, entry point)], those flows included: what an event's
    SubFlowList names. read_flow(name) -> flowchart"""
    seen, files, todo = set(), set(), list(calls)
    while todo:
        f, entry = todo.pop()
        if (f, entry) in seen:
            continue
        seen.add((f, entry))
        files.add(f)
        fc = read_flow(f)
        for i in fc.reachable(fc.entry_point(entry).main):
            e = fc.events[i]
            if e.type in ('subflow', 'callswitch'):
                todo.append((e.flowchart or f, e.entry))
    return sorted(files)


def bridge_row(rows, flows):
    """the bridge event's row in GameAnalyzedEventInfo (`rows`: the table's list of rows) names the flow files
    its new call runs (it names none in the game's files)"""
    row = _only([r for r in rows if r['__RowId'] == BRIDGE_ENTRY], 'GameAnalyzedEventInfo', 'the row ' + BRIDGE_ENTRY)
    if 'SubFlowList' in row:
        raise SystemExit('GameAnalyzedEventInfo: %s already names flow files' % BRIDGE_ENTRY)
    row['SubFlowList'] = list(flows)


def _bypass(fc, drop, waits_too=False, within=None):
    """the events `drop` (steps with one way on) are left out: whatever led to one goes where it went; a wait
    that led into one goes too (waits_too); a question left with nothing to ask goes too. Only events
    reachable from `within` (event indexes) are rewired (default: all). Returns the indexes left out."""
    drop = set(drop)
    area = set(range(len(fc.events))) if within is None else {i for s in within for i in fc.reachable(s)}

    def skip(i):
        while i is not None and i in drop:
            i = fc.events[i].next
        return i

    changed = True
    while changed:
        changed = False
        for i in sorted(area - drop):
            e = fc.events[i]
            if waits_too and e.type == 'action' and _name(fc, e) in WAITS and e.next in drop:
                drop.add(i)
                changed = True
            elif e.type == 'switch' and e.cases and all(skip(c) is None for _, c in e.cases):
                drop.add(i)
                changed = True
    for i in sorted(area - drop):
        e = fc.events[i]
        if e.type == 'switch':
            e.cases = [(v, skip(c)) for v, c in e.cases if skip(c) is not None]
        elif e.type == 'fork':
            if any(f in drop for f in e.forks):
                raise SystemExit('%s: a branch to leave out starts a fork' % fc.name)
        else:
            e.next = skip(e.next)
    for ep in fc.entry_points:
        if ep.main in drop:
            if skip(ep.main) is None:
                raise SystemExit('%s<%s>: nothing would be left' % (fc.name, ep.name))
            ep.main = skip(ep.main)
    fc.update_entry_points()
    return sorted(drop)


def guides_edit(fc):
    """ActionGuide's entries GUIDE_ENTRIES without their screens (GUIDE_SCREENS) and the waits in front of
    them; returns lines saying what was changed"""
    starts = [fc.entry_point(n).main for n in GUIDE_ENTRIES]
    reach = {i for s in starts for i in fc.reachable(s)}
    calls = [i for i in sorted(reach) if fc.events[i].type == 'subflow' and fc.events[i].flowchart == ''
             and fc.events[i].entry in GUIDE_SCREENS]
    if not calls:
        raise SystemExit('%s: no screens in %s (game files differ from what this was made for)'
                         % (GUIDE_FLOW, ', '.join(GUIDE_ENTRIES)))
    others = {i for ep in fc.entry_points if ep.name not in GUIDE_ENTRIES for i in fc.reachable(ep.main)}
    dropped = _bypass(fc, calls, waits_too=True, within=starts)
    if set(dropped) & others:
        raise SystemExit('%s: a step left out also runs from other entry points' % GUIDE_FLOW)
    return ['%s, %s: the tutorial screens left out (%s), with the waits and questions only for them (%s)'
            % (GUIDE_FLOW.split('/')[-1], ' and '.join(GUIDE_ENTRIES),
               ', '.join('%s %s' % (fc.events[i].name, fc.events[i].entry) for i in calls),
               ', '.join(fc.events[i].name for i in dropped if i not in calls) or '-')]


def guide_call_edit(fc, path):
    """the one call of ActionGuide<GUIDE_CALLS[path]> in this get's flow is left out; returns lines saying what
    was changed"""
    entry = GUIDE_CALLS[path]
    i = _only([k for k, e in enumerate(fc.events) if e.type == 'subflow' and e.flowchart == 'ActionGuide'
               and e.entry == entry], path, 'the call of ActionGuide<%s>' % entry)
    if _bypass(fc, [i]) != [i]:
        raise SystemExit('%s: more than the screen would be left out' % path)
    return ['%s: the tutorial screen ActionGuide<%s> left out (%s)' % (path.split('/')[-1], entry, fc.events[i].name)]
