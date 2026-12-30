# Post effects

![Nowhere Man's looks](../images/post_effects.jpg)

## Where they are
- 254 `PostProc` objects live in `world/shared/gen/camera.milo_xbox`: film, sepia, black and white, video, trails, kaleidoscope, underwater, posterize, flashes.
- A song's `P9Director` animation has a `postproc` track of `(name, frame)` keys. Its handler is called `postproc_interp`: between two keys the game **blends** one effect into the next. Two keys on the same frame are a hard cut.
- A camera shot can name its own effect. The song's blending stops while that shot is up. None of Nowhere Man's sets use this.

## What a PostProc holds (rev 30, starting at byte 17)
| Field | Type |
|---|---|
| Bloom color, intensity, threshold | 4 floats, 1, 1 |
| Luminance map | string |
| Color correction revision | int |
| **Finished color matrix** | 12 floats: 3x3, then an offset |
| Hue, saturation, lightness, contrast, brightness | 5 floats |
| Levels: in low, in high, out low, out high | 4 colors |
| Flicker: strength range, seconds range | 2 + 2 floats |
| Noise tiling, second layer's size, strength, keep still, texture | 2, 1, 1 floats, byte, string |
| Light trail threshold, duration | 2 floats |
| Emulated frame rate | float |
| Posterize steps, brightness limit | 2 floats |
| Kaleidoscope slices, size, angle, radius, flip | 4 floats, byte |
| Distortion | float |
| Video feedback ("hall of time") speed, color, mix, solid | float, color, float, byte |
| Previous frame blend, its color weights | float, color |
| Gradient map, opacity, index, depth start, depth end | string, 4 floats |
| Refraction map, distance, scale, panning, speed, angle | string, 8 floats |
| Chromatic aberration | float |
| Vignette color, strength | color, float |

The color matrix already contains the hue, contrast and levels settings, so nothing has to be guessed: `out = rgb x matrix + offset`, on display (not linear) values.

## In Blender
A compositor group called `TBRB post effects` (Blender 5+). Four dials in it are yours to turn: `EFFECTS amount`, `GRAIN amount`, `BLOOM amount`, and `PS3 POSTERIZE` (0 or 1).

**From the game's numbers:** colors, timing, flashes, vignette color, grain texture.

**Estimates:** the bloom's curve and size, the order of the steps, grain strength and vignette shape.

**Not done:** light trails, smear, screen ripple, color fringes.

Only the parts a song uses are built, so most songs render as fast as before.

## Kaleidoscope
I Am the Walrus uses it with 2 slices, which is one mirror line through the middle of the screen. The angle turns while the song blends between the `kaleidoposter_a_white_*` effects, so the mirror line spins.

## Gradient maps
The picture's brightness picks a color from a small strip texture (`gradient_black_lightpurple.tex`, `gradient_black_orange.tex`). This happens before the color matrix: Come Together's `gradient_hueshift` only turns the hue of a gray gradient, which would do nothing the other way round.

## Video feedback ("hall of time")
![Copies behind the band](../images/frame_copies.jpg)

The game draws the band over its own last frame, slightly enlarged and tinted, again and again. Measured on Xbox 360 footage of Nowhere Man (speed 2, mix 0.2):

- **Size:** each copy is 1.112 times the one before, from the center of the screen. That fits `1 / (1 - 0.05 x speed)`.
- **Tint:** each copy is about 10% closer to the effect's color, so half the mix value.
- **Layers:** the band always stays on top. Only the background is replaced.

Blender's compositor has no last frame, so the importer makes 14 copies from the current frame, cutting the band out by depth. Copies appear one per frame, like the game's. The difference: the game's copies show slightly older poses, and these all share the current one. "Solid rings" isn't done yet.

## Xbox 360 and PS3 differ
The effect files are identical, but in side by side footage the one-step posterize shows on PS3 and not on Xbox 360. The importer follows the Xbox. Set `PS3 POSTERIZE` to 1 for the other look (last picture above).

An effect that names no noise texture shows no grain, whatever its noise strength says.

## Not everything is a post effect
Come Together uses black and white `PostProc`s, but its set changes color too. Its `scenetrigger` track fires `cometogether_BW_normal` and `cometogether_contrastgrey`, and Abbey Road holds animations such as `color_BW_shift.anim`. Those are separate from the post effects.
The stripes and spots of its second half are in `world/dreamscape/abbeyroad01wallfade`, and the band's own `Char_colors.anim` turns them into black and white ink. The Unity exporter reads both (`context/GREEN-SCREENS.md`). The Blender importer doesn't yet.
