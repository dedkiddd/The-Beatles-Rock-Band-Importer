# Green screens

The game has 39, in `world/dreamscape/greenscreen/scene/gen/`. **All 39 are in Unity (`tbrb_clip_importer/unity_green.py`), and so are Come Together's two.**

## The plan
- All 39. The favourites get their own buttons, next and back go through the rest.
  - Clouds `cloudy`, vines `vines01`, USSR `russr`, Helter `rhelter`
  - Kaleidos `kaleido01`, `kaleido02`, `rkaleido03`, `lucykaleido`, `withinkaleido`
  - Fireworks `fireworks01`, `fireworks02`
- Pressing Kaleido or Fireworks again goes to the next version.
- On desktop and in VRChat cameras the picture is locked to the screen. In a VR headset it's a still dome with a floor.
- Synced for everyone, with a local switch for whether you see it. Changed by buttons only.
- Real objects far away. One small hidden camera films the chosen one into a texture, and the screen or dome shows that. Only the chosen one costs anything.
- In the game the studio's walls and floor vanish. Furniture, rugs and amps stay in front (`roomhide.anim`, `wall.anim`, `wood_floor.anim`).

## How the game does it
- **The whole scene hangs on `world.cam`, the live camera.** That's why it's locked to the screen. Objects either name `world.cam` as their parent, directly or through a group, or name the scene, which hangs on it too.
- So chain the **local** matrices up to there. The result is camera space: the camera at the origin, looking along +Y, Z up. The saved world matrices are wrong for this.
- `ScreenMask` = a full-screen layer. After the Draw part: draw order (float), material name, colour rgba, rect. Negative order = behind the scene. `whitebackground` is only that.
- `TexRenderer` = one scene filmed into a texture for another: `lightboke`, `projection`, `projectionbird`, `rsomething`. These need a second small camera.
- `Cam` objects inside the scenes are mostly leftovers, except the ones a TexRenderer names.

`tools/read_greenscreens.py` lists every mesh and particle system of a scene in camera space.

## Rules found, checked against screenshots
- **Triggers are the script.** An EventTrigger entry is: anim, blend, delay, two switches, rate, start, end, period, type (`range`, `loop`, `shuttle`), scale. Rates: 0 = 30 frames a second, 1 = 480 a beat, 3 = 1 a beat. Start above end plays backwards. The exporter runs a list of triggers (`CUES`) and writes one looping timeline per scene.
- **Colour settings on an Environ** (hue, saturation, lightness, contrast, brightness) make a matrix that goes over the lit colour. `cloudy` runs at saturation 100, which is why the raw picture looks wrong. The sum is in `colour_matrix`.
- **A ScreenMask with a material shows the material's colour**, not the mask's times it (measured on `russr`: 43 in the game, 47 here). Without one, the mask's own.
- **Meshes: Milo Toolset turns the v of the uv over for Blender.** Turn it back, or skylines hang upside down.
- A matrix that mirrors has its third axis turned over (Unity: the second), or animated turns come out flipped.
- `russr`'s text fits a camera about 51 degrees wide.

## The older mesh format
Some meshes are plain floats, 80 bytes a corner: place (0-2), normal (4-6), colour (8-11), uv (12-13), each group padded to 4. After the mesh's own name: two ints and a byte, the corner count, a zero byte, the corners, the triangle count, three u16 each. Others hold nothing because they borrow another mesh's shape (`geom_owner`). With both, every mesh reads.

`MeshAnim` = a corner list per key frame. The vines' leaves have two, so they blend between them.

## Still wrong or missing
- `lightboke` also has a spotlight whose picture falls on the band only. Not made.

## The second camera
A `TexRenderer` names what it draws, its Cam and the picture it fills. In `projection` and `projectionbird` it draws a `RndDir`: **a whole little scene inside the file**, with its own version number, list of entries and place in front of that camera (`inner_scenes`). Names repeat between them (`gobo01.mesh` three times), so each is read as a file of its own.
A trigger that plays a `RndDir` plays everything in it. `gobo_swap.anim` picks which one is filmed.
In Unity (`film` in the exporter, `Eye` in the builder) it stands 60 units behind the main camera with a 512 x 512 camera of its own, on only while that screen is up. In the material the picture is called `@film`.

