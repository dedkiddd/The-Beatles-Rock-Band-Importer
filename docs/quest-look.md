# How the Quest avatars get the game's look

Written for another Claude (or anyone) who has to work on this or do the same for another model. It covers the **PC Colors** version (`Look.PC`), the one in use. Everything here is read from the code on the `quest-avatars` branch.

| File in `unity/` | What it does |
|---|---|
| `TBRBCharacter.shader` | The PC shader. This is the look being copied |
| `TBRBCore.cginc` | The game's lighting maths, shared by the PC shader and the Quest baker |
| `TBRBQuestBake.shader`, `.cginc` | Editor only. Draws the matcaps and the texture sheets |
| `TBRBQuest.cs` | Makes the whole Quest avatar |
| `TBRBTufts.cs` | Grows the mesh fur |
| `TBRBLowPoly.cs` | Takes triangles away |

## 1. The problem

Quest avatars can only use VRChat's own mobile shaders. That rules out custom shaders, see-through surfaces, cut-outs, and a cube map of your own. The PC look depends on all of those.

So there's no custom Quest shader. The avatar uses **`VRChat/Mobile/Toon Standard`**, and everything special is worked out in the editor and stored in textures, vertex colours, mesh shape and material settings.

- **Matcap:** a picture of a lit ball. The shader looks up the colour by which way the surface faces the camera. It can hold any lighting at all, as long as the light stays put relative to the viewer.
- **Texture sheet:** the colours of all the clothes, already adjusted so that sheet × matcap comes out as the PC colour.
- **Mask:** says how much of the matcap each spot gets.

## 2. The look being copied

`TBRBCore.cginc` is the game's lighting, rebuilt from its compiled Xbox 360 shaders. Three things matter most:

**The game adds light in display (gamma) space.** Unity and Quest multiply in linear light. This difference causes most colour mismatches, so every bake converts on purpose: `ToGame` is linear to gamma, `FromGame` is gamma to linear.

**There are three kinds of surface:**

| | Diffuse | Highlight | Rim |
|---|---|---|---|
| 0 Clothes | plain `saturate(N·L)` | Phong, `pow(R·L, power)` | `lit * (1 + 0.3r) + 0.7r` |
| 1 Skin | wrapped: `N·L * (.55, .60, .65) + (.45, .40, .35)`, so red reaches furthest into the shadow | Phong × `(1 - NdotV²)²`, so only near the edges | `lit * (1 + r)` |
| 2 Hair | same wrap as skin | two strand highlights, see section 6 | `lit + r` |

`r` is the light's rim (`pow(1 - NdotV², rimPower)`) times the rim colour squared.

**The power comes from the texture.** The specular map's RGB is the shine colour. Its alpha times `_SpecPower` is how tight the shine is.

### The light it's baked in

The owner asked for the PC colours with no coloured lamps, so `Look.PC` uses one place called `White`, in display values:

- `.55` all round
- one `.75` white lamp, from `(.15, .42, .9)`: x to your left, y up, z towards you
- no colour grade

`Compared.png` lights the PC avatar in the same white light, so the comparison is fair.

There's also **Era Light**, which uses the game's own lamps for each venue. It runs the same code with different lamps and a grade.

## 3. Baking a matcap

One pass of `Hidden/TBRB/QuestBake` draws a 256 × 256 ball. For each pixel:

1. `N` comes from the position in the circle: `(x, y, sqrt(1 - x² - y²))`. `V` is `(0, 0, 1)`. Past the edge it repeats the edge, so there's no dark ring.
2. Run the game's lighting with the material's real numbers: specular colour, power, second highlight, rim colour, rim power, "rim always show".
3. The albedo is a **grey as bright as the material usually is** (.12 to 1), not white. So one matcap works for every colour on the garment. That brightness is the texture's average, or its main colour if more than 60% of it is one colour, so empty corners don't count. A strong red counts as at least half its strongest channel, or it loses its depth. Clothes also get their shine in grey. Skin and hair keep the colour of theirs.

Then it's stored as a **multiplier in linear light** (`_Whole = 1`):

```
matcap = FromGame(finished game colour) / (FromGame(usual albedo) * gain)
```

`gain` is there because a picture can't be brighter than white, but a highlight on dark cloth can be many times brighter than the cloth. `Strongest()` finds the brightest point, up to 64×, and stores the matcap that much darker.

**Why divide:** the game *adds* shine, but a multiply matcap can only multiply. Dividing by the usual albedo first cancels out.

## 4. The three texture sheets

Every texture on the avatar goes onto one sheet, up to 4096, with 6 pixels of real neighbouring texture round each piece so mipmaps don't bleed. UVs are moved to match.

### `Sheet.png`, the colours

This isn't a copy of the diffuse textures. For every pixel, `Paint()` solves for the colour that comes out right on Quest:

