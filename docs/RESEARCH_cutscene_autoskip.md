# Research: cutscenes and useless text skipped automatically (2026-11-28)

The user, 2026-11-28: cutscenes skipped automatically, "like they are in normal randomizers"; a cutscene that
gives an item (Saria's gift) fades out at the trigger, skips, and fades back in where Link gets the item;
useless text (Navi, tutorials, the Kokiri at the shop...) skipped; "ideally the player should load in and not
be stopped". This reopens decision 48 (the game's own skip is enough) and changes decision 15.

Research only: nothing built, nothing in the game's folder touched. Everything below was read from the game's
files with the project's own readers (`formats/evfl.py`, `tools/cutscene_list.py`, `tools/start_state.py`).

## 1. How the game skips today
- **Timeline and movie cutscenes (108 story scenes, 1 h 57 min in all)** are each run by a flow step
  `EventSystemActor.EventTransition` (`EventName` = the scene) in a "lead-in" flow. **Every one of the 108 is
  started that way;** none is started straight from a map. Right after it the flow usually asks
  `EventQueryIsEventSkipedMostRecent` (was it skipped?) to pick a fade.
  Example, walking onto the bridge (`Goto_HyruleCastle`, entry `KokiriForest_ArriveLostWood`): fade out ->
  warp Saria, Navi, Link -> `EventTransition Dm_Kokiri_0150` (Saria's goodbye, 1 min 42 s) -> skipped? ->
  `EventTransition Dm_Kokiri_0155` (the ocarina) -> `HyruleField_ChangeENV = true` -> change map to Hyrule Field.
- **A timeline file cannot set a flag or give an item** (found in phase 1): whatever a timeline scene "does"
  is in the flow around it. So leaving a timeline out loses nothing but the film.
- **Flowchart cutscenes (210 story scenes)** are flows themselves: camera, animation, talk and wait steps
  mixed with the steps that matter. 123 set flags or quest steps, 39 give items, 88 have text. The game's
  own skip region exists in 9 of them (the Great Fairies): `EventTriggerSkipAcceptStart` marks the start,
  and a skip jumps to `EventTriggerSkipEnd`, placed **just before the item is handed over**
  (`Dm_SY_GetInEvent`). That is the game's own "skip to the item get".
- **"Played"** is saved per event: `HavePlayedEvent.<event>`, a Bool field of a struct with 3,647 fields
  (one per event). Map logic asks it (e.g. the bridge's trigger area is gone once `Dm_Kokiri_0150` is
  played; Saria stops Link at his house while `Dm_Kokiri_0060` is not played). **The game's own flows set
  these fields themselves** (26 steps `EventTriggerSetGameDataBool HavePlayedEvent.<event> = true`, e.g. in
  `AllSage`, `Defeat_Ganon`, `Dm_SY_BancChangeArrive`).

## 2. Ways to end a cutscene by itself
**A. Data only, "mark it played" (timelines and movies).** In the lead-in flow, replace
`EventTransition <scene>` with `EventTriggerSetGameDataBool HavePlayedEvent.<scene> = true`. Every step after
it (flags, items, the next scene, the change of map) still runs, and every "has it been played?" stays true.
One kind of edit for all 108 scenes, all in flow files the builder already reads and writes byte for byte.
To see in game: the fades (the flow fades out before and expects the scene to fade in after: where the
fade-in comes from when no scene runs), and where Link stands afterwards (lead-ins warp him before the scene;
a scene's last frame may also place him).

**B. Data only, "condensed" flowchart scenes.** For a flowchart scene: keep its branches and every step that
changes the game (flags, quest steps, items, the next event, a change of map, warps of Link, autosave, time of
day) and drop the camera, animation, voice, talk, effect and wait steps. `tools/cutscene_list.py` already
sorts steps into these groups (`flow_facts`), so a read-back can prove nothing that matters was dropped. Same
"mark it played" when a lead-in starts it by `EventTransition`.

**C. A code patch** that makes the game press skip by itself (the game's own skip, in every scene). Closest
to "normal randomizers" and covers everything at once, but the project has never patched the game's code
(only romfs files), and finding the spot means reading the game's program. Not researched further: no data
for it in the files.

Recommended: **A for timelines and movies, B for flowchart scenes**, area by area as the roadmap goes, each
area's scenes in its own part with an in-game round.

## 3. Item scenes: fade out, skip, fade in at the item get
The game has a stand-alone "Link holds the item up" step: `Dm_SY_GetInEvent`, entry `GetInEvent` (pose,
fanfare, item window, the item added; 60 entries for shops, bottles, the Great Fairies...). The Great Fairy
scenes already call it at the end of their own skip.

Saria's gift, as it would be built: the bridge flow fades out (it does already, `Event21`), marks
`Dm_Kokiri_0150` played (no film), then instead of `Dm_Kokiri_0155` (440 frames: Saria hands it over, then
`GetPouchContent<DisplayGetByActorName>` and `EventTriggerAddOrRemovePouchContent` at its `Event77`/`Event68`):
fade in -> `Dm_SY_GetInEvent<GetInEvent>` with the check's item -> fade out -> Hyrule Field as now.
`HavePlayedEvent.Dm_Kokiri_0155` is asked by nothing. The check's item goes in the get step (the builder's
`LW_SARIA_GIFT` edits the scene's own two steps today; it would edit this one instead).
The other 38 flowchart scenes that give something get the same shape: their item steps become one
`GetInEvent` per item, after a fade-in.

## 4. Useless text: what it is and what it sets
**Walk-in events** (a map starts them when Link walks into an area, no button): 236 in the whole game, 26 in
the forest areas. Each is gated by "not played" (or a flag of its own), so it is removed by starting a new
file with it played and its own flags set. The forest's text ones:

| Event | Text windows | Sets (would be set from the start) |
|---|---|---|
| `KokiriForest_Kokiri_011_StopInFrontOfShop_00` (the Kokiri who stops Link at the shop) | 2 | `KokiriForest_Kokiri_011_StopInFrontOfShop_00`, `Area_InterestDisplay_01` |
| `KokiriForest_StopInFrontOfLinkHouse` -> `Dm_Kokiri_0060` (Saria at Link's house) | scene | autosave only |
| `KokiriForest_Kokiri_006_Backflip_00`, `_JumpSlash_00`, `Npc_Kokiri_006_Child_PlayingTutorial_OutsideArea`, `_Crawl` (the training Kokiri's lessons) | 11, 12, 1, 2 | `ActionGuide_IsRequestTutorialScreen`, the Kokiri's own lesson flags (`..._ActionTypeZero_Ready`, `..._ActionSuccess_once`, `..._ActionTypeD_Clear`, `..._ActionTypeA_Ready`) |
| `KokiriForest_Get_StoneOfForest_Completed_Event` -> `Dm_Kokiri_0145` (Mido after the Deku Tree) | 2 | `KokiriForest_Npc_Kokiri_Mido_Child_Blocker` (Mido's wall), `Get_StoneOfForest_Complete_Mido_TalkEnd`, autosave: **needed**, so condensed (B), not removed |

**Tutorial screens after an item:** `ActionGuide<ActionGuide>`, called from the item get
(`Dm_SY_GetInEvent`), opens the "how to use it" screens (flags `UI_IsNeedOpenPlusMenu...ActionGuide`). One
edit, that entry ending at once, would remove them for every item.

**Navi:** 116 events. Her hints (`NaviHint_*`, 7; `Navi_EnemyHint_*`, one per enemy) are asked for by the
player (the button, targeting). Her balloon notes have 512 "seen" flags (`HavePlayedNaviBalloonMessage.typeNNN`)
and the game sets two of them from flows. Which of hers stop Link without a button press is to be seen in
game; the list can say which ones the maps start.

**NPC first talks:** 405 "talked" flags (`HaveTalked_Special.*`) are set by flows; setting them from the start
would change what NPCs say. Not proposed: talking is a button press.

## 5. Loading straight into play on a new file
What runs on a new file, in order (all from the game's files):
1. `Opening_LoadingKokiriForest` (sequence `Opening.module`) -> `Dm_Kokiri_0000`, the opening movie, 2 min 34 s
   (the only scene with the game's skip turned off; `skippable_opening` opens it).
2. `Opening_Introduction`: time 06:00, quest step `Meet_DekuTree` Step01, autosave -> `Dm_Kokiri_0030`, the
   Deku Tree sends Navi, 3 min 29 s.
3. `Dm_Kokiri_0045`, Link wakes and the house door opens: `KokiriForest_LinkHouseDoor_Open`, the "Kokiri
   Forest" title, `Dm_Kokiri_0050_After_Near_End` -> `Dm_Kokiri_0050`, 19.6 s.
4. Outside, Saria stops Link (`Dm_Kokiri_0060`) while it is not played.
So: 1 and 2 by A (their steps kept), 3 by B (its three flags kept), 4 by starting the file with
`HavePlayedEvent.Dm_Kokiri_0060` set. The start state can set struct fields already (the dungeon records),
so `HavePlayedEvent.<event>` from the start is the same kind of node. To see in game: where Link appears
(in the house or at its door) when the wake-up scene is cut.

## 6. What this does not settle (questions for the user)
1. Always on, or a setting (decision 15 has it as a setting)? **Answered 2026-11-28: always on.**
2. Which texts count as useless: the walk-in talks above (shop Kokiri, Saria at the house, the training
   Kokiri's lessons), the item tutorial screens, Navi's balloon notes? Anything to keep?
   **Answered: "all of those are uselss".**
3. Story scenes that only talk (the Deku Tree's speech, Mido after the Deku Tree): condensed to their flags
   with no text at all, or keep a line? **Answered: "story scenes that are only talk should be skipped when
   possible".**
4. Part 5 (Lost Woods) before or after this work? **Answered: "Cutscenes first".**

Recorded as decision 54 (`docs/ROADMAP_DECISIONS.md`), with its parts in `docs/ROADMAP.md`, phase 2.
