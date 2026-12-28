# Replays

While the AI trains, it saves every 1000th match, and every match that sets a record: the fastest finish, the biggest
comeback, the most lead changes. Each one is a small JSON file (1 to 30 KB) that plays back exactly, years later, in the
browser or in your own code.

## Watch one

- **Drop the file on the game's window.** That works with any replay from any machine.
- Or open *Replays* in the menu. It lists the matches in `runs/` next to `serve.py`, so on the Raspberry Pi all of its own.
- Or as a link: `http://localhost:8000/?replay=/runs/main/replays/8-desk/round-000122000.json`

Space pauses, the left and right arrows jump five seconds, C changes the camera, Esc leaves.

## Where they are

```
runs/main/replays/
    index.jsonl                          one line per replay: file, round, lesson, why it was saved, result
    1-roll/  2-edges/  ...  8-desk/      one folder per lesson
        round-000122000.json             every 1000th match
        fastest-000099953.json           records
        comeback-000104904.json
        thriller-000122166.json
```

"Round" is the number of the match in this training. Round 1 is the very first one, in which the AI rolls around at random.

## What is in the file

A real one, with the long lists cut short:

```json
{"game": "Hamster Heist", "format": 1, "rules": "e9f70802c26d",
 "round": 122166, "why": "most lead changes so far", "stage": 8, "name": "desk", "seed": 129933336996912,
 "players": [{"kind": "ai", "round": 122166}, {"kind": "ai", "round": 122166}],
 "result": {"winner": 0, "seconds": 180.00, "points": [2600, 2400], "stored": [[20, 3, 2], [20, 2, 2]], "lead_changes": 16, "comeback": 650},
 "hash": "c367a3fc37aa6ea1",
 "step": 5,
 "buttons": ["0ooGGGGG11GGGG1GG1GGGGGG212122222LN4...", "0iiAAA999AAAA9A999AA9AA98999A9897KLA..."],
 "track": {"ticks": 15, "scale": 10, "hamsters": [[-140, -25, 5, -140, -25, 5, -115, -35, 5, ...], [140, -25, 5, 140, -25, 5, ...]], "walnut": [0, -25, 7, ...]}}
```

| Field | Meaning |
|---|---|
| `game`, `format` | What this is. The format number changes if the layout of the file ever does. |
| `rules` | Fingerprint of the rules, the physics and the maps this was played with. See "What makes it exact". |
| `round`, `why` | Which match of the training it was, and why it was kept. |
| `stage`, `name` | The lesson, 1 to 8. 1 to 6 have one hamster, 7 and 8 have two. |
| `seed` | The number all chance in this match comes from: where seeds fall, when the cat strikes. |
| `players` | Left hamster first. `ai` with the round its brain is from (an older version if the numbers differ), or `bot` with the name of a scripted hamster. |
| `result.winner` | 0 = left, 1 = right, -1 = nobody: a draw, or time ran out on a single hamster. |
| `result.points` | 1000 for each finished part of the shopping list, less for an unfinished one. |
| `result.stored` | What ended up in each pantry: `[seeds, berries, walnuts]`. |
| `result.lead_changes`, `result.comeback` | How often the lead changed, and how many points the winner was behind at worst. |
| `hash` | Fingerprint of the last moment of the match, to prove that a playback went the same way. |
| `step`, `buttons` | **The match itself**: one text per hamster, one letter for every `step` ticks. A tick is 1/60 second, so 12 letters are one second. |
| `track` | The way everything rolled, for drawing and statistics. Not needed for playing back. |

**Matches of people.** *Watch it* after a match, then *Save*, gives you such a file, too. Instead of `step` and `buttons` it has `exact`: for each hamster the
buttons of every single tick as base64 of 16-bit numbers (little-endian), because people do not decide in steps of 5 ticks. Bits 0-7: direction
(0 = right, 64 = away from you, 256 = a full circle), 8: rolling, 9: jump, 10: dash. The players have `kind` `name`.

**The letters.** Look up the position of the letter in
`0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz+-*/=_` (the first one is 0):

