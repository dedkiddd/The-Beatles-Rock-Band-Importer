# Unity and VRChat avatars

Made for Unity 2022.3 with the built-in render pipeline, on PC. It has been checked in the Unity editor on all four Beatles. It hasn't been tested inside VRChat yet.

## Using it

1. Install the add-on in Blender (2.6 or newer).
2. Copy the files in [`unity/`](../unity) into one folder in your project's `Assets`. You need the VRChat avatar SDK. The mics and amps also need [VRCFury](https://vrcfury.com).
3. In Unity, open **TBRB > Beatle Maker**. The first time, point it at your Xbox game files (the folder that holds `char`) and at `blender.exe`. The PS3 files are optional: they add the PS3 look.
4. Pick a Beatle, tick his outfits, instruments, mics and amps, and press **Make**.

A hidden Blender reads the game files, so the one you have open isn't touched. The first build of a Beatle with everything ticked takes about five minutes, most of it Unity importing textures.

You get `<Beatle>.prefab`. It's yours to change: making him again updates what's underneath and leaves your changes alone. To swap looks later, change **Console Look** on the materials.

A Beatle with every outfit is a big download, and VRChat will rank him Very Poor. Tick fewer outfits for a lighter one.

## His menu

- **Clothes:** the outfits.
- **Hair & Extras:** hairstyles, facial hair, glasses, hats and masks, headphones, jewellery. Each one follows the outfit until you pick something else.
- **Face:** ready-made faces, and sliders to mix your own. Both are made from the game's own face shapes.
- **Guitars** or **Drums**, below.
- **Props:** mics, amps and mixing desks. Turning one on leaves it standing in the world. Turn it off and on again to move it.
- **Stage Lights:** fades from the world's lighting to the game's.

**Drums** (Ringo)
- The kit you pick appears around him and locks to the world after 0.2 seconds. **Move Kit** lets it follow him again, and **Kit Height** moves it up and down.
- Hit a drum or cymbal with either stick and it reacts with the game's own animation. Resting a stick on a drum doesn't count.
- Right fist kicks. Left fist closes the hi-hat.
- **Pin Feet** is on to begin with. It keeps both feet on the pedals, and they work the pedals too. Sit down in real life for this: his legs stay at the kit, so if his hips are far from the seat, his trousers stretch.

**Guitars and bass** (the others)
- They all hang off one bone, each with its own offset, so there's one PhysBone for the lot. Grab the neck and it pivots on its body, and it can be posed.
- **Chords:** 27 of the game's own hand shapes. Paul's are for his right hand, because he plays left-handed. They only shape the fingers: moving your hand to the neck is up to you.
- **Pick Hand** holds a pick.

**Hair** gets PhysBones, on the bones the game uses.

How the drums know where they are: each head and cymbal is measured from the kit's own mesh (middle, tilt and size). A drum gets a ball whose top just clears the head. A cymbal gets two flat strips across the drummer's side, because a ball that wide would also reach the drums below it.

## What comes out

- **Body:** head, eyes and anything else the mouth moves (facial hair, some hairstyles), because VRChat only plays visemes on one mesh. Shape keys: `vrc.v_*`, `Blink`, each of the game's own face shapes as `tbrb_*`, and `hide_*`, which folds a moustache away inside his head.
- **Eyelid bones:** `LeftEyelidUpper`, `LeftEyelidLower` and the right-hand pair, so lids can be adjusted by hand. The other face bones are merged into the head.
- **Resting face:** the skeleton's own pose, except for George. His skeleton has half-shut eyes, and the game's `Base` clip opens them by 42 degrees, so that clip is used for him. The others' `Base` clips were made for a slightly different head size and would warp their faces.
- **Outfit_\*, Hair_\*, Glasses_\*** and so on: a mesh for each thing you can switch. Hair and scarf bones are kept.
- **Fur:** the game draws fur coats and the walrus costumes as the same mesh again in layers, each a little further out. Here those layers are real, and the shader cuts them into strands.
- **Guitars:** a `Guitar` bone, from the middle of the body up through the fretboard to `Guitar_End`.
- **Drums:** the kit with the game's own bones and a clip for every hit, plus `Pin_` bones: Ringo's legs, seated with his feet on the pedals.
- **poses.fbx, refs.fbx:** hand shapes as clips, and where the guitar and sticks sit on him.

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
