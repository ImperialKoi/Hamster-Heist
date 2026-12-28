HAMSTER HEIST ON THE RASPBERRY PI 5

The AI of the game learns here by playing against itself, for as long as you
let it. You can watch it get better, and play against it, from any computer in
your home network.


START IN FIVE STEPS

You need a Raspberry Pi 5 with the 64-bit Raspberry Pi OS, an active cooler,
the official 27 W power supply (or an equally strong one) and 3 GB of free
space. NAME is your user name on the Pi. "raspberrypi" is what the Pi is
called, if you have not changed it.

  1. On your PC, in the folder with the package, open a terminal and send it:

         scp hamster-heist-pi.tar.gz NAME@raspberrypi.local:

     (Or carry the file over on a USB stick, into your home folder.)

  2. Log in to the Pi:   ssh NAME@raspberrypi.local
     (Or sit down at it and open a terminal.)

  3. Unpack:             tar xzf hamster-heist-pi.tar.gz

  4. Start:              cd hamster-heist-pi
                         ./train.sh

  5. It prints two addresses. Open them in the browser of your PC: the game,
     and the training lab, which shows what the AI is learning.

That is all. You can close the window, the training goes on.


EVERY DAY

  ./status.sh           How is it doing? Also tells you if the Pi gets too hot,
                        the power supply is too weak or the space runs out.
  ./stop.sh             Saves and stops. Ctrl+C in the window does the same.
  ./train.sh            Goes on where it stopped.
  ./autostart.sh on     From now on it starts by itself when the Pi is switched
                        on, also after a power cut. "off" undoes that.

Pull the plug if you have to: the state is saved every few minutes, and at most
those minutes are lost. The Pi stays usable while it trains, everything else
goes first.


WHAT IT DOES ALL DAY

One round is one whole match. The AI goes through eight lessons: rolling, gaps,
carrying seeds home, climbing for berries, pushing the walnut, dodging the cat,
a first rival, and at last the whole game on the desk. It moves on when it is
good enough. The last lesson never ends, there it just keeps getting better:
against itself, against older versions of itself, against scripted hamsters.

How long does it take? We had no Raspberry Pi to measure on, so this is an
estimate: an hour or two for the first seven lessons, about a day until it is
as strong as the rivals the game comes with. After that every further week
still helps, but in smaller steps.

"Strength" is an Elo number as in chess: with 100 points more than the
opponent you win about 64 of 100 games.


THE RIVALS IN THE GAME

The game comes with eight rivals from a short test run on a PC. Every six hours
the Pi lets its own brains play against them. As soon as one of them is
stronger than the champion, new rivals move in: eight ages of the AI from this
Pi, with new ghosts for the lessons and new highlights.

  ./rivals.sh           Do that now.


REPLAYS

Every 1000th match and every record is saved in runs/main/replays. In the game
they are under "Replays". A replay file dropped on the game's window works too.


SPACE AND THE MEMORY CARD

A month of training takes about 1 GB, nearly all of it replays. If space gets
short, delete older files in runs/main/replays (the training does not need
them), but never runs/main/checkpoint.bin: that file is the AI's memory.

Saving writes about 6 GB a day. A good memory card takes that for years. If you
have an SSD, unpack the package there.


GOING ON SOMEWHERE ELSE

The training is like a saved game: it can move, but two cannot be merged. Let
one machine train, then take the file to the other one.

  Take it away          ./export.sh
                        writes web/hamster-run.zip and prints an address where
                        your PC can download it.

  Bring it back         On your PC:  scp hamster-run.zip NAME@raspberrypi.local:hamster-heist-pi/
                        On the Pi:   ./stop.sh
                                     ./import.sh hamster-run.zip
                                     ./train.sh
                        What was here before is moved aside, not deleted.

Kaggle has its own package with its own instructions. It uses the same file.


A NEW VERSION OF THE PACKAGE

  ./stop.sh, then unpack the new package over the old one (step 3), then
  ./train.sh. Your training in the folder "runs" is not touched.


IF SOMETHING IS WRONG

  "Permission denied"       Type   bash train.sh   once. That also repairs it.
  raspberrypi.local         Ask the Pi for its number with   hostname -I   and
  is not found              use that instead.
  It is hot and slow        Fit an active cooler. It does not break anything.
  "The trainer crashed"     It starts again by itself. If it keeps happening,
                            look at the end of runs/main/diary.txt.
  Start all over again      ./stop.sh, then   mv runs/main runs/old


WHAT IS IN THIS FOLDER

  train.sh stop.sh status.sh rivals.sh autostart.sh export.sh import.sh
                            the commands
  hamster-pi5               the trainer, one program without any extras
  rules.txt                 to check that this machine plays the same game
  publish.py                picks the rivals for the game, used by rivals.sh
  serve.py, web/            the game and the small server that shows it.
                            Without training:   python3 serve.py --lan
  runs/                     everything the training produces
