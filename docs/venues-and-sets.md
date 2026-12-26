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

## Showing and hiding set pieces
An `EventTrigger` (rev 12) holds, in order: its anims, its sounds, a list of names to **show**, then a list of names to **hide** (each with a delay). I Am the Walrus is built on this: `walrus_clouds` shows `clouds.grp` and hides the wall, tunnel, waves and bullseye groups. A piece is only visible while it and every group it's in are showing.

## Backdrops that follow the camera
The Walrus clouds, waves, tunnels and bullseyes are groups whose parent is `world.cam`, so they move with the game's camera and always fill the view. Their positions in the file are just where that camera was when the set was saved. The importer hangs them on the current shot's camera, 20 times farther away and 20 times bigger, so they look the same but stay behind the band. Each is lit as if it were still next to its own light.

An `Environ` can also carry its own color matrix. The Walrus backdrops use one that pushes the colors much harder.

## Fur
Two of the materials in John's walrus suit point to a `Fur` object: number of layers, thickness in inches, then curl and tint settings. The game draws the suit again for each layer, a bit further out each time, and the texture's alpha decides where the strands are. The importer does the same with geometry nodes, without the curl or the wind.

## Song info
Each song's milo holds a `P9SongPref` object with its venue, sets, outfits, instruments, tempo and camera style, plus the four `.lipsync` files. The importer reads them from there, so songs don't need to be unpacked first.
