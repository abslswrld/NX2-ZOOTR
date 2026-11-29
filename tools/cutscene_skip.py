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
