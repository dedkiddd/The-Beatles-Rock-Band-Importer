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
- **Revolution's pictures are painted flat on the curtain** (`stage_curtain_render.mat`, seen again and again along it). The three projectors light only the floor and the riser, not the curtain or the amps (`dry`). Found by solving the camera of the owner's video from the amps and the riser, then reading where each fist sits.
- A material's stretch and turn go round the **middle** of the picture (.5, .5), not its corner. Only the performance spaces do this so far. Everywhere else a repeating texture may sit a little off, which nobody can see.
- What a video shows has the song's colour filter in it. Revolution's fists are white and pink in the files, yellow and red on screen (`tint`, `hue`, `inside`).
- **Light on people that changes:** light probes can't change while playing, so Abbey Road has none (`Lightmapping.lightingDataAsset = null`). Three directional lamps that only touch the player layers (9, 10, 18) do it, one `ForcePixel` and two `ForceVertex` (those end up in the same place as probes and cost almost nothing), plus `RenderSettings.ambientLight`. Udon may change all of that. Everybody sees the light of the place **they** are in.
- A Beatle's `.env` often takes its colour from another one (`owner`), and his lamps from Paul's. Reading `paul.env` alone gives black. The other venues' `people` in the manifest still ignore the owner. Fixing that changes finished worlds, so ask first.
- A new Udon script goes in the list in `TBRBWorldShow.Programs()`, or adding it fails. The first build after that only makes its program asset. Build once more.
- What only adds light on top: the game fades display colours first, then adds. Fading with alpha in linear light comes out far too strong (fog looked like grey balls). `intensify` on a material doubles its colour.
- The colours of floating bits are baked into their corners (`bits.bytes`). To make fog weaker, change its material's colour, not the numbers in `bits.json`.
- A tiny camera that films a flat scene has to look down on it (`LookRotation(down, forward)`). The game's film scenes lie flat.
- A bought or old Udon prefab can have buttons whose program no longer exists. They look fine and do nothing (`3.0 Mirror`). `TBRBMirror` drives the mirrors instead.

**Rebuilding**
- The owner sets things by hand. The builder keeps what's changed on a set's **materials** (it compares with `_made~`, a copy from the last build). Anything else, like moved objects or removed colliders, still has to go in the builder.
- The control room's window and mixer have no colliders on purpose. The owner asked.
- Sullivan and Shea were tuned before some lighting rules were found. Rebuilding them changes how they look. Ask first.
- Builders replace only `<venue> set`. The VRCWorld (world ID), spawn and anything added outside it stay. Don't put your own things inside it.
- **Some of the game's meshes have every triangle twice:** John's third Pepper trousers and shoes. It also stops any code that makes meshes lighter, because no edge has only two triangles.
- **Never call `AssetDatabase.FindAssets` from `OnGUI`.** It runs on every mouse move, and it used up 5 GB in a few minutes. Look it up once and keep it.
- **Unity says "IPC channel to LicensingClient doesn't exist" and quits with code 199:** the licence program (`Unity.Licensing.Client`) hangs. Opening Unity Hub doesn't help: it can't reach it either. Suspected: an old copy of it still running after Unity crashed or was closed by force. Restart the PC, or end every `Unity.Licensing.Client` in Task Manager. Not confirmed yet.
- **Shine must follow the picture, not single triangles.** `Gloss` picked shiny triangles one by one, and in game that gave grey triangular patches. A shiny part only counts when its edge is a real change in the picture and it shines much more than the cloth beside it (a lapel), or when it's a whole loose piece.
- **Averaging a texture's alpha over the whole picture lies.** The Walrus mittens share a picture that's mostly empty, so they counted as see-through and vanished on Quest. Look only at the part the mesh uses.
- **`Editor.log` can grow past 1 GB** from one Unity message, "the GUIStateObj is deleted, but is accessed", over and over. It's Unity's own window code. Which window sets it off isn't known. Restarting Unity starts a new log.
- **"It has PhysBones" isn't "his hair moves".** The biggest locks belong to the Rooftop and 1968 hair, so keeping the biggest ones left Ed Sullivan hair, which he wears by default, with none. Check it per hairstyle.
- **Animations count for Quest's 10 MB.** Seven playing loops imported without compression were about 2 MB of it. Measure with `BuildPipeline.BuildAssetBundles` for Android, one bundle per kind of thing.
- **Play mode with Unity set to Android:** VRCFury stops with an "Invalid Mobile Materials" window for the PC avatar in the scene, and that one turns pink. Press OK. It doesn't touch the project. Play mode also stands still while Unity is behind other windows.
- **Something on a face looks sunk in or missing?** Measure the head first. The game draws John, Paul and Ringo at 97, 96 and 94% of their modelled size, and eyelids rest where the game's Base clip has them. The eyelashes are the dark edge of the lids, not a mesh of their own.
- **Quest avatars lose ALL PhysBones over 8 of them or 64 bones.** A big John has 33. A tail or ears that somebody adds count too, so leave room: `TBRB > Fix Quest PhysBones` prints the count.
- **Feathers count as hair in the game** (`_Variation` 2), so code that leaves hair alone leaves those alone too. Go by the name.
- **`AnimationClip.SampleAnimation` on an avatar puts him back at 0,0,0.** Move him after it, or a test camera sees nothing.
- **Change a resting pose before the base mesh is taken, never after.** Shape keys are the difference with the base, so anything corrected in between ends up in every one of them.
