# How Ringo's drumming works

The rules are in `config/midi_parsers.dta`. Notes are on the `RINGO` track.

| Limb | Notes |
|---|---|
| Right hand | 27 snare, 31 hi-hat, 36/37 left crash, 38/39 right crash, 42 ride, 47 left tom, 49 right tom, 51 floor tom |
| Left hand | 26 snare, 30 hi-hat, 34/35 left crash, 46 left tom, 48 right tom, 50 floor tom |
| Both hands | 40 right cymbal grab, 41 left cymbal grab |
| Right foot | 23 big kick, 24 kick |
| Left foot | 25 opens the hi-hat |

## Big hit or small hit?
It goes by the **space between notes**, never by velocity:

- Big: 0.75 s free on both sides
- Normal: 0.37 s
- Tap: 0.22 s
- Closer than that: he hovers

Repeated hi-hat notes use a figure-8 motion.

## Cymbal grabs
They only happen on notes 40 and 41. The right stick hits and the left hand grabs, for both cymbals. Girl has 16 of them.

Kits have cymbals in different places, so the game steers the stick tips onto each kit's own targets. The importer does that too, then slides the hand until the fingers rest on the rim.
