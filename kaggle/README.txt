HAMSTER HEIST ON KAGGLE

Kaggle lends you a computer for some hours a week. That gives the AI a push: it
trains there, and then goes on at home on the Raspberry Pi with what it has
learned. You need a free account on kaggle.com. The names of the buttons below
may differ a little, Kaggle changes them now and then.

The trainer only uses the processor. So a session WITHOUT a graphics card is
the right one: a graphics card would not make it any faster, and only sessions
with one use up your weekly GPU hours.


THE FIRST TIME

  1. On kaggle.com choose Create, New Dataset. Drag these two files in:
         hamster-x64
         rules.txt
     Call it "hamster-heist" and create it. It stays private.

  2. Choose Create, New Notebook. In the notebook: File, Import Notebook, and
     pick hamster-heist-training.ipynb.

  3. On the right: Add Input, then your dataset "hamster-heist". Set the
     Accelerator to None.

  4. Save Version, "Save & Run All (Commit)", Save. Now it runs for eleven hours
     and you can switch your computer off.

  5. Later: open the notebook, look at the finished version, go to Output and
     download hamster-run.zip.


GOING ON FROM THERE

  On the Raspberry Pi   Copy hamster-run.zip into the folder hamster-heist-pi:
                          ./stop.sh
                          ./import.sh hamster-run.zip
                          ./train.sh

  On Kaggle again       Upload hamster-run.zip as another dataset (Create, New
                        Dataset), add it to the notebook as a second input and
                        do step 4 again. The notebook finds it by itself and
                        takes the one with the most rounds.

  From the Pi to here   ./export.sh on the Pi makes the same hamster-run.zip.

The training is like a saved game: it can move from one machine to the other,
but two cannot be merged. While Kaggle trains, the Pi can just as well rest:
what it learns in the meantime is replaced when the file from Kaggle comes back.


SETTINGS

The first cell of the notebook has them: how many hours, how many processor
cores, and whether to start from zero. Kaggle ends every session after a fixed
time (12 hours as far as we know). Stay an hour below it, so that everything is
saved in time.
