# Hamster Heist: design (v0, before critique)

> Two toy hamsters in capsule balls fight over sunflower seeds on a kid's desk at night.
> Stuff your cheeks, get home, bank the loot. Get rammed and you spill it.
> **Objective: have more seeds in your nest than your rival when the 2:00 clock runs out.**

## 1. Why this game
| Need | How this meets it |
|---|---|
| Clear objective | One number: seeds banked. Visible as a growing pile in each nest. |
| Fun vs. an AI | Greed against safety. A big haul makes you slow and a target. One good ram flips the match. Not decided by aim or reflexes alone, which an AI would always win. |
| Really 3D | Momentum, ramps, jumps, book stacks, falling off the desk. |
| Trainable on a Pi 5 | Small state (two balls, ~20 seeds), cheap sphere physics, small network. |
| Natural curriculum | Roll -> don't fall -> bank -> dodge the cat -> fight -> full match. People learn it in the same order. |
| Well-made models | Everyday desk objects (books, mug, pencils, rulers) can be modelled really well from scripts. Only the hamster and the cat are organic, and both are rounded, toy-like shapes. |

## 2. Rules
Unit = one ball diameter (about 3.5 cm "in reality"), ball radius 0.5. z is up. Physics at 60 Hz.

**Rolling.** `dv/dt = a*dir - k*v` on the ground, a = 16, k = 1.78 (top speed 9 u/s, time constant 0.56 s). In the air: 35 % steering, almost no drag. Gravity 25.
**Jump.** 8 u/s up: 1.28 high, 0.64 s, 5.8 far at full speed. Clears pencils, single books, and a ramming rival.
**Dash.** +8 u/s in the steering direction, 0.3 s, 2.5 s cooldown. Doubles as attack, escape and gap crossing.
**Cheeks.** Touch a seed to stuff it. Capacity 12. Each seed: -3 % acceleration/top speed, +6 % mass.
**Nest.** Inside your own nest one seed is banked every 0.1 s. You can't be made to spill while inside it.
**Ram.** Being hit faster than 4 u/s spills a share of your seeds, growing with impact speed. Being dashed into spills at least half and stuns for 0.35 s. Spilled seeds scatter 1.5 to 4.5 units and can be picked up by anyone after 0.5 s.
**Falling off.** You lose everything you carried (it reappears around the desk) and respawn at home after 1.5 s.
**Golden peanut.** At 0:30, 1:00 and 1:30 on top of the centre book stack. Worth 5, weighs 5.
**The cat.** Watches whoever carries the most. Every 8 to 14 s a paw hovers over its target (1.2 s, tracking), locks (0.7 s, shadow fixed), slams (radius 1.8). Anyone under it spills everything and is stunned 0.8 s.
**Feeding frenzy.** Last 25 s: seeds drop much faster.
**Tie.** Play on for up to 30 s; the next banked seed wins.

## 3. Maps = curriculum = campaign
The AI learns in six stages. Each stage has its own map and adds exactly one idea. People play the same six as a campaign, against the AI's best saved run as a ghost (stages 1-4) or live (5-6).

| # | Map | New idea | Objective | Episode |
|---|---|---|---|---|
| 1 | Cutting Board (rimmed board, 16x10) | rolling, stopping | touch 8 seeds, one after another | <= 30 s |
| 2 | Coasters (islands joined by rulers, no walls, small gaps) | edges, jumping | collect 10 seeds, falls cost time | <= 45 s |
| 3 | Book Club (terraced books, ramps, nest) | carry weight, banking | bank as many as possible | 60 s |
| 4 | Windowsill (long, narrow) | the cat | bank as many as possible, don't get swatted | 60 s |
| 5 | Cookie Tin (small round lid, no walls) | the rival | outscore a rival | 60 s |
| 6 | **The Desk** (36x22) | everything | **the real game** | 120 s |

The Desk is mirror-symmetric in x (nests left and right, wall at the back, open edge at the front and sides). Player 2 sees a mirrored world, so one network plays both sides.

Maps live in `maps/*.json`, the single source of truth. A script turns them into C tables (collision), Blender reads them to place and bake props, and the browser reads them for effects.

## 4. The AI
- **Same rules as people**: no hidden speed or strength. Decides 12 times a second and every decision takes effect one step later (83-166 ms reaction time).
- **Sees** ~120 numbers, not pixels: own motion, cheeks, cooldowns, nest directions, rival motion and load, 8 nearest seeds, seed density in 8 directions, cat state, 24 height probes around it, clock and score.
- **Acts**: direction (none + 16), jump (2), dash (2).
- **Network**: 120 -> 128 -> 128 -> 21 action outputs + 1 value. About 36k weights.
- **Learns** with PPO, written in C, using all 4 Pi cores. Checked against PyTorch on the PC.
- **Rewards**: seeds banked and lost, small pickup and approach shaping that fades out; in stages 5-6 the score difference and the win.
- **Self-play** in stages 5-6: 50 % against itself, 35 % against saved older versions (preferring ones it loses to), 15 % against scripted bots. Strength tracked as Elo.
- **Promotion** to the next stage when a stage's target is met over a window of matches, or its step budget is used up.

## 5. Files the trainer writes
`runs/<name>/`
- `ckpt/latest.bin` + snapshots: portable between PC, Kaggle and Pi. Atomic writes, safe to pull the plug.
- `replays/stageN/round_0012000.json`: every 1000th round.
- `replays/stageN/best_*.json`: rounds that set a record (fastest, highest score, biggest steal, best comeback).
- `log.jsonl`, `status.json`: for the dashboard.

A replay stores seed + actions (exact re-simulation), state checksums, and coarse position keyframes, so it can still be played if the engine changes later.

## 6. The browser game
three.js + the C engine as WebAssembly (same code as the trainer, including the network).
- Modes: **Duel** (choose an AI rank), **Campaign**, **Replay theatre**, **Training lab** (live charts, replay list).
- AI ranks are real snapshots from training, from clumsy to champion, each a hamster with its own hat.
- Keyboard + mouse and gamepad. Chase camera, optional whole-desk camera.
- Night-time desk: warm lamp (real-time shadows), moonlight and bounce light baked in Blender, cat eyes in the dark.
- Target: 60 fps at 1440p on an integrated GPU, with automatic quality scaling.
- Served by a small Python script, on the PC or straight from the Pi.
