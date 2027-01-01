# Venues for VRChat worlds (Unity 2022, built-in pipeline)

Work in progress: Ed Sullivan, Shea Stadium, the Apple rooftop and the Cavern Club. PC only.

**The idea.** The game never lights a set with every lamp in the room. Each group of objects names an Environ, and an Environ names a handful of lights. Importing all of them as Unity lights is slow (each one can draw everything it touches again) and looks wrong (every lamp hits everything). Here each material carries its own light list, and one shader does the game's sums in a single pass. The scene has no Unity lights, shadows or lightmaps.

- `tbrb_clip_importer/unity_world.py`: `export_world(root, 'sullivan', 'shea', 'rooftop' or 'cavern', folder)` writes `set.fbx`, `Textures/` and `manifest.json`. Meshes are merged per material, light list and room. The mesh's own vertex colours are kept: the stage floor's soft edge is in their alpha. Lamps are placed where the file aims them. Needs Milo Toolset, like the rest.
- In Unity: everything in `unity/` whose name isn't about avatars (`TBRBSet`, `TBRBBeam`, `TBRBFlare`, `TBRBPeople`, `TBRBSky`, `TBRBLook`, `TBRBCore.cginc`, `TBRBAir.cginc`, `TBRBWorldBuilder.cs`, `TBRBShow.cs`, `TBRBButton.cs`, `TBRBWay.cs`, `TBRBPanel.png`) goes in `Assets/TBRB Worlds`, `unity/Editor/TBRBWorldShow.cs` in `Assets/TBRB Worlds/Editor`, the export in `Assets/TBRB Worlds/sullivan` (or `shea`, `rooftop`, `cavern`). Then **TBRB > Worlds > Build ...**.
- Light positions are world positions in the materials. After moving, turning or scaling the set: **TBRB > Worlds > Refresh Lights**.
- Avatars are lit by light probes filled with the game's own band and crowd light. A rebuild keeps the baked probes and writes the values into the asset. Don't use the `LightProbes.bakedProbes` setter there: after a second bake it crashes Unity 2022.3.22.

**How the game lights a set.** Measured on Shea against screenshots taken in the game with its post-processing and beams off; the bare picture then matches to 1-2 levels out of 255.

- Only the first **two** ordinary (point) lamps on an Environ's list count, dark ones included. A projected one comes on top.
- Light worked out per corner (materials that aren't per pixel) stops at 1. Shea's grass gets about 2, so it's the bare picture everywhere.
- A 'prelit' material uses the vertices' colours **instead of** its own colour, not times it.
- A material's second pass that adds light is the same as a glow map (the scoreboard's yellow letters).
- Mirrored pieces stay inside out. Shea's lit galleries only show because of that.
- A spotlight beam is 2.65 times the lamp's colour at most, falls off evenly from the middle to the edge, peaks a seventh of the way down and fades evenly to the end. Each beam stops at 1. The sum doesn't, and the film colours come after it: white bulbs stay white inside a beam and turn warm outside it.

**Crowd.** The game's file holds a seat list, 8 low-poly girls and a card for every seat. Here a small flat camera films the 8 girls from 12 sides (one draw, 67k triangles), and each seat's card shows the side its viewer would see, in the seat's own colour. Within `_Near` metres (5) the card steps aside for the real girl in the same pose. Everything moves on the graphics card, from the game's bone animation stored in a texture (`TBRBPeople.shader`). The six cameramen work the same way, always real, on the game's 200-frame loop.

**The control panel** (`TBRBShow.cs`, UdonSharp). Two rows, and every button shows what it's set to. Buttons with nothing to do in a venue are left out.

