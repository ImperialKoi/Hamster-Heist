# Tasks

Status: `[ ]` todo, `[~]` in progress, `[x]` done and verified. Order = priority.

## Phase 0-2: Setup, design, engine
- [x] Tools (Blender, Zig), local git, `docs/DESIGN.md`, `docs/STYLE.md`
- [x] Physics, rules, 8 stages, 8 maps, scripted bots, test suite
- [x] Same game bit for bit on Windows, in the browser (`tests/test_wasm.py`) and on the Pi binary in an ARM emulator (`tests/test_arm.py`)

## Phase 3: AI (`trainer/`)
- [x] Trainer: PPO self-play, lesson plan, league, records, replays, resuming; saves a brain at every clear step in strength; learning rate falls in long runs
- [x] Test runs t1 (Elo 1257 after 0.7 h) and t3 (Elo 1379 after 1.5 h, fills the whole pantry alone in 74 % of tries)
- [x] `hamster rate` / `solo` (`trainer/arena.c`), `publish.py runs/NAME`: rivals, ghosts, school career, replays -> `web/ai/`, `web/replays/`
- [~] Running since 2026-12-28 10:10, 45 min each: `runs/t4` (fresh, new trainer: many snapshots for the ladder) and `runs/xa xb xc` (t3 continued with
      lr 1e-3 / 4e-4 / 4e-4 + less entropy bonus). Compare them with `build/arena.exe rate`, set the best settings as default, delete xa xb xc
- [ ] Publish the shipped AI: `PY publish.py runs/t3 runs/t4 --force` (the present one in `web/ai` is only a placeholder from a quick trial)

## Phase 4: Art (`art/`, guide: `art/README.md`)
- [x] Hamster, all 40 props, sky, floor; full-quality light for all 8 maps (45 min for all; re-bake a map after any change to its props)
- [x] Portraits of rivals and of you in every outfit (`PY tests/portraits.py`)
- [ ] `docs/title.jpg` for the README

## Phase 5: Browser game (`web/`, contracts: `docs/CLIENT.md`)
- [x] Everything connected: duel ladder, lessons with ghosts, watch it learn, replay theatre, watch the match just played, wardrobe, settings, help, lab
- [x] `tests/test_game.py` (48 checks, plays like a person), `test_sound.py`, `test_lab.py`, `shots_ui.py`
- [ ] Update `docs/CLIENT.md` (wardrobe, exact replays, icons are drawn)

## Phase 6: Ship
- [x] `package.py`, `pi/`, `kaggle/`, README, `Play.bat`; `tests/test_package.py` runs the Pi scripts with a pretend trainer
- [ ] All engine tests again, performance at 2560x1600, final review, long test
- [ ] Ideas if there is time: something for the small boards to stand on (they float over the dark floor)
