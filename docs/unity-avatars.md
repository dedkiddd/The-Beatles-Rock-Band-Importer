# Unity and VRChat avatars

Made for Unity 2022.3 with the built-in render pipeline. The rig, face and both looks have been checked in the Unity editor on all four Beatles in their Ed Sullivan suits. It hasn't been tested inside VRChat yet.

## Using it

1. Copy the files in [`unity/`](../unity) into your project's `Assets`.
2. In Blender, open the **TBRB** tab, then **Unity / VRChat export > Export a Beatle**. Pick the Beatle, outfit and instrument, and export to a folder inside `Assets`. The PS3 folder is optional.
3. In Unity, select the new folder and use *TBRB > Build Selected Avatar (Xbox look)* or *(PS3 look)*.

You get a prefab with materials, a humanoid rig and, if the VRChat SDK is there, a descriptor with visemes, eye movement, blinking and a **Stage Lights** slider. To swap looks later, change **Console Look** on the materials.

Building again resets the materials to the game's values, but never replaces an avatar prefab that already exists. Delete the prefab to have it remade.

## Making him playable

> **Still being tested.** In a live test in the Unity editor, the kit locking, every drum hit, the kick, the hi-hat, the chords and the hair worked. **Pin Feet didn't hold his feet yet**, and fixes for relocking the kit after Move Kit and for letting go of a chord haven't been tested. Nothing here has been tried inside VRChat.

Select the same folder and use *TBRB > Make Playable*. It makes a second prefab, `<name>_play`, which is a variant of the avatar's prefab, so changes you make to the avatar show up in it too. This needs the VRChat SDK.

**Drums**
- The kit appears around him and locks to the world after 0.2 seconds. **Move Kit** lets it follow him again, and **Kit Height** moves it up and down.
- Hit a drum or cymbal with either stick and it reacts with the game's own animation. Resting a stick on a drum doesn't count.
- Right fist kicks. Left fist closes the hi-hat.
- **Pin Feet** keeps both feet on the pedals, and they work the pedals too. Sit down in real life for this: his legs stay at the kit, so if his hips are far from the seat, his trousers stretch.

**Guitars and bass**
- Strapped on where the game has it. Grab the neck and it pivots on its body, and it can be posed.
- **Chords:** 27 of the game's own hand shapes. Paul's are for his right hand, because he plays left-handed. They only shape the fingers: moving your hand to the neck is up to you.
- **Pick Hand** holds a pick.

**Hair** gets PhysBones, on the bones the game uses.

How the drums know where they are: each head and cymbal is measured from the kit's own mesh (middle, tilt and size). A drum gets a ball whose top just clears the head. A cymbal gets two flat strips across the drummer's side, because a ball that wide would also reach the drums below it.

## What comes out

- **Body:** head, hands, eyes and anything else the mouth moves (moustaches, beards, sideburns), because VRChat only plays visemes on one mesh. Shape keys: `vrc.v_*`, `Blink`, and each of the game's own face shapes as `tbrb_*`.
- **Eyelid bones:** `LeftEyelidUpper`, `LeftEyelidLower` and the right-hand pair, so lids can be adjusted by hand. The other face bones are merged into the head.
- **Resting face:** the skeleton's own pose, except for George. His skeleton has half-shut eyes, and the game's `Base` clip opens them by 42 degrees, so that clip is used for him. The others' `Base` clips were made for a slightly different head size and would warp their faces.
- **Outfit:** the rest of the clothes and the hair. Hair and scarf bones are kept, ready for PhysBones.
- **Guitars:** one `Guitar` bone, from the middle of the body up through the fretboard to `Guitar_End`.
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
