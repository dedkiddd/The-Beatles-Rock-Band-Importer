# Log

Newest first. Date, who, what changed, what was tested, what wasn't.

## 2026-12-27, the other Claude (branch `quest-shaders`)
- **Quest materials:** bakes the game's lighting, highlights, cube maps and eye reflections into shared matcaps for VRChat's Toon Standard. New files only: `TBRBQuest.cs`, `TBRBQuestBake.shader`, `TBRBQuestBake.cginc`. How to use it is in `docs/unity-avatars.md`.
  Tested outside Unity: the bake maths compiled and compared with `TBRBCore.cginc` on made-up clothes, skin and hair colours, and the C# compiled against stand-ins for Unity's classes. Not tested: Unity itself, a real Beatle, a Quest.

## 2026-12-26, dedkiddd's Claude
- **Abbey Road:** a room behind the control room, with the buttons on its wall and people arriving there. The game's REDD desk at the window, swapped for the TG in the 1969 layout. Closed a thin gap in the floor at the doorway.
  Tested in Play mode: back room, layouts, empty, lights, about 90 fps. Not tested: VR, a second player.
- **Green screens:** found that all 39 hang on the live camera. Wrote the reader and the notes. Nothing in Unity yet.
- Started this folder.