## Come Together
Its backdrops aren't in `greenscreen/`. They're in `dreamscape/abbeyroad01wallfade`, where Studio Two itself fades into them: `ctanim01` to `08` are stripes, `ctdee01` to `04` spots, `cometogether_contrastgrey` plain white (`FADES` in `unity_green.py`). That makes 41 in Unity.
The band and the furniture turn to ink with them (`Char_colors.anim`, `color_BW_highconstrast.anim`, last frame). `INK` holds the numbers: anything darker than about .4 goes black, the rest white.

## The dancer
`renderlady.tex` is a whole character (`char/extras/gen/female_extras15`) dancing in front of a camera that hangs on her, all in one flat colour. Something uses `c_dreamscape_dance_snake`, the flower stage `c_dreamscape_dance_hula`. `unity_dancer.py` films both ahead of time and stores how far each spot is from her outline. It needs OpenCV.
On Something's wall she's three cards that add about 22 of 255 to the red. That faint is right, measured in a video.

## Rules that cost time
- **Blend 5 takes away** (white minus the picture), whatever the material's alpha says. It was drawn as see-through until Come Together showed it. Stripes 1 to 5, Indian 1 and 3 changed with that.
- An animation can carry a `blend` of its own that beats the material's.
- **The scene has a place of its own** in front of the camera: a Trans before the file's first entry (`root_of`). Without it Helter, Kaleido 3, the birds, the moires and others sit in the wrong spot.
- Things with the same draw order go farthest first.
- Solid things need their far side hidden (`hide`), or the back is painted over the front. USSR's star was black because of it.
- An `Environ`'s colour settings go on with **levels**: in from, in to, out from, out to. Projected Bird turns black and white round with them.
- Things in no group take the light the scene itself names, just before its first entry. Only `projectionbird` has one.
- Particles are worked out ahead of time, by the game's rules, into rows (`ROW` in the exporter).
- The map writing in USSR is backwards in the game too.
- `fireworks01` has quiet gaps, so one black picture doesn't mean it's broken. Compare pictures of the **same second**.

- A picture turns and sizes round its **middle**, not its corner.
- A material can name another one to paint over it (`next_pass`): the bird wallpaper's flowers, Eleanor Rigby, USSR.
- Particles use only their own colour and the scene's ambient light. The material's colour and alpha don't count (black crows, no sun).
- Loops: turning and sliding go on from where they are. By the end everything must be back where it began (`p.fit`), or you see a jump.
- **A trigger's speed can be below 0.** From frame 570 back to 0 at speed -1 is forwards again. We read it as "takes no time" and the clouds stood still.
- **Two keys on one frame are a jump.** For a sliding picture it's a jump of one whole picture, which can't be seen: leave it out and slide on.

## Each one, as far as read

| Scene | What it is |
|---|---|
| `cloudy` | 2 flat meshes, 1024 cloud picture, alpha blend plus an additive copy at .753, sliding down over 570 and 285 frames |
| `vines01` | 73 meshes: two flower patterns, a rainbow screen, a shadow overlay, vines that grow (`tex_xfm y` .55 to 1, plus MeshAnims) and leaves. Lit by `area.lit`, whose colour changes over 6 frames of `color_swapping.anim` |
| `russr` | 44 meshes, 16 PropAnims: red base, map overlays, blurred skyline, gears, stars, 3D "USSR" text, rays, girls, plane. `showhide.anim` picks what shows |
| `rhelter` | 3 particle systems over a flat colour: (.502,.251,0), (.263,.471,.027), (.043,.396,.459), (.412,.086,.086) |
| `kaleido01` | star planes, 2 particle systems, colour and alpha over 100 frames |
| `lucykaleido` | 3 discs, sliding over 200 frames, turning over 2000, switching between 3 pictures |
| `withinkaleido` | 1 disc, 6 pictures, 2 particle systems |
| `fireworks01`, `02` | 4 to 5 particle systems with animated emit rates. `02` adds 4 colour backdrops |

Heavy ones: `rsomething`, `russr`, `vines01`, `birdwallpaper`, `projection`. All 39 together are about 45 MB of textures.

## Seen in real screenshots
- Vines: brown vines and white tulips over a slow pink to green gradient.
- USSR: a city map over everything, orange and cream rays, blue skyline, a yellow screen with girls saluting.
- Clouds: grey and blue. Solved, see the colour settings above. Ours is still a little bluer.
- Helter: flat maroon, green or teal with black ink blots.
