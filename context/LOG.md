# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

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
