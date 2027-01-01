# The Beatles: Rock Band Importer

A Blender add-on that brings *The Beatles: Rock Band* back to life in Blender: the band, the songs, the sets, the camera shots and the lighting, all read straight from your own copy of the game's files.

![The band on the hillside](images/hillside_grass.jpg)

> # ⚠️ THIS IS AI MADE ⚠️
>
> ## If you don't like that, don't be discouraged: go make your own that's NOT AI!
>
> The code and docs here were written by an AI (Claude), with a person directing it, testing it and calling out what looked wrong. Everything in [`docs/`](docs) about how the game works is free to use for your own version.
>
> **This is just for fun.**

## The goal

To port *The Beatles: Rock Band* as close to the original as possible. The importer gets the game into Blender first, and from there it can go into Garry's Mod, Unity / VRChat and Roblox.

## What it can do

**The band**
- Builds John, Paul, George and Ringo for a song, with the right outfits, hair and instruments
- Fretting and strumming from the song's MIDI, using the game's own hand shapes
- Ringo's drumming, foot pedals and cymbal grabs
- Lip sync and facial animation
- Outfit swaps in the middle of a song, and leaning in to the mics
- Sitting down when the game says so, like George in the studio

**The sets**
- Live venue band spots and mic stands
- Dreamscapes such as Abbey Road, the hillside and the greenscreen scenes, switching when the song does
- Moving set pieces, and props that follow each mic setup

**Camera shots**
- The song's real cut times, with a real shot from the game for every cut
- Shots hide and move the Beatles, like in the game
- The game picks different shots every time you play, so there's a **Reshuffle** button

**The look**
- Sets shaded the way the game does it, with glow and shadow layers
- The game's own lights on each Beatle, including the ones that follow the camera
- Grass and leaves, camera shake and focus blur
- The song's film looks, color grades, white flashes, kaleidoscopes and trailing copies of the band (Blender 5+)

![Post effects in Nowhere Man](images/post_effects.jpg)

![Copies trailing behind the band](images/frame_copies.jpg)

**Green Day: Rock Band**
- Billie Joe, Mike and Tre playing a whole song, with their filmed performance, faces, drums, the song's camera cuts, its stage and light show, and its sound: [Green Day songs](docs/green-day.md)

**Garry's Mod export**
- Playermodels with outfits as bodygroups, face flexes, ragdolls and hair physics
- Song animations as ActMod emotes, with animated instruments

**Unity / VRChat export** (new, still being tested)
- A window in Unity: Blender runs once and you get one big prefab with all his outfits, instruments, mics and amps. Tick what you want and press a button for an avatar with only that on him, menus included
- Desktop players can have him play by himself, with the game's own strumming, fretting and drumming
- Hair, facial hair, glasses, hats and headphones as toggles, faces, the 15 visemes and blinking
- Drums you can play with contacts, feet pinned to the pedals, guitars you can grab, and the game's chord shapes
- The game's own character shader rebuilt for Unity, with an Xbox 360 look and a PS3 look
- Download: [Beatle Maker for Unity](downloads/TBRB_Beatle_Maker.unitypackage) and [the Blender add-on it needs](downloads/tbrb_clip_importer.zip)
- How to use it: [Unity and VRChat avatars](docs/unity-avatars.md)

![The band in Unity, and John's visemes](images/unity_avatars.jpg)

## Pictures

I Am the Walrus:

![I Am the Walrus](images/i_am_the_walrus.jpg)

| | |
|---|---|
| ![Hillside](images/hillside_band.jpg) | ![Abbey Road](images/abbey_road.jpg) |
| ![Ed Sullivan](images/ed_sullivan.jpg) | ![Nowhere Man, lit](images/hillside_grass.jpg) |
| ![The tree on the hill](images/hillside_tree.jpg) | ![Paul at the mic](images/paul_closeup.jpg) |
| ![Ringo's cymbal grab](images/cymbal_grab.jpg) | ![Greenscreen scenes](images/greenscreen_scenes.jpg) |

Every cut in Nowhere Man (quick previews, no lighting):

![Nowhere Man cuts](images/nowhere_man_cuts.jpg)

## What you need

- **Your own copy of the Xbox 360 version, extracted.** Files should end in `.milo_xbox`; PS3 and Wii files won't work on their own (the Unity export can use PS3 files for the PS3 look, next to the Xbox ones). No game files are included here, so please don't ask for them.
- **Blender 5.2 or newer.** Tested on 5.3.
- **The zip from the [Releases page](https://github.com/dedkiddd/The-Beatles-Rock-Band-Importer/releases).**
- **[Milo Toolset](https://github.com/Jimmyeatswaffles/milotoolset) by jimmyeatwaffles.** It isn't in the zip because it's his, but the add-on has a button that gets it for you.

Keep the game's folders the way they were extracted, all inside one main folder. The importer looks upwards from the song for the folder that holds `char`:

```
your game folder/
  char/
  world/
  songs/
    iamthewalrus/
      iamthewalrus.mid
      gen/iamthewalrus.milo_xbox
```

DLC songs go in there the same way.

## How to use it

1. In Blender, go to *Edit > Preferences > Add-ons > Install from Disk* and pick the zip.
2. In the 3D view, press **N**, open the **TBRB** tab and click **Get Milo Toolset**. You only do this once.
3. Click **Import a song's band** in the same tab, or use *File > Import > TBRB Band for a Song (.mid)*, and pick a song's `.mid`.
4. Wait. Blender looks frozen while it builds, usually for a few minutes.
5. Press play in camera view. For different camera shots, use *Object > Reshuffle TBRB Camera Shots*.

**Want sound?** Put an `.mp3` named like the song (`iamthewalrus.mp3`) next to its `.mid`, or choose an audio folder in the import options.

Some default folders in the Garry's Mod export (`D:\...`) are from the PC it was made on. Change those if you use it.

## What's missing

- Crowds (left out on purpose for now)
- Falling leaves, birds and other moving particles
- Some post effects: light trails, smear, screen ripple
- Post effects in Blender 4.5
- Eye contact: shots can tell a Beatle where to look, and that isn't used yet
- Camera shots and lighting have only been checked on Nowhere Man and I Am the Walrus, so expect surprises on other songs

## How the game works

Notes on what was figured out from the files:

- [Camera shots](docs/camera-shots.md)
- [Lighting, materials and grass](docs/lighting-and-materials.md)
- [Post effects](docs/post-effects.md)
- [Venues, dreamscapes and mics](docs/venues-and-sets.md)
- [Body moves](docs/body-moves.md)
- [Drumming](docs/drums.md)
- [Guitar hands](docs/guitar-hands.md)
- [Garry's Mod export](docs/garrys-mod.md)
- [Unity and VRChat avatars](docs/unity-avatars.md)

## Credits

- *The Beatles: Rock Band* was made by Harmonix. This is an unofficial fan project with no connection to Harmonix, MTV Games, Apple Corps or The Beatles.
- [Milo Toolset](https://github.com/Jimmyeatswaffles/milotoolset) by jimmyeatwaffles reads the characters, instruments and textures.
- Thanks to the people behind io_import_milo (alliwantisyou3471, neotame4), MiloEditor (ihatecompvir) and Mackiloha (PikminGuts92), whose work helped with understanding the files.
