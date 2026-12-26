# How the guitar hands work

The rules are in `config/midi_parsers.dta`, and the hand shapes are in `char/rigging/gen/guitar_rh` and `guitar_lh`.

## Where the hand goes
Notes 41 to 57 are frets 1 to 17. They slide a target along the neck, and the hand follows with IK.

## What shape it makes
| Notes | Shape |
|---|---|
| 96 to 99 | single strings, low to high |
| 60, 62, 64, 67, 69 | open C, D, E, G, A |
| 84, 85, 86, 92 | E-shape barre: major, minor, sus6, 7 |
| 87, 88, 89, 93, 115 | A-shape barre: major, minor, sus4, 7, sus6 |
| 90 / 91 | hand open / all fingers flat |
| 94 / 95 | string bends |

Other notes pick the version of that shape:

- 100 to 107: index, middle, ring, pinky (the odd note adds vibrato)
- 75 minor, 76 major, 77 sus4, 81 sus6, 82 seven

## Strumming
108/109 pick down and up, 110/111 strum down and up, 112 to 114 thumb, index and middle finger picking.
