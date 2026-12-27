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

**Rebuilding**
- Sullivan and Shea were tuned before some lighting rules were found. Rebuilding them changes how they look. Ask first.
- Builders replace only `<venue> set`. The VRCWorld (world ID), spawn and anything added outside it stay. Don't put your own things inside it.
- A `.unitypackage` made with Python's default tar format is ignored by Unity without a word. Use `tarfile.USTAR_FORMAT`.
- A mesh can hang on a parent and still be in a group of its own with its own lights (Budokan's stage floor). Its own group counts. `own_group` in `VENUES`.
- `SpotlightDrawer` holds how bright a venue's beams are: 3 for Shea, .5 for Budokan. A `Spotlight` without a beam picture has no beam.
- `export_world` for Shea stops with `KeyError: 'c_idle_01'`: its crowd has a man in it, and the men have no clip by that name. It did before Budokan too. Give Shea its own `moves` in `VENUES`, as the Cavern and Budokan have. Not fixed, because Shea is approved as it is.
- The film look saved for a venue isn't what a running show looks like (Rooftop, Budokan). Measure it on a video before judging lamps: with the saved one, right lamps look far too dark.
- **Quest:** `#pragma only_renderers d3d11` means nothing is drawn there, and GrabPass (`TBRB/Look`) breaks. Run TBRB > Check Shaders for Quest before an Android upload.
- **Static or sparkles on Quest only:** look for `sqrt`, `pow` or a division whose input can go a hair below 0 or reach 0. PC cards hide it, phone chips don't. Put a `max(x, 0)` round it.
- **Textures that hold numbers** need `sampler2D_float` or `Texture2D_float` for Quest, one declaration for each name: in `sampler2D_float _A, _B;` only `_A` gets it.
- **Never read `_WorldSpaceCameraPos` in `frag`** in a shader for Quest: Unity's compiler can look up the wrong eye there, a different one for every pixel (TV static). Read it in `vert` and pass it on. A shader that compiles isn't proof: read the code it makes (`TBRB > Write Quest Shader Code to the Log`).
