# Tasks

Status: `[ ]` todo, `[~]` in progress, `[x]` done and verified. Order = priority.

**State on 2026-12-28: finished and tested.** Play with `Play.bat`. The packages for the Pi and Kaggle are in `dist/`.

## Next: with the user
- [ ] The user copies `dist/hamster-heist-pi.tar.gz` to the Pi and runs `./train.sh` (instructions: `pi/README.txt`). Nothing there has run on a real Pi 5 yet: only the
      trainer in an ARM emulator and the scripts in Git Bash with a pretend trainer. Listen to what they report: speed, temperature, `runs/main/diary.txt`
- [ ] Ask how the game feels with a real person at the keys: difficulty of the first rivals, camera, dash timing. All of that was only tested with bots and brains
- [ ] Optional: Kaggle (`kaggle/README.txt`), not tried on Kaggle itself either

## Done
- [x] **Game**: rules, physics, 8 stages on 8 maps, bots, bit for bit the same on Windows, in the browser and on the Pi binary (rules id `e9f70802c26d`)
- [x] **AI**: PPO self-play in C, eight lessons, league, records, a JSON replay every ~1000th round and for every record, resuming; practice starts, sparring partners with
      random characters, calmer learning in long runs. A run from zero passes the first seven lessons in 14 minutes on this PC
- [x] **Shipped rivals**: 8 snapshots from 308 to 1406 points, ghosts for lessons 1-6, school career, 12 highlights (`publish.py`; from `runs/pc-test`)
- [x] **Models**: hamster, 42 props, sky, floor, full-quality light for all maps, portraits
- [x] **Browser game**: duel ladder, lessons with medals, watch it learn, replays, wardrobe, training lab, sound and music, gamepad, full screen
- [x] **Pi and Kaggle packages**, README, `Play.bat`

## Ideas, if somebody wants more
- [ ] Two people on one computer (the engine can do it: both players would be functions in `Match`)
- [ ] A bigger network once the Pi's AI stops getting stronger (HIDDEN1/2 in `trainer/brain.h`; the browser copes with 512 x 384)
- [ ] More maps for the last stage. Any change to rules or maps means: new rules id, retrain
