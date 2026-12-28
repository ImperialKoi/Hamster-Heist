# Tasks

Status: `[ ]` todo, `[~]` in progress, `[x]` done and verified. Order = priority.

## Phase 0-2: Setup, design, engine
- [x] Tools (Blender, Zig), local git, `docs/DESIGN.md`, `docs/STYLE.md`
- [x] Physics, rules, 8 stages, 8 maps, scripted bots, test suite
- [x] Same game bit for bit on Windows, in the browser (`tests/test_wasm.py`) and on the Pi binary in an ARM emulator (`tests/test_arm.py`)

## Phase 3: AI (`trainer/`)
- [x] Trainer: PPO self-play, lesson plan, league, records, replays, resuming (tested in `runs/t1`: all 8 stages, 60 % against bots, Elo 1260 after 45 min)
- [~] Test run `runs/t3` (log `tmp/t3.log`) with better lesson plan + exploration floor. Compare with t1; does "alone" (whole list with nobody in the way) rise?
- [ ] `hamster ladder`: pick 8 snapshots about 150 Elo apart -> `web/ai/ladder.json`; ghosts per stage -> `web/ai/medals.json`, `web/replays/`
- [ ] First strong AI for the shipped game

## Phase 4: Art (`art/`, guide: `art/README.md`)
- [x] Hamster; prop pipeline (procedural materials baked to textures); light baking per map (`PY art/bake_maps.py [map] [--fast]`)
- [~] Workflow "model-the-props" (4 modellers): boards, things, room, cast. Script: see PROGRESS.md
- [ ] Check every preview in `art/build/preview/`, build `book_atlas` (`art/props/books.py`), fix weak ones, bake all 8 maps in full quality
- [ ] Icons (`web/assets/icons`) and portraits (`web/assets/portraits`)

## Phase 5: Browser game (`web/`, contracts: `docs/CLIENT.md`)
- [x] `engine.js`: engine bridge, brains, matches, replays (`tests/test_client.py`)
- [~] `stage3d.js`, `actors.js`, `fx.js`, `input.js`, `main.js` (lead)
- [~] Workflow "client-parts" (4 agents): sound, paper interface (hud, screens), training lab, Pi/Kaggle package + README + docs/REPLAYS.md
- [ ] Put together: duel ladder, stages with ghosts, watch it learn, replay theatre

## Phase 6: Ship
- [ ] All tests, performance, long test, final review of the finished game, README check
