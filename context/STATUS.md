# Status

Last updated: 2026-12-26. Work happens on the branch `unity-avatars`.

## Who is on what

| Task | Who | Since |
|---|---|---|
| Abbey Road, green screens | dedkiddd | 2026-12-26 |
| Budokan, on the branch `budokan-world` | the other one of us | 2026-12-27 |

**Shea around a stage of your own** (branch `stage-world`): the other one of us, since 2026-12-27. Written, not run in Unity yet.

## Up for grabs

Free to take. Put your name in the table above first.

| Task | Clashes with |
|---|---|
| Buttons for a new world, with [BUTTONS.md](BUTTONS.md) | nothing |
| Avatars: redo Paul, George and Ringo with the newest "Get everything" export | nothing |
| Garry's Mod: moving eyes, first-person hands, smaller textures | nothing |

`unity-avatars` stays its own branch and isn't merged into `main`. Start your own branch from it.

## VRChat worlds

| World | State |
|---|---|
| Ed Sullivan | done |
| Shea Stadium | done |
| Rooftop, with Apple Corps below | done |
| Cavern Club | done |
| Abbey Road, Studio Two | studio, 11 layouts, control room and back room work. See below |
| Budokan | stage measured against the game, see below. Uploaded for Quest too, and the user says it works there (2026-12-27) |
| the rest | not started |

"Done" means checked in Unity's Play mode. **None has been tried by Claude in VR or with a second player.**

### Abbey Road, what's left, in order
1. **Studio light.** The game's walls are about 1.2 to 1.6 times brighter than ours. Needs studio screenshots without post-processing.
2. The band's own amps. The game's colour presets (`Presets.anim`) as looks.
3. **Performance spaces** 01, 02, 02rev, 03, 04, 06, with teleports. There is no 05. 02rev is Revolution.
4. **Green screens:** all 39 are in Unity with their buttons. Buttons, both second cameras and the view from the control room pass in Play mode at 68 to 91 fps. Left out: the dancing woman in Something and the band's spotlight in Lights. Not tried: VR, a second player. See [GREEN-SCREENS.md](GREEN-SCREENS.md).
5. A recording box: put your VRChat camera in it and it shows a director's camera running the game's real shots.

All buttons go in the back room behind the control room. The owner adds a mirror there himself (`SimpleUdonMirror/3.0 Mirror.prefab`, his own). It had no material, Reflect Layers on "Nothing" and a depth of 0.

### Budokan, what's left
1. The stage, backdrop, letters and film colours are measured against the game. Still by eye: the arena behind the crowd, the beams, how bright the filmed crowd is.
2. The girls hold up signs in the game (リンゴ, BEATLES, ジョン). Ours don't.
3. VR, a second player, and a timing on the RX 550.

## Avatars
- All four Beatles export with outfits, hair, instruments, props, visemes, faces, Play For Me and one-press trimmed versions (`docs/unity-avatars.md`).
- Only John has been redone with the newest "Get everything" export.
- Later: **switch the guitars' PhysBones off while a playing animation runs** (Play For Me), if that can be done. Otherwise the guitar starts going up and down and out of his hand. Asked for by the owner.
- Ideas for later: a real solo for the Solo animation, emotes, a texture atlas (last).

## Way later: Quest
The owner's plan, not started. PC stays the priority.
- Two shaders: one that matches the game, and one like VRChat's Toon Standard that's just bright.
- Everything for Quest goes on a texture atlas and uses shared textures.

## Blender importer
- Works: band, sets, cameras, lighting, post effects (`README.md`).
- Not done: live particles, light trails and a few other post effects, Come Together's grey studio.

## Garry's Mod
- Playermodels with bodygroups, flexes, ragdolls and hair physics are built, at scale 1.12.
- To do: moving eyes, c_hands, smaller textures.
