# Green Day: Rock Band songs in Blender

**File > Import > Green Day: Rock Band Song (.mid)**, or the button in the TBRB tab. Pick `songs/<song>/<song>.mid` in your extracted Xbox 360 files.

You get Billie Joe, Mike and Tre in the song's own outfits, playing the whole song, with:
- **their bodies, fingers and sticks** from the game's filmed performance, one clip per person per song
- **faces:** the singing, on Mike and Tre too where they sing along, and the song's basic faces, brows and eyelids in between
- **instruments** the song uses, and drums that move when they're hit
- **the song's own camera cuts** on one camera, with a marker on each. That includes the three handheld cameras that were filmed with the band
- **sound:** a folder of separate tracks (any name that starts like the song, each track on its own strip), or one file named like the song. Separate tracks get lined up with the notes by themselves

- **the stage and its light show**, see below

Leave people out with the three name buttons. Cuts that only show somebody who isn't there go to a matching shot of somebody who is.

Encrypted `.mogg` files aren't read. Bring the sound as `.ogg`, `.wav`, `.mp3` or `.flac`.

## Stage and lights
The **Stage** list in the import window:
- **Stage and lights:** the song's venue (Dookie warehouse, Milton Keynes, Fox Theater) with its props
- **Just the band and the lights:** no map. The band, their mics and instruments, and the venue's beams and changing lights on black. Much lighter
- **Nothing:** only the band

The lights do what they do in the game: each look (colours, strength, aim) goes on at the song's own moment and steps or fades on the beat, strobes included. **Fast songs flash a lot.**

**Picture effects** adds the song's contrast, colour grades and film looks in the compositor (Blender 5).

See it with the viewport on **Rendered** (Eevee). In Solid view the lights don't show, on purpose: that's the one to scrub in.

## Not there yet
- The crowd, the screens, American Idiot's light-up sign, flames and fireworks
- Smear and colour fringes of some picture effects
- Some close-ups frame people a bit differently than the game
- The mic only comes off its stand in the game's own clips where the stand comes along

## How it works
See the top of `tbrb_clip_importer/greenday.py`, and `greenday_lights.py` for the stage and lights.
