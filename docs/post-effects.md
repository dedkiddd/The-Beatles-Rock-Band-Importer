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
A compositor group called `TBRB post effects` (Blender 5+). Three dials in it are yours to turn: `EFFECTS amount`, `GRAIN amount`, `BLOOM amount`.

**From the game's numbers:** colors, timing, flashes, vignette color, grain texture.

**Estimates:** the bloom's curve and size, the order of the steps, grain strength, vignette shape, and the video feedback, which is faked with three enlarged copies.

**Not done:** kaleidoscope, smear, screen ripple, gradient maps, color fringes.

## Not everything is a post effect
Come Together uses black and white `PostProc`s, but its set changes color too. Its `scenetrigger` track fires `cometogether_BW_normal` and `cometogether_contrastgrey`, and Abbey Road holds animations such as `color_BW_shift.anim`. Those are separate from the post effects.
