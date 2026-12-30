# Status

Last updated: 2026-12-27. Work happens on the branch `unity-avatars`.

## Who is on what

| Task | Who | Since |
|---|---|---|
| Abbey Road, green screens | dedkiddd | 2026-12-26 |
| Quest avatars (branch `quest-avatars`) | the other one of us | 2026-12-27 |

## Up for grabs

Free to take. Put your name in the table above first.

| Task | Clashes with |
|---|---|
| Buttons for a new world, with [BUTTONS.md](BUTTONS.md) | nothing |
| Avatars: redo Paul, George and Ringo with the newest "Get everything" export | nothing |
| Garry's Mod: moving eyes, first-person hands, smaller textures | nothing |
| Budokan as a new world | the scripts Abbey Road uses, so better after it |

`unity-avatars` stays its own branch and isn't merged into `main`. Start your own branch from it.

## VRChat worlds

| World | State |
|---|---|
| Ed Sullivan | done |
| Shea Stadium | done |
| Rooftop, with Apple Corps below | done |
| Cavern Club | done |
| Abbey Road, Studio Two | nearly done. See below |
| Budokan and the rest | not started |

"Done" means checked in Unity's Play mode. **None has been tried by Claude in VR or with a second player.**

### Abbey Road, what's there
- The studio with 11 layouts, the control room (mixer swaps, tape reels turn), the back room with every button, and the ashtray's smoke turning.
- **Green screens:** all 39, with loops that close and birds and sun like the game's videos.
- **Color filters:** 31 of the game's screen effects as buttons, just for who presses. `TBRBFilter`, numbers from `filters.json` (`FILTERS` in `unity_world.py`). Left out: gradient maps, bloom, trails and ripples.
- **Empty box:** no props, green when no green screen is up, with its own panels. It stands at x 1500, out of everybody's view.
- **Mirror:** the owner's own mirror (`3.0 Mirror.prefab`), with new buttons on the wall beside it (`TBRBMirror`).

### Abbey Road, what's left, in order
1. **Performance spaces** 01, 02, 02rev, 03, 04, 06, with teleports. There is no 05. 02rev is Revolution. Put them out along x like the empty box; the back room's end wall has room for the buttons beside EMPTY BOX.
2. **Studio light.** The game's walls are about 1.2 to 1.6 times brighter than ours. Dark filters show it most. Needs studio screenshots without post-processing.
3. The band's own amps. The game's colour presets (`Presets.anim`) as looks.
4. A recording box: a director's camera running the game's real shots (the owner: "maybe").
5. Left out of the green screens: the dancing woman in Something and the band's spotlight in Lights.

Not tried: VR, a second player. In a headset the kaleidoscope filters only do their colours, since bending the view makes people sick.

## Avatars
- All four Beatles export with outfits, hair, instruments, props, visemes, faces, Play For Me and one-press trimmed versions (`docs/unity-avatars.md`).
- Only John has been redone with the newest "Get everything" export.
- Later: **switch the guitars' PhysBones off while a playing animation runs** (Play For Me), if that can be done. Otherwise the guitar starts going up and down and out of his hand. Asked for by the owner.
- Ideas for later: a real solo for the Solo animation, emotes, a texture atlas (last).

## Quest
PC stays the priority.
- **Era Light** (`TBRB > Quest Version`, branch `quest-avatars`): Quest John lit the way the game lights him in each place, matched to recorded gameplay. Built and checked in Unity with John in Cavern, Pepper and Walrus outfits. Next: a headset. It took the place of the unfinished Painted look.
- **Avatars** (`TBRB > Quest Version`, branch `quest-avatars`): a second, lighter avatar: Bright or Matcap (the two looks the owner asked for), or Game Shine (closest to PC), each its own avatar, everything on one texture sheet, and PhysBones cut to VRChat's limit. Made and checked in Unity with John (5 outfits). Next: upload it, look at it on a headset, then merge.
- Too many triangles, meshes and material slots for any rank but Very Poor while he has several outfits. One outfit and one guitar is the way to a better one.
- Worlds: not started.

## Blender importer
- Works: band, sets, cameras, lighting, post effects (`README.md`).
- Not done: live particles, light trails and a few other post effects, Come Together's grey studio.

## Garry's Mod
- Playermodels with bodygroups, flexes, ragdolls and hair physics are built, at scale 1.12.
- To do: moving eyes, c_hands, smaller textures.
