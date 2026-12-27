# Tasks

Status: `[ ]` todo, `[~]` in progress, `[x]` done and verified. Order = priority.

## Phase 0: Setup
- [x] Survey machine, ask the user questions
- [x] Download Blender 5.2.6 + Zig 0.17.1 into `tools/` (portable, checksums verified)
- [x] Local git repo, .gitignore

## Phase 1: Design
- [x] `docs/DESIGN.md` v1 (shopping list: seeds, berries, walnuts), `docs/STYLE.md` ("Handmade Midnight")
- [~] Critique workflow: fun review done and folded in. RL, art and engine reviews were stopped unfinished at the usage limit (see PROGRESS.md)

## Phase 2: Engine (`engine/`, `maps/`)
- [x] Physics, rules, 8 stages, 8 maps, scripted bots
- [x] Test suite: rules, exact left/right symmetry, exploits, cat fairness, fuzz (`tests/test_engine.py`)
- [x] WebAssembly build (`engine/wasm.c`), bit-identical to Windows in 48 whole matches (`tests/test_wasm.py`)
- [ ] Same check for ARM (built, never run). `hamster check` must compare with an expected id, so the user can run it on the Pi

## Phase 3: AI (`trainer/`)
- [x] Network, PPO gradients, Adam in C, verified against PyTorch
- [x] Observations (`engine/obs.c`): own state current, rival and cat 2 decisions late (`tests/test_obs.py`)
- [~] Trainer (`trainer/train.c`): runs, masters stage 1, writes replays, brains, log, status, checkpoint. Not tested yet: resuming, stages 3-8, league
- [ ] **NEXT: read `tmp/t1.log`** (how far did the 21-minute test run get?), then test resuming and the duel stages
- [ ] Test runs on this PC, tuning, a first strong AI
- [ ] Pi 5 package (one command, resumes by itself), Kaggle notebook

## Phase 4: Art (Blender, `art/`)
- [x] Hamster (sculpt, fur shells, stuffed-cheeks morph)
- [ ] Prop pipeline (procedural materials -> baked textures) + first props as the quality bar
- [ ] All props of `maps/models.json`, seeds, berry, walnut, cat paw, capsule ball, room and window
- [ ] Baked light per map (lamp mask, lamp bounce, window light)

## Phase 5: Browser game (`web/`)
- [ ] Play loop (WASM), camera, input, scoreboard
- [ ] Duel, campaign with ghosts, replay theatre, training lab
- [ ] Sound, music, feedback effects, menus, tutorial prompts

## Phase 6: Ship
- [ ] README, packaging, long test, final review
