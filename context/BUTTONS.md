# The buttons

How to make buttons that match the ones in the worlds. The owner approved this look after several rounds, so copy it, don't restyle it.

![sizes, states and colours](button-ref-plain.png)

This picture has the right sizes and colours with **plain stand-ins** for the frames and letters. The real ones are the game's art and can't be in a public repo. With your own copy of the game's `ui` folder, draw the real sheet and look at it before you start:

```
python tools/make_buttons.py <ui folder> <somewhere outside the repo>/button_ref.png ref
```

## Make some

```
python tools/make_buttons.py <ui folder> <...>/MyButtons.png "SPAWN|upstairs" "MUSIC|on,off" "RAIN|on,off||you" "WEATHER!|sun,rain"
```

`NAME|word,word|which one is on|who`

| Part | What it does |
|---|---|
| `NAME` | the big word. Letters, digits, spaces, `-` and `&` only |
| `word,word` | its settings, or one word that says what it's about |
| which one is on | leave it out: every state gets its own cell. `0`: just that one, picked |
| who | `all` (red) or `you` (blue). Left out: red |
| `!` after the name | the last setting isn't "off", so don't draw it dark |

It prints which cell each one landed in. You get one 2048 x 2048 picture, 4 across and 8 down, counted along the rows from the top left. It holds 32 cells.

**The four files it needs**, as `.png`, under `ui/`. dedkiddd already has them as pictures, so ask him if yours are still in the game's own format.

| File | For |
|---|---|
| `options/gen/options_cal_border_TopBot.png` | the red, orange and gold frame |
| `main/gen/extras_cal_border_TopBot01.png` | the blue frame |
| `gen/BureauGrotWide-Black(Bld54).png` | the name's letters |
| `track/gen/Agenda-Semibold(31).png` | the small words' letters |

No `ui` folder? Use `-` in its place and you get the plain version. Good for testing, not for a finished world.

## The rules

- **Red** changes it for everybody. **Blue** changes it only for you. Keep that meaning.
- The setting that's on is **gold with a gold line under it**. The others are the quiet colour.
- **Off** is the same button in the dark, with "off" still in gold.
- A button that only does something (next, previous, spawn) has one quiet word and no line.
- Name in capitals, settings in small letters. Short, everyday words: "put away", not "disabled".
- One flat colour on the card.

**Don't add** gradients, flowers, sparkles, beads or pills. They were tried and turned down, because they make it look AI-made. The same goes for icons, glows, shadows, new colours or another font. Going plainer was turned down too: it needs the game's own frame and letters.

## In Unity

What `Picture`, `Quad` and `Panel` in `unity/Editor/TBRBWorldShow.cs` do:

- **Texture:** clamp, mipmaps on, aniso 8, max size 2048, compression High Quality. sRGB **off** with our `TBRB/Set` shader, which does its own colour maths. sRGB **on** with any other shader. Get this wrong and the buttons look washed out or too dark.
- **Material:** `TBRB/Set`, `_Lit` 0, `_Cull` 0. One material for the whole panel, no light on it.
- **A button:** a quad of .40 x .20 m showing one cell. Cell `n` starts at `u = n % 4 * .25`, `v = 1 - (n / 4 + 1) * .125` (whole numbers) and is .25 x .125 big. Pull each edge in by .001 so the neighbours don't bleed in.
- **States:** one quad per state in the same place, and only the right one is active. Nothing is swapped or redrawn, so it costs next to nothing.
- **Pressing:** a trigger `BoxCollider` of .4 x .2 x .05 and `TBRBButton` on the button's object. Set `show` to the script that does the work and `press` to the name of its public method. Set `InteractionText` to say what pressing does.
- **Red buttons sync:** the script that does the work keeps the setting in a `[UdonSynced]` number, takes ownership, calls `RequestSerialization()`, and redraws in `OnDeserialization` too. `TBRBShow.cs` is the example. Blue ones never sync.
- **On the wall:** .42 m from button to button, .33 m from row to row, on one dark board (`0D0B12`) .012 m behind them. Red row on top.

## Changing the buttons we already have

Those are lists at the top of `tools/make_panel.py`. The Unity scripts count cells in the same order, so **add at the end of a list**, never in the middle, and change the script with it. For your own world, use `make_buttons.py` and a picture of your own instead.

After it's in: look at it in the scene, press every button in Play mode, and check that no state shows the wrong cell.
