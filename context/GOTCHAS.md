# Gotchas

Things that cost time once already.

**Reading the game's files**
- The same mesh name can appear many times in one set. Decide which copy belongs to what by where it stands, not by name.
- A saved world position is only where the thing stood when the file was saved. If its parent is `world.cam`, use the local one: it hangs on the camera.
- The angle or colour saved in a light can be a leftover. A Light can borrow another's colour, and layouts and waypoints can place it.
- Meshes with "shadow" in the name can be real. Check whether the material has a picture.
- Some meshes use an older vertex format that Milo Toolset refuses ("no next-gen vertex block"). See [GREEN-SCREENS.md](GREEN-SCREENS.md).
- A missing file from `world/shared` means a missing mic or amp. The exporter now says so.
- **Cube maps:** `CubeTex.cube` is the shared one, for nearly everything. Abbey Road's own `room_reflection.cube` is for the windows only.
- Milo Toolset has no license, so don't put its code in this repo.

**Unity**
- **Never press Assets > Reimport.** It re-imports the whole project, over an hour.
- Never call the `LightProbes.bakedProbes` setter after a second bake. It crashes Unity 2022.3.22.
- A shader property declared `Color` is turned to linear even through `SetVector`.
- A new UdonSharp script has to compile once before a builder can use it ("outdated script version"). Build again.
- VRChat's thumbnail tool points every camera at its own picture. `TBRBShow` gives the crowd's camera its picture back.
- If a switch's default place changes in the builder, keep the old place in `Defaults[]`, or the builder thinks somebody dragged it there.
- Invisible slopes over stairs must pass over the step edges, or players bounce.
- `VRCConstraintSource` has to be made with its constructor, or it's wiped on save.
- Animating only x, y and z of a material's colour sets w to 0, so it turns see-through. Give all four a curve.
- Import kit clips with Resample Curves on, or Ringo's legs bend backwards.
- Avatar layers: Write Defaults on everywhere, or VRCFury stops each upload to ask.
- Don't add an AssetPostprocessor to someone's project. It re-imports every texture.
- Look at a picture as well as the numbers. A test once said "0.0 mm off" while the legs were backwards.

- **Players slide sideways when they stand far from the middle of the world**, without touching anything: 3 mm a second at 100 m, 6 at 200 m, a lot more at 1500 m. Height is held by the floor. So put extra places **above** each other (Abbey Road's are at y 100 to 700), never beside. A full-screen card or dome needs bounds that reach that far, but not down to the green screens' cameras at y -3000.
- The syntax check in the sandbox doesn't know types. After sending scripts, check `Library/ScriptAssemblies/Assembly-CSharp-Editor.dll` is newer than your files. If not, look for `error CS` in Editor.log. Otherwise the build quietly runs the old scripts.
- The game lights a thing at its corners unless it has a normal map. Only lamps that **throw a picture** are per pixel on it (`mixed` in the manifest, `_MIXED` in `TBRBSet`). Doing everything per pixel puts round spots on big curtains.
- A performance space's looks are more than a picture. Their triggers (`gobo_earth.trig`...) also swap the lights (`environment.anim`), recolour the ordinary lamps (`pointlight_color.anim`) and aim **three** projectors (`light_trans01.anim`). A lamp can take its colour from another one (`owner`).
- Some turned meshes store their normals **already turned** (Revolution's back curtain, 03's stage). Turning them again left the curtain nearly dark under its projector. The performance spaces check for it. The finished worlds don't, and were tuned to look right without: leave them.
- What only adds light on top: the game fades display colours first, then adds. Fading with alpha in linear light comes out far too strong (fog looked like grey balls). `intensify` on a material doubles its colour.
- A tiny camera that films a flat scene has to look down on it (`LookRotation(down, forward)`). The game's film scenes lie flat.
- A bought or old Udon prefab can have buttons whose program no longer exists. They look fine and do nothing (`3.0 Mirror`). `TBRBMirror` drives the mirrors instead.

**Rebuilding**
- The owner sets things by hand. The builder keeps what's changed on a set's **materials** (it compares with `_made~`, a copy from the last build). Anything else, like moved objects or removed colliders, still has to go in the builder.
- The control room's window and mixer have no colliders on purpose. The owner asked.
- Sullivan and Shea were tuned before some lighting rules were found. Rebuilding them changes how they look. Ask first.
- Builders replace only `<venue> set`. The VRCWorld (world ID), spawn and anything added outside it stay. Don't put your own things inside it.
