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
