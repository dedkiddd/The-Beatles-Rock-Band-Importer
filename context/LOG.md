# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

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

## 2026-12-26, dedkiddd's Claude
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
