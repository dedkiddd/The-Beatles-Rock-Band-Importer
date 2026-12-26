# Venues, dreamscapes and mics

## Where everyone stands
Each venue has a `P9WaypointConfiguration` table: one spot per mic setup for each Beatle, mic and movable prop. An entry is a name, then 11 blocks of 49 bytes (12 big-endian floats and a flag). All zeros means "not set". For the Beatles the flag is **stand (1) or sit (0)**.

The 11 setups, in order: JohnPaul, Paul, GeorgeJohnPaul, George, John, Ringo, KeyboardJohn, KeyboardPaul, KeyboardGeorge, Sitar, RingoSolo. The default is Paul.

If an object and its group both have an entry, the **group's** wins. That's how Abbey Road's drum screen ends up behind Ringo.

## Sitting
When the flag says sit, a guitarist uses the `sit` clip group of his `guitar_dream_*` body set (`g_seated_play_02` and so on). Some setups put him next to the couch, a chair or a stool. A few have no seat anywhere near him, and none was found in the files, so the importer adds one of the studio's chairs. That part is a stand-in.

![George sitting](../images/george_sits.jpg)

## Song tracks (`song.anim`, 30 fps)
- `configuration`: mic setup changes
- `scenetrigger`: set changes
- `dream_outfit`: studio and dream outfit swaps
- `shot`: camera cuts
- `sing_<member>`: how far he leans in to the mic

## Dreamscapes
- A song's `MiniVenues` and `Scenes` list its sets, found under `world/dreamscape/`.
- Set milos have other directories nested inside them.
- `WorldInstance` objects are props loaded from `world/shared/`.
- Event triggers start `PropAnim`s, which show, hide, move, fade and color things. If start and end are equal, it holds that frame.
- `ScreenMask`s are full-screen color or texture layers. A negative draw order puts them behind the scene.

## Leaning in to the mic
Each Beatle's rig has a `mic.ikhead` that bends the spine and head so his mouth reaches the mic, driven by `sing_<member>`.
