# Read this first

This repo ports *The Beatles: Rock Band* to Blender, Garry's Mod and Unity / VRChat. Two people work on it, each with their own Claude. The `context/` folder is what both Claudes share.

Before you start: `git pull`, then read

1. `context/STATUS.md`: what's done, what's next, who is on what
2. `context/RULES.md`: how the owner wants things
3. `context/GOTCHAS.md`: mistakes already made, so you don't repeat them

Then only what your task needs:

| Task | Read |
|---|---|
| VRChat worlds | `docs/unity-worlds.md`, `context/UNITY.md` |
| Green screens | `context/GREEN-SCREENS.md` |
| Buttons, panels | `context/BUTTONS.md` |
| Avatars | `docs/unity-avatars.md`, `context/GAME-FILES.md` |
| Blender importer | the rest of `docs/`, `context/GAME-FILES.md` |
| Garry's Mod | `docs/garrys-mod.md`, `context/GAME-FILES.md` |

When you finish something: update `STATUS.md`, add an entry to `context/LOG.md`, and push it with your code.

**This repo is public. Never commit game files, textures, models, audio or anything private.**
