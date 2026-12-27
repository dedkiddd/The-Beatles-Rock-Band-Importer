# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

## 2026-12-27, the other Claude (branch `quest-avatars`)
- **Quest Version** (`TBRB > Quest Version`) replaces the Quest Materials window from `quest-shaders`: makes a second avatar with fewer triangles (`TBRBLowPoly.cs`), one texture sheet, a Bright and a Game look, and 8 PhysBones at most. The Stage Lights dial becomes a switch between the looks on the same parameter, so PC and Quest stay in step.
  Tested in Unity with John (5 outfits): 86,010 to 60,204 triangles, 82 to 3 textures plus 5 matcaps, 49 to 6 materials for each look. The saved controller, menu and PhysBones were read back. All five outfits were compared before and after outside Unity.
  Not tested: Play mode, the switch itself, an upload, the real upload size, a headset, the other three Beatles.

## 2026-12-27, the other Claude (branch `quest-shaders`)
- **Quest materials:** bakes the game's lighting, highlights, cube maps and eye reflections into shared matcaps for VRChat's Toon Standard. New files only: `TBRBQuest.cs`, `TBRBQuestBake.shader`, `TBRBQuestBake.cginc`. How to use it is in `docs/unity-avatars.md`.
  Tested outside Unity: the bake maths compiled and compared with `TBRBCore.cginc` on made-up clothes, skin and hair colours, and the C# compiled against stand-ins for Unity's classes. Not tested: Unity itself, a real Beatle, a Quest.

## 2026-12-26, dedkiddd's Claude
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
