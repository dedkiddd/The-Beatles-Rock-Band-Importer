# Body moves

How the game moves a Beatle's body while he plays, and what the importer does with it. Hands, frets, drums and faces are separate.

**Where a move comes from**, in this order:

1. **A name the song picks** (`hist_clip_<member>` in the song's director track). First looked up in the song's own clips (`char/<member>/song/gen/<SongClips>`), then as a group in his normal sets (`char/<member>/body/gen`): `song_dlc_singplay_norm_03`, `keys_stand_lh_rest_rh_qtr`. Most DLC works like that, and so do parts of songs on the disc (Come Together's and Hey Bulldog's piano).
2. **A mood** (`body_<member>`: play, play_mellow, idle...), which picks from the set for his instrument, the song's tempo and the era.

**Speed.** The header of a clip has its first beat, last beat, beats per second, play flags and blend length in beats.

- Flag `0x200`: real time. Idles and filmed mocap.
- Without it: on the song's beat, one beat of the clip per beat of the song's tempo map. Never doubled or halved, also when a song is charted at half time. A move recorded at 141 BPM runs at 62% in an 87 BPM song.
- `0x1000`, `0x2000`, `0x4000`: starts at the same spot within 1, 2 or 4 beats as the song is at.

**From one to the next.** A clip lists, for every other clip in its set, pairs of beats: leave here, come in there. The importer takes the last one before the end, blends for as long as the clip says, and keeps going until the song picks something else.

Checked with the game: in Lovely Rita, Paul's head goes down once a beat (1.45 times a second), on the beat. His hips in the importer follow the video at 0.84 to 0.94 (1 = the same) in three steady shots. In I Feel Fine, Ringo sways at the plain tempo of the chart, and John's verse is 36.9 beats long in a slot of 36.9.

Not settled: which round of a looping move the game is in at a given second, and the stick clips (still at the speed they were recorded, lined up on their hit).
