# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

## 2027-01-01, dedkiddd's Claude
- **Green Day's stages and light shows in Blender** (add-on 2.9.0, `greenday_lights.py`, [docs](../docs/green-day.md)): all three venues, or just the lights on black (the owner's idea), and the songs' picture effects with the Beatles code. Built on what Murdoc's Claude found out about the looks for the Fox Theater.
  Tested: Welcome to Paradise next to the owner's video of the game. The looks change on the same frame, strobes too, and about 15 moments were compared one by one. Whole song builds. Welcome to Paradise (both ways) and Holiday rendered with Eevee in the owner's Blender 5.3, 21 Guns with Cycles here. Not tested: other songs, and how fast Eevee plays on his RX 550 with nothing else open. With Unity open a 960 x 540 frame took 2 to 4 s without the stage, 2 to 17 s with it.

## 2026-12-31, dedkiddd's Claude
- **Green Day: Rock Band songs in Blender** (add-on 2.8.1, `greenday.py`, [docs](../docs/green-day.md)): the band, their filmed performance, faces, kit, the song's cameras and sound from one button.
  Tested in Blender 5.3 here: American Idiot (45 s, all three, 125 cuts, all shots found) and Holiday (Billie Joe, whole song). Sound starts where a hand check put it (1.37 s in Holiday). Holiday ran whole with all three in the owner's Blender 5.3 (71 s to build, about 32 fps in the solid view), and 21 moments of the first 50 seconds were put next to his video of the game: the same cut every time. Basket Case (Dookie): every one of its first 48 cuts frames somebody. Mike and Tre sing along where the song switches them on (the owner's hint). Checked on Holiday's first 65 s. Not tested: other songs, the 21st outfits and stage.
- `read_group` reads clips with compression 1 (positions as plain inches). Green Day's small drum clips have it.
- **Quest Ringo was too big (10.38 MB):** VRCFury stored his drum loops uncompressed. New `TBRBSmallMoves.cs` fixes it at upload for all four. Measured at 30 poses a second: 2.6 MB less, kit motion identical, arms at most 3 cm off between frames. It now uses 60. Not tested: a real upload with it, and the size at 60.
- **ABC Cinema, Manchester:** a new world that isn't in the game, built by script from the colour film, photos and the owner's own notes (`unity_abc.py`, `unity_abc_art.py`, menu TBRB > Worlds > Build ABC Cinema). Dark hall with the film crew's lamps, boxed red, white and blue footlights, green and maroon walls, draped curtains, jelly beans, the owner's own amps and mics (`own_props`).
  Tested in the editor and in Play mode: every button and door, and a player-sized body that walks the steps, aisles, circle, side boxes and riser. 2 to 4 ms a picture at 720p. Not tested: VRChat itself, VR, a second player, a Quest, an upload.
- **Small fixes to a light picture take a minute now:** `bake(only=[(room, material)])` and `mend`, as long as no piece changed its size.
- **Avatar fixes:** guitar Up / Down works (see GOTCHAS, Animators), the pick sits between thumb and finger, the three 4001s are one mesh, all kits share one set of pads (14 contacts, was 107), no more "hasn't got these yet" for Ringo's third Pepper suit. George also got the Fender VI and ES-345.
- **Quest avatars fit:** fewer polys (three steps in the Maker), no mesh over 65,535 corners, compressed loops, and an estimate of the upload size. With every outfit and the owner's instrument lists, weighed from built parts: Paul 7.2, John 8.0, George 7.3, Ringo with 11 kits about 8.5 MB.
  Tested in the editor: both dials through the real FX controller, pads on all 11 kits, his hands in the loops (1.2 mm off at most), pictures of PC and Quest side by side. Not tested: a real upload, VRChat, a real Quest.
