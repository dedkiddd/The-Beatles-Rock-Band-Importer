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

To port *The Beatles: Rock Band* as close to the original as possible. The importer gets the game into Blender first, and from there it can go into Garry's Mod and Roblox.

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
- The song's film looks, color grades, white flashes and trailing copies of the band (Blender 5+)

![Post effects in Nowhere Man](images/post_effects.jpg)

![Copies trailing behind the band](images/frame_copies.jpg)

**Garry's Mod export**
- Playermodels with outfits as bodygroups, face flexes, ragdolls and hair physics
- Song animations as ActMod emotes, with animated instruments

## Pictures

| | |
|---|---|
| ![Hillside](images/hillside_band.jpg) | ![Abbey Road](images/abbey_road.jpg) |
| ![Ed Sullivan](images/ed_sullivan.jpg) | ![Nowhere Man, lit](images/hillside_grass.jpg) |
| ![The tree on the hill](images/hillside_tree.jpg) | ![Paul at the mic](images/paul_closeup.jpg) |
| ![Ringo's cymbal grab](images/cymbal_grab.jpg) | ![Greenscreen scenes](images/greenscreen_scenes.jpg) |

Every cut in Nowhere Man (quick previews, no lighting):

![Nowhere Man cuts](images/nowhere_man_cuts.jpg)

## What you need

- **Your own copy of the game, extracted.** No game files are included here, so please don't ask for them.
- Blender 4.5 or 5.3 (the versions it's installed and used on)
- The **milotoolset** Blender add-on (required)
- The **io_import_milo** Blender add-on (for the dreamscape sets)

## How to use it

1. Zip the `tbrb_clip_importer` folder and install it in Blender under *Edit > Preferences > Add-ons > Install from Disk*.
2. Go to *File > Import > TBRB Band for a Song (.mid)* and pick a song's `.mid` in your extracted game folder.
3. Wait for it to build, then press play in camera view.
4. For different camera shots, use *Object > Reshuffle TBRB Camera Shots*.

Some default folders in the code (`D:\...`) are from the PC it was made on. Change those if you use the Garry's Mod export.

## What's missing

- Crowds (left out on purpose for now)
- Falling leaves, birds and other moving particles
- Some post effects: kaleidoscope, trails, screen ripple
- Post effects in Blender 4.5
- Eye contact: shots can tell a Beatle where to look, and that isn't used yet
- Camera shots and lighting have only been checked on Nowhere Man, so expect surprises on other songs

## How the game works

Notes on what was figured out from the files:

- [Camera shots](docs/camera-shots.md)
- [Lighting, materials and grass](docs/lighting-and-materials.md)
- [Post effects](docs/post-effects.md)
- [Venues, dreamscapes and mics](docs/venues-and-sets.md)
- [Drumming](docs/drums.md)
- [Guitar hands](docs/guitar-hands.md)
- [Garry's Mod export](docs/garrys-mod.md)

## Credits

- *The Beatles: Rock Band* was made by Harmonix. This is an unofficial fan project with no connection to Harmonix, MTV Games, Apple Corps or The Beatles.
- Thanks to the people behind milotoolset, io_import_milo and MiloEditor.