- Quest shows `colour × lerp(1, matcap, mask)`.
- It takes 64 directions spread over the visible half of a ball, and works out the game's real result for **this pixel's own** albedo, specular colour and power in each.
- It tries 21 mask strengths, 0 to 1. For each it solves the best colour by least squares, with the overall brightness counting 4 times extra.
- It keeps the closest colour and mask.

That's how a button gets a button's shine and wool gets wool's from the same matcap.

Colours are allowed to go up to 4× (`Room = 4`). The sheet stores `colour / 4`, and the material's `_Color` is 4 in linear light to undo it.

### `Sheet shine.png`, the mask

Half size, linear, red channel. It's the mask that `Paint()` solved, and goes in `_MatcapMask`. The shine-on-black pieces are the exception: theirs comes straight from the game's shine map, as brightness against the brightest spot, to the power of 1.5.

### `Sheet bumps.png`, the normals

Half size. The normal maps with the game's "de-normal" flattening already applied. A PS3 material uses its Xbox map here, because the PS3 ones aren't Unity normal maps.

### Compression

- ASTC 6x6 normally.
- With more than 8 outfits, 8x8 at the same resolution, and the shine and bumps at 1024.
- Matcaps are 128 at 6x6.

## 5. Material settings

Shared by all: `_MainTex` the sheet, `_BumpMap` the bumps, `_BumpScale 1`, `_LimitBrightness 1`, `_ShadowAlbedo 0`. `_Culling` is 0 if the PC material was two-sided, otherwise 2. Keywords: `USE_NORMAL_MAPS`, `USE_MATCAP`.

| | Cloth, skin, hair, things | Shine on black | Eyes | Metal |
|---|---|---|---|---|
| `_MatcapType` | 1 (multiply) | 0 (add) | 0 (add) | 0 (add) |
| `_Matcap` | the baked light | the shine alone | reflection | reflection |
| `_MatcapMask` | shine sheet | shine sheet | none | none |
| `_Color` | 4 in linear light | white | white | white |
| `_Ramp` | nearly white, .906 to 1 | same | none | the game's falloff |
| `_ShadowBoost` | 0 | 0 | .3 | .3 |
| `_MinBrightness` | .02 | .02 | .1 | .05 |

**The nearly white ramp is important.** The lighting is already in the matcap. A normal ramp would shade him a second time, with a hard edge that depends on where the world's sun is. World brightness still counts, so he gets dark in a dark room.

**Which materials exist:** Skin (with nails), Hair (with brows and lashes), Eyes, Metal, Things (guitars, headphones, mics), See-through, and the clothes. Clothes that look alike in a matcap share one: the closest pairs are merged while they differ by under 3.5%, or while there are more than 14.

## 6. Hair

**On PC** the game uses two highlights that run across the strands:

```
t  = dot(R, strand)          strand = the bitangent, so the texture's direction
sn = sqrt(1 - t²)
spec = light * R·L * (spec1 * pow(sn, power) + spec2 * pow(sn, power * 0.075))
```

The first is a tight band. The second is very wide and gives the soft glow.

**On Quest** the same maths goes in the matcap, but a matcap can't know which way each strand runs. So the strand is taken as **straight down, laid along the surface**: `normalize(up - N * N.y)`. That puts the band of light across the head where you'd expect it. A highlight that follows each strand is the one part that's lost.

Also done for hair:

- **Wrapped light**, the same as skin, so it never goes flat black on the dark side.
- **Coloured highlights.** Skin and hair are close to one colour, so their matcaps keep the colour of the shine. Clothes come in every colour, so theirs is grey.
- **See-through strands made solid.** The clear pixels are filled with the nearest solid colour, so there are no black fringes.
- **Swinging.** All hair is on one PhysBone, because more than 8, or over 64 bones, makes VRChat remove all of them. A lock with two bones needs no extra end bone. Every hairstyle gets its biggest lock first, then the biggest of the rest.

## 7. Fur

### PC: shells

The game's own method, in `TBRBCharacter.shader`:

- The furry mesh is repeated 8 times in one place. The second UV set says which layer each copy is.
- The vertex shader pushes each layer out along the normal, and drags it down the body with gravity, more towards the tips.
- The texture's alpha says how tall the strand is at that spot. Each layer shows only what's taller than it, so the strands get thinner towards the tips.
- Colour goes from a roots tint to an ends tint. No specular, rim or normal map: just soft light.

It needs see-through layers, so none of it works on Quest.

### Quest, step 1: a solid base

- Only the innermost layer is kept. It has no holes.
- It's pushed out by 60% of the fur's length, so he's as thick as on PC.
- Specular and rim are set to zero. The tint is the average of the roots and ends colours.
- `Comb()` cleans the texture. The gaps between strands hold random colours that nobody sees on PC. Each pixel becomes an average of its neighbours weighted by **alpha cubed**, so only real strand colour spreads.
- **Very dark fur** is stored up to 14× brighter, with the material's colour turned down to match. Otherwise ASTC turns near-black into green and purple blocks. If it needs more than 4×, half its saturation goes too. Brown fur keeps all of its colour.

