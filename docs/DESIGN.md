# Hamster Heist: the game and its AI

Two toy hamsters in capsule balls raid a child's desk at night. **Fill your pantry before sunrise.**
Look and sound: `docs/STYLE.md`. Exact numbers: `engine/sim.h` (rules) and `engine/sim.c` (stage table). This file says *why*.

## 1. The goal: a shopping list with three parts
| Part | On the desk | What it asks of you |
|---|---|---|
| Seeds | 20 | **Forage.** Roll over them, carry up to 8 in your cheeks, take them home. More = slower. |
| Berries | 5 | **Climb.** They grow on perches: the book stack, upturned flowerpots, rulers sticking out over the edge. One fills 2 cheek places. |
| Walnuts | 2 | **Push.** Too big to carry. Roll or dash it home like a football. One on the desk at a time, both want it. |

- First to finish the list wins at once. Otherwise the fuller pantry at sunrise (3:00) wins. Each part counts a third (1000 points).
- Tie: overtime, next thing stored wins, a draw after 30 s.
- You only pick up what your list still needs.

### Everything else there is to do
- **Dash**: 0.25 s wind-up everyone can see, 4 units straight, then a skid. Makes the rival drop half of what it carries, kicks the walnut,
  crosses gaps. Two dashes cancel out. Dodge by hopping or sidestepping. It is *not* a faster way to travel (tested: < 20 %).
- **Raids**: lead by 250 points and your nest pops open. The rival can then help itself (berries first) until the pantries are level.
  This is the comeback rule: theft alone only levels the score, carrying the loot home is what wins.
- **Walnut shot**: a walnut kicked at 7+ units/s hits a hamster like a dash.
- **Gumdrops**: bounce pads, the quick way up to the pots.
- **The cat**: goes for whoever carries most. The paw hovers, then its shadow stops **where you are heading**. Rolling on gets you hit; brake,
  turn, or lure it onto your rival. It takes everything, and it also bats the walnut around. Livelier towards sunrise. Safe at home.
- **Edges**: fall off and you lose your load and 1.5 s.

### Decisions behind the rules (from the design critique, with simulations)
- Rolling contact never costs anything, only a dash does: people can't see "faster than 4 units/s".
- Hop + dash used to be up to 130 % faster than rolling. Air steering now has the same top speed as the ground.
- New seeds fall in heaps of 4 with a shadow 1 s ahead: something to race for. Without it, two players play solitaire.
- Drops come from their own random stream: same match seed = same drops for everybody (ghost races). In duels every heap comes twice, mirrored.
- 256 steering directions for people, 16 for the AI.
- Not taken over: 2:00 matches and the golden peanut (replaced by the shopping list).

## 2. Eight stages = the AI's school and the players' campaign
Every stage is the same game with a shorter list, its own map and one new idea.

| # | Stage | Map | List | New idea |
|---|---|---|---|---|
| 1 | First Steps (`roll`) | Cutting Board | touch 8 seeds, one at a time | rolling |
| 2 | Coaster Hop (`edges`) | Coasters | touch 10 seeds | edges, jumping, dashing over gaps |
| 3 | Snack Run (`stash`) | Snack Tray | 16 seeds home | cheeks, weight, nest |
| 4 | Berry Climb (`climb`) | Bookshelf | 3 berries home | climbing, gumdrops |
| 5 | Nutball (`nutball`) | Game Board | 3 walnuts home | pushing and shooting |
| 6 | Cat Nap (`cat`) | Windowsill | 10 seeds, 2 berries | the cat |
| 7 | Cookie Tin (`rival`) | Tin lid | 20 seeds | a rival: dashes and raids |
| 8 | The Desk (`desk`) | Desk | 20 + 5 + 2 | everything |

## 3. The AI
- Plays with the same buttons as people. Decides 12 times a second (every 5 ticks); its choice takes effect one decision later.
- **Reaction time like a person's**: it sees the rival and the cat as they were 2 decisions ago, so 250-333 ms in total.
- One network for all stages and both sides: hamster 2 sees a mirrored world.
- PPO with self-play, all in C (`trainer/`). Curriculum: next stage once the current one is mastered, old stages stay in the mix.
- Duels: against itself, against older versions, against scripted bots. Most bots get a random character (greedy, timid, aggressive, clumsy) and older
  versions sometimes play less carefully: after the same training 76.6 % instead of 71.5 % against the bots. People play differently from its own kind, too.
- **Practice starts**: a third of the matches in the solo lessons begin somewhere on the map, often close to a berry (in duels they made no difference). Without them one run was
  stuck in lesson 4 for 80 M decisions: it had decided that the berry at the end of the ruler is not worth the risk. With them: 17-29 M. Such matches
  do not count for statistics, records or replays.
- Step size and the bonus for unpredictability shrink with the square root of the decisions made. A constant step size stood still after 700 M decisions.
- Every 1000th match and every record is saved as a JSON replay.

## 4. The browser game
- **Camera**: default is a fixed-angle diorama view that frames both hamsters (W is always "away", no mouse needed). C = camera behind your hamster.
- **Duel** first: the front page starts a match. Opponents are real training snapshots, picked by measured strength, evenly spaced, each a hamster
  with its own name, coat and hat. After a win the next one is suggested, after a loss the one before.
- **Wardrobe**: the first win against a rival earns its hat or fur colour. A reason to climb the whole ladder.
- **Lessons**: the eight stages, 1-6 against bronze / silver / gold ghosts (real AI runs on the same night), 7-8 against rivals 3, 5 and 8.
- **Watch it learn**: untrained, 1,000, 5,000 ... rounds on the same board at once, with name tags. Join in with Enter.
- **Replay theatre** (graph, jumps, cameras, speeds) and **Training lab** (a lab notebook, live).
- Feedback: synthesised sound and music that follows the tension, hit pause, camera shake, rubber-stamp call-outs, tips that disappear once understood.

## 5. How we know it is good
`tests/test_engine.py` (rules, symmetry, exploits, fuzz), `tests/fairness.py`, `tests/bot_stats.py` (pace and balance).
Targets for a match between equals: 1:45-2:30, 3+ lead changes, half-time leader wins 55-70 %, 50 +/- 1.5 % per side.
