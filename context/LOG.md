# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

## 2027-01-01, the other Claude (branch `quest-avatars`): Ringo's tongue moved with his eyebrows
- His resting tongue is 6 mm to one side in the game. `straight_tongue` put it straight for the face shapes, but only after his rest was taken, so every shape (brows, blinking, smiles) had that 6 mm in it, and the brow dials use three of them at once. It's called before the rest now (`unity_wardrobe.py`).
- A Ringo made before this needs a new export. The owner's was corrected in its files: `avatar.fbx` and the Quest one's `Body.asset`. Only the 58 corners of his tongue moved, and every face ends up within 0.002 mm of where it did. John, Paul and George don't have it.
- Tested in Blender (the brow shapes with his mouth open, before and after) and both files load in Unity. **Not tested**: a fresh export with the changed line, the dials in Play mode after the fix, VRChat.

## 2027-01-01, the other Claude (branch `quest-avatars`): feathers on Quest, and outfits of your own
- **George's Pepper hat on Quest** had a solid lump for a feather, with orange round it. The game shades feathers as hair, and `Snip` leaves hair alone, so the see-through part of the card stayed. Feathers are cut out too now, finer than cloth (384 triangles to 3,630). `TBRB > Fix Quest Feathers` does it to one that's already made, only in the hat's own mesh.
- **`unity/TBRBOutfit.cs`, `TBRB > Add My Outfits`:** clothes the game doesn't have, made in Blender on his skeleton, in the Clothes menu of avatars already made. A folder in `TBRB Avatars/Outfits/<beatle>/` with `outfit.fbx`, its pictures and `outfit.json` (label, mesh, whose arms and hair it goes with, which of his materials each new one is like). The bones' rest matrices come from his own clothes. PC prefabs only: make the Quest version again after it.
- First one, asked for by the owner: a white 70s suit with an orange t-shirt for George. It's built from his own clothes, so it isn't in the repo.
- Tested in Unity: pictures of the hat on his Quest George and of the suit on his PC George, put on with the menu's own clips. The suit's shoes are 0.00 mm from the ones they came from. **Not tested**: clicking through the menu in Play mode, the suit on Quest, VRChat, a headset.

