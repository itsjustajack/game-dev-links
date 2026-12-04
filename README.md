# Creative Helper

A calm, offline Android helper for worldbuilding and creative writing. One question, one idea, one step at a time.

- **No AI, no cloud, no servers, no APIs.** Ideas are built on the phone from small built-in parts.
- **Home:** a fast line ("Got an idea? Type it here." saves straight to Maybe), then five big buttons: World, Person, Magic, Story, Thing.
- **Names:** never a list. A person or a place gets ONE name at a time, with how to say it, and a check that it does not clash with a name you already kept.
- **Thing:** one special object, one owner, one thing it does, one cost, and the reason it only works for that owner.
- **Magic:** 4 steps in order (can do, cannot do, costs, goes wrong). A new power starts only after the last one is finished.
- **Story:** 3 beats (starts, turns, ends).
- **My Book:** your Canon card on top, then Kept and Maybe. Saves by itself.
- **Add a repo:** paste a public GitHub link and tap Add. The app clones it on the phone with JGit, keeps only text files (.md, .txt, .json, .yaml, .yml, under 1 MB), and learns short lines from them. Nothing from a repo is ever run. The first repo you add wins when two disagree.

## Where the built-in ideas come from

The built-in parts follow the craft rules of
[story-skills](https://github.com/danjdewhurst/story-skills) (place, character, artifact and system templates, naming and name-clash rules),
[claude-creative-writing](https://github.com/cjdavis62/claude-creative-writing) (cause, consequence, tension) and the
Brandon Sanderson craft lens in [great-author-lens](https://github.com/danlinyu/great-author-lens) (limits beat powers, clear costs, a way to fail, promise and payoff).
They are written fresh, not copied.

## Build

`./gradlew assembleDebug` (needs the Android SDK). GitHub Actions builds the APK and runs the Maestro test in `.maestro/flow.yaml` on an emulator for every push.
