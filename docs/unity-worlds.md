# Venues for VRChat worlds (Unity 2022, built-in pipeline)

Work in progress: Ed Sullivan is the first one. PC only.

**The idea.** The game never lights a set with every lamp in the room. Each group of objects names an Environ, and an Environ names four lights at most. Importing all of them as Unity lights is slow (each one can draw everything it touches again) and looks wrong (every lamp hits everything). Here each material carries its own light list, and one shader does the game's sums in a single pass. The scene has no Unity lights, shadows or lightmaps.

- `tbrb_clip_importer/unity_world.py`: `export_world(root, 'sullivan', folder)` writes `set.fbx`, `Textures/` and `manifest.json`. Meshes are merged per material, light list and room. The mesh's own vertex colours are kept: the stage floor's soft edge is in their alpha. Lamps are placed where the file aims them. Needs Milo Toolset, like the rest.
- In Unity: everything in `unity/` whose name isn't about avatars (`TBRBSet`, `TBRBBeam`, `TBRBPeople`, `TBRBLook`, `TBRBCore.cginc`, `TBRBWorldBuilder.cs`, `TBRBShow.cs`, `TBRBButton.cs`, `TBRBButtons.png`) goes in `Assets/TBRB Worlds`, `unity/Editor/TBRBWorldShow.cs` in `Assets/TBRB Worlds/Editor`, the export in `Assets/TBRB Worlds/sullivan`. Then **TBRB > Worlds > Build Ed Sullivan**.
- Light positions are world positions in the materials. After moving, turning or scaling the set: **TBRB > Worlds > Refresh Lights**.
- Avatars are lit by light probes filled with the game's own band and crowd light. A rebuild keeps the baked probes and writes the values into the asset. Don't use the `LightProbes.bakedProbes` setter there: after a second bake it crashes Unity 2022.3.22.

**Crowd.** The game's file holds a seat list, 8 low-poly girls and a card for every seat. Here a small flat camera films the 8 girls from 12 sides (one draw, 67k triangles), and each seat's card shows the side its viewer would see, in the seat's own colour. Within `_Near` metres (5) the card steps aside for the real girl in the same pose. Everything moves on the graphics card, from the game's bone animation stored in a texture (`TBRBPeople.shader`). The six cameramen work the same way, always real, on the game's 200-frame loop.

**Switches** (`TBRBShow.cs`, UdonSharp): stage lights (the game's BRIGHT and SILHOUETTE presets) and crowd mood are synced for everyone. The film look and the close-up girls are local. They're shader globals (`_UdonTBRBDark`, `_UdonTBRBMood`, `_UdonTBRBFlat`), so changes cost nothing.

**Film looks.** The game's colour matrix for the venue, colour or black and white, as one full-screen draw that exists only while it's on (`TBRBLook.shader`). It isn't Unity's post-processing: the empty layer alone took 2 ms on an RX 550, and HDR 16 ms at 1440p. Nothing here needs HDR.

**Reflections.** The mics, stands and glass use the game's cube map times the ambient light. That is faint, so `_ReflectAmount` on the material turns it up: 1 is the game, 2.5 is the default here. A rebuild leaves it alone.

**Players.** Everything but the floor cables has a mesh collider. Invisible boxes back the walls and floors, and invisible slopes lead from the seats to the stage and onto the riser. The switches are on the side wall. Drag `Switches` anywhere and a rebuild keeps it there.

**Building again** replaces only `<venue> set`. The VRCWorld with its world ID, the spawn, the camera and anything added outside the set stay. VRChat's thumbnail tool points every camera in the scene at its own picture, so `TBRBShow` gives the crowd's film camera its picture back when the world starts.

Not done: the game's bloom, film grain and smoke; players keep the bright stage light when the stage goes dark; other venues. The lamp beams are an estimate.
