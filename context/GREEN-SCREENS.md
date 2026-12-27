# Green screens

The game has 39, in `world/dreamscape/greenscreen/scene/gen/`. **Read, not built in Unity yet.**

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

## The older mesh format
Milo Toolset refuses some meshes. They are plain floats, big-endian. After the mesh's own name come two ints and a byte, then:
- corner count (u32), one zero byte
- 80 bytes a corner: position is floats 0 to 2, uv is floats 12 and 13
- triangle count (u32), then three u16 each

Checked by drawing the vine leaves. Still not reading: 22 of `birdwallpaper`'s 33 meshes, 3 of `russr`'s 44, 2 of `kaleido01`'s 4.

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
- Clouds: much darker and greyer than the raw picture. Our test drawing is too white, so something still darkens it (the scene has `cloud_color.env`). Not solved.
- Helter: flat maroon, green or teal with black ink blots.
