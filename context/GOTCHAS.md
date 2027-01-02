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

**Quest**
- VRChat on Android draws with OpenGL ES 3 only, both eyes at once. `#pragma only_renderers d3d11` means nothing at all is drawn there, without any warning.
- No `GrabPass`. Take the pixel that's already there: `void frag(v2f i, inout half4 screen : SV_Target)` in a first SubShader with `only_renderers gles3 metal`. It can't read the pixel next door.
- `sampler2D` holds only rough numbers there. Use `sampler2D_float` or `Texture2D_float` for textures that hold positions.
- Random numbers from `frac(sin(x) * 43758)` come out different in the chip's two passes, so things flicker or stand in the wrong place. `TBRBRandom` counts in whole numbers instead.
- **Static on walls, only in a headset:** with both eyes drawn at once, Unity hands each pixel the eye's number as a decimal (`stereoTargetEyeIndex`) and chops it. .9999 becomes the wrong eye, -.0001 becomes garbage. Every pixel that then asks `_WorldSpaceCameraPos` gets a random eye: white noise, in the chip's own blocks. After `UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX`, set `unity_StereoEyeIndex` from `> 0.5` under `UNITY_STEREO_MULTIVIEW_ENABLED`, as `TBRBSet` does. Anything worked out per corner is safe. A camera in VRChat or the editor never shows it.
- `sqrt` of a hair below 0 is a broken pixel there. Use `max(x, 0)`.
- To check a shader for it without switching the project: `ShaderUtil.GetShaderData(...).CompileVariant(..., ShaderCompilerPlatform.GLES3x, BuildTarget.Android)`. A SubShader that isn't for PC is missing there, so compile a copy without the `only_renderers` line.
- **Never build an Android asset bundle to test something.** It switches the owner's whole project to Android, and his Unity freezes at that.

