# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

## 2026-12-27, the other Claude (branch `walrus-world`)
- **I Am the Walrus** as a world: concrete, clouds, waves, bullseye, striped and dotted tunnels, the four colours, and the song's own list of scenes and picture effects on a synced clock. All new files (`unity_walrus.py`, `TBRBWalrus*`, `tools/pack_walrus.py`, `tools/make_walrus_panel.py`); nothing shared was changed. How it works: `docs/unity-worlds.md`.
  Tested outside Unity: the export; the picture maths, by running `TBRBWalrus.cginc` as GLSL; the shaders compile as HLSL and the C# against stand-ins. Not tested: Unity, VRChat, VR, a second player, frame rate.
  First try in Unity: it stopped on "cloud_background.png is missing", because the pictures had come in as cube maps. Fixed in the builder and the package. After that it built.
  The board has the loading screen's sky, alive, and the game's letters if you have them. Not seen in Unity yet.

## 2026-12-26, dedkiddd's Claude
- **Abbey Road:** a room behind the control room, with the buttons on its wall and people arriving there. The game's REDD desk at the window, swapped for the TG in the 1969 layout. Closed a thin gap in the floor at the doorway.
  Tested in Play mode: back room, layouts, empty, lights, about 90 fps. Not tested: VR, a second player.
- **Green screens:** all 39 hang on the live camera. New exporter `unity_green.py`: shapes, lamps, layers, particles, and one timeline each from the game's triggers. Vines, USSR and clouds compared with screenshots: same shapes in the same places. Not tested: anything in Unity.
- **Beatle Maker as a `.unitypackage`** in `downloads/`, with the add-on it needs. After changing an avatar script, the shader or the add-on, run `python tools/make_unitypackage.py`. Checked: the files inside match the repo. Not tested: importing it into an empty Unity project.
- Started this folder.
