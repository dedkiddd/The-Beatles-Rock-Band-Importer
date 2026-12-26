# Venues, dreamscapes and mics

## Where everyone stands
Each venue has a `P9WaypointConfiguration` table: one spot per mic setup for each Beatle, mic and movable prop. An entry is a name, then 11 blocks of 49 bytes (12 big-endian floats and a flag). All zeros means "not set".

The 11 setups, in order: JohnPaul, Paul, GeorgeJohnPaul, George, John, Ringo, KeyboardJohn, KeyboardPaul, KeyboardGeorge, Sitar, RingoSolo. The default is Paul.

If an object and its group both have an entry, the **group's** wins. That's how Abbey Road's drum screen ends up behind Ringo.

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
