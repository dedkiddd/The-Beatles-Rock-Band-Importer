# Status

Last updated: 2026-12-27. Work happens on the branch `unity-avatars`.

## Who is on what

| Task | Who | Since |
|---|---|---|
| Abbey Road, green screens | dedkiddd | 2026-12-26 |
| Quest avatars (branch `quest-avatars`) | the other one of us | 2026-12-31 |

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
- **Green screens:** all 39 and Come Together's own two (41), with loops that close and birds and sun like the game's videos.
- **Color filters:** 37 of the game's screen effects as buttons, just for who presses. `TBRBFilter`, numbers from `filters.json` (`FILTERS` in `unity_world.py`). Three of them move (Color Split, Ripples, Crazy Ripples). F takes a filter off from anywhere, and so does holding jump, for VR. A sign over the buttons says so (`TBRBSign.png`). Left out: gradient maps, bloom and trails.
- **Come Together:** its stripes and spots come from `abbeyroad01wallfade`. While they're up, everybody and everything in the room turns to black ink and paper (`TBRBInk`), on any avatar. Pressing again gives the plain white one. In the control room you stay in colour.
- **The filmed dancer:** the woman in Something's wall and the flower stage's hula girls (the FLOWERS button's third look). Danced and filmed ahead of time by `unity_dancer.py`, drawn by `TBRBDancer.cginc`.
- **Empty box:** no props, green when no green screen is up, with its own panels. It stands above the studio, at y 100.
- **Performance spaces:** 01, 02, 02rev (Revolution), 03, 04 and 06, stacked above the studio (y 200 to 700). There is no 05. Their looks change with a button for everyone. `TBRBPlaces` shows only the one you're in.
- **What's in the performance spaces:** sparkles on 01's curtain, fog in 02 and 02rev, moving flowers in 03 (from Hello Goodbye), a spotlight for each Beatle in 02, nine pictures in Revolution's, and a button that puts the mics away. Curtains, mics and stands have no colliders, so every button can be reached. 03's main floor is .6 m under its stage, with two ramps up.
- **Lights on people:** every green screen and every look of a space lights the players with the game's own Beatle lights (Vines: pink and green, changing as it goes). `TBRBLights`, numbers from `people.json` (`unity_people.py`). Works on any avatar.
- **Studio colors:** a COLORS button for everyone with six looks from the game's file (normal, blue, green, black & white, blue shadows, bulldog), and NORMAL to end them. `TBRBRoom` tells the shader, numbers from `studio.json` (`STUDIO` in `unity_people.py`).
- **The game's camera:** `TBRBDirector` cuts between the game's real shots for the place and layout you're in (`shots.json`). Just for who switches it on. B or jump goes back to your own view. Next, last, hold, wide or close, zoom, and aim at you: as buttons in the back room and every space, and on a screen as keys (N M H G X T).
- **Camera boxes:** put your own VRChat camera in one and it gets the game's camera, while you keep your own eyes. Can't be tested in the simulator, so it needs a real try in VRChat.
- **The scene:** the owner saved the remake over his old `Assets/dreamscapes.unity`, with its world ID. That is the real scene now. The builder works in whatever open scene holds the set.
- **Mirror:** the owner's own mirror (`3.0 Mirror.prefab`), with new buttons on the wall beside it (`TBRBMirror`).

### Abbey Road, what's left, in order
1. Uploading. All five scenes hold their world IDs and open as the right world in VRChat's panel (2026-12-27). The owner has to press OK on VRChat's copyright box himself.
2. For a later update: the band's spotlight in Lights.

Dropped by the owner: the band's own amps. Players bring their own as world drops.

Not tried: VR, a second player. The kaleidoscope filters bend the view in a headset too. The owner is fine with that.

## Avatars
- All four Beatles export with outfits, hair, instruments, props, visemes, faces, Play For Me and one-press trimmed versions (`docs/unity-avatars.md`).
- **Swap Arms** (branch `quest-avatars`): a toggle in Clothes for his short and long arms, in the Beatle Maker, for avatars already made (`TBRB > Add Swap Arms`, PC and Quest) and in the Blender add-on's TBRB tab. Next: Play mode and a headset.
- **Guitar Pick** (branch `quest-avatars`): a toggle in the Guitars menu, in the Beatle Maker and for avatars already made (`TBRB > Add Guitar Pick`). Done on Paul. Next: Play mode and a headset, and John, George and Ringo.
- **Outfits of your own** (branch `quest-avatars`): `TBRB > Add My Outfits` puts clothes made in Blender in his Clothes menu. Done with one suit on PC George. Next: Play mode, and the Quest version made again with it.
- **Merging `unity-avatars` into `quest-avatars`**: not done, they clash in `TBRBQuest.cs`, `TBRBBeatleMaker.cs` and `unity_wardrobe.py`. Choose a Quest maker first. The face fix is in both.
- **Mesh fur** (branch `quest-avatars`): the rooftop coat and the Walrus 1 costume have fur made of little tufts on Quest. Next: see it move in game, then maybe the Yellow Submarine jacket.
- **Quest clean-up** (branch `quest-avatars`): grey patches on suits and guitars, dark strings and missing Walrus mittens are fixed in pictures of the owner's John with every outfit. **All 19 outfits fit**: 8.7 MB with GoGo Loco (it was 15.2), and 29 of 32 locks of hair and the guitar swing in Play mode. Next: he uploads it and looks in game.
- Only John has been redone with the newest "Get everything" export.
- Later: **switch the guitars' PhysBones off while a playing animation runs** (Play For Me), if that can be done. Otherwise the guitar starts going up and down and out of his hand. Asked for by the owner.
- Ideas for later: a real solo for the Solo animation, emotes, a texture atlas (last).

## Quest
PC stays the priority.
- **PC Colors, White Light** (`TBRB > Quick Quest Version`, branch `quest-avatars`): **the look the owner asked for**: a 1:1 copy of the PC one without coloured lighting. Built and measured in Unity: on average 2 to 10 of 255 away from the PC one in the same light, the face 3. Next: a headset.
- **Era Light** (`TBRB > Quest Version`, branch `quest-avatars`): Quest John lit the way the game lights him in each place, matched to recorded gameplay. Built and checked in Unity with John in Cavern, Pepper and Walrus outfits. Next: a headset. It took the place of the unfinished Painted look.
- **Avatars** (`TBRB > Quest Version`, branch `quest-avatars`): a second, lighter avatar: Bright or Matcap (the two looks the owner asked for), or Game Shine (closest to PC), each its own avatar, everything on one texture sheet, and PhysBones cut to VRChat's limit. Made and checked in Unity with John (5 outfits). Next: upload it, look at it on a headset, then merge.
- Too many triangles, meshes and material slots for any rank but Very Poor while he has several outfits. One outfit and one guitar is the way to a better one.
- Worlds: not started.
- The owner's **live** worlds already have an old Android version each. Uploading only for Windows leaves that one up for Quest players.

## Blender importer
- Works: band, sets, cameras, lighting, post effects (`README.md`).
- Not done: live particles, light trails and a few other post effects, Come Together's grey studio.

## Garry's Mod
- Playermodels with bodygroups, flexes, ragdolls and hair physics are built, at scale 1.12.
- To do: moving eyes, c_hands, smaller textures.
