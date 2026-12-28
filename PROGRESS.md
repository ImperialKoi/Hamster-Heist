# Progress log

Newest entry at the bottom. Each entry: what was done, what was decided and why, what is still open.

## 2026-12-27 (session 1)

### Setup
- Surveyed the machine (see CLAUDE.md). Folder was empty, not a git repo.
- Asked the user four questions. Answers: both big downloads approved; **Pi 5**; trains **as long as needed**, plus
  **Kaggle ~40 h/week**; players use a **computer browser**.
- Started downloads: Blender 5.2.6 LTS, Zig 0.17.1. Release notes confirm `zig cc` is still included (Clang 22.1.8).

### Key technical decision: one engine in C, compiled three ways
The game simulation is plain C, compiled by `zig cc` to
1. a Windows exe (testing here), 2. static Linux binaries (Pi 5 aarch64, Kaggle x86_64), 3. WebAssembly (the browser game).
Why: the AI trains on *exactly* the game people play, there is no second implementation to drift, and C is far faster on a
Pi than Python/PyTorch. Replays only need seed + inputs because the simulation is deterministic across all three.

### Tools and first experiments (all worked)
- Blender 5.2.6 and Zig 0.17.1 unpacked in `tools/`, checksums verified. One C file compiles for Windows, Pi 5, Kaggle, WASM.
  Blender runs in portable mode (its config stays inside `tools/`). Cycles is CPU only on this machine.
- **Clang fuses multiply-adds by default** (`-ffp-contract=on`), which would make ARM physics differ from x86/WASM.
  The simulation must always be compiled with `-ffp-contract=off`; the network/learning code may use `fast`.
- `engine/nn.h` + `trainer/learn.c`: network, PPO gradients, Adam. `tests/test_learn.py` compares them with PyTorch:
  relative error < 1e-6 everywhere. 354k samples/s per PC thread (121-128-96-21 policy + 121-128-64-1 value).
- Hamster test: sculpting with signed distance functions in numpy (`art/sdf.py`, `art/hamster_shape.py`), then meshing.
  Looks very good. The "stuffed cheeks" shape is the same vertices projected onto a fatter sculpt, so it is a clean
  morph target. To refine: shorter legs, smaller ears, whiskers, fuzz.
- Design critique workflow (4 reviewers) running: fun, RL, art, engine. Findings go into docs/DESIGN.md v1.

### User feedback (mid-session 1), verbatim
> 1. make sure all design (3d models, ui, etc.) all follow a set theme (e.g. low poly, natural, cartoonish, anything you want)
> 2. make sure the game is fun to play (the objective has multiple parts, theres other parts of the game besides just the one thing)

Decisions:
- Theme "Handmade Midnight" -> docs/STYLE.md.
- v0 objective ("bank the most seeds") was one-note. New objective: **fill your pantry before sunrise**: 12 seeds, 3 berries,
  1 walnut. First to finish wins; at sunrise the fuller pantry wins. The golden peanut and the frenzy are dropped, the
  walnut (pushed like a football) and pantry raids replace them. More stages follow, one per skill.

### Engine v0 works
- `engine/sim.c` (rules, physics), `engine/solid.h` (collision), `engine/bots.c`, `maps/*.json` -> `maps/build_maps.py`.
- Ball physics verified: top speed, jump height 1.35, ramps, zero resting jitter.
- Plotting the engine's map tables found a bug (seeds on top of mugs): spots must be reachable *and* have a way home.
- three.js r188 removed PCFSoftShadowMap and all ambient-occlusion passes. Bake AO instead.
- QuadriFlow fails on tiny meshes with a misleading "not manifold" message; `art/make_hamster.py` remeshes at 100x.
- Fur = 18 shells in `web/js/hamster.js`, looks great in headless Chrome.

### Engine v1: the shopping list (rules rewritten twice in session 1)
- First version of the new rules, then the "fun" critic's report (it had simulated the design in Python). Adopted: dash wind-up, capped air
  speed, only dashes cause spills, cat strikes where you are heading, nest of the leader opens for raids, heaps with a visible shadow,
  mirrored drops, 256 steering directions, delayed view of rival and cat for the AI, measured opponent ladder, fixed camera as default.