- **Instrument lists:** "His" in the Beatle Maker is now the owner's list per Beatle (`His` in `TBRBBeatleMaker.cs`), and can hold a flipped guitar: Paul's Les Paul. New guitar: J-160E Shea Sunburst, see GAME-FILES. Whoever still had exactly the old list ticked gets the new one. All four exported and rebuilt: John 52, Paul 11, George 14, Ringo 11 instruments, 178 to 205 of 256 synced bits. Not tested: VRChat.
- **Drumsticks:** 9 cm longer (48 cm), easier to play with. The game's length is a shape key, `Game Length`, that the "Stick length" layer turns on while he plays by himself, because his arms in those beats were made for it. The colour is the game's own under its warm lamps (it has no texture, and is green in white light). Ringo and Ringo Quest rebuilt, both lengths measured. Not tested: VRChat, VR.
- **Unused Wii models:** looked at all 690 that only the Wii disc has, see GAME-FILES. Not in the add-on yet.
- **Beatle Maker lag:** the window searched the whole project for its own folder several times per redraw and on every click. Now once. Measured in the owner's project: one search 91 ms, a whole redraw now 17 to 60 ms.
- **Quest avatars:** `TBRBQuest.cs` and `TBRBBake.shader`. Compared with the PC shader side by side in the editor on all four Beatles, in normal, dim and bright light. Not tested: a real Quest, uploading, the ID hand-over.
- **All four Beatles rebuilt**, with the owner's list (see STATUS). Tested: every menu clip shows and hides what it should, no missing scripts, all under 256 synced bits. Not tested: VRChat itself, the gestures live, VR.
- **Worlds on Quest:** the crowd was marked PC only, so Quest never drew it. Fog and beams no longer use random numbers that differ between the chip's two passes, and can't make broken pixels. The color filters, film looks and Come Together's ink read the pixel straight from the chip instead of copying the screen. Kaleidoscopes and moving ripples need a copy, so Quest skips those. Quest gets the crowd's far pictures only, filmed every third frame.
  Tested: every shader and material compiles for Android, for one eye and two. Not tested: a real Quest. The fog fix is a best guess.
- **All five worlds:** video player with a button, Find Your Friends, saved in the owner's scenes. Cavern's stairs: the slope goes through the steps instead of floating over them, smooth walls instead of flyers and bulbs that catch you. Abbey Road: chairs and couches have no colliders, and green screens hide the floor in VR too.
  Tested in Play mode: each world, every button, no errors. Not tested: VR, a second player, a real video.
- **Shea's lights on the Beatle avatars:** `TBRBCharacter` gives each colour of a light probe its own direction. Shea lights them warm from one side and cool from the other, and that used to be squashed into one light. Avatars need a new upload for it. Compiles, not looked at in Shea yet.

## 2026-12-27, dedkiddd's Claude
- **Come Together:** its stripes, spots and plain white as two more green screens, everybody turned to ink with them, and six of the song's screen effects as color filters. Read from the song's own file and compared with the owner's video.
- **Green screens fixed:** Stripes 1 to 5, Indian 1 and 3 had the wrong colours (see GREEN-SCREENS, blend 5).
- **Way out of a filter:** F, or holding jump. A sign over the buttons says so.
- **The filmed dancer:** the woman in Something and the flower stage's hula girls. The song never switches the hula girls on, so nobody can compare those with a video.
  Tested in Play mode: all of the above, 88 to 94 fps, the hold-jump way through its timer. Not tested: the F key, a real held jump, VR, a second player.
