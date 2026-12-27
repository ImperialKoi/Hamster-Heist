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