- `tests/test_engine.py` found real bugs: the walnut favoured hamster 0 when both hit it on the same tick; the tin's lookup grid was off
  centre; mirrored angles differed in the last bit; dash + hop was 30 % faster than rolling; a taken berry perch passed its berry on to the
  left pot more often. All fixed; mirrored matches now stay mirrored exactly.
- List on the desk went from 12/3/1 to 20/5/2 because gumdrops made berries quick. Bot matches: 1:43-2:14, 2.5-4.2 lead changes.
- Engine speed: ~1.7M ticks/s on one PC core (= 28,000 times real time).

### Trainer and browser engine (end of session 1, stopped by the usage limit)
- `trainer/`: thread pool, matches + rewards (`match.c`), PPO loop, lesson plan, league, records, checkpoints (`train.c`), JSON replays (`replay.c`,
  every replay is re-simulated before it is written). Networks 195-256-128-21 (policy) and 195-256-128-1 (value).
- First run `runs/t1`: Stage 1 (roll) mastered after 1452 rounds; Stage 2 (edges) mastered after 13270 rounds. Stage 2 looked stuck at 11 % (5 M decisions) and then clicked.
  The jump entropy falls to 0.01 early on, so watch whether jumping is learned where it is really needed (stages 2, 4). Fall-penalty data from the
  unfinished RL review is in `tmp/critic-rl/`.
- ~100k decisions/s on 8 threads, 86 % of it learning. Measured while the reviewers used 7 cores, so measure again before tuning.
- Test run `runs/t1` (log `tmp/t1.log`) was still going when the session ended; it stops by itself after 21 minutes. Throwaway, can be deleted.
- `build.py win` fails while a training run is using `build/hamster.exe`: stop the run first. The exe is older than the `engine/golden.c` split,
  so it still reports rules id 89261853f09b; after a rebuild it is e9f70802c26d. The rules themselves did not change.
- Reviews: only the "fun" one finished. The unfinished ones (RL, art, engine) looked at design v0. Transcripts:
  `~/.claude/projects/C--Users-ziwei-Downloads-ai-game/c2041ffe-14d1-4301-a738-cd089426430e/subagents/workflows/wf_1cbf1b34-6e9/`. Better to start
  new reviews of the current design than to resume that run.

## Session 2 (2026-12-27, evening)
- **Engine fix**: hamsters falling past the desk edge sank into the wall (they were outside the lookup grid). All solids are tested there now.
- **ARM verified**: the real Pi binary runs in an emulator (`tools/unicorn`) and plays bit-identically: rules id e9f70802c26d everywhere.
- **First whole training run** (`runs/t1`, 45 min on this PC): stages 1-7 mastered after 1,452 / 13,270 / 3,841 / 24,889 / 8,291 / 4,344 / 22,208 rounds,
  then the desk: 65 % against the bots, Elo 1260 at 400 M decisions. All replays play back exactly in the browser. Habits (`tests/habits.py`): stores ~26 seeds
  (raids back and forth), 3 of 5 berries, 0.3-0.8 of 2 walnuts, so matches always last the full 3 minutes. Hardly ever falls. Playing with less randomness
  does not make it stronger (`tests/heat.py`).
- **Changes to the lesson plan** because of that: practises the whole list with an idle rival until it works ("alone" in the log), a finished list pays more the
  earlier it comes, weak old stages are repeated most, 512 matches at a time and 8192 per batch.
- **Exploration floor**: run t2 forgot the jump button in the early stages (entropy 0.004) and got nowhere in stage 4. The bonus for randomness now rises while a
  button is used less than a floor (`learn()` in train.c). Run t3 tests it. This would have cost days on the Pi.
- **Art pipeline**: `art/README.md` is the guide. Two workflows run in parallel (their scripts are kept under
  `~/.claude/projects/C--Users-ziwei-Downloads-ai-game/c2041ffe-14d1-4301-a738-cd089426430e/workflows/scripts/`): "model-the-props" (run wf_952f2ba6-4b6)
  and "client-parts" (run wf_981d51db-33f). If a session ends while they run, check which files exist and continue from there.
