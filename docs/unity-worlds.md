# Venues for VRChat worlds (Unity 2022, built-in pipeline)

Work in progress: Ed Sullivan is the first one. PC only.

**The idea.** The game never lights a set with every lamp in the room. Each group of objects names an Environ, and an Environ names four lights at most. Importing all of them as Unity lights is slow (each one can draw everything it touches again) and looks wrong (every lamp hits everything). Here each material carries its own light list, and one shader does the game's sums in a single pass. The scene has no Unity lights, shadows or lightmaps.

- `tbrb_clip_importer/unity_world.py`: `export_world(root, 'sullivan', folder)` writes `set.fbx`, `Textures/` and `manifest.json`. Meshes are merged per material, light list and room. The mesh's own vertex colours are kept: the stage floor's soft edge is in their alpha. Lamps are placed where the file aims them. Needs Milo Toolset, like the rest.
- `unity/TBRBSet.shader`, `TBRBBeam.shader`, `TBRBCore.cginc`, `TBRBWorldBuilder.cs`: put these in `Assets/TBRB Worlds`, the export in `Assets/TBRB Worlds/sullivan`, then **TBRB > Worlds > Build Ed Sullivan**.
- Light positions are world positions in the materials. After moving, turning or scaling the set: **TBRB > Worlds > Refresh Lights**.
- Avatars are lit by light probes filled with the game's own band and crowd light.

Not done: the crowd, cameramen, changing stage lights, moving parts, the venue's colour grading and bloom. The lamp beams are an estimate.