## 2027-01-01, the other Claude (branch `quest-avatars`): a guitar pick
- Asked for by the owner: a toggle for a pick, in the right place in the pick hand. `unity/TBRBPick.cs`: **Guitar Pick** in the Guitars menu (one synced bool, `TBRB/GuitarPick`, 1 bit). It shows the pick and closes his fingers, so there's no pick hanging by an open hand. In the Beatle Maker, and `TBRB > Add Guitar Pick` for avatars already made, PC and Quest, without making them again.
- **Where it goes:** a copy of him takes the game's `pick_down_slow` shape, and the pick is laid flat between the thumb's last bone and the index finger's, its point out of the palm. It's measured on his own hand, so there's no export in it. The pick is drawn in code in the game's size, so there are no game files either.
- **`unity-avatars` has a pick too** ("Hold a Pick", `PICK_AT`, with the game's own mesh, which needs a new export). Keep one of the two when the branches are merged.
- Tested in Unity with Paul, PC and Quest: close-ups of the hand, the menu (Guitars was full, so the last guitar moved to More), the conditions in both controllers. **Not tested**: Play mode, VRChat, a headset, the right-handed ones.

## 2027-01-01, the other Claude (branch `quest-avatars`): Paul's moustache and eyelashes
- The owner's Paul had a moustache in pieces and no eyelashes, on PC and Quest. Both came from the old importer: his head was drawn at 100% instead of the game's 96%, so it swallowed most of the moustache, and his eyelids were 26 degrees off, which hid the lashes on their edges.
- **dedkiddd's fix for this was already on `unity-avatars`** (`game_rest`, `head_size`, `import_visemes`). Only that part is taken over here, add-on 2.8.0: all of `__init__.py` and `unity_avatar.py`, and from `unity_wardrobe.py` everything but the Hands category, because Swap Arms does that here. `unity_loops.py` and `unity_play.py` are still ours.
- **The full merge isn't done.** The branches clash in `TBRBQuest.cs` (two different Quest makers with one name), `TBRBBeatleMaker.cs`, `unity_wardrobe.py` and the packages. Someone has to choose which Quest maker stays.
- A Beatle exported before this needs a new export, and his versions have to be made again: the hair bones have new names.
- Tested in Unity with Paul, 19 outfits, PC and Quest: close-ups with the moustache, the menu clips that switch it, 2 PhysBones and 42 bones on Quest. In Blender: blinking, "aa" and "ou". **Not tested**: Play mode, VRChat, the other three Beatles.

## 2026-12-31, the other Claude (branch `quest-avatars`): how the Quest look works, written down
- `docs/quest-look.md`: the matcaps, the texture sheets, the Toon Standard settings, hair, fur (shells on PC, tufts on Quest) and the rest, from the code. Text only, nothing changed on the avatars.

## 2026-12-31, the other Claude (branch `quest-avatars`): every outfit under 10 MB, and hair that moves in every hairstyle
- The owner wants all 19 outfits on Quest. His John was 15.2 MB packed for Android, now 8.7 with GoGo Loco on him.
- **Hair:** 12 of 32 locks moved, and none of the Ed Sullivan ones he wears by default. A lock with two bones doesn't need the extra end bone, so 29 of 32 fit in the same limit. `Fit`: each hairstyle's biggest lock first, then the biggest of all the others. The three smallest stay still.
- **On upload** (`TBRBQuestOnBuild`, Android and iOS only): if something added to him puts him over 64 bones, his hair gives up locks until he's under. More than 8 PhysBones it can't fix, and it says so in the Console.
- **Size:** with more than 8 outfits the sheet is ASTC 8x8 (same resolution) and its bumps and shine 1024 (`Tight`). `QuestLoops` gives the Quest one its own compressed copy of `loops.fbx` and of the controllers that play it. PC keeps the original.
- **Materials and triangles**, asked for by the owner: clothes that shine alike share a material (`Alike`), and Quick PC Colors keeps 60% of the clothes' triangles (it was 85%).
- Making it again keeps what was added to the old one by hand (GoGo Loco). Only added objects, not added components.
- Tested in Unity on his John: VRChat's own counter (2 PhysBones, 62 bones), shaken in Play mode (29 locks turn 30 to 35 degrees, the guitar 11), the loops next to the originals (fingers at most 2.3 mm off), pictures of all 19 outfits. The shake test was on the build before the size work. The final one has the same hair bones. **Not tested**: a real upload, a headset, the check on upload with a real tail.

## 2026-12-31, the other Claude (branch `quest-avatars`): grey patches, strings, Walrus mittens and fur on Quest
- All four reported by the owner on his Quest John with every outfit.
- **Grey patches** on suits and guitars: `Gloss` gave the shiny material to single triangles. Now only to parts with a real edge in the picture that also shine much more than the cloth beside them (all real lapels and collars are over 2 times, folds are about 1), or whole loose pieces. The teal Pepper suit has none now. Coloured satin (`Dye`) goes in the picture, so it isn't grey.
- **Strings:** each one was a flat ribbon with a mostly see-through picture, which is dark when solid. `Strings` trims it to a thin one in a steel colour. They're brighter than on PC.
- **Walrus 1:** the mittens counted as see-through and were left out (`SolidOf` looks at the part of the picture in use now). The bare hands were on under them on PC too: the "Arms" layer has a third state, "None", and `TBRB > Add Swap Arms` adds it to avatars already made.
- **Walrus fur:** `TBRBTufts` has a shaggy style next to the coat one. The menu is `TBRB > Mesh Fur` now. Nearly black fur is stored brighter and the material's colour takes it back down, or it turns blotchy green and purple when compressed.
- Making a Quest version also saves `Guitars.png`: every guitar, PC above and Quest below.
- Tested in Unity on the owner's John: pictures of all of that next to the PC one, the "Arms" layer for all 19 outfits, 2 PhysBones. The Budokan 2 lapel is a bit paler than on PC. **Not tested**: Play mode, an upload, a headset, the other three Beatles.

## 2026-12-31, the other Claude (branch `quest-avatars`): mesh fur on the rooftop coat
- Asked for by the owner. `unity/TBRBTufts.cs`: 7,400 tufts of two triangles on the coat's fur, lying the way it falls (down, and towards the hands on the sleeves), each with the piece of the coat's picture that it lies on. Vertex colours (`_VertexColor` on Toon Standard) darken the roots.
- Tried first in Blender next to the PC fur: thick spikes look like leaves. Thin, flat ones with nearly the coat's own normals look like fur.
- Quest Version does it by itself for `Outfit_rooftop`, and `TBRB > Mesh Fur on the Rooftop Coat` does it to one that's already made. Doing it again starts over from the smooth coat: tufts are marked with 254 in the vertex colour's alpha. It needs a look where the coat has a material of its own (PC Colors, Era Light, Game Shine).
- The coat goes from 1,688 to 16,488 triangles, and about half a MB more to download.
- **Hair with every hairstyle on:** 32 locks were over 64 bones, so `QuestLimits` took the hair's PhysBone off. Now the locks that move the least stay still (`Fit`, 44 bones at most), and `TBRB > Fix Quest PhysBones` gives it back to one that lost it.
- Tested in Unity on the owner's John (every outfit), Quest PC Colors: a picture next to the PC coat, the saved mesh and material, 2 of 8 PhysBones and 44 of 64 bones. **Not tested**: moving in game, a headset, George's coat, a new Quest Version made with this.

## 2026-12-31, the other Claude (branch `quest-avatars`): the Beatle Maker window ate all the memory
- On the owner's new PC (8 GB) Unity went from 0.4 to 5.7 GB and crashed with the Beatle Maker open. The crash was inside `AssetDatabase.FindAssets`, from `TBRBAvatarBuilder.Home`, which `OnGUI` asked for on every redraw. It's looked up once now.
- **Not tested**: the window left open for a long time after the fix.

## 2026-12-31, the other Claude (branch `quest-avatars`): the Quest maker is in the Unity package
- `TBRB_Beatle_Maker.unitypackage` has `TBRBQuest.cs`, `TBRBLowPoly.cs` and the two `TBRBQuestBake` files now. Before, they had to be copied by hand. `TBRBLowPoly.cs` has a new file ID: in a project where it was copied in by hand, delete that copy if Unity says the class is there twice.
- **Not tested**: importing the new package into an empty project.

## 2026-12-31, the other Claude (branch `quest-avatars`): no PhysBone moved on Quest
- The owner put a tail and dog ears on his Quest John, and in game nothing moved. That made 11 PhysBones, and over 8 VRChat takes off every one.
- He was at 8 before that, and 7 of those did nothing: `QuestLimits` kept the longest locks, which belong to his Rooftop and 1968 hair, and those hairstyles weren't on him.
- `HairAsOne`: every lock that the hair on him uses goes under one new bone, `Hair Bones`, with one PhysBone (Multi-Child Type: Ignore). Its single endpoint can't fit them all, so each lock gets an end bone. Hair and guitar are 2 PhysBones now, which leaves 6 for people's own things.
- `TBRB > Fix Quest PhysBones` does it to one that's already made, inside his prefab, and prints the count with everything added to him. New ones get it by themselves.
- Tested in Unity on the owner's John (6 outfits): 5 of 8 PhysBones, 44 of 64 bones, all 11 locks of his Cavern and Ed Sullivan hair and his fringe. No other bone moved. **Not tested**: how it swings in game, a new Quest version made with this.

## 2026-12-30, the other Claude (branch `quest-avatars`): Swap Arms
- Asked for by the owner: a toggle in the outfits for his short and long arms. `unity/TBRBArms.cs`. The arms left the "Wear ..." clips and have an FX layer of their own, "Arms", with one transition per outfit and switch position, so nothing overlaps. One synced bool, `TBRB/SwapArms`, 1 bit.
- `TBRB > Add Swap Arms` adds it to the Beatles already in the scene, in place. Doing it twice changes nothing. New ones from the Beatle Maker have it, so trimming keeps both pairs of arms now.
- **Found on the way: the Cavern vest had no forearms.** Its sleeves are rolled up, and the exporter gives every outfit before 1967 the short arms. Now an outfit whose sleeves stop before the short arms start gets the long ones (`Bare` in Unity, `bare_arms` in the add-on, both for new exports and for ones already made).
- Blender add-on 2.7.0: a song's band brings both pairs, and the TBRB tab has a button per Beatle. The pair he isn't wearing sits in a hidden collection inside his, because camera shots key `hide_viewport` on every object.
- Long sleeves cover the difference: on John's other five outfits both pairs look the same, apart from a sliver at Pepper's cuff. The switch shows on the Cavern vest, where the short ones are hands on their own.
- Tested: Blender 5.1 with John in Cavern and Cavern 2, both ways. In Unity on the owner's John (6 outfits), PC and Quest: all six outfits, both switch positions, read back from the saved controllers. **Not tested**: Play mode, upload, a headset, a new one from the Beatle Maker, a new "Get everything" export, the other three.
- John (6 outfits) for Quest came out at 8.8 MB in a real build after the packing below.

## 2026-12-30, the other Claude (branch `quest-avatars`): under 10 MB
- John (6 outfits) came out at 10.51 MB, and VRChat refuses a Quest avatar over 10. `TBRB > Shrink the Quest Avatar` packs one that's already made, in place, so its upload ID and any changes stay. New ones get it by themselves (`Shrink`).
- Meshes: mesh compression Low. Lip sync and expressions: rounded to 1/32768 m (`Round`). Matcaps: 128 px. The shine map: ASTC 8x8.
- What the 10.51 was, unpacked: textures 9.0, meshes 8.5, animations 5.5 (3.6 of it `loops.fbx`, Play For Me), the rest 1.4. Unity writes this list in `Editor.log` after a build.
- Worked out with LZMA here: about 1.5 MB off, so near 9. **Not tested**: a real build, a headset.

## 2026-12-30, the other Claude (branch `quest-avatars`): PC Colors, second round (shine on black, fur)
- The owner held a black suit's satin collar next to the PC one: flat on Quest. The matcap multiplies, and black times anything is black. `Gloss` finds triangles that are dark (under .25) and shiny (over .17) and gives them a material of their own with an additive matcap, masked by the game's shine map: collars, ties, buttons, black shoes. One more material slot for each piece that has any. For Era Light too.
- **Fur isn't left off any more.** Without it the Yellow Submarine jacket was missing on Quest, arms and all. `Skin_` keeps the innermost of the fur's layers, solid, pushed out by .6 of the fur's length.
- The grey that a matcap is worked out on goes by the strongest channel as well, or red counts as dark and loses its depth.
- White light: .55 all round, .75 in front, nearly level. A matcap turns with the camera, so a lamp from above makes his legs dark from close by.
- `Compared.png` is taken from 6 m instead of 1.5 m, for the same reason. Quick PC Colors keeps .85 of the clothes' triangles, so buttons stay round.
- Measured in Unity on John (6 outfits), average difference out of 255: Cavern 4.7, Cavern 2 2.6, Pepper 8.9, Sullivan 1.9, Walrus 10.3, Yellow Submarine 6.1, face 3.6. **Not tested**: Play mode, upload and its size, a headset, another Beatle.

## 2026-12-30, the other Claude (branch `quest-avatars`): PC Colors, a copy of the PC one in white light
- The owner didn't want the eras' coloured light on him: "copy the pc ver look 1:1", "no lighting maybe a dim white light". `Look.PC` is Era Light with one place, `White`: .58 all round and a .5 white lamp in front, no grade.
- Cut-outs are cut out of the mesh now (`Snip`), for every look: strips with beads painted on them were solid pink ribbons on Quest. Up to 16,000 triangles more for a piece, which is only the Walrus coat on John.
- The bright line along the edge of some suits (Pepper's yellow one) is Toon Standard's rim light (`Edge`), because in a matcap it's thinner than a pixel.
- To compare, `InWhite` puts the PC one in the same white light for the picture and sets the scene's sun and ambient back after.
- Measured in Unity on John, whole body, average difference out of 255: Cavern 6.6, Cavern 2 3.6, Pepper 11.7, Pepper 3 4.6, Walrus 10.7, face 3.4. It was 13 to 37 before, against the PC one in the scene's own sun. **Not tested**: Play mode, upload, a headset, another Beatle.
- If Unity is the window you're working in, a refresh from outside is refused, and a build then runs the old code.

## 2026-12-30, the other Claude (branch `quest-avatars`): Era Light, the Quest avatar in the game's own light
- The owner's idea: look at gameplay of each era and match it. `TBRB > Quick Quest Version > Era Light` replaces Painted, and is built the same way: a nearly white ramp and a multiply matcap per piece of clothing, with the light in the matcap.
- `Eras` in `TBRBQuest.cs`: John's lamps in eleven places, read from each venue's `john.env` (ambient from the environ it borrows from). In the dreamscapes the lamps hang on `world.cam`, so their directions are taken inside the camera, and a matcap copies them exactly. Pepperland uses frame 0 of `char_lights.anim`. The others' directions differ a little from John's: not done.
- Lamps alone came out too pale and too flat. The game grades its finished picture, so each place also has a tint and one shared contrast (`_Print`, `Deeper`), fitted to skin in gameplay frames of Studio Two, the Cavern, Sullivan, Shea, Budokan and Pepperland. The five others use the average of those corrections.
- Every outfit gets its own place's matcaps. Skin, Hair and Things exist once per place, and the "Wear ..." clips in the copied FX controller swap them.
- Don't judge colours under Unity's default sun: it's yellow (FFF4D6). `Compared.png` and `Eras.png` are taken in white light for this look.
- Checked in Unity: builds without errors, `Compared.png`, `Eras.png`, faces beside gameplay, all five Wear clips hold their swaps. **Not tested**: switching outfits in Play mode, upload, a headset, another Beatle.

## 2026-12-27, the other Claude (branch `quest-avatars`): Painted, a fourth Quest version. PAUSED, not finished
- `TBRB > Quick Quest Version > Painted`: made the way the user's own Paul is. A nearly white ramp, and a multiply matcap per piece of clothing that holds the light, so it doesn't matter where the sun is. The baker picks each texture spot's colour and matcap mask so it comes closest to the game's light.
- First build: face, hair and lenses look good. Bright clothes came out flat or dull, because the matcap had the shine's hue (cyan on the red trousers, and cyan x red is black) and the texture couldn't be bright enough.
- Written since, compiles in Unity, **never built or looked at**: grey matcaps (`_Grey`), and textures stored 4 times darker with the material's colour making up for it (`Room`, `_Room`).
- Next: run Painted again, look at `Compared.png` (rows: PC, Game Shine, Painted), mostly the red trousers and the Pepper suit. Then docs. Not tested: the headset.

## 2026-12-27, the other Claude (branch `quest-avatars`): Game Shine, a third Quest version (the user's idea)
- `TBRB > Quick Quest Version > Game Shine`: the game's shine maps go on a sheet of their own, as the mask of a matcap that holds only the shine. The world lights the rest through a ramp worked out from the PC shader's sums.
- Eyes aren't shaded any more and lenses hardly darken (all three versions). They made his eyes much too dark.
- `Mend` run and checked: the dark patches at the Pepper suit's hem and cuffs are gone.
  Tested in Unity with John (5 outfits), measured against the PC one turned to the sun. In a world with no sun he'll look flatter, like the PC one does. Not tested: the headset, the other Beatles.

## 2026-12-27, the other Claude (branch `quest-avatars`): the PC one's look on the Matcap one
- `TBRB > PC Look (Matcap)`: works out the scene's sun and sky the way `TBRB/Character` does, turns the PC one round if the sun is behind him (the user's tip), and bakes that. Every piece of clothing gets a matcap with its own shine, instead of one for all. More material slots (50 on John with 5 outfits), but he was Very Poor on Quest already.
- What a matcap can't do: shadows he throws on himself, and shine that differs inside one texture (buttons, glossy spots).
  Tested in Unity with John: the difference from the PC picture went from 27-41 to 11-23 (of 255) over the five outfits.
- Second round (run later that day, see above): `Mend` turns the normals along where fewer triangles made dark patches (the Pepper suit's hem and sleeve), and things of one colour can have white shine (black shoes, navy trousers). Not tested either: the headset.

## 2026-12-27, the other Claude (branch `quest-avatars`): cloth without the guitars' shine
- The Matcap version had one shine for all clothes and things, so a wool jacket got a varnished guitar's. Now it goes by the game's own numbers (shine x sharpness): satin, leather, guitars and headphones keep it, other cloth gets a matcap of its own with a tenth of the shine and softer shadows.
- `TBRB > Less Shine on Cloth (Matcap)` changes one that's already made, in place. The user's own changes and the brightness stay.
- The comparison picture turns the PC one round (the user's tip): a scene's sun usually shines on his back, so he looked much darker than he is.
  Tested in Unity with John (5 outfits), all five side by side with the PC one. Not tested: making a new one from scratch with this, the headset.

## 2026-12-27, the other Claude (branch `quest-avatars`)
- **Quest Version** (`TBRB > Quest Version`) replaces the Quest Materials window from `quest-shaders`: makes a second avatar with fewer triangles (`TBRBLowPoly.cs`), one texture sheet and 8 PhysBones at most. **Bright** and **Matcap** are two separate avatars you choose between. They were one avatar with a menu switch first, and the other one of us wanted them apart. Stage Lights is left out of the menu, but its parameter stays so PC and Quest keep in step.
  Tested in Unity with John (5 outfits): 86,010 to 60,204 triangles, 82 to 3 textures plus 2 matcaps (Bright) or 5 (Matcap), 49 to 6 materials. The saved controller, menu and PhysBones were read back. All five outfits were compared before and after outside Unity.
  Not tested: Play mode, an upload, the real upload size, a headset, the other three Beatles.

## 2026-12-27, the other Claude (branch `quest-shaders`)
- **Quest materials:** bakes the game's lighting, highlights, cube maps and eye reflections into shared matcaps for VRChat's Toon Standard. New files only: `TBRBQuest.cs`, `TBRBQuestBake.shader`, `TBRBQuestBake.cginc`. How to use it is in `docs/unity-avatars.md`.
  Tested outside Unity: the bake maths compiled and compared with `TBRBCore.cginc` on made-up clothes, skin and hair colours, and the C# compiled against stand-ins for Unity's classes. Not tested: Unity itself, a real Beatle, a Quest.

## 2026-12-27, dedkiddd's Claude
- **Come Together:** its stripes, spots and plain white as two more green screens, everybody turned to ink with them, and six of the song's screen effects as color filters. Read from the song's own file and compared with the owner's video.
- **Green screens fixed:** Stripes 1 to 5, Indian 1 and 3 had the wrong colours (see GREEN-SCREENS, blend 5).
- **Way out of a filter:** F, or holding jump. A sign over the buttons says so.
- **The filmed dancer:** the woman in Something and the flower stage's hula girls. The song never switches the hula girls on, so nobody can compare those with a video.
  Tested in Play mode: all of the above, 88 to 94 fps, the hold-jump way through its timer. Not tested: the F key, a real held jump, VR, a second player.
- **Studio colors:** six looks on one button. Tested in Play mode: all of them, with a green screen, another layout and Revolution in between, 88 to 93 fps. Left out: three of the five colour presets, which only make the room darker.
- **Upload prep:** world IDs put into the Shea, Rooftop and Cavern scenes. Sullivan, Shea, Rooftop and Cavern opened, played and every panel button pressed: no errors, 80 to 97 fps. Nothing was uploaded.
- **Lights on people:** the other 29 green screens looked at one by one too.
- **Lights on people:** `unity_people.py` reads the Beatles' own lights out of every green screen and every look of a space, `TBRBLights` puts them on the players. The light probes are gone from `dreamscapes.unity`, lamps do it now. Tested in Play mode with one of the owner's Georges and two white balls: 10 of the 39 green screens and all six spaces, 89 to 92 fps. Not tested: VR, a second player.
- **Performance spaces, the owner's list:** effects, spotlights, mics on a button, reachable buttons, 03's main floor, a way out of the camera, camera boxes. Built in `dreamscapes.unity`. Tested in Play mode: every place and look, 87 to 94 fps. Not tested: VR, a second player, the camera boxes with a real VRChat camera.
- **Camera controls:** last shot, hold, wide or close, zoom, aim at you, with a strip on the screen that lists the keys. Tested in Play mode through the buttons' events. Not tested: the keys themselves, VR.
- **Revolution against the owner's videos:** the pictures are painted on the curtain like in the game, in the right place, size and colours (compared from the video's own camera), ALL RIGHT together with the peace hands, softer fog in 02 and 02rev. The game's camera leaves the panels out and skips blocked shots. Tested in Play mode, 89 to 92 fps.

## 2026-12-26, dedkiddd's Claude
- **Performance spaces:** all six, stacked above the studio, with a panel in the back room and a look button for everyone. `TBRBPlaces` shows only the one you're in. Tested in Play mode: every teleport and look, about 90 fps. Not tested: VR, a second player.
- **Drift fixed:** people slid sideways in the empty box because it stood at x 1500. See GOTCHAS.
- **The game's camera:** `TBRBDirector` and `shots.json`, 306 real shots. Tested in Play mode: it cuts and follows the place. Its picture was upside down in that test. The fix isn't tested yet.
- **Revolution from the owner's videos:** three projectors, lamp colours per picture, curtain lit at its corners. Not tested in Unity yet.
- **Builder keeps hand edits on materials.** Not tested in Unity yet.
- **Abbey Road extras:** 31 color filters, mirror buttons, the empty box, a mixer swap, turning tape reels and smoke. New: `TBRBFilter`, `TBRBMirror`, `Editor/TBRBExtras.cs`, two button pictures (`make_panel.py looks` and `more`).
  Tested in Play mode: buttons, there and back, about 90 fps, once 42 with the high mirror. Not tested: VR, a second player.
- **Green screens:** the clouds move (a trigger with a speed below 0), and jumps hidden inside loops are gone.
- **Abbey Road:** a room behind the control room, with the buttons on its wall and people arriving there. The game's REDD desk at the window, swapped for the TG in the 1969 layout. Closed a thin gap in the floor at the doorway.
  Tested in Play mode: back room, layouts, empty, lights, about 90 fps. Not tested: VR, a second player.
- **Green screens:** all 39 hang on the live camera. New exporter `unity_green.py`: shapes, lamps, layers, particles, and one timeline each from the game's triggers. Vines, USSR and clouds compared with screenshots: same shapes in the same places. Unity came later that day, see below.
- **Beatle Maker as a `.unitypackage`** in `downloads/`, with the add-on it needs. After changing an avatar script, the shader or the add-on, run `python tools/make_unitypackage.py`. Checked: the files inside match the repo. Not tested: importing it into an empty Unity project.
- Started this folder.
- **Buttons:** [BUTTONS.md](BUTTONS.md), a reference sheet and `tools/make_buttons.py`, which draws new ones from one line each. Checked: the worlds' own pictures come out exactly as before.
- **Green screens in Unity:** all 39 built. Fixed: a scene has its own place in front of the camera (Helter, Kaleido 3, birds, moires), and animated colours turned see-through because Unity zeroes the parts of a colour that aren't animated.
  Tested in Play mode: USSR, Kaleido (pressed twice), Helter, off, and the view from the control room, 53 to 91 fps. USSR lines up with screenshots, backwards map writing included. Not tested: VR, a second player.
- **Green screens, the last ones:** Projection and Projected Bird have their second camera, colour levels are read, solid shapes hide their far side, and Something lost the dancer's stray body parts. Tested in Play mode: USSR, Kaleido twice, Helter, Projection, Projected Bird, control room, off, 68 to 91 fps. Not tested: VR, a second player.