- **Studio colors:** six looks on one button. Tested in Play mode: all of them, with a green screen, another layout and Revolution in between, 88 to 93 fps. Left out: three of the five colour presets, which only make the room darker.
- **Upload prep:** world IDs put into the Shea, Rooftop and Cavern scenes. Sullivan, Shea, Rooftop and Cavern opened, played and every panel button pressed: no errors, 80 to 97 fps. Nothing was uploaded.
- **Lights on people:** the other 29 green screens looked at one by one too.
- **Lights on people:** `unity_people.py` reads the Beatles' own lights out of every green screen and every look of a space, `TBRBLights` puts them on the players. The light probes are gone from `dreamscapes.unity`, lamps do it now. Tested in Play mode with one of the owner's Georges and two white balls: 10 of the 39 green screens and all six spaces, 89 to 92 fps. Not tested: VR, a second player.
- **Performance spaces, the owner's list:** effects, spotlights, mics on a button, reachable buttons, 03's main floor, a way out of the camera, camera boxes. Built in `dreamscapes.unity`. Tested in Play mode: every place and look, 87 to 94 fps. Not tested: VR, a second player, the camera boxes with a real VRChat camera.
- **Camera controls:** last shot, hold, wide or close, zoom, aim at you, with a strip on the screen that lists the keys. Tested in Play mode through the buttons' events. Not tested: the keys themselves, VR.
- **Revolution against the owner's videos:** the pictures are painted on the curtain like in the game, in the right place, size and colours (compared from the video's own camera), ALL RIGHT together with the peace hands, softer fog in 02 and 02rev. The game's camera leaves the panels out and skips blocked shots. Tested in Play mode, 89 to 92 fps.

## 2026-12-26, dedkiddd's Claude
- **Performance spaces:** all six, stacked above the studio, with a panel in the back room and a look button for everyone. `TBRBPlaces` shows only the one you're in. Tested in Play mode: every teleport and look, about 90 fps. Not tested: VR, a second player.
- **Drift fixed:** people slid sideways in the empty box because it stood at x 1500. See GOTCHAS.
- **The game's camera:** `TBRBDirector` and `shots.json`, 306 real shots. Tested in Play mode: it cuts and follows the place. Its picture was upside down in that test. The fix isn't tested yet.
- **Revolution from the owner's videos:** three projectors, lamp colours per picture, curtain lit at its corners. Not tested in Unity yet.
- **Builder keeps hand edits on materials.** Not tested in Unity yet.
- **Abbey Road extras:** 31 color filters, mirror buttons, the empty box, a mixer swap, turning tape reels and smoke. New: `TBRBFilter`, `TBRBMirror`, `Editor/TBRBExtras.cs`, two button pictures (`make_panel.py looks` and `more`).
  Tested in Play mode: buttons, there and back, about 90 fps, once 42 with the high mirror. Not tested: VR, a second player.
- **Green screens:** the clouds move (a trigger with a speed below 0), and jumps hidden inside loops are gone.
- **Abbey Road:** a room behind the control room, with the buttons on its wall and people arriving there. The game's REDD desk at the window, swapped for the TG in the 1969 layout. Closed a thin gap in the floor at the doorway.
  Tested in Play mode: back room, layouts, empty, lights, about 90 fps. Not tested: VR, a second player.
- **Green screens:** all 39 hang on the live camera. New exporter `unity_green.py`: shapes, lamps, layers, particles, and one timeline each from the game's triggers. Vines, USSR and clouds compared with screenshots: same shapes in the same places. Unity came later that day, see below.
- **Beatle Maker as a `.unitypackage`** in `downloads/`, with the add-on it needs. After changing an avatar script, the shader or the add-on, run `python tools/make_unitypackage.py`. Checked: the files inside match the repo. Not tested: importing it into an empty Unity project.
- Started this folder.
- **Buttons:** [BUTTONS.md](BUTTONS.md), a reference sheet and `tools/make_buttons.py`, which draws new ones from one line each. Checked: the worlds' own pictures come out exactly as before.
- **Green screens in Unity:** all 39 built. Fixed: a scene has its own place in front of the camera (Helter, Kaleido 3, birds, moires), and animated colours turned see-through because Unity zeroes the parts of a colour that aren't animated.
  Tested in Play mode: USSR, Kaleido (pressed twice), Helter, off, and the view from the control room, 53 to 91 fps. USSR lines up with screenshots, backwards map writing included. Not tested: VR, a second player.
- **Green screens, the last ones:** Projection and Projected Bird have their second camera, colour levels are read, solid shapes hide their far side, and Something lost the dancer's stray body parts. Tested in Play mode: USSR, Kaleido twice, Helter, Projection, Projected Bird, control room, off, 68 to 91 fps. Not tested: VR, a second player.
