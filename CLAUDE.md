# ai-game: working notes for Claude

**Read order when resuming (the user hits 5-hour limits, so sessions get cut off):**
1. This file (rules, layout, commands, gotchas)
2. `TASKS.md` (what is done / in progress / next)
3. The last few entries of `PROGRESS.md` (what happened, decisions, open problems)
4. `docs/DESIGN.md` (the game + AI spec) when touching gameplay, observations or training

Update `TASKS.md` and `PROGRESS.md` *as you go*, not at the end. Commit locally after every working step.

## What the user asked for
- A high quality, fun 3D game with a clear objective. Game choice is fully up to us.
- An AI trained on it in separate stages: different maps, simpler objectives first, the final game last.
- Final training runs on **their Raspberry Pi 5**, for as long as needed. This PC is for tests only.
  They also have **Kaggle, ~40 free hours/week**, usable as a booster.
- Save every ~1000th training round, plus rounds that did particularly well, as **JSON** files that can be played back later.
- Later, human players try to beat the AI, in a **browser on a computer**.
- All 3D models well made (Blender).
- **One set theme for everything**: models, UI, text, sound (added by the user mid-session 1). Ours: "Handmade Midnight",
  see `docs/STYLE.md`. Check every new asset or screen against it.
- **The objective must have several parts, and there must be more to the game than one thing** (also added mid-session 1).
  Ours: fill your pantry before sunrise = 12 seeds (forage) + 3 berries (climb) + 1 walnut (push it home), plus ramming,
  raiding the rival's pantry and the cat. See `docs/DESIGN.md`.

## Hard rules from the user
- **Any download > 50 MB, or anything that changes the computer outside this folder: stop and ask first.**
  - Approved 2026-12-27: Blender 5.2 LTS portable zip (405 MB), Zig 0.17.1 zip (100 MB), both into `tools/`.
- Keep everything inside this folder. No installers, no PATH/registry edits, no global `pip install`.
- Nothing gets pushed or uploaded anywhere. Git is local only.

## Assumptions told to the user (not objected to)
- One "training round" = one full match/episode.
- The user copies a folder to the Pi and starts it with one command. We have no access to the Pi.

## This machine
- Windows 11, Ryzen 9 7940H (8c/16t), 39 GB RAM, Radeon 780M iGPU, 2560x1600@144. No NVIDIA/CUDA.
- `python` on PATH is the Microsoft Store stub. Real one: `C:\Users\ziwei\AppData\Local\Programs\Python\Python312\python.exe` (3.12.4; has numpy 1.26, torch 2.3.1 CPU, PIL, matplotlib, scipy).
- No node, no gcc/MSVC, no WSL. Chrome and Edge are installed (used headless for screenshots).

## Layout and commands (PY = the real Python above)
- `engine/` game rules, physics, bots, observations, WASM entry (C) | `maps/*.json` -> `PY maps/build_maps.py` -> `engine/maps_data.h`
- `trainer/` AI training (C), `trainer/arena.c` = `hamster rate` / `solo` | `art/` Blender scripts | `web/` browser game | `docs/` design and style | `tests/`
- `pi/`, `kaggle/` start scripts and instructions -> `PY package.py` -> `dist/` | `Play.bat` starts the game for the user
- Build: `PY build.py [win pi5 kaggle web test arena]` (`arena.exe` = the same program under another name, for use while a training keeps `hamster.exe` busy)
- Train: `build/hamster.exe train --run runs/NAME --threads 8 --hours 0.5` (continues an existing run). Leave cores free for other work.
- Put a training into the game: `PY publish.py runs/NAME [runs/OTHER ...] [--force]` -> `web/ai/`, `web/replays/` (rivals, ghosts, race, highlights)
- Art: `bash art/bl.sh art/make_props.py -- NAME` builds one prop, preview in `art/build/preview/`; `PY art/bake_maps.py [map] [--fast]` bakes the light of a map
  (needed after any change to one of its props, full quality 1-10 min each); `PY tests/portraits.py` renders the portraits. Guide: `art/README.md`
- Browser: `PY serve.py`; module contracts and flow in `docs/CLIENT.md`

### Tests (run independent ones at the same time)
| Command | What |
|---|---|
| `PY tests/test_engine.py`, `test_obs.py`, `test_learn.py`, `test_wasm.py`, `test_arm.py` | rules, observations, gradients, browser = Windows = Pi bit for bit |
| `PY tests/fairness.py`, `bot_stats.py` | no side is favoured; pace of a match |
| `PY tests/test_game.py [menus duel lessons replays mash soak pad]` | plays the finished game like a person, 1-2 min |
| `PY tests/test_sound.py`, `test_lab.py`, `test_package.py [--no-build]`, `test_client.py runs/NAME` | sound, lab page, packages and Pi scripts, replays of a run |
| `PY tests/perf.py [2560x1600]`, `shots_ui.py [names]`, `look.py OUT.png PAGE --js ...` | smoothness, pictures of menus, pictures of anything |
| `PY tests/habits.py runs/NAME 8 self` | what does the AI do? |
- Any change to rules or maps: rebuild `test` and `web`, run all tests, retrain (the rules id changes, old brains and replays no longer fit).
- Rules id now: `e9f70802c26d`.