### Quest, step 2: tufts

Thousands of small tufts grow out of that base. Each is **2 triangles and 4 points**: two at the root, one raised in the middle, one at the tip.

| | Rooftop coat | Walrus |
|---|---|---|
| Tufts per m² | 5250 | 3600 |
| Length | 30 mm | 46 mm |
| Width | 10.8 mm | 13.5 mm |
| Tip lifts off by | 6.2 mm | 10.5 mm |
| Random turn | .24 rad | .30 rad |
| Brightness at root, middle | .74, .92 | .50, .80 |

(The tip is always 1.)

1. **Where:** random points weighted by triangle area. A point is thrown away if it's too close to another facing the same way, so there are no bald spots or clumps.
2. **Direction:** down on the body, blending to "along the sleeve and a bit down" between 17 and 27 cm from the middle. Then a small random turn.
3. **Variety:** length, width, lift and ridge each vary by 20 to 40%, and each tuft's brightness by up to 7%.
4. **Colour:** each corner finds the closest spot on the coat and takes **that spot's UV**. So the tuft shows the piece of coat it lies on, with no texture of its own. If that would cross a UV seam, it uses the root's UV.
5. **Normals:** almost the coat's own normal, tilted only slightly. A tuft's real normals would give every one its own light and dark side, and the fur would look like scales.
6. **Depth:** dark roots and light tips are painted in the **vertex colours** (`_VertexColor 1`). This does most of the work of looking like fur. The base underneath is darkened too, and the material is raised by 1.06 (coat) or 1.25 (Walrus) to make up for it.
7. **Movement:** each tuft takes the blended bone weights of its root.

Result: about 15,000 triangles and half a MB on the coat.

## 8. Other features

- **Eyes:** the game's eye reflection picture is baked into an **additive** matcap. The ramp is removed, because shading turns the whites grey.
- **Shine on black (satin lapels, buttons, black shoes):** multiplying black gives black, so these parts get their own additive material. A group of triangles only counts if its edge is a real change in the picture (.7 or more) and it shines at least 1.6 times as much as the cloth beside it, or if it's a loose piece. Picking triangles one by one gave grey patches.
- **Coloured satin:** a teal lapel is black in the diffuse and teal in the shine map. The additive shine is white, so `Dye()` adds the shine map's colour to the sheet.
- **Bright suit edges:** in a matcap that line is thinner than a pixel. Toon Standard's own rim (`USE_RIMLIGHT`) draws it, with its width and sharpness worked out from the game's rim power.
- **Beads and lace:** Quest has no cut-outs, so the mesh is cut along the edge of the picture, at alpha .25. Feathers are cut finer, at .45.
- **Guitar strings:** flat ribbons with a thin line painted on them on PC. Each ribbon is narrowed to its line and given a flat steel colour, `(.70, .69, .66)`.
- **Lenses:** `VRChat/Mobile/Particles/Multiply`, on their own small sheet.
- **Triangles:** clothes keep 60%, hair and things 75%, and the face all of them. Points are only removed, never moved, so UVs, weights and lip sync stay exact. Normals are then turned to fit the new surface (`Mend`), or you get dark patches.

## 9. How close it is

Average difference from the PC avatar in the same white light, out of 255, on John: Sullivan 1.9, Cavern 2 2.6, face 3.6, Cavern 4.7, Yellow Submarine 6.1, Pepper 8.9, Walrus 10.3. That was measured on 30 December, before the later fur, shine, material and compression changes, so measure again if you need today's numbers.

**What it can't do:** light that reacts to a lamp's position, highlights that follow each hair strand, see-through fur, and fur that moves on its own. The shine is always the same from the viewer's side, because a matcap turns with the camera.

**Tested:** pictures in Unity, and hair movement in Play mode. The latest build, with all 19 outfits, hasn't been checked on a headset yet.

## 10. Doing this for another model

1. Get the original shader's maths. Don't match by eye.
2. Pick one fixed light, and photograph the PC avatar in **exactly** that light.
3. Work out which colour space the original adds light in. Convert on purpose.
4. Bake one multiply matcap per kind of surface, in linear light, divided by the usual albedo, with a gain.
5. Solve the texture and mask against the finished matcap, not separately.
6. Make the ramp nearly white so nothing is lit twice.
7. Give additive matcaps to eyes, metal and anything shiny on black.
8. Replace see-through things with real shape: cut the mesh, narrow the ribbons, grow tufts.
9. Put PC and Quest side by side for every outfit, and measure the difference.
10. Watch dark colours after ASTC compression. They break first.