```
position = direction + 17 (if jump is pressed) + 34 (if dash is pressed)
direction: 0 = none, 1 = right, then counter-clockwise in 16 steps: 5 = away from you, 9 = left, 13 = towards you
```

So `0` is "nothing pressed", `9` rolls left, `Q` (26 = 9 + 17) hops left and `h` (43 = 9 + 34) dashes left.

**The track.** Every `ticks` ticks (four times a second) the position of each hamster and of the walnut: x, y, z, x, y, z and so
on, multiplied by `scale`. x goes right, y away from you, z up, and 1 is the diameter of one ball. `walnut` is empty in lessons
without one.

**The index.** Each line of `index.jsonl` repeats the main fields and adds `foe` (`none`, `itself`, `bot` or `older version`),
`side` (which hamster the learning AI played) and `time` (when, in Unix seconds).

## Play one back in JavaScript

The browser game does nothing else. In a module on a page served by `serve.py`, next to `index.html`:

```js
import { loadEngine, replayMatch, rulesId } from './js/engine.js';

await loadEngine('engine.wasm');
const replay = await (await fetch('/runs/main/replays/8-desk/round-000122000.json')).json();
const match = replayMatch(replay);
while (!match.game.done) {
  for (const event of match.tick()) {                  // one tick, 1/60 second; draw a picture here instead of racing through
    if (event.type === 'CAT_HIT') console.log(`second ${Math.round(match.game.tick / 60)}: the cat got hamster ${event.who}`);
  }
  const [left, right] = match.game.balls;              // left.x, left.y, left.z, left.dashing, left.cheeks(0) ...
}
const same = match.game.hash === replay.hash;
console.log(same ? 'exactly as recorded' : `recorded with rules ${replay.rules}, this is ${rulesId()}`);
match.free();
```

`web/js/engine.js` explains everything else you can ask the game for.

## Draw the paths in Python

This only uses `track`, so it needs nothing but matplotlib. Save it as `paths.py`, then
`python paths.py runs/main/replays/8-desk/round-000122000.json`.

```python
import json, sys
import matplotlib.pyplot as plt

with open(sys.argv[1], encoding="utf8") as f:
    replay = json.load(f)
track = replay["track"]
things = [("Left hamster", "#a8571a", track["hamsters"][0])]
if len(track["hamsters"]) > 1: things.append(("Right hamster", "#35549a", track["hamsters"][1]))
if track["walnut"]: things.append(("Walnut", "#6b6478", track["walnut"]))

fig, axes = plt.subplots(1, len(things), figsize=(5 * len(things), 4.2), sharex=True, sharey=True, squeeze=False, layout="constrained", facecolor="#f6ebd3")
for ax, (name, color, numbers) in zip(axes[0], things):
    x, y, z = ([n / track["scale"] for n in numbers[k::3]] for k in range(3))   # the three coordinates take turns
    ax.plot(x, y, color=color, lw=1.6)
    ax.plot(x[0], y[0], "o", color=color, ms=9, mec="#f6ebd3", mew=2)           # where it started
    ax.set(title=name, aspect="equal", facecolor="#f6ebd3")
fig.suptitle(f"Stage {replay['stage']}, round {replay['round']:,}: {replay['result']['seconds']:.0f} seconds, points {replay['result']['points']}")
fig.savefig("paths.png", dpi=120)
```

## What makes it exact

The game has no hidden chance. The same `seed` and the same `buttons` always give the same match, down to the last bit, on the
Raspberry Pi, on Kaggle, on Windows and in the browser. That is why a few hundred letters are enough for a whole match, and why
the trainer can check every replay by playing it once more before it writes the file.

`rules` says for which version of the game that is true. It is computed by playing 16 test matches and changes with the smallest
change to the rules, the physics or a map. `./hamster-pi5 check` prints it for the trainer, `rulesId()` for the browser.

## When the rules change

A replay with another `rules` number still opens, but it is played with today's rules: sooner or later a hamster misses a seed that
used to be there, and from then on the match goes its own way. The game tells you when that happens. The `track` in the file stays
true, it is what really happened.

To see an old match exactly, use the game from back then: the `web/` folder of the package the training ran with contains the
right engine. Keep that package together with the replays you want to treasure.
