# Camera shots

## The cut list
A song's milo holds a `P9Director` animation with a `shot` track: a time (30 fps frames) and a **category**, not a named shot.

- `J_NEAR`, `GJPR_FAR`, `G_CLOSEUP_HAND`: who is in it (George, John, Paul, Ringo) and how close
- `dc_...`: special shots, such as `dc_gjpr_walkplay`

Nowhere Man has 53 cuts.

## Picking a shot
Each set's milo holds many `BandCamShot` objects per category. The game picks one that fits, so it differs every time. A shot fits when its flags match:

| Flag | Values |
|---|---|
| Mic setup | bits 1 to 1024, same order as in [venues](venues-and-sets.md) |
| Facing | Left 4096, Right 8192, Center 16384, Behind 32768 |
| Dreamscape style | Slow 65536, Fast 131072, Psych 262144 (the song's `DreamscapeCamera`) |

The rules are in `world/world_objects.dta` and `band_macros.dta`. The importer adds two of its own: don't repeat recent shots, and prefer a new facing.

## What a shot holds (BandCamShot rev 27, CamShot rev 42)
- **Keyframes:** hold time, blend time, ease, vertical field of view (radians), transform (cameras look along +Y), screen offset, targets, focus target, parent, shake, zoom
- **Targets:** the camera turns so the target lands on the screen offset (+x right, +y up)
- **Path:** an optional `TransAnim` the camera flies along, used by circling shots
- **Hide list:** Beatles hidden during the shot
- **Per Beatle:** a teleport switch and spot, an animation group, and an optional lighting swap (such as `george_silhouette.env`). If teleport is off, the saved spot is an editor leftover.

## Greenscreen scenes
The backdrop is drawn from its own camera and put behind the band, so it always fills the frame. In Blender it hangs on an empty that follows the active shot.
