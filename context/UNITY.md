# Working on the worlds

Unity 2022.3.22f1, built-in pipeline, linear colour, VRChat Worlds SDK with UdonSharp. `docs/unity-worlds.md` has the setup and how each venue works.

**The flow**
1. `export_world(root, venue, folder)` in `unity_world.py` reads the game's files and writes `set.fbx`, `Textures/` and `manifest.json`. It runs in Blender, or in plain Python with `bpy`.
2. Copy the scripts and the export into `Assets/TBRB Worlds`.
3. **TBRB > Worlds > Build ...** makes the scene.
4. Compare with screenshots of the game, then time it, then walk through it in Play mode.

**Main files**

| File | Job |
|---|---|
| `unity_world.py` | exporter; `VENUES` holds what's special about each venue |
| `TBRBSet.shader`, `TBRBCore.cginc` | the game's lighting, one pass, light list in the material |
| `TBRBLights.cs` | the light on players: the game's own for each green screen and look, from `people.json` |
| `TBRBWorldBuilder.cs` | builds scenes: set, crowd, colliders, probes, switches |
| `TBRBShow.cs`, `TBRBButton.cs` | the panel in every world |
| `TBRBRoom.cs` | Abbey Road's layouts, lamps, mixing desks |
| `TBRBFilter`, `TBRBInk`, `TBRBDancer` | color filters, Come Together's ink, the filmed dancer |
| `TBRBSky`, `TBRBBeam`, `TBRBFlare`, `TBRBPeople`, `TBRBLook` | sky and smoke, beams, flares, crowd, film colours |
| `TBRBWorldShow.cs` | editor tools: test pictures and panels |

**Coordinates.** The game uses inches with Z up. Unity metres = `(-x, z, -y) * 0.0254`.

**Global shader values:** `_UdonTBRBDark`, `_UdonTBRBMood`, `_UdonTBRBFlat`, `_UdonTBRBPlain`, `_UdonTBRBClear`, `_UdonTBRBRoom` (layout + 1, 0 = as built), `_UdonTBRBLampP`, `_UdonTBRBLampC`.

**Abbey Road, in Unity metres**
- Studio: x -11 to 7, z -6.7 to 4.8, floor y 0
- Control room: x -17.02 to -11.05, z -7.31 to -1.21, floor y 3.53, ceiling 6.59
- Back room (not in the game): x -23.2 to -17.27. People arrive at (-21.4, 3.58, -4.26). The panel is on the wall at z -7.27. The back wall and the wall at z -1.21 are free for a mirror.
- Layouts by the game's number: 2 = 66-68 (the start), 3 = 69, 6 = Yellow Sub, 8 = at the back

**Speed so far** (RX 550, 1080p, editor): Sullivan about 2.5 ms, Shea 5 to 7.5, Cavern 4 to 7, Abbey Road 2 to 6.
