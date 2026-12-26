# Lighting, materials and grass

## Environs
An `Environ` is an ambient color, a list of lights and optional fog. Groups of set objects each use one, and every Beatle has his own (`john.env`, `paul.env`...).

On the hillside, the band's lights are parented to `world.cam`, the live camera. The warm light always comes from one side of the picture and the cool one from the other, whatever the shot.

In Abbey Road the band's lights have no parent. The waypoint table holds their angle for each mic setup, and the angle saved in the light itself is a leftover.

Light types seen: 0 point, 1 directional, 3 projected texture.

## Materials (Mat rev 55)
| Blend | Meaning |
|---|---|
| 1 | solid |
| 2 | add |
| 3 | see-through by alpha |
| 4 | add, scaled by alpha |
| 6 | multiply (tints what's behind it) |

Backface culling is a byte stored after the texture and next-pass names. It's on for nearly everything; the butterfly wings are an exception.

Also stored: color, whether it uses the Environ, whether it uses baked vertex light, alpha cut-off, texture tiling and the texture name. `hill_lighting.mat` is a multiply layer, so ignoring blend modes turns it into a solid shell over the hill.

Colors are display values, so they go to Blender's linear color as `x ^ 2.2`. The sets are shaded as emission with this math, and only the Beatles get real Blender lights.

## Grass and leaves
They're `ParticleSys` objects with every particle saved at the end of the file: a count, then 36 bytes each (position xyzw, color rgba, size). The hillside has 1,630. They always face the camera, which the importer does with geometry nodes.

## More about Environs
- Near its end, an `Environ` names another one: whose **ambient and fog** it uses. John, Paul and Ringo's all name `george.env`, which is why animations that brighten the band only touch George's.
- After that name comes a switch for its own **color grading** (a finished matrix, then hue, saturation, lightness, contrast, brightness and levels).
- Abbey Road's sets animate those values: `color_BW_shift.anim`, `color_Blue_shift01.anim`, `color_Bulldog_shift.anim`. That's how Come Together's studio goes gray. What's saved in the file for those is only the last frame someone previewed, so the importer ignores it. Playing these animations isn't done yet.
