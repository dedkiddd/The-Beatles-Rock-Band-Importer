# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

## 2026-12-27, the other Claude (branch `walrus-world`): the picture effects on Quest, two weak spots less
- The user saw glitched effects on Quest. Unity's log has no Walrus upload since the Quest effects went in, so that was most likely still the old version that copies the screen. It needs a new Android upload.
- Meanwhile in `TBRBWalrus.cginc`: the colour strips are sums now, not a list looked up by number, and the posterizing no longer divides by nothing when it's unused.
  Tested: the strips give the same colours as before, every Walrus shader but the PC-only one passes the Quest check, and the script built for Android answers that it's on a phone. Not tested: the headset.

## 2026-12-27, the other Claude (branch `walrus-world`): Walrus on Quest
- **Picture effects on Quest and phones:** they copied the screen (GrabPass), which breaks there. Now `TBRBWalrus.cs` keeps that off on Android and iOS, and the sky and the concrete put the effect's colours on themselves (`WalrusColours`): tints, black and white flashes, stepped colours, colour strips, glow. People and the board don't change colour there. No grain and no mirror line, as in a PC headset. PC is unchanged.
  Tested: every Walrus shader compiled for Quest's Vulkan and GLES3 from Unity, UdonSharp compiled. Not tested: a headset, a phone, frame rate.

## 2026-12-27, the other Claude (branch `walrus-world`)
- **I Am the Walrus** as a world: concrete, clouds, waves, bullseye, striped and dotted tunnels, the four colours, and the song's own list of scenes and picture effects on a synced clock. All new files (`unity_walrus.py`, `TBRBWalrus*`, `tools/pack_walrus.py`, `tools/make_walrus_panel.py`); nothing shared was changed. How it works: `docs/unity-worlds.md`.
  Tested outside Unity: the export; the picture maths, by running `TBRBWalrus.cginc` as GLSL; the shaders compile as HLSL and the C# against stand-ins. Not tested: Unity, VRChat, VR, a second player, frame rate.
  First try in Unity: it stopped on "cloud_background.png is missing", because the pictures had come in as cube maps. Fixed in the builder and the package. After that it built.
  The board has the approved buttons (`make_buttons.py`), with the loading screen's sky behind them. Not seen in Unity yet.

## 2026-12-26, dedkiddd's Claude
- **Abbey Road:** a room behind the control room, with the buttons on its wall and people arriving there. The game's REDD desk at the window, swapped for the TG in the 1969 layout. Closed a thin gap in the floor at the doorway.
  Tested in Play mode: back room, layouts, empty, lights, about 90 fps. Not tested: VR, a second player.
- **Green screens:** all 39 hang on the live camera. New exporter `unity_green.py`: shapes, lamps, layers, particles, and one timeline each from the game's triggers. Vines, USSR and clouds compared with screenshots: same shapes in the same places. Unity came later that day, see below.
- **Beatle Maker as a `.unitypackage`** in `downloads/`, with the add-on it needs. After changing an avatar script, the shader or the add-on, run `python tools/make_unitypackage.py`. Checked: the files inside match the repo. Not tested: importing it into an empty Unity project.
- Started this folder.
- **Buttons:** [BUTTONS.md](BUTTONS.md), a reference sheet and `tools/make_buttons.py`, which draws new ones from one line each. Checked: the worlds' own pictures come out exactly as before.
- **Green screens in Unity:** all 39 built. Fixed: a scene has its own place in front of the camera (Helter, Kaleido 3, birds, moires), and animated colours turned see-through because Unity zeroes the parts of a colour that aren't animated.
  Tested in Play mode: USSR, Kaleido (pressed twice), Helter, off, and the view from the control room, 53 to 91 fps. USSR lines up with screenshots, backwards map writing included. Not tested: VR, a second player.