- *For everyone* (synced): stage lights (the game's BRIGHT and SILHOUETTE presets, Sullivan only), the crowd's mood (the rooftop has Clap instead), and stage gear: the amps, mics and stands can be put away, so people can bring their own.
- *Just for you*: the crowd on or off, close-ups in 3D or as cards, the film look, and smoke (smoke, haze and beams). A hidden crowd isn't drawn or filmed at all. Shea's painted stands stay, because they're part of the set.
- Lights, mood, close-ups, film colours and haze are shader globals (`_UdonTBRBDark`, `_UdonTBRBMood`, `_UdonTBRBFlat`, `_UdonTBRBPlain`, `_UdonTBRBClear`), the rest are objects switched off.
- `tools/make_panel.py` draws the picture. Give it the game's `ui` folder and it uses the game's own letters and menu frames: `python tools/make_panel.py <ui folder> <...>/TBRB Worlds/TBRBPanel.png`. That one is made of the game's art, so the repo only has the plain one. **TBRB > Worlds > Update The Buttons** swaps the panel in the open scene and touches nothing else.

**Film looks.** The game's colour matrix for the venue, colour or black and white, as one full-screen draw that exists only while it's on (`TBRBLook.shader`). It isn't Unity's post-processing: the empty layer alone took 2 ms on an RX 550, and HDR 16 ms at 1440p. Nothing here needs HDR.

**Reflections.** The mics, stands and glass use the game's cube map times the ambient light. That is faint, so `_ReflectAmount` on the material turns it up: 1 is the game, 2.5 is the default here. A rebuild leaves it alone.

**Players.** Everything but the floor cables has a mesh collider. Invisible boxes back the walls and floors, and invisible slopes lead from the seats to the stage and onto the riser. The switches are on the side wall. Drag `Switches` anywhere and a rebuild keeps it there.

**Building again** replaces only `<venue> set`. The VRCWorld with its world ID, the spawn, the camera and anything added outside the set stay. VRChat's thumbnail tool points every camera in the scene at its own picture, so `TBRBShow` gives the crowd's film camera its picture back when the world starts.

**Shea.**

- *The painted crowd* is the game's: a few hundred strips with a picture of a crowd, sliding up and down on ten different curves in a 2 second loop (`_SLIDE`). About 8,000 triangles in four draw calls.
- *The stand behind home plate* has filmed girls instead, one row for each strip taken out. The game has its girls on platforms that hang in the air over home plate, for close-ups only.
- *The blue light* is the game's three widest beams. It draws a beam as a flat picture that turns with the camera, which can't work in VR, so here they're columns of haze with a real shape, added up along the line of sight in each material (`TBRBAir.cginc`). No fog, no overdraw.
- *Film colours* are part of the materials too, so they cost next to nothing. Avatars don't get them.
- *The sky* is a bowl smaller than the stadium. It's drawn before everything else.
- *The banners* shake with the game's own animation (`_MOVE`), and the five policemen turn their heads.
- *Camera flashes and tower flares* are one draw call each (`TBRBFlare.shader`).
- An invisible slope goes straight up the front of the stage, over the police barriers. Three more lead up at the back, from both sides, and onto the riser. A ring of invisible walls follows the fence.

**Rooftop.** Compared with 24 screenshots and two songs filmed in the game, from solved cameras.

- *Sizes and places* fit to about 5 pixels at 1080p. Brick, door, trim and wood land within about 5%, the glass within 15%. The roof tiles are a bit dark.
- *Rules found here* (`'measured': True` on the venue, so Sullivan and Shea don't use them): a mirrored or stretched object's normals go through its matrix uncorrected. Planks lit by a projecting lamp ignore the material's own colour. Materials lit per corner ignore the shine map. A reflection is cube x ambient, once. Props bring their own small cube, and its pixels are blended as display colours: in real light the 32 pixel cube shows hard steps.
- *Unity changes colours behind your back.* A shader property declared `Color` is turned to linear even when it's set with `SetVector`, so the ambient light arrived at about a fifth. The builder now writes the value that comes out right, on the rooftop only. Sullivan and Shea were tuned without it: tried on Shea, its stage floor went from matching the game to a third too bright, so they stay as they are.
- *Sky*: the game's layers in the game's order, two of them drifting, plus birds and sunbeams (`TBRBSky.shader`).
- *Crowd*: 335 filmed cards on the roofs and in the street, men and women. They stand and watch. The crowd button makes them clap for 15 seconds (`claps` on `TBRBShow`), for the end of a song.
- *Ways* (`TBRBWay.cs`): there are no walls round the roof. Jumping off the front lands you in the street. The back yards and the net bring you back up.

**Cavern.** Compared with 19 screenshots, from solved cameras (most fit to under a pixel).

- *A lamp can borrow another lamp's colour.* A Light names a colour owner in its chunk. The colour saved in the light itself is then just a leftover.
- *Its projected lamps don't fade, and shine the same way everywhere*, like the sun: use the lamp's direction, not the line to the lamp. That's what makes the tall Vox white. In the shader this goes with "starts to fade" being as far as the range (`beam_full`).
- *Meshes with "shadow" in the name can be real.* `stage_area_backwall_shadow` gives the back wall its round, dark edge. They're kept when their material has a picture.
- *The stage floor's lamp* is about twice as wide and half as bright as its numbers say. Measured, not understood (`cones`).
- *Smoke, dust and fog* are cards the shader moves by itself, as many as the file keeps alive (`_PUFF` in `TBRBSky.shader`). Each fades out before you're inside it. The beams are soft and round, 0.72 times as wide as the file says (measured across them in two screenshots), and the game's fog picture decides where they're bright and how far they reach (`Smoky` in `TBRBBeam.shader`). They thin out for whoever stands in one.
- *The wide lamp's haze* is a column like Shea's, 5 times weaker and half as long.
- *Crowd*: 165 people. The game turns their lamps round with the camera: faces from the stage, shapes from the back. One light from the stage does both.
- *The dying tube* on the stairs keeps the game's beat (56 frames).
- The stairs are the way in. A slope stands in for the steps, and another leads up to the stage.

Not done: the game's bloom and film grain; players keep the bright stage light when the stage goes dark; other venues. The lamp beams are an estimate.

## Fox Theater, 21st Century Breakdown (`twentyfirst`, from Green Day: Rock Band)

The same engine a year later, so the room goes through `export_world` and everything else through `tbrb_clip_importer/gdrb_world.py`. It stands on its own: nothing in `unity/Fox` needs the TBRB scripts.

- **Export:** `gdrb_world.export(root, folder)`, root being the unpacked Green Day: Rock Band. Writes what `export_world` writes, plus `looks.bytes` and `looks.json` (the light show), `stage.bytes` (housings) and `crowd.bytes`.
- **In Unity:** everything in `unity/Fox` goes in `Assets/Fox Theater`, the export in `Assets/Fox Theater/Game`. Then **Fox > Build The Theater**, twice the first time: the first press only compiles the buttons. It makes its own scene, `Fox Theater.unity`. **Fox > Open The Theater** opens it again without building anything. A rebuild replaces the object `Fox Theater` and the materials in `Made`. VRCWorld, the spawn and anything else in the scene stay.
- **The light show:** the game has 105 looks. Each says what 94 stage lights (colour, strength, aim) and 44 lamps do, at one or more moments, timed in beats. They're all rows of one table texture. `FoxShow` only says which rows are on, `FoxMix.shader` blends them into a texture one row high, and the room, beams, glare, housings and crowd all read that. So 94 moving lights cost three draw calls and no objects that move.
- **Everybody sees the same** without sending anything: the automatic show goes by the server's clock. Only the buttons are synced.
- **Strobes are off** until somebody presses STROBES: flashing can hurt people. Without them the show uses the 31 looks that don't flash.
- **Walking:** ramps up to the stage, slopes over the steps, walls where the set ends. The game never shows the hall's floor, so `_Floor` adds a little light there, and `_Gap` opens an aisle through the painted crowd on the terrace.
- **Light on players:** three Unity lights without shadows follow the looks. `RULES.md` says no realtime lights. They only touch players, because nothing in the theatre uses Unity's light, but they aren't timed on the RX 550 yet.
- `tools/make_fox_panel.py` draws the buttons. No game art in it.
- **Singers' mic stands:** the exporter has them since American Idiot. A theater built before that gets them with a new export and a rebuild.

## Milton Keynes, American Idiot (`americanidiot`, from Green Day: Rock Band)

The open-air stage with the runway. Same exporter, same scripts and shaders as the Fox Theater, so it needs `unity/Fox` in `Assets/Fox Theater`.

- **Export:** `gdrb_world.export(root, folder, venue='americanidiot')` into `Assets/American Idiot/Game`.
- **In Unity:** **Fox > Build American Idiot** makes `Assets/American Idiot/American Idiot.unity`, **Fox > Open American Idiot** opens it again. `Editor/IdiotBuilder.cs` has what only this world has. It's a world of its own, with its own world ID.
- **The light show:** 114 looks, 117 stage lights, the same table as the theater's. `_Spots` in the materials is the number of stage lights. 33 looks don't flash, and those are all the show uses until somebody presses STROBES.
- **The sign:** the game has 4 animations of 1,000 frames that switch its bulbs, cut into 24 patterns here (`gdrb_anim.py`). `FoxSign.shader` lights the bulbs, the sign's motor lowers it 4.14 m, like the game's.
- **The screens:** a camera films the stage and cuts to another view every 8 seconds, on PC and only for who leaves SCREENS on. Quest gets the game's colour pattern instead.
- **Flames, sparks, fireworks:** the game's places, `FoxPuff.shader`, 50 particle systems. `FoxExtra.cs` fires them by itself with the show, or from the buttons, for everybody.
- **The crowd:** 2,363 people. The game's lists overlap (different shots use different lists), so `seats` leaves out doubles. The far field is painted, `_Grey` takes the red out of it.
- **Not from the game:** an aisle through the crowd (`_Gap` cuts the fence), an invisible slope up to the drums, the board with the buttons, and the FIELD LIGHTS button's light.

## Abbey Road, Studio Two (`abbeyroad01`)

One file holds the whole room for each of eleven band layouts: where every screen, rug, mic, cable, the couch and the piano stand, and the band. Two lamps go along with them.

- `layouts.bytes`: one matrix (3 x 4 floats, in the set's space) for each piece in each layout. The builder turns it into a small picture with a row for each layout. `TBRBSet` stands the pieces up from it (`_MOVE` with `_MoveStill`), and the row comes from one number for the whole scene, `_UdonTBRBRoom`. So a change of layout costs nothing, and the room is never drawn more than once.
- What a layout doesn't use is parked 25 m under the floor. That's how the game does it.
- `solids` in the manifest: invisible boxes for what's big enough to bump into. `TBRBRoom.cs` puts them where the layout has them. Mics, cables, rugs and small things have none, on purpose.
- `moved` in the manifest: the lamps of the game's `room_lights.anim`, where frame n is layout n (position, range and colour). The shader reads them for materials that list one of those lamps (`_LAMPS`).
- "Lights off" isn't a look of the game's. The room keeps 6% of its lamps and 42% of its ambient light, about twice what the game dims it to for its spotlights. The control room stays on.
- Several mics share a stand, and one piece of the wall has the same name as a mic's arm. Which copy belongs to what is decided by where it stands (`_whose`).
- The control room's door is left out, with the shade painted on it, so people can walk in.
- **Not from the game:** the room behind the control room (`BackRoom` in the builder), with the buttons on its wall. It's made of the game's walls, ceiling, floor and wood, and lit by a copy of the control room's lamp. The exporter only takes the back wall away (`cutout`). People arrive there.
- *The mixing desks* are the game's (`char/prop/mixer`), but the exporter doesn't read them yet: `mixers.bytes` was made by hand from an FBX of them. Without that file the control room just has no desk. The REDD stands where the floor's painted shade has room for one. `TBRBRoom` swaps it for the TG in layout 3, the one for 1969.
- `python tools/make_panel.py room` draws the plain picture for its buttons, `TBRBPanelRoom.png`.

Not done: the light isn't matched to pictures of the game yet, and the band's own amps aren't placed.