- **Run t3** (1.5 h on this PC, 6 threads): stage 8 after 0.2 h, Elo 1379, whole list alone 74 %. Saved in `runs/t3`, can be continued (`HHSAVE2`).
- Main loop `web/js/main.js` works with stand-ins for the parts that were not there yet (`web/dev/play.html`, `tmp/play_test.py`): 144 fps while training ran.
- Light: the hidden window frame that shapes the moonbeam also blocked the lamp on small maps; the lamp of the windowsill stood outside the house. Fixed in
  `art/bake_map.py`, plus a dim room light from the player's side so that fronts are not black.

## Session 3 (2026-12-28)
- Both helper workflows had been cut off by the usage limit, nearly done. Not restarted (they would start cold and cost a lot): the lead finishes their parts.
- Everything is connected and playable. New since the plan: a **wardrobe** (beat a rival for the first time and win its hat or fur), exact recordings of your own
  matches, name tags in the race, arrows at the edge for the chase camera, `Play.bat`, `rivals.sh` on the Pi (its own AI moves into the game by itself).
- Found by testing: the web server refused connections on a busy machine (queue of 5, now 128); one impossible number could silence all sound for good (guarded);
  clumsiness ("heat") hardly weakens the AI because 12 decisions a second average out, so weak rivals must be younger brains.
- `python3` in Git Bash is the Store stub, and `flock` is missing: `tests/test_package.py` brings its own stand-ins for both.
- **Learning rate**: after 700 M decisions a rate of 1e-3 stood still, 4e-4 gained 50 points in 45 minutes. The Pi trains for weeks, so rate and randomness bonus now
  shrink with the square root of the decisions. The AI beats its own older versions far more clearly (92 %) than the scripted raider (62 %): it had become used to its own
  kind. Hence sparring partners with random characters and older versions that play less carefully (`variety`).
- **Stalls** of up to 1 s came from the browser preparing each kind of paper, mask and shadow the first time it is drawn, not from our code. Cure: `rehearse()` and `warmUp()`.
- **Reading the code found what tests had not**: rematch followed the rival, R twice left ghosts on the desk, a missing file left the cover closed. All tested now.
- Windows animation effects are off on this PC, so Chrome reports "reduced motion" and the game starts in its calm style. Test the lively one with
  `localStorage` settings `calm: false`.
- **Final comparison** (from t3's continuation, 45 min each): variety among sparring partners 1339 points and 76.6 % against the bots, without 1313 and 71.5 %. Default: on.
- **The run from zero got stuck in lesson 4** (climb): 25 % because it only ever fetched the two easy berries of four. `tmp/perch.py` counted which berries are taken.
  Cure: practice starts (`--scatter`, default 0.35). The stuck run continued with them clicked after 18 M decisions, two new runs needed 17 M and 29 M for that lesson.
  Lesson 2 also became much quicker (1,700-2,100 rounds instead of 3,600-13,000). Always check a run from zero after changing the trainer: the Pi will do exactly that.
- `runs/pc-test` = t3 + its continuations xc and y1 joined into one story (3 h, 487,447 rounds). The shipped rivals come from it and from t4.
- **Practice starts in duels** (`--scatter-duel`): tested from the same checkpoint, 16 minutes each: 1228 with, 1226 without, 50:50 against each other. No use, so off.
  Two runs with the same settings can differ by 50-100 points and by a factor of two in the time a lesson takes: never judge a change from one run each.
- A run from zero with the final trainer passes all seven lessons after 63-65 M decisions (14 minutes on this PC with 5 threads; estimated an hour or two on the Pi).

### Finished (2026-12-28)
All tests pass: `test_game.py` (61 checks), sound, lab, engine, observations, gradients, WASM = Windows = ARM, packages. 2560x1600: ~100 fps, 1080p: 144 fps, no stalls.
My test runs were deleted, `runs/pc-test` stays as an example (and as the source of the shipped rivals).
