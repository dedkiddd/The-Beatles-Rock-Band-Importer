# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

## 2026-12-27, the other Claude (branch `stage-world`): Shea around a stage of your own. In progress, NOT RUN YET
- `TBRB > Worlds > Shea Around My Stage` (`Editor/TBRBStage.cs`): saves the open scene with your stage, builds Shea the usual way, takes the Beatles' stage out, puts yours behind the infield with its base sunk into the grass, and saves a new scene. Lamps only for the stage (layer Environment), light probes moved to the new stage, panel and spawn in the infield.
- `unity_world.py`: Shea's crowd names its own moves. The men have no `c_idle_01`, so exporting Shea stopped with a KeyError. The export runs again.
- `TBRBWorldBuilder.Far`: a scene can say where the band's light is.
  Tested: the export. Not tested: anything in Unity (the user's PC went offline while the files were copied over).

## 2026-12-27, the other Claude (branch `budokan-world`): the static on Quest, fixed
- The `TBRBErf` change didn't stop it: the user still saw static with an upload that had it. The real Quest code showed why. In `TBRBSet`'s pixel part, Unity's compiler never fetched which eye it was drawing, and used the pixel's colour as the eye's number instead. So the haze was worked out from a junk place, a different one each pixel. Smoke off skips that code, which is why the toggle mattered.
- `TBRBSet` and `TBRBBeam` now work out the eye's place in `vert` and pass it on (`i.eye`).
- `TBRB > Check Shaders for Quest` looks for it, and `TBRB > Write Quest Shader Code to the Log` writes out the code the headset gets.
  Tested: the check fails on the old `TBRBSet` and passes on the new one, the junk lookup is gone from the Quest code, and the PC view looks the same. The user uploaded it and says it now works on their Quest.

## 2026-12-27, the other Claude (branch `budokan-world`): places read exactly on Quest
- The crowd's seats and movement, the banners' movement and the painted crowds' slides are numbers in textures. Quest reads a texture roughly unless it's declared `_float`, which puts things centimetres off, forty metres out. Now declared, in `TBRBPeople` and `TBRBSet`. The Quest check looks for this too.
  Tested: the code Unity makes for Quest now reads them exactly. Not tested: the headset.

## 2026-12-27, the other Claude (branch `budokan-world`): static on Quest
- **TV static over Budokan on a Quest headset, gone with the smoke switched off** (seen by the other one of us): the haze's `TBRBErf` was `sqrt(1 - exp(-x))`. A phone chip's `exp` can come out just over 1, and the root of a negative number is garbage. Now a formula without root or exp. The beams got the same care, and haze columns that aren't used are skipped.
  Tested: the haze worked out for one Budokan view with the scene's own numbers. With coarse rounding the old one lost up to 31% of the pixels, the new one none, and it's within 0.07 of 255 of the old PC picture. Compiles for Quest. Not tested yet: the headset.

## 2026-12-27, the other Claude (branch `budokan-world`): the crowd on Quest
- **Crowd on Quest:** `TBRBPeople.shader` was only made for PC (`#pragma only_renderers d3d11`), so nothing of the crowd could be drawn on Quest, in any world. Now also Vulkan and GLES3.
- **TBRB > Check Shaders for Quest** (`TBRBQuestCheck.cs`): compiles every TBRB shader with the kinds the project's materials use, the way a Quest upload does, and lists what can't work there. No need to switch to Android.
  Tested: all four kinds of crowd compile for Quest, and the crowd looks the same on PC. Not tested: a headset, frame rate with the full crowd.

## 2026-12-27, the other one of us, with Claude
- **TO STAGE**, a blue button on Budokan's panel: `TBRBWay` with a spot on the stage (`stage` in `Venue`, `GOES` in `make_panel.py`, cell 23). The spot, `On the stage (teleport)`, can be dragged and stays there when the buttons are updated, not after a full rebuild. The other cells are unchanged, but redraw your own `TBRBPanel.png` with the game's art once. Checked in the saved scene, not pressed in Play mode.
- **A button that brings the panel up to the stage**, on the back of Budokan's drum riser: `TBRBMove.cs` (new, needs its program asset, so **Update The Buttons** asks for a second press the first time), `up` in `Venue`, cells 24 and 25. Blue: it moves the panel for whoever pressed it only. The button and `Panel up here (spot)` can be dragged. Seen in the scene, not pressed in Play mode.
- **Budokan's lights and colours**, measured on two videos of Paperback Writer (one recorded from the PS3 version in an emulator, one from a console), from three solved cameras. The film look of a running show isn't the saved `film_budokan`: `look` in `VENUES`, 4 of 255 off on average over 2264 spots, the saved one was 22 off. Two lamps per material holds here too. The projected stage lamp doesn't light the drum riser. The measuring was done with a small renderer of our own that does the shader's sums, not in Unity.
  Refresh Lights now brings the film colours to the beams and flashes as well. Not tested: Play mode, VR.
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
