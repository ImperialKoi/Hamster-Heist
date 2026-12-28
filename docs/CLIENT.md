# The browser game: who does what

Plain ES modules, no build step, no frameworks, no network access except our own server. three.js is vendored (`web/vendor/three/`).
Look: `docs/STYLE.md`. Rules: `docs/DESIGN.md`. Start: `PY serve.py`, then http://localhost:8000.
Runs on a laptop with integrated graphics at 60+ fps; the page must look right from 1280x720 to 3840x2160 and at 16:10.

| File | Job |
|---|---|
| `index.html`, `js/main.js` | game modes (duel, stage, race, replay), main loop, glue |
| `js/engine.js` | WASM engine, brains, bots, matches, replays. Read its comments first |
| `js/stage3d.js` | renderer, baked light, maps, camera |
| `js/actors.js`, `js/fx.js` | hamsters in balls, items, walnut, cat; particles and marks |
| `js/input.js` | keyboard, mouse, gamepad |
| `js/hud.js`, `js/screens.js`, `css/ui.css` | everything made of paper: scoreboard, call-outs, menus |
| `js/sound.js` | all sound and music, synthesised |
| `js/store.js` | settings, progress, your outfit, the prizes; in localStorage |
| `assets/paper/drawings.js` | everything the interface draws itself: icons, medals, crayon scenes |
| `lab.html`, `js/lab.js`, `css/lab.css` | the training lab (its own page) |
| `css/base.css` | shared: fonts, colour variables, `.paper`, `.tape`, `.btn`, `kbd` |
| `dev/*.html` | test pages, one per module, driven by `tests/browser.py` (headless Chrome). Not shipped |

**Smoothness.** What appears for the first time in the middle of a match makes the browser or the graphics driver pause for up to a second. So `Stage3D.warmUp()`
draws all 3D things once, and `rehearse()` in main.js shows every kind of paper once behind the cover. Anything new that can appear during a match belongs there, too.
`tests/perf.py` measures it.

## Modes and flow
- **Title** (the desk at night behind it, camera drifting) -> one big *Play* button that starts a **duel** against the suggested rival.
- **Duel**: `versus` card (portrait, name, one line, the shopping list) -> 3-2-1 -> match -> `result` card (*R* = rematch within 1.5 s).
  Ladder of 8 rivals, all open from the start. After a win the suggestion moves up one, after a loss down one, after two losses in a row down two.
  Two arenas: *The desk* (stage 8, 3:00) and *Cookie tin* (stage 7, short).
- **Stages**: the 8 lessons the AI went through. 1-6 are solo races against its ghosts (bronze, silver, gold = younger to older AI, same seed, so the
  same seeds fall in the same places). 7-8 are duels, medals for beating rivals 3, 5 and 8.
- **Watch it learn** (race): the AI after 1, 1000, 5000 ... rounds plays the same stage at once as ghosts. Press a key to join in.
- **Replays**: shipped ones, those of local training runs (`/runs/`), or a JSON file dropped on the window. Seek, speed, camera.
- **Wardrobe**: the first win against a rival earns its hat or fur (`PRIZES` in `js/store.js`).
- **Watch it**: the match just played, as an exact replay (`Match.record()` keeps the buttons of every tick in `exact`).
- **Training lab**: `lab.html`.

## Data files
`ai/ladder.json`
```json
{"rules": "e9f70802c26d", "rivals": [{"rung": 1, "id": "crumb", "name": "Crumb", "line": "Found a ball. Likes the ball.", "coat": "cream", "wear": null,
  "brain": "ai/crumb.brain", "elo": 640, "round": 1452, "hours": 0.02, "heat": 1.0}]}
```
`ai/medals.json`: `{"stages": [{"stage": 1, "seed": 123, "ghosts": [{"medal": 1, "round": 900, "seconds": 21.2, "file": "replays/stage1-bronze.json"}]}]}` (medal 1 bronze, 2 silver, 3 gold)
`ai/evolution.json`: `{"brains": [{"round": 1, "hours": 0.0, "brain": "ai/evo-1.brain"}]}`
`replays/index.json`: `[{"file": "replays/x.json", "title": "Biggest comeback", "stage": 8, "round": 105704, "why": "biggest comeback so far", "seconds": 180, "points": [600, 700], "winner": 1, "lead_changes": 4, "comeback": 300}]`
`ai/history/status.json`, `ai/history/log.csv`: copy of the training run behind the shipped AI (same format as in `/runs/NAME/`), used when `/runs/` is not there.
Rule for all of them: a missing file hides the feature, it never breaks the page.

