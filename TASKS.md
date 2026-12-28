# Tasks

Status: `[ ]` todo, `[~]` in progress, `[x]` done and verified. Order = priority.

## Phase 0-2: Setup, design, engine
- [x] Tools (Blender, Zig), local git, `docs/DESIGN.md`, `docs/STYLE.md`
- [x] Physics, rules, 8 stages, 8 maps, scripted bots, test suite
- [x] Same game bit for bit on Windows, in the browser (`tests/test_wasm.py`) and on the Pi binary in an ARM emulator (`tests/test_arm.py`)

## Phase 3: AI (`trainer/`)
- [x] Trainer: PPO self-play, lesson plan, league, records, replays, resuming
- [x] Test runs t1 (Elo 1257 after 0.7 h) and t3 (Elo 1379 after 1.5 h, fills the whole pantry alone in 74 % of tries): the new lesson plan is much better
- [x] `hamster rate` / `hamster solo` (`trainer/arena.c`), `publish.py runs/NAME`: rivals, ghosts, school career, replays -> `web/ai/`, `web/replays/`
- [ ] Trainer: save a brain whenever it got clearly stronger (the ladder has a hole between "knows only seeds" and "plays the whole game"); `BRAIN@HEAT` in `rate`
- [ ] First strong AI for the shipped game: publish the best run

## Phase 4: Art (`art/`, guide: `art/README.md`)
- [x] Hamster; prop pipeline; light baking per map (`PY art/bake_maps.py [map] [--fast]`); all props modelled
- [ ] Check every preview in `art/build/preview/`, fix weak ones, bake all 8 maps in full quality (only quick bakes so far; re-bake after any change to a prop!)
- [ ] Icons (`web/assets/icons`) and portraits (`web/assets/portraits`)

## Phase 5: Browser game (`web/`, contracts: `docs/CLIENT.md`)
- [x] `engine.js`: engine bridge, brains, matches, replays (`tests/test_client.py`)
- [x] `stage3d.js`, `actors.js`, `fx.js`, `input.js`; `main.js` written and tested with stand-ins (`web/dev/play.html`)
- The helper agents were stopped by the usage limit (2026-12-27 21:12); the lead finishes their parts:
  - [ ] `hud.js` + `ui.css` written, check; `screens.js` still missing
  - [ ] `sound.js` written, was being reworked (`tmp/sound/clips_new.js`), check
  - [ ] Training lab (`lab.html`, `js/lab.js`, `css/lab.css`, `tests/test_lab.py`) nearly done: narrow layouts, check
  - [ ] `package.py`, `pi/`, `kaggle/`, `docs/REPLAYS.md` written, check; `README.md` and `tests/test_package.py` missing
- [ ] Put together: duel ladder, stages with ghosts, watch it learn, replay theatre, "watch the match I just played"

## Phase 6: Ship
- [ ] All tests, performance, long test, final review of the finished game, README check
