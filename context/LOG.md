# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

## 2026-12-27, the other one of us, with Claude
- **Budokan**, branch `budokan-world`: **TBRB > Worlds > Build Budokan**. Everything from the file: the arena, painted crowd, 750 filmed people, shaking banners, lit letters, two beams, camera flashes, film colours, the panel. Slopes from the floor to the platform, the stage and the drums. `tools/pack_world.py` makes one package of a venue.
  Small edits to files Abbey Road uses too, all behind the venue's name or a new `VENUES` key, so the other worlds come out as before (checked on Shea's export only, before and after: manifest, banners, crowd and textures are the same byte for byte. The others weren't checked).
  Tested: builds in Unity 2022.3.22 without errors, looks right in the Scene view, light probes baked. Not tested: Play mode, the slopes, the buttons, speed, VR, a second player, and nothing compared with the game.

## 2026-12-26, dedkiddd's Claude
- **Abbey Road:** a room behind the control room, with the buttons on its wall and people arriving there. The game's REDD desk at the window, swapped for the TG in the 1969 layout. Closed a thin gap in the floor at the doorway.
  Tested in Play mode: back room, layouts, empty, lights, about 90 fps. Not tested: VR, a second player.
- **Green screens:** all 39 hang on the live camera. New exporter `unity_green.py`: shapes, lamps, layers, particles, and one timeline each from the game's triggers. Vines, USSR and clouds compared with screenshots: same shapes in the same places. Unity came later that day, see below.
- **Beatle Maker as a `.unitypackage`** in `downloads/`, with the add-on it needs. After changing an avatar script, the shader or the add-on, run `python tools/make_unitypackage.py`. Checked: the files inside match the repo. Not tested: importing it into an empty Unity project.
- Started this folder.
- **Buttons:** [BUTTONS.md](BUTTONS.md), a reference sheet and `tools/make_buttons.py`, which draws new ones from one line each. Checked: the worlds' own pictures come out exactly as before.
- **Green screens in Unity:** all 39 built. Fixed: a scene has its own place in front of the camera (Helter, Kaleido 3, birds, moires), and animated colours turned see-through because Unity zeroes the parts of a colour that aren't animated.
  Tested in Play mode: USSR, Kaleido (pressed twice), Helter, off, and the view from the control room, 53 to 91 fps. USSR lines up with screenshots, backwards map writing included. Not tested: VR, a second player.
- **Green screens, the last ones:** Projection and Projected Bird have their second camera, colour levels are read, solid shapes hide their far side, and Something lost the dancer's stray body parts. Tested in Play mode: USSR, Kaleido twice, Helter, Projection, Projected Bird, control room, off, 68 to 91 fps. Not tested: VR, a second player.
