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

## ABC Cinema, Manchester (`abc`)

Not a venue of the game: the hall where Pathé filmed the Beatles in colour on 20 November 1963 (Ardwick, today's O2 Apollo). Built by script out of sums, with the games' own parts in it.

- `unity_abc.py` builds the room, `unity_abc_art.py` paints what no game has (the swirl ceiling, the walls, the ruched curtain, seats, carpet). `collect` reads the parts once from *The Beatles: Rock Band* (Ludwig kit, AC30s, mics, lamps, curtains, boards, crowd) and *Green Day: Rock Band* (gold reliefs, doors, signs, the lamps on stands).
- **Where things stand** comes from the film: the camera of its one wide shot was solved from the men, the mics and the amps, then the amps, riser and curtains were read off through it. The hall comes from photos and the theatre's seating plan. The left half of the curtains and the row of red swags follow the owner's own model of this stage: the film never shows them well.
- **Light.** Unlike the game's venues it has a light picture: Cycles works out four layers ahead of time (stage, follow spots, house lights, the film crew's lamps), `MIX` adds them up for the two looks of the LIGHTS button, and `_BAKED` in `TBRBSet` multiplies. Stored as half a display colour, so 2 is the most. The gear is lit by lamps, like everywhere else, because it can be put away. Its shadow on the boards is a picture of its own that goes with it.
- **The hall is dark on purpose** (the owner asked, and the film shows it): the house lights are almost out, and the crowd is lit by the film crew's two lamps at the sides of the stage (`FILM`). `OUT` turns the lit glass of the house lamps down. Want it lighter? Raise `house` in `MIX` and export again, no new bake needed.
- **Blue haze:** two beams from the back of the circle, and a flare that you only see from in front of the lamp (`tight`). These two stay when the lights go off (`dark` in the manifest).
- **Hanging cloth:** the folds of a swag come from one height map, `swag_form`. The mesh is pushed out by it and the picture is shaded by it, so the two always fit. Same for the ruched curtain (`festoon_form`).
- **Footlights:** red, white and blue in boxes that are closed to the hall. Jelly beans borrow the light of the boards under them, they aren't baked.
- **Gear:** the tall bass cabinet, the little amps, and the mics are the owner's own (`ABC_prop_pack.fbx`, read by `own_props`), made from the game's models. The stands are as low as the film's.
- Geometry changed: bake again (20 minutes at 2048). Pieces that kept their size: `bake(only=...)` and `mend`, a minute. Only colours, or `MIX`: just export.
- `face_people` turns every piece so its front is the side people can see, by looking from 22 places.
- **Crowd:** Ed Sullivan's girls in 9 of 10 seats, each in the light at her seat (added to the 8th number, `_SeatLight`), and darker from behind (`_Behind`). Her three colour numbers are her hair or blouse, the game's own: don't put light in there. Only the front rows have real girls up close, the rest are always cards (the 8th number of a seat).
- **The stage can be closed** for a performance (`TBRBStage`, one STAGE button behind the curtains). LIGHTS, STAGE GEAR and VIDEO then move back there too, so the hall keeps only MOOD and the buttons that are just for you. **VOICE AMP** appears beside them: with it on, the cast's voices reach the whole hall while they're on stage (`ampGain`, `ampNear`, `ampFar`). Opening the stage switches it off. There's a wall then that only people outside the cast feel, and they're put back in the hall if they get past it. It starts open. The cast's VRChat names go in `Stage for the cast` in the scene, or in a text file on the web (`castList`). Only the cast and the instance's owner can press it. As long as no names are in, whoever is master can.
- Curtains have no colliders. The back wall and the sides of the wings stop people.
- **The doors** lead to the circle and back (`TBRBWay`). The real stairs are in the lobby, which isn't built.
