# Game files: what `docs/` doesn't cover

[MiloEditor / ImMilo](https://github.com/ihatecompvir/MiloEditor) is the reference for Milo formats. Set files are read by the add-on's own `_SetMilo`, meshes and textures by Milo Toolset. Xbox files are big-endian.

## Trans (inside Mesh, Group, Light, Cam...)
Revision 9, then local matrix (12 floats, three axis rows then position), world matrix (12 floats), constraint (u32), target name, a byte, parent name. Names are a u32 length plus text.

## The game's compiled shaders
In `xbox_shaders`, constant names intact. Little-endian: u32 version, then for each type a name, a count, and entries of u64 option bits, vertex shader, pixel shader (each u32 size + data).

Option bits: 0 lit, 1 specular map, 2 specular, 3 environment map, 4 diffuse map, 5 normal map, 7 glow map, 14 rim always, 15 rim map, 20 anisotropy, 22 bloom, 24 detail normal, 30 skin, 31 hair.

## Character shading
All in display values. Lights 0 to 2 give diffuse, specular and rim, lights 3 to 6 diffuse only.
- Normal: `z = saturate(1 - x*x - y*y)`, no square root.
- Skin uses the base normal for diffuse, and base + detail for specular, rim and fresnel.
- Diffuse: clothes `saturate(N.L)`. Skin and hair wrap: R `.55*NL+.45`, G `.60*NL+.40`, B `.65*NL+.35`.
- `F = 1 - (N.V)^2`. Rim = `F^max(rimPower, .5) * light`, only when `L.V < 0` unless "rim always". Rim colour is squared.
- Specular: clothes `(R.V)^p`, skin the same times `F^2`. `p` = specular map alpha x power, at least .5.
- Hair: `S = sin(angle between reflected view and bitangent)`, specular `saturate(R.L) * (spec1*S^p + spec2*S^(.075p))`.
- Final: clothes `lit*(1 + .3*rim) + .7*rim + spec`, skin `lit*(1 + rim) + spec`, hair `lit + rim + spec`.
- The PS3 maths is the same. Its normal maps are half size, and it uses the blue channel as Z.

## Fur
`Fur` object, revision 3, from byte 17: layers (int), then thickness, curvature, shell_out, alpha_falloff, stretch, slide, gravity, fluidity, roots tint (4), ends tint (4), detail texture, tiling, wind. Inches.

For layer `i` of `n`, `f = i/(n-1)`:
- length = `i ? thickness * f^(1 - .7*shell_out) : thickness/n`
- `st = stretch*f`, `sl = slide*f^curvature`; `D` = down along the surface = `normalize(N*(N.up) - up)`
- position = `P + N*length + D*min(sl, sl*gravity) - up*max(-N.up, 0)*min(st, st*gravity)`
- `at = (i/n)^(1 + 2*falloff)`, alpha = `i ? saturate((a - at)/(1 - at)) : 1`, tint = `lerp(roots, ends, f)`
- Layer 0 is solid, the rest blend in order.

## Guitar hands (song MIDI)
- Fret position: notes 41 to 57 = frets 1 to 17.
- Shape: 96 to 99 single strings, low to high. 60 C, 62 D, 64 E, 67 G, 69 A open chords. Barres: 84 E major, 85 E minor, 86 E sus6, 87 A major, 88 A minor, 89 A sus4, 92 E7, 93 A7, 115 A sus6. 90 open, 91 all down, 94 and 95 bends.
- Which finger: 100/101 index, 102/103 middle, 104/105 ring, 106/107 pinky. Odd = vibrato.
- Chord kind: 75 minor, 76 major, 77 sus4, 81 sus6, 82 seven.
- Strum: 108 pick down, 109 pick up, 110 strum down, 111 strum up, 112 thumb, 113 index, 114 middle.

## Drums (track RINGO)
- Right hand: 27 snare, 31 hi-hat, 36/37 left crash, 38/39 right crash, 40 grab right, 41 grab left, 42 ride, 47 left tom, 49 right tom, 51 floor tom.
- Left hand: 26 snare, 30 hi-hat, 34/35 left crash, 46 left tom, 48 right tom, 50 floor tom.
- Feet: 23 and 24 kick, 25 opens the hi-hat.
- Big, normal or tap comes from the **spacing** between notes (.75, .37, .22 s), never velocity.
- Cymbals are grabbed only on 40 and 41: the right stick hits, the left hand grabs.

## Event triggers and PropAnims
A trigger entry with start equal to end means "hold that frame". Set changes in a song fire `<set>_<name>`, plus `ns_start.trig` whenever a set comes up. A thing shows only while it and every group holding it show.

## Lip sync
The 15 VRChat visemes were measured from 44 songs' lip sync against their lyrics. Weights are in `VISEMES` in `unity_avatar.py`.

## Garry's Mod
- The game's units are inches, so models fit Source without scaling. The playermodels use 1.12 on purpose.
- ActMod emotes: the whole body is resized evenly about the pelvis, then hands and feet are placed on the emote's spots by bending elbows and knees.
- studiomdl allows 64 materials a model, so outfits are split into early and late models.
- Milo Toolset's bind corrections tear Paul's left eyebrow. Import it as stored (`PM_AS_STORED`).
