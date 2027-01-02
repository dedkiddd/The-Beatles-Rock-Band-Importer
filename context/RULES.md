# Rules

From the owner (dedkiddd).

**The look**
- As close to the original game as possible. When in doubt, read the game's files and measure against screenshots. Don't guess.
- Xbox 360 look first, PS3 look as an option.
- New worlds are made from the game's files only, not from older fan versions.
- Buttons: the game's menu frames round a flat card, the current setting underlined in gold. No gradients, flowers, sparkles, beads or pills. That look is approved, so keep it. How to make them: [BUTTONS.md](BUTTONS.md).
- Wii models only where asked for (the Cavern Premier kit).

**Lag is the biggest worry**
- The test card is an RX 550 with 2 GB.
- No realtime Unity lights, no HDR, no Unity post-processing. Time every change.
- PC only for now. Quest comes way later, see `STATUS.md`.

**Working**
- Be honest. If an idea is bad, say so and say why. Ask when something is unclear.
- Say what was tested and what wasn't.
- Never overwrite someone's own scenes or edits. Builders replace only what they made.
- Push importer updates to the repo.
- Every add-on update gets its own version number and goes to the owner as a zip, `tbrb_clip_importer_<version>.zip`, in the main folder of his extracted Beatles files. He installs it himself. Don't change the add-on inside his Blender.
- Never commit game files or anything made from game art. The `TBRBPanel...png` pictures in the repo are the plain versions on purpose.
- The README says the project is AI made. Leave that in.

**Decided**
- No crowds in Blender scenes. Crowds in the VRChat worlds, yes.
- No drum sounds on the avatars.
- Never stretch bones to make an animation fit. Resize evenly.
- Roblox is parked: audio uploads are too hard.
- **Guitars on avatars:** every fretboard on the same level, one pivot in the middle of the body, the same for all, whatever the size of the body. Only how far up the neck starts may differ. Where it hangs on him does change with the instrument. The guitar moves to fit the bone, never the other way round. Want them somewhere else in the hand? Move all of them alike. His own old pack was made like that.
