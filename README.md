# Hamster Heist

![Hamster Heist](docs/title.jpg)

Two hamsters in glass balls raid a child's desk at night. **Fill your pantry before sunrise:** gather 20 seeds, climb for 5 berries,
push 2 walnuts home. Ram your rival, raid its nest when it leads, and keep an eye on the cat.

Your rivals are eight ages of one AI. Nobody showed it anything: it learnt the game in eight lessons, by playing.

## Play
Double-click **`Play.bat`**. It opens the game in your browser. (Anywhere else: `python serve.py --open`. Needs Python 3.8+, nothing else.)

| | Keyboard | Gamepad |
|---|---|---|
| Roll | `W` `A` `S` `D` or arrows | left stick |
| Jump | `Space` | A |
| Dash: ram, leap, kick | `J`, `Shift` or mouse click | X |
| Camera, again, pause, full screen | `C`, `R`, `Esc`, `F` | Y, View, Menu |

- **Play** starts a match against a rival of about your strength. Win and the next one is waiting.
- **Wardrobe**: beat a rival for the first time and win its hat or fur for your own hamster.
- **Lessons**: the eight stages the AI learnt on. In the first six you race its ghosts for medals.
- **Watch it learn**: the AI untrained, after 1,000 rounds, after 5,000 ... all on the same board at once. You can join in.
- **Replays**: every 1000th training match and all records, with graph, cameras and slow motion. *Watch it* after a match shows, and saves, your own.
- **Training lab**: how the learning goes, live.

## Train the AI on the Raspberry Pi 5
Everything is in one file: **`dist/hamster-heist-pi.tar.gz`**. Copy it to the Pi, unpack it, run `./train.sh`. That is all. It trains for as long as you
let it, survives power cuts, and shows the game and the training lab to every computer in your home network. Once its AI is stronger than the
rivals in the game, it replaces them by itself. Step by step, with everything that can go wrong: [`pi/README.txt`](pi/README.txt).
(After changes to the game, `py package.py` builds the file again.)

**Kaggle as a booster:** `dist/hamster-heist-kaggle/`, instructions in [`kaggle/README.txt`](kaggle/README.txt). A training is like a saved game: it can move between
the machines in both directions.

**Bring the trained AI home to this PC:** run `./export.sh` on the Pi, download the file it names, unpack it to `runs/pi`, then `py publish.py runs/pi`.

### The eight lessons
| | Lesson | New idea |
|---|---|---|
| 1 | First steps | rolling |
| 2 | Coaster hop | edges, jumping, dashing over gaps |
| 3 | Snack run | cheeks, weight, the way home |
| 4 | Berry climb | climbing, gumdrops |
| 5 | Nutball | pushing the walnut |
| 6 | Cat nap | the cat |
| 7 | Cookie tin | a rival |
| 8 | The desk | the whole game, against itself and older versions of itself |

It moves on when it is good enough, and keeps practising the old lessons. Every 1000th match and every record is saved as a small JSON file that plays
back exactly: [`docs/REPLAYS.md`](docs/REPLAYS.md).

## How it is made
One game engine in C (`engine/`) runs everywhere, bit for bit the same: in the trainer (`trainer/`, also C: no Python or PyTorch needed on the Pi) and, as WebAssembly,
in the browser (`web/`, three.js). All models are made with Blender scripts (`art/`), all sounds are computed (`web/js/sound.js`).

| | |
|---|---|
| Rules and the reasons behind them | [`docs/DESIGN.md`](docs/DESIGN.md) |
| Look and sound: "Handmade Midnight" | [`docs/STYLE.md`](docs/STYLE.md) |
| Browser game, module by module | [`docs/CLIENT.md`](docs/CLIENT.md) |
| Models and light | [`art/README.md`](art/README.md) |
| Build and test commands | [`CLAUDE.md`](CLAUDE.md) |

Fonts: Baloo 2 and Patrick Hand (SIL Open Font License), 3D library: three.js (MIT).
