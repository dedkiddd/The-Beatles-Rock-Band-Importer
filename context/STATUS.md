# Status

Last updated: 2027-01-02. Work happens on the branch `unity-avatars`.

## Who is on what

| Task | Who | Since |
|---|---|---|
| Abbey Road, green screens | dedkiddd | 2026-12-26 |

## Up for grabs

Free to take. Put your name in the table above first.

| Task | Clashes with |
|---|---|
| Buttons for a new world, with [BUTTONS.md](BUTTONS.md) | nothing |
| Garry's Mod: moving eyes, first-person hands, smaller textures | nothing |
| Budokan as a new world | the scripts Abbey Road uses, so better after it |

`unity-avatars` stays its own branch and isn't merged into `main`. Start your own branch from it.

## Avatars, the owner's next list

1. Big beards for everybody: done, not tried in VRChat yet.
2. Outfits from the fan-made custom DLC: works (`unity_dlc.py`), Your Mother Should Know is on all four. 37 more songs can be ticked.
3. His old avatars remade on the new ones, with extra parts to tick. Those parts and his own avatars stay out of this repo.

## Green Day in Blender

The importer builds whole songs (`greenday.py`) with their stage, light show and picture effects (`greenday_lights.py`, add-on 2.9.0). Missing: crowd, screens, sign, flames. The worlds for VRChat are on the branches `fox-theater` and `american-idiot`.

## VRChat worlds

| World | State |
|---|---|
| Ed Sullivan | done |
| Shea Stadium | done |
| Rooftop, with Apple Corps below | done |
| Cavern Club | done |
| Abbey Road, Studio Two | nearly done. See below |
| Budokan and the rest | not started |
| ABC Cinema, Manchester (not in the game, built from footage) | built and tested in Play mode: `Assets/TBRB Worlds/abc/abc_test.unity`. Needs its own world ID. Not tried in VRChat or VR. See `docs/unity-worlds.md` |

"Done" means checked in Unity's Play mode. **None has been tried by Claude in VR or with a second player.**

### In every world since 2026-12-31
- **Video player** (the owner's ProTV Hangout) with a VIDEO button for everybody, one beside it and one on the world's panel. It starts off, and costs nothing while it's off (`TBRBVideo`).
- **Find Your Friends** by the spawn.
- **Quest:** the crowd, fog, lights and most color filters are made for it now. **Nobody has seen it on a real Quest yet.** The rules are in [GOTCHAS.md](GOTCHAS.md).
- `TBRB > Worlds > Update This World` (`Editor/TBRBFit.cs`) put these into the finished scenes without a rebuild. After a rebuild, run it again.
- All five are saved and were played in Unity with every button pressed. **They still have to be uploaded, Windows and Android.**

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
- All four Beatles are rebuilt with the add-on's 2.7 export: outfits, hair, instruments, props, visemes, faces, Play For Me and one-press versions (`docs/unity-avatars.md`).
- **New on 2026-12-31:** sing gestures, long and short hands, a pick, every Beatle's own amps (with the AC30 and the Super Beatle), drum mics for Ringo, guitar positions with a wheel, more drum styles and song loops, a kick drum that can be spammed, playing for VR users, PhysBones off while a playing animation runs.
- Heads and skinning now follow the game exactly, so teeth, lips and tongues sit right.
- After a rebuild, `Refit` and `Rehang` in `TBRBTrim.cs` give finished versions the new bones and the guitars' new places.
- **New on 2027-01-01:** every guitar's strings on one line, one pivot in the middle of the body. All four are rebuilt in the owner's project. His versions still have to be uploaded again.
- **New on 2027-01-01, later:** stick length dial, giant sticks, a pinched pick, a kick for every fist, guitars closer and lower. The owner's versions are updated and have to be uploaded again.
- Not tested: VRChat itself, VR, a second player.
- Ideas for later: a real solo for the Solo animation, emotes.

## Quest avatars
- The Beatle Maker makes a PC one, a Quest one, or both. The Quest one is made from the finished PC one by `TBRBQuest.cs`, with two looks: like the game, or bright.
- Everything is `VRChat/Mobile/Toon Standard` on two atlases, plus Particles/Multiply for glass. Shine is a matcap with a baked mask, not Toon Standard's own specular. The why is in [GOTCHAS.md](GOTCHAS.md).
- See-through things are cut into real mesh. Fur is little tufts.
- Upload the PC one first, for Windows. The Quest one takes over its blueprint ID, for Android.
- **Not tested: a real Quest.**

## Blender importer
- Works: band, sets, cameras, lighting, post effects (`README.md`).
- Not done: live particles, light trails and a few other post effects, Come Together's grey studio.

## Garry's Mod
- Playermodels with bodygroups, flexes, ragdolls and hair physics are built, at scale 1.12.
- To do: moving eyes, c_hands, smaller textures.
