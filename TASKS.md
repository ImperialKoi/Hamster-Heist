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
- [x] Learning settings compared (0.75 h each, continued from t3): lr 1e-3 = no progress, 4e-4 = +50 points, 4e-4 with less entropy bonus = +65.
      Defaults now fall by themselves with the number of decisions (`calmer()` in train.c)
- [~] Running since 10:54, 0.75 h: `runs/y0` (as before) against `runs/y1` (`--variety 0.7`: sparring partners with random characters). Then:
      `build/arena.exe rate` with bot:mix, bot:raider, both `latest.brain` -> keep the better default
- [ ] Publish the shipped AI: `PY publish.py runs/t3 runs/t4 runs/<winner> --force` (in `web/ai` is a quick trial version, good but with few candidates)
- [ ] A last run from zero with the final trainer (10-15 min, `runs/t5`): exactly what the Pi will do. All lessons must be passed
- [ ] Delete throwaway runs (xa xb xc x3 y0 y1 t1), keep t3, t4 and what was published

## Phase 4: Art (`art/`, guide: `art/README.md`)
- [x] Hamster, all 40 props, sky, floor; full-quality light for all 8 maps (45 min for all; re-bake a map after any change to its props)
- [x] Portraits of rivals and of you in every outfit (`PY tests/portraits.py`)
- [x] `docs/title.jpg` for the README (`PY tests/title.py`); stool and posts below the small boards (light for board, coasters, tray, nutball, tin is being baked)

## Phase 5: Browser game (`web/`, contracts: `docs/CLIENT.md`)
- [x] Everything connected: duel ladder, lessons with ghosts, watch it learn, replay theatre, watch the match just played, wardrobe, settings, help, lab
- [x] `tests/test_game.py` (48 checks, plays like a person), `test_sound.py`, `test_lab.py`, `shots_ui.py`
- [x] Full screen, saving own matches, `docs/CLIENT.md`

## Phase 6: Ship
- [x] `package.py`, `pi/`, `kaggle/`, README, `Play.bat`; `tests/test_package.py` runs the Pi scripts with a pretend trainer
- [x] 2560x1600: 60-75 fps while the processor is fully busy; no stalls (warm-up + dress rehearsal)
- [ ] All engine tests again, rebuild everything, `PY package.py`, `tests/test_package.py`, `tests/test_arm.py`
