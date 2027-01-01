# Green Day: Rock Band songs in Blender

**File > Import > Green Day: Rock Band Song (.mid)**, or the button in the TBRB tab. Pick `songs/<song>/<song>.mid` in your extracted Xbox 360 files.

You get Billie Joe, Mike and Tre in the song's own outfits, playing the whole song, with:
- **their bodies, fingers and sticks** from the game's filmed performance, one clip per person per song
- **faces:** Billie Joe's singing, and the song's extra faces, brows and eyelids for all three
- **instruments** the song uses, and drums that move when they're hit
- **the song's own camera cuts** on one camera, with a marker on each. That includes the three handheld cameras that were filmed with the band
- **sound:** a folder of separate tracks (any name that starts like the song, each track on its own strip), or one file named like the song. Separate tracks get lined up with the notes by themselves

Leave people out with the three name buttons. Cuts that only show somebody who isn't there go to a matching shot of somebody who is.

Encrypted `.mogg` files aren't read. Bring the sound as `.ogg`, `.wav`, `.mp3` or `.flac`.

## Not there yet
- The stage, its lights, screens and post effects
- Dookie's and 21st Century Breakdown's stages have no measured spot for the band, so the cameras fixed to those stages miss there. Cameras that follow a person are right
- The mic only comes off its stand in the game's own clips where the stand comes along
- Lipsync for Mike's and Tre's backing vocals

## How it works
See the top of `tbrb_clip_importer/greenday.py`.
