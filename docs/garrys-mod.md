# Garry's Mod export

- **Units:** the game is in inches, so models come out the right size in Source.
- **Skeleton:** the game's bones are matched to Valve's `ValveBiped` names. TBRB arms and torsos are shorter than HL2's, so the "proportion trick" keeps the Beatles' own shape during normal animations.
- **Faces:** the game moves faces with bones. The exporter samples each mouth and eye shape and saves it as a flex.
- **Outfits:** bodygroups, with hair, facial hair, glasses and headphones separate. Source allows 64 materials per model, so each Beatle is split into early and late models.
- **Hair:** jigglebones.
- **Emotes:** ActMod animations are made for HL2's skeleton. While one plays, a client script resizes the whole body evenly and puts the hips where the emote expects. Stretching each bone to HL2 lengths was tried first and looked wrong. The Beatles' arms are shorter, so elbows and knees then bend until the hands and feet reach the emote's spots.
- **Long songs:** split into parts that play one after the other.
