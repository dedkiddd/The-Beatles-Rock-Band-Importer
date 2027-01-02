# Unity and VRChat avatars

Made for Unity 2022.3 with the built-in render pipeline, for PC and Quest. It has been checked in the Unity editor on all four Beatles. It hasn't been tested inside VRChat yet.

## Using it

1. Install [`tbrb_clip_importer.zip`](../downloads/tbrb_clip_importer.zip) in Blender: *Edit > Preferences > Add-ons > Install from Disk*. It has to be 2.7 or newer. Then press **Get Milo Toolset** in the TBRB panel (*N* in the 3D view).
2. In Unity, open a project with the VRChat avatar SDK and double-click [`TBRB_Beatle_Maker.unitypackage`](../downloads/TBRB_Beatle_Maker.unitypackage). It holds the scripts and the shader, and nothing from the game: the Beatles come from your own copy. The mics and amps also need [VRCFury](https://vrcfury.com).
3. In Unity, open **TBRB > Beatle Maker**. The first time, point it at your Xbox game files (the folder that holds `char`) and at `blender.exe`. The PS3 files are optional: they add the PS3 look. So are the Wii files: they have Ringo's Premier kit (see below).
4. Pick a Beatle and press **Get everything**. Blender reads all his outfits, hair, instruments, mics and amps, and Unity makes one big prefab with all of it. You do this once.
5. Tick what this avatar should have, for example two outfits and one guitar.
6. Tick **PC**, **Quest** or both, and choose how the Quest one looks.
7. Press **Put my John in the scene**. That one has only what you ticked, and it's ready to upload. The PC one stands at 0, the Quest one at x -10.

**The big prefab always keeps everything.** What you don't tick is deleted from the one in your scene: meshes, instruments, props, menu entries, even the moustaches that are part of his face mesh. It isn't linked to the big prefab, and it has its own menu, parameters and controllers, saved with it in `<beatle>/Versions/<name>`. Want other picks? Tick them and press the button again: no Blender. The ones you already made keep their picks and menus. If you get everything again later, they take over the new meshes too. Your ticks are remembered for each Beatle.

**Making one for somebody else.** Every part can be picked by itself, so "Cavern, Sullivan and Pepper with all the hair and glasses" or "only the J-160E and a Hofner" are both a few clicks:

- **Hair & extras** go with the outfits you tick. Open that section to change it, for each kind: **Match outfits**, **All**, **None**, or tick them one by one.
- **Instruments** are picked one by one too, including everybody else's: a Hofner on John comes mirrored, for his right hand. **His** ticks the list for that Beatle: what he plays in the game's songs, and what else suits him (John's SG, blue Strat, J-200, Framus and classical; George's blue Strat, J-160E and Framus; Paul's Texan and a flipped Les Paul). Change it at `His` in `TBRBBeatleMaker.cs`.
- **J-160E Shea Sunburst** isn't a guitar of its own in the game: it's the finish from Shea's stage, where it's only 128 pixels. The add-on puts those colours on the HD wood of the stripped J-160E. If you have a better picture with the same layout, save it as `_work~/own/gibson62j160_shea_diff.png` next to the builder's scripts and get him again.
- **Name** is what his prefab and folder are called. Leave it empty and he's named after his outfits.


**Everybody else's instruments** is a closed section below his own: a drum kit for John, Paul or George, a guitar for Ringo, or a guitar made for the other hand, mirrored (so its headstock logo reads backwards).

A hidden Blender reads the game files, so the one you have open isn't touched. Getting everything takes about seven minutes for John: four in Blender, the rest is Unity importing. Making one from it takes seconds, or half a minute if he gets every instrument.

The big one is `<Beatle>.prefab`. It's yours to change: getting everything again updates what's underneath and leaves your changes alone. The same goes for his materials, unless an export brings new values for one. To swap looks later, change **Console Look** on the materials.

You can also drop the big prefab in a scene yourself. Its inspector has the same lists, where you can also keep one hairstyle or hat of an outfit that's off, and a button that deletes what's unticked. If you upload it without pressing that, the unticked things are still left out.

It matters: John with everything is hundreds of thousands of triangles and well over 100 MB of textures; with two outfits, two guitars, a mic and an amp he's 34,000 and 20 MB. Instruments weigh the most: three outfits with all 51 instruments is 311,000 and 126 MB.

**Take pictures** makes contact sheets of all of it (outfits, heads, faces, instruments, playing, props) in `TBRB Renders`, next to the builder's folder.

## Photo Studio

**TBRB > Photo Studio** takes pictures of the Beatles you've made, without touching your scene or the avatars.

- **Who:** any of the four, in the same clothes or each in his own.
- **Clothes:** every outfit on the avatar, custom songs' too (tick those in the Beatle Maker first).
- **Your own textures:** drop a picture on Torso, Pants or Shoes, from the project or any folder. Save the picture again in your paint program and the studio updates by itself. With "Same clothes" on, one picture dresses all four.
- **Doing:** standing, waving, dancing, sitting, singing, playing guitar or drums with the avatar's own animations, or any animation clip of yours. **Moment** picks the frame.
- **Picture:** drag to look around, scroll to get closer, Shift + drag to move. Background color or none (see-through PNG), light, up to 8K.

Pictures go to `TBRB Renders` in the project's folder, next to `Assets`.

## Quest

The Quest one is made from the finished PC one, with the same menus and parameters (`TBRBQuest.cs`). Upload the PC one first. The Quest one then takes over its blueprint ID by itself; switch the platform to Android and upload that one. To make one from a PC Beatle you already have, select him and use **TBRB > Quest Version of the Selected Beatle**.

- **Shader:** `VRChat/Mobile/Toon Standard` on everything, because Quest doesn't allow the game's own. Two looks:
  - **Like the game** comes as close as Toon Standard can: light ramps with the game's own falloff (skin and hair wrap light round, red furthest), and matcaps made from its shine power and colours, its cube maps and its eye reflection. Hair shine is measured: his real hair is lit with the game's shader from six sides, and every strand's line is baked into the shine map. The game adds light up in display colours and Toon Standard doesn't, so the shine map holds the difference that makes on each spot.
  - **Bright** has no shading from the world. The folds are painted into the texture instead, and only metal and eyes keep a matcap.
- **Atlas:** one for him and his clothes, one for instruments and props, each with colour, normals and shine. It's as small as everything fits, 2048 x 2048 at most. What repeats too often (amp cloth, chrome) keeps its own texture.
- **See-through parts** become real mesh, cut along the edge in the picture. Guitar strings become thin strips. Spectacle lenses use VRChat's Multiply particle shader, which only tints.
- **Fur:** real mesh too. One smooth coat halfway up the fur, with up to 15,000 thin hairs (24,000 on everything he owns) growing out of it along the curve the game's fur takes. Each has two triangles and the colour of the coat on its spot, darker at the root and lighter at the tip.
- **Polys:** "Fewer polys" (the default) slides corners together wherever that moves the surface, its picture or how it bends by less than about 3 mm in all, "Fewest" allows 5.5 mm, "Every poly" leaves all of them. Mouth and eyelids keep every corner, and nothing new is invented, so face shapes and seams stay exact. Fur gets fewer, thicker hairs.
- **Size:** when he's made, the Maker says about how many MB he'll be (Quest allows 10). It's an estimate from parts that were really built. If he's over, his atlases are packed tighter by themselves (ASTC 8x8), first what he plays, then his clothes.
- **Same thing, other finish:** guitars and kits with the same mesh (the three Rickenbacker 4001s, most Ludwig kits) share one, with materials that look at another spot of the atlas.
- **Animations:** VRCFury copies them for the upload and stores every key in full, which was 3.7 MB of Ringo. `TBRBSmallMoves.cs` runs right after VRCFury and switches Unity's small format back on, for the Beatles only. It works on PC uploads too.
- **Drum pads:** all kits share one set of 12 contacts that moves to the kit that's out. With his sticks that's 14, and Quest switches all of them off above 16.
- **What Quest won't do:** no stage lights, 8 PhysBones (the guitar's and the hair he's wearing come first), and 10 MB. He's still far over Quest's "Poor" limit in triangles, so others have to choose **Show Avatar** to see him.

## His menu

- **Clothes:** the outfits.
- **Hair & Extras:** hairstyles, facial hair, glasses, hats and masks, headphones, jewellery, and long or short hands. Each one follows the outfit until you pick something else.
  Facial Hair also has **Big Beard (Paul's Rooftop)** for John, George and Ringo. The game never gave them one: it's Paul's, fitted to their faces and in their own hair colour.
- **Clothes from custom songs.** Fan-made songs often bring outfits. Point "Custom songs" (under the game folders) at the folder with `songs.dta`, open "Clothes from custom songs", tick some and press "Get the rest". You need the songs yourself: they aren't in here.
- **Face:** ready-made faces, and sliders to mix your own. Both are made from the game's own face shapes.
- **Sing With Hand** (John, Paul and George): rock 'n' roll makes his mouth do an "oh", pointing an "ah". Paul uses his left hand, the others their right.
- **Guitars** or **Drums**, below.
- **Props:** mics, amps and mixing desks. Turning one on leaves it standing in the world. Turn it off and on again to move it.
- **Play For Me:** the game plays for him, below.
- **Stage Lights:** fades from the world's lighting to the game's.

**Drums** (Ringo)
- The kit you pick appears around him and locks to the world after 0.2 seconds. **Move Kit** lets it follow him again, and **Kit Height** moves it up and down.
- Hit a drum or cymbal with either stick and it reacts with the game's own animation. Resting a stick on a drum doesn't count.
- **Sticks > Stick Length** is a dial from the game's 39 cm to 78 cm. In the middle they're 48 cm. **Giant Sticks** makes them four times as big, for fun. While he plays for you they're the game's, in the game's place (shape keys `Game Length` and `Extra Length`).
- The sticks are 14 mm thick like real ones (the game's are 20 to 25 and go through his fingers) and sit where his closed hand has room (`STICK_GRIP` in `unity_play.py`).
- Right fist kicks, every time and as fast as you can press it: letting go resets the pedal at once, and the kick drum jumps further than in the game so you can see it. Left fist closes the hi-hat.
- **Pin Feet** is on to begin with. It keeps both feet on the pedals, and they work the pedals too. Sit down in real life for this: his legs stay at the kit, so if his hips are far from the seat, his trousers stretch.

**The Premier kit.** Ringo's real Cavern kit is only in the Wii version: the other consoles recolour the Ed Sullivan Ludwig. Its shells, heads, hoops and badges use the Wii's pictures exactly as they are; the cymbals, seat and reflection come from the Xbox kit. The Wii has no normal maps, so the tubes and rims borrow the Xbox kit's, and the lugs, claws, brackets and pedals get theirs baked from their own shape when the kit is exported. The metal's shine is tightened a little (specular power 6 instead of 0), because the Xbox chrome goes white under normal lights and hides them.

**Guitars and bass** (the others)
- They all hang off one bone, so there's one PhysBone for the lot. The strings of every guitar run along the same line in front of it: level fretboards, the neck always in the same place. The guitars are moved for that, not the bone, which sits in the middle of every body. Grab the neck and it pivots there, and it can be posed. All guitars sit 27 mm back and 20 mm down from the bone's line (`NeckNearer`, `NeckLower`), so the neck lands in your palm when you grab it.
- The pick is pinched between thumb and finger, its point to the strings (`PICK_AT`, `PICK_TURN` in `unity_play.py`).
- **Chords:** 27 of the game's own hand shapes. Paul's are for his right hand, because he plays left-handed. They only shape the fingers: moving your hand to the neck is up to you.
- **Pick Hand** shapes his hand for a pick, **Hold a Pick** puts one in it.
- **Position:** every instrument has its own place on him, because a J-200 is far thicker than a Telecaster: where the game hangs it, early ones higher and later ones lower. The bone goes along. **Up / Down** and **Left / Right** move it to where you want it.

**Play For Me** (desktop and VR)
- John, Paul and George: stand, slow, medium, fast, sing and play, solo, or just sing. Ringo: a slow, a medium (with a fill) and a fast beat, parts of I Feel Fine, Ticket to Ride, Come Together, Tomorrow Never Knows, Birthday and his solo in The End, or sing. His instrument comes out by itself.
- When you walk, his legs are VRChat's and the rest goes on playing. Ringo sits down, so he can't walk off, and his kit comes to where he is.
- In VR it takes over your arms until you switch it off. On desktop it stops for emotes, sitting, crouching and jumping.
- While it runs, the guitar's PhysBone is off and the guitar goes back to the game's spot, so it can't drift out of his hand.
- Ringo's parts are read from the song's own drum chart in your game files.
- Animation: every layer has Write Defaults on, VRChat's copied ones included. Any mix makes VRCFury stop each upload to ask about it.
- They're loops, not songs. A short part goes through the same importer as the game's songs, so his body, strumming, fretting and stick hits are the game's own clips.

**Hair** gets PhysBones, on the bones the game uses.

How the drums know where they are: each head and cymbal is measured from the kit's own mesh (middle, tilt and size). A drum gets a ball whose top just clears the head. A cymbal gets two flat strips across the drummer's side, because a ball that wide would also reach the drums below it.

## What comes out

- **Body:** head, eyes and anything else the mouth moves (facial hair, some hairstyles), because VRChat only plays visemes on one mesh. Shape keys: `vrc.v_*`, `Blink`, each of the game's own face shapes as `tbrb_*`, and `hide_*`, which folds a moustache away inside his head.
- **Eyelid bones:** `LeftEyelidUpper`, `LeftEyelidLower` and the right-hand pair, so lids can be adjusted by hand. The other face bones are merged into the head.
- **Resting face:** the game's `Base` clip, for everybody. John's, Paul's and Ringo's heads are 97, 96 and 94% of the size they were modelled at, and a mesh can have a size of its own on top (Ringo's teeth). Every point goes through the game's own skinning with those sizes, or the teeth and lips don't fit each other.
- **Tongue:** Ringo's rests a quarter inch to the left in the game. Here it's straight. "Tongue Out" is drawn out further than the game's, which never leaves the mouth.
- **Outfit_\*, Hair_\*, Glasses_\*** and so on: a mesh for each thing you can switch. Hair and scarf bones are kept.
- **Fur:** done the way the game does it, from its own shader. The furry mesh is repeated once per layer, all in one place, and the second UV set says which layer each face is. TBRB/Character pushes the layers out, lets gravity drag them down his body, and fades the strands towards the tips, using the Fur object's own settings. The missing piece, how each layer's numbers are worked out, comes from the [Dance Central 3 decompilation](https://github.com/rjkiv/dc3-decomp), which shares the engine. The game also lets fur trail behind when he moves: that isn't in yet.
- **Guitars:** a `Guitar` bone, from the middle of the body up through the fretboard to `Guitar_End`.
- **Drums:** the kit with the game's own bones and a clip for every hit, plus `Pin_` bones: his legs, seated with his feet on the pedals. Whoever plays gets them fitted to his own leg length. Import the kit with **Resample Curves** on: as Euler curves, the clips lose their rotation order when they're copied onto the avatar, and his legs, the stool and the crash cymbal point the wrong way.
- **poses.fbx, refs.fbx:** hand shapes as clips, and where the guitar and sticks sit on him.
- **loops.fbx:** the playing loops.

## Visemes

The game moves faces with bones, and its lip sync is a list of face shapes and strengths over time. To find out what each sound looks like in the game, the lyrics of the 44 on-disc songs were matched to the lip sync (31,257 sung syllables), and the shapes used during each sound were averaged. The results are in `VISEMES` in `unity_avatar.py`. Consonants are short and blur into the vowels around them, so those are less certain than the vowels.

## The shader

Rebuilt from the game's compiled shaders.

- Lighting is done on gamma-space colours, as on the consoles.
- **Skin** uses two normals: a smooth one for the main light and a detailed one for shine, so pores only show up in highlights.
- **Hair** has two highlights that run along the strands.
- Normal map Z is `1 - x*x - y*y`, with no square root.

### Xbox 360 and PS3

Both versions do the same lighting maths. The compiled PS3 shaders were run next to this one on random pixels, and the biggest difference was about 0.00000009. What does differ on PS3:

- Normal maps are half the size and compressed harder.
- The normal's Z is read straight from the map's blue channel, so surfaces come out slightly flatter.
- Some of the full-screen effects also blend four neighbouring pixels, which softens the whole picture.
- Bloom is built from two blur sizes instead of three.

The first two are exact here. An avatar can't change the whole screen, so the softness is imitated by reading textures slightly blurrier (**PS3 Softness**), and the bloom isn't included. On a character by itself the two looks are very close.
