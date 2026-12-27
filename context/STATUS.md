# Status

Last updated: 2026-12-27. Work happens on the branch `unity-avatars`.

## Who is on what

| Task | Who | Since |
|---|---|---|
| Abbey Road, green screens | dedkiddd | 2026-12-26 |
| Quest materials for avatars (branch `quest-shaders`) | the other one of us | 2026-12-27 |

## VRChat worlds

| World | State |
|---|---|
| Ed Sullivan | done |
| Shea Stadium | done |
| Rooftop, with Apple Corps below | done |
| Cavern Club | done |
| Abbey Road, Studio Two | studio, 11 layouts, control room and back room work. See below |
| Budokan and the rest | not started |

"Done" means checked in Unity's Play mode. **None has been tried by Claude in VR or with a second player.**

### Abbey Road, what's left, in order
1. **Studio light.** The game's walls are about 1.2 to 1.6 times brighter than ours. Needs studio screenshots without post-processing.
2. The band's own amps. The game's colour presets (`Presets.anim`) as looks.
3. **Performance spaces** 01, 02, 02rev, 03, 04, 06, with teleports. There is no 05. 02rev is Revolution.
4. **Green screens**, all 39, favourites first: clouds, vines, USSR, Helter, kaleidos, fireworks. See [GREEN-SCREENS.md](GREEN-SCREENS.md). Can go before 3.
5. A recording box: put your VRChat camera in it and it shows a director's camera running the game's real shots.

All buttons go in the back room behind the control room. The owner adds a mirror there himself.

## Avatars
- All four Beatles export with outfits, hair, instruments, props, visemes, faces, Play For Me and one-press trimmed versions (`docs/unity-avatars.md`).
- Only John has been redone with the newest "Get everything" export.
- **Quest materials** (`TBRB > Quest Materials`): written on branch `quest-shaders`, not run in Unity yet. An extra: it changes no PC script or material, only sets an Android size on textures that have none. Next: run it, compare on a headset, merge.
- Ideas for later: a real solo for the Solo animation, emotes, a texture atlas (last).

## Blender importer
- Works: band, sets, cameras, lighting, post effects (`README.md`).
- Not done: live particles, light trails and a few other post effects, Come Together's grey studio.

## Garry's Mod
- Playermodels with bodygroups, flexes, ragdolls and hair physics are built, at scale 1.12.
- To do: moving eyes, c_hands, smaller textures.