`publish.py` writes all of them from a training run.

Pictures: icons are drawn (`pic(name)` in `assets/paper/drawings.js`). `assets/portraits/<rival id>.webp` and `assets/portraits/you-<coat>-<wear|none>.webp` are renders
of the real 3D models, made by `tests/portraits.py`.

The cast, weakest first: crumb, pip, biscuit, button, captain, woolly, duchess, foil.

## hud.js
```js
new Hud(root)                      // root: an empty div over the canvas; pointer-events only where needed
begin({ stage, players })          // stage: entry of STAGES in engine.js (need, seconds, touch, players). players: [{ name, you }], index = side. Resets, slides in
update(s, dt)                      // every frame. s = { points: [n, n], stored: [[seeds, berries, walnuts], ...], cheeks: [[seeds, berries], ...],
                                   //   seconds: left, night: 0..1, overtime: bool, open: [bool, bool] }.  touch stages count points instead of stored
count(n)                           // 3, 2, 1, 0 = "Go!"
stamp(text, { tone, side })        // rubber stamp call-out; tone good | bad | gold | info; side 0 left, 1 right, none = middle
pop(x, y, text, tone)              // little note floating up from a point on the screen (CSS pixels): "+6"
hint(text, keys)                   // sticky note with a tip, keys: ['W', 'A', ...] drawn as kbd; hint(null) takes it off
replay(bar)                        // strip under a replay: { ticks, log: [[p0, p1], ... once per second], marks: [{ tick, kind }], players, on: { seek(tick), speed(x), pause(), camera(), exit() } }
replayAt({ tick, speed, paused })  // every frame; replay(null) removes the strip
end()                              // slides out
```
## screens.js
```js
new Screens(root, { store, save, sound, act })   // act(name, data) tells main.js what the player chose. sound may be null
show(name, data), hide(), open                   // open = name of the current screen or null
key(code)                                        // main.js forwards keys while a screen is open: arrows, Enter, Escape; returns true if used
```
| Screen | Data | `act` calls |
|---|---|---|
| `title` | `{ rival, wins }` rival = suggested ladder entry | `duel {rung}`, `screen {name}` |
| `rivals` | `{ rivals, rung }` | `duel {rung, stage: 7 or 6}` (index from 0), `back` |
| `stages` | `{ stages, medals, ghosts }` (STAGES, store.medals, medals.json or null) | `stage {index}`, `back` |
| `race` | `{ stages, brains }` | `race {index}`, `back` |
| `theatre` | `{ shipped, runs: [{ name, replays }] }` | `replay {url}` or `{json}`, `back` |
| `wardrobe` | `{ rivals }` changes `store.look` | `dress`, `duel {rung}`, `back` |
| `settings` | `{}` changes `store.settings` directly, calls `save()` | `settings`, `back` |
| `help` | `{}` how to play: one page, five little drawings, the keys | `back` |
| `pause` | `{ mode }` | `resume`, `restart`, `screen {name: 'settings'}`, `leave` |
| `versus` | `{ rival, stage }` | `ready` (Enter, click, or by itself after 2.2 s) |
| `result` | `{ mode, won: true/false/null, players: [{ name, points, stored, totals }], seconds, best, medal, newMedal, ghosts, stage, rival, next, up, prize, line }` totals = `Game.totals(i)` | `again`, `next`, `leave`, `watch` |

## sound.js
```js
new Sound(), unlock()              // first click or key press
volume({ effects, music })         // 0..1
event(ev, { me, pan, near })       // an engine event (EV in engine.js): ev.type, ev.n; me: did I do it / does it concern me; pan -1..1; near 0..1 loudness
rolling(i, { speed, grounded, surface, near, pan })   // every frame per hamster: glass ball on wood | paper | cloth | felt | tin | cork | tray
winding(i, k)                      // dash wind-up 0..1, 0 = off
cat(k)                             // 0..1 how close the cat is to striking
ui(name)                           // hover press back open close tick count go stamp medal
music(name, { tension })           // title | match | overtime | win | lose | draw | null; tension 0..1 may be updated every frame
quiet(on)                          // pause menu: loops off, music low
```