**Quest avatars**
- Only VRChat's own mobile shaders are allowed. Toon Standard has no cutout and no see-through.
- Its specular is grey or the base colour, and it always mirrors the world's reflections. The game's shine has its own colour and mirrors nothing. So shine is a matcap times a mask.
- The game adds shine to the finished colour in gamma. Toon Standard adds it in linear. The mask holds the **difference** at each spot, `linear(base + shine) - linear(base)`. On something black, half the shine is far less than half of that.
- A matcap can't go past white. If a measured one does, scale it by its brightest channel and make the mask stronger. Clamping each channel turns orange into yellow.
- Hair shine is measured: `HairShine` lights his real hair with the game's shader from six sides and sorts the shine by which way it faces.
- A colour a shader doesn't list under Properties isn't converted to linear by `SetColor`. The bake shader lists all of them.
- **Fur without see-through:** one smooth coat halfway up the fur, in full colour, plus thousands of hairs of two triangles. Each hair has the colour of the coat where it grows, one colour from root to tip, and the coat's own normal. Hairs with a painted texture or a normal of their own look like leaves.
- The game's fur gets its length from the droop (`_FurMotion.y`), not from its thickness (`_FurShape.x`). Grow hairs along `FurOffset`'s curve.
- A strand texture imported as sRGB darkens a lot: .8 is only .6 in linear light.
- Nails and George's feather use the game's hair shader too. Don't measure hair shine on them: his hair turned green.
- Some meshes have their normals inwards (the black AC30's stand). The game's shine doesn't care, Toon Standard's light does. `Cutter` turns them round.
- A shine power of about .5 catches every light at once and looks nearly white in the game. One matcap can't, so it gets `gain`.
- Limits: 8 PhysBones, 64 bones on them, 16 contacts, 10 MB, no lights, no sounds.

**Avatars**
- The game scales some head bones. Bake that into the mesh (true skinning), or teeth and tongues sit wrong.
- Hair bones have the same names on different wigs. Each outfit gets bones of its own.
- Two meshes with the same name swap places when a model is imported again.
- A mesh with another number of bones than its renderer is simply invisible, with no error. That happens to finished versions after a rebuild (`Refit`).
- A script that doesn't compile while a Beatle is being built breaks that build.
- Never put a `//` comment in the middle of a long line. It eats the rest, and it still compiles.

**Animators**
- A way out of a state with an exit time below 1 is only looked at once a round. Past that moment it waits for the next round, even if the clip doesn't loop. So a pedal you let go too late stayed down. Use no exit time for "let go".
- A clip that only has a transform's `m_LocalPosition.y` still writes its whole position. Two layers that each move one axis of the same object undo each other: the last one wins. Give every axis its own object.

**Size of an avatar**
- Unity doesn't compress a mesh with more than 65,535 corners. One fur coat over that weighed more than 18 outfits together.
- **VRCFury undoes animation compression.** Its copies always have `m_UseHighQualityCurve` on, whatever the import settings say. Ringo's Quest build was 10.4 to 11.3 MB because of it, while the Maker's estimate said 8.7. Measured on his own build files: 3.72 MB of animations became 1.13 with it off (`TBRBSmallMoves.cs`). The price: one pose per clip frame, so humanoid clips go to 60 a second. Look at the Editor.log's list of used assets before you shrink textures.
- The loops with animation compression off were 2.8 of 10 MB. "Optimal" makes that 0.6.
- To check C# without touching the owner's project: run Unity's own `csc.dll` with a copy of `Library/Bee/artifacts/*/Assembly-CSharp.rsp` that points at the new files.

**Editor windows**
- Don't change `QualitySettings.globalTextureMipmapLimit` for a preview that redraws all the time, only for a final picture.
- `AssetDatabase.FindAssets` searches the whole project: 91 ms in the owner's. `OnGUI` runs several times per redraw, so nothing in it may search, not even hidden in a property (`TBRBAvatarBuilder.Home` did). Look things up once and keep them.

**Unity in the background**
- Scenes can be looked at without opening them: `EditorSceneManager.OpenPreviewScene` (not public, use reflection) and a camera with `camera.scene` set. To change one, open it additively, save it and close it again, so whatever the owner has open stays.
- Occlusion data and light probes are in world positions. After scaling or moving static things, bake the occlusion again.
- The owner's front window can't be pressed from the background. Put the files there, and press when he's in another window.
- A minimized window can't be controlled at all. Behind other windows is fine.
- A covered Unity window stops ticking, so scripts that wait for `EditorApplication.update` sleep. Start them from a menu item instead, and do everything in that one call. In Play mode, `Application.runInBackground = true`.

**Rebuilding**
- The owner sets things by hand. The builder keeps what's changed on a set's **materials** (it compares with `_made~`, a copy from the last build). Anything else, like moved objects or removed colliders, still has to go in the builder.
- The control room's window and mixer have no colliders on purpose. The owner asked.
- Sullivan and Shea were tuned before some lighting rules were found. Rebuilding them changes how they look. Ask first.
- Builders replace only `<venue> set`. The VRCWorld (world ID), spawn and anything added outside it stay. Don't put your own things inside it.

**Green Day: Rock Band**
- Line sound up with the sung notes as well as the drums. Drums alone fit just as well a whole bar off (Holiday: 0.27 s against the right -1.37 s).
- `mikedirnt_skeleton` has his hips at 0. Don't use it to place his meshes, they're right as imported.
- Every member's face shapes have the same names, so importing the next one replaces them. Rename the finished ones first.
- Filmed cameras `cam_a`, `cam_b`, `cam_c` follow Billie Joe, Mike and Tre, in the band's own space and counted from the song's start. American Idiot also has `cam_a_ramp_bj` and so on: other clips, don't mix them up.
- The three outfits have the same file, material and mesh names. Milo Toolset takes those for one and the same, and everybody ended up in Tre's clothes. `bring()` marks them with the member's name.
- A shot's byte after the parent says whether the camera turns with what it's on. Guitar close-ups do, face shots don't.
- Older Milo Toolsets (the owner's) can't open `billiejoe.milo_xbox`, so the mics are read piece by piece. They also mark textures as see-through by their alpha, which is shine.
- **Lights:** a look's byte 25 is its clock: 3 counts in beats, 0 in 30ths of a second. The two American Idiot intros that "can't be read" are the second kind (holds of 60). A Spotlight's two beam sizes are widths, not radii.
- **Shots list what they don't show** (cables, lamps, whole groups). Without that list things hang in front of the camera. A few still do (a post in Dookie), `clear()` catches those.
- The set's materials have a tint (`color`) that matters a lot: ceiling planks are a third as bright as their picture, one wall is orange.
- The songs' picture effects are the same format as the Beatles'. All 462 read with `parse_postproc`.
- There's one singing track for the whole band. `vox_clone_<member>_enabled` in the director track switches it on for Mike and Tre, and their own face keys fade out for that long. Its keys are a byte and a frame.

## Body moves
- **Play flag 0x200 in a clip's header means real time. Without it the clip runs on the song's beat**, never doubled or halved, also for songs charted at half time. All body moves except idles and filmed mocap are on the beat.
- A move a song picks by name can be a group in the normal sets (`song_dlc_...`, `keys_...`), not only in the song's own file.
- Director keys at 0.000001 s count, except empty ones.
- A blend can start while the one before isn't done. Blend from where he is, not from the last clip, or he jumps.

## Pictures
- Solid view needs alpha "Straight" to cut a picture out. Don't set it on everything: most alphas are shine, and shiny things get holes. In Rendered view both look the same as long as the alpha is used.

## One Beatle's things on another
- Their heads differ in shape, not just size. To carry a beard over (`unity_beard.py`), match eyes, ears, nose, chin and the spots the face shapes move, then lay it on the skin. The lip rolls, open smiles and open puckers move other spots on each face, and John frowns and puckers inside his mouth: leave those out.
- Don't copy the other one's mouth movement. Skin came 5 mm through the beard on an "oh". Move it with the skin under it.
- Hair shines twice in the game, the second time in its own colour (`spec2RGB`). With a grey one a brown beard looks green.
- **Saved versions share the big prefab's face mesh.** Anything new on the face shows up on all of them, unfolded and with no button. `NewOnFace` takes care of it at every rebuild.
- The Milo Toolset from 2027-01-01 moves normal maps with a tilted background back to flat (`hair_detail_normals`, George's 1969 trousers, his Revolver jacket, Ludwig rims). The PS3 files have the same tilt, so the game wants it. Use `normal_map` from `unity_avatar.py`, not the toolset's `decode_normal`.

## Custom songs
- Their pictures are for the PS3: DXT blocks have the other byte order, and normal maps point the other way in green.
- A look starts from the song's own outfit, and a history or dream version has its own. Which sleeves and hair go with it comes from the newest outfit among its pieces.
- Only the plain files are read (`.milo_ps3`, `songs.dta`). The encrypted ones stay closed.
