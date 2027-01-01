# Unity and VRChat avatars

Made for Unity 2022.3 with the built-in render pipeline, on PC, with a baked version for [Quest](#quest). It has been checked in the Unity editor on all four Beatles. It hasn't been tested inside VRChat yet.

## Using it

1. Install [`tbrb_clip_importer.zip`](../downloads/tbrb_clip_importer.zip) in Blender: *Edit > Preferences > Add-ons > Install from Disk*. It has to be 2.6 or newer. Then press **Get Milo Toolset** in the TBRB panel (*N* in the 3D view).
2. In Unity, open a project with the VRChat avatar SDK and double-click [`TBRB_Beatle_Maker.unitypackage`](../downloads/TBRB_Beatle_Maker.unitypackage). It holds the scripts and the shader, and nothing from the game: the Beatles come from your own copy. The mics and amps also need [VRCFury](https://vrcfury.com).
3. In Unity, open **TBRB > Beatle Maker**. The first time, point it at your Xbox game files (the folder that holds `char`) and at `blender.exe`. The PS3 files are optional: they add the PS3 look. So are the Wii files: they have Ringo's Premier kit (see below).
4. Pick a Beatle and press **Get everything**. Blender reads all his outfits, hair, instruments, mics and amps, and Unity makes one big prefab with all of it. You do this once.
5. Tick what this avatar should have, for example two outfits and one guitar.
6. Press **Put my John in the scene**. That one has only what you ticked, and it's ready to upload.

**The big prefab always keeps everything.** What you don't tick is deleted from the one in your scene: meshes, instruments, props, menu entries, even the moustaches that are part of his face mesh. It isn't linked to the big prefab, and it has its own menu, parameters and controllers, saved with it in `<beatle>/Versions/<name>`. Want other picks? Tick them and press the button again: no Blender, and the ones you already made stay as they are. Your ticks are remembered for each Beatle.

**Making one for somebody else.** Every part can be picked by itself, so "Cavern, Sullivan and Pepper with all the hair and glasses" or "only the J-160E and a Hofner" are both a few clicks:

- **Hair & extras** go with the outfits you tick. Open that section to change it, for each kind: **Match outfits**, **All**, **None**, or tick them one by one.
- **Instruments** are picked one by one too, including everybody else's: a Hofner on John comes mirrored, for his right hand.
- **Name** is what his prefab and folder are called. Leave it empty and he's named after his outfits.


**Everybody else's instruments** is a closed section below his own: a drum kit for John, Paul or George, a guitar for Ringo, or a guitar made for the other hand, mirrored (so its headstock logo reads backwards).

A hidden Blender reads the game files, so the one you have open isn't touched. Getting everything takes about seven minutes for John: four in Blender, the rest is Unity importing. Making one from it takes seconds, or half a minute if he gets every instrument.

The big one is `<Beatle>.prefab`. It's yours to change: getting everything again updates what's underneath and leaves your changes alone. The same goes for his materials, unless an export brings new values for one. To swap looks later, change **Console Look** on the materials.

You can also drop the big prefab in a scene yourself. Its inspector has the same lists, where you can also keep one hairstyle or hat of an outfit that's off, and a button that deletes what's unticked. If you upload it without pressing that, the unticked things are still left out.

It matters: John with everything is hundreds of thousands of triangles and well over 100 MB of textures; with two outfits, two guitars, a mic and an amp he's 34,000 and 20 MB. Instruments weigh the most: three outfits with all 51 instruments is 311,000 and 126 MB.

**Take pictures** makes contact sheets of all of it (outfits, heads, faces, instruments, playing, props) in `TBRB Renders`, next to the builder's folder.

## His menu

- **Clothes:** the outfits, and **Swap Arms**: the game has two pairs of arms for him, short (only hands, for long sleeves) and long (with forearms). Each outfit comes with the pair that fits it, and this puts on the other one. An avatar made before this gets it with **TBRB > Add Swap Arms**, PC and Quest, and keeps its upload ID.
- **Hair & Extras:** hairstyles, facial hair, glasses, hats and masks, headphones, jewellery. Each one follows the outfit until you pick something else.
- **Face:** ready-made faces, and sliders to mix your own. Both are made from the game's own face shapes.
- **Guitars** or **Drums**, below.
- **Props:** mics, amps and mixing desks. Turning one on leaves it standing in the world. Turn it off and on again to move it.
- **Play For Me:** the game plays for him, below.
- **Stage Lights:** fades from the world's lighting to the game's.

**Drums** (Ringo)
- The kit you pick appears around him and locks to the world after 0.2 seconds. **Move Kit** lets it follow him again, and **Kit Height** moves it up and down.
- Hit a drum or cymbal with either stick and it reacts with the game's own animation. Resting a stick on a drum doesn't count.
- Right fist kicks. Left fist closes the hi-hat.
- **Pin Feet** is on to begin with. It keeps both feet on the pedals, and they work the pedals too. Sit down in real life for this: his legs stay at the kit, so if his hips are far from the seat, his trousers stretch.

**The Premier kit.** Ringo's real Cavern kit is only in the Wii version: the other consoles recolour the Ed Sullivan Ludwig. Its shells, heads, hoops and badges use the Wii's pictures exactly as they are; the cymbals, seat and reflection come from the Xbox kit. The Wii has no normal maps, so the tubes and rims borrow the Xbox kit's, and the lugs, claws, brackets and pedals get theirs baked from their own shape when the kit is exported. The metal's shine is tightened a little (specular power 6 instead of 0), because the Xbox chrome goes white under normal lights and hides them.

**Guitars and bass** (the others)
- They all hang off one bone, each with its own offset, so there's one PhysBone for the lot. Grab the neck and it pivots on its body, and it can be posed.
- **Chords:** 27 of the game's own hand shapes. Paul's are for his right hand, because he plays left-handed. They only shape the fingers: moving your hand to the neck is up to you.
- **Pick Hand** closes his fingers the way the game does for a pick. **Guitar Pick** does that and puts a pick in them, in the hand he plays with: the left one for Paul, the right one for the others. An avatar that was made before this gets it with **TBRB > Add Guitar Pick**, PC and Quest. Another colour: the materials in `TBRB Avatars/Pick`.

**Play For Me** (desktop)
- John, Paul and George: stand, slow, medium, fast, sing and play, solo, or just sing. Ringo: a slow, a medium (with a fill) and a fast beat, or sing. His instrument comes out by itself.
- When you walk, his legs are VRChat's and the rest goes on playing. Ringo sits down, so he can't walk off, and his kit comes to where he is.
- It does nothing in VR, where your own hands do it, and it stops for emotes, sitting, crouching and jumping.
- Animation: every layer has Write Defaults on, VRChat's copied ones included. Any mix makes VRCFury stop each upload to ask about it.
- They're loops, not songs. A short part goes through the same importer as the game's songs, so his body, strumming, fretting and stick hits are the game's own clips.

**Hair** gets PhysBones, on the bones the game uses.

How the drums know where they are: each head and cymbal is measured from the kit's own mesh (middle, tilt and size). A drum gets a ball whose top just clears the head. A cymbal gets two flat strips across the drummer's side, because a ball that wide would also reach the drums below it.

## Quest

**TBRB > Quest Version** makes a second, lighter avatar from the one you pick. The PC one isn't changed.

1. It comes with [`TBRB_Beatle_Maker.unitypackage`](../downloads/TBRB_Beatle_Maker.unitypackage). It needs VRChat SDK 3.8.1 or newer.
2. Make a small version of him first (few outfits, few instruments) and drag him into the window.
3. Pick **PC Colors** (closest to the PC one, in plain white light), **Era Light** (the game's own coloured light), **Bright**, **Matcap** or **Game Shine** and press the button. It appears next to him, and its folder has a picture of the PC one beside it. `TBRB > Quick Quest Version` does the same without the window.
4. Upload the PC one. Then press **Give it the PC one's upload ID**, switch Unity to Android and upload the Quest one. Now they're one avatar in VRChat. Only one of the two can go with a PC avatar: the last one uploaded.

- **Bright:** VRChat's Toon Standard with soft shadows, in the world's light.
- **Game Shine:** closest to the PC one. The world lights him, with shadows that fall off like the PC shader's, and the game's own shine maps say where he shines. Each piece of clothing is a material of its own. Needs a sun in the scene while you make it.
- **Matcap:** the game's lights, highlights and rim baked into matcaps, in white or in the stage's yellow and purple. Always in front of him; the world decides how bright. Cloth has a soft matcap of its own (**Shine on cloth**), and satin, leather, guitars and headphones keep their shine. For one made before that: `TBRB > Less Shine on Cloth (Matcap)`, which keeps whatever you changed on his materials. `TBRB > PC Look (Matcap)` goes further: with the PC one in the same scene, it bakes that scene's sun and sky into a matcap for each piece of clothing, so he looks like the PC one with the sun on his face. It makes new materials called *PC look ...* and leaves yours in the folder.
- They're separate avatars, with nothing of the other on them. **Stage Lights** is left out of the menu, because it can't work on Quest. Its parameter stays, so PC and Quest keep in step.
- **Triangles:** only points that can go without showing. None are moved, so texture coordinates, bones and face shapes stay exact. Small pieces like buttons and medals are protected, and the face keeps everything.
- **Textures:** one sheet for everything, one for its bumps at half size, and a tiny one for see-through things.
- **PhysBones:** VRChat takes off all of them over 8, or over 64 bones. His hair is all on one and the guitar has one, so there are 6 left for a tail or ears of your own. For a Quest avatar made before this, press **TBRB > Fix Quest PhysBones**. It also prints the count.
- Press it again to remake it. The old one is replaced unless you changed one of its materials.

**PC Colors** is the PC one's own colours, shine and bright suit edges in a dim white light. No coloured lamps, and the world's sun doesn't give him a light and a dark side. How bright the world is still counts. `Compared.png` in his folder has the PC one in the same white light above him.

**Era Light** puts the game's own light on him:
- Each outfit gets the lamps of where he wore it: Cavern, Ed Sullivan, Shea, Budokan, the rooftop, Sgt. Pepper and Walrus. Outfits without a place of their own get Studio Two's. His face, hands, hair and guitars switch along when he changes clothes.
- **Light of** in the window gives everything one place's light instead. There's also Field, Hillside and Good Morning. `Eras.png` in his folder shows him in all eleven.
- The colours and directions of the lamps come from the venues' files. How each place's picture is graded was matched to faces in recorded gameplay. Rooftop, Field, Hillside, Good Morning and Walrus had no clean face to match, so those are close guesses.
- The light stays on the same side of him as you walk round him. In the game's dreamscapes it does too.

**Over 10 MB?** Make the Quest version again: with more than 8 outfits it packs itself tighter now. A John with all 19 outfits and GoGo Loco came to 8.7 MB. `TBRB > Shrink the Quest Avatar` packs the pictures and meshes of an older one tighter, but not its playing animations. If it's still too big, leave out an outfit or pick the 2048 sheet.

**Hair and guitar that swing:** VRChat takes ALL PhysBones off a Quest avatar with more than 8, or over 64 bones. His hair is on one, his guitar on another, and each hairstyle's biggest locks move. Add a tail or ears and his hair makes room by itself when you upload. `TBRB > Fix Quest PhysBones` does that now, and prints the count.

**Things you added to him**, like GoGo Loco, go along when you make the Quest version again.

**Fur:** the rooftop coat and the Walrus 1 costume get mesh fur, thousands of little tufts, about 15,000 triangles on the coat, and about half a MB each. **TBRB > Mesh Fur** does it to one that's already made, and saves a picture of each next to the PC one.

**An older one with grey patches, dark strings or no Walrus mittens:** run **TBRB > Add Swap Arms** once on the PC avatar (it takes the bare hands off under the mittens), then make the Quest version again. It replaces the old one.

What Quest can't do: see-through fur (other fur is one solid layer, as thick as the fur), a highlight that follows each strand of hair, and shine that differs across one piece of clothing.

The whole method, with every number: [quest-look.md](quest-look.md). In short: `TBRBQuestBake.shader` draws a ball with the maths in `TBRBCore.cginc`. The matcap multiplies the texture, and highlights are divided by the usual texture colour first. A matcap can't go above white, so it's stored darker and the material's colour is above 1 to match. If you pick a new colour by hand, that part is lost.

## What comes out

- **Body:** head, eyes and anything else the mouth moves (facial hair, some hairstyles), because VRChat only plays visemes on one mesh. Shape keys: `vrc.v_*`, `Blink`, each of the game's own face shapes as `tbrb_*`, and `hide_*`, which folds a moustache away inside his head.
- **Eyelid bones:** `LeftEyelidUpper`, `LeftEyelidLower` and the right-hand pair, so lids can be adjusted by hand. The other face bones are merged into the head.
- **Resting face:** the skeleton's own pose, except for George. His skeleton has half-shut eyes, and the game's `Base` clip opens them by 42 degrees, so that clip is used for him. The others' `Base` clips were made for a slightly different head size and would warp their faces.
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
