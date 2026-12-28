#!/bin/bash
# Packs the training into one file, to go on with it on another machine (Kaggle, a second Pi, a PC).   ./export.sh
. "$(dirname "$(readlink -f "$0")")/common.sh"
OUT=web/hamster-run.zip            # in web/, so that a browser on another computer can fetch it

[ -e "$RUN/checkpoint.bin" ] || { say "There is nothing to pack yet: the training has not been saved once."; exit 1; }
say "Packing $(thousands "$(find "$RUN" -type f | wc -l)") files, one moment."
python3 - "$RUN" "$OUT" << 'END' || { say "That did not work. Is there enough free space?"; rm -f "$OUT.tmp"; exit 1; }
import os, sys, zipfile
run, out = sys.argv[1:]
skip = {"lock", "checkpoint-spare.bin", "checkpoint-damaged.bin"}
with zipfile.ZipFile(out + ".tmp", "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
    for folder, _, names in os.walk(run):
        for name in names:
            if name not in skip and not name.endswith(".tmp"):
                path = os.path.join(folder, name)
                z.write(path, os.path.relpath(path, run))
os.replace(out + ".tmp", out)
END
say "Done: $PWD/$OUT, $(thousands "$(du -m "$OUT" | cut -f 1)") MB, round $(thousands "$(field round)")."
if busy; then
  [ "$PORT" != 0 ] && say "Download it on another computer: $(address)/hamster-run.zip"
  say "The training here goes on. But two machines cannot be merged: when you bring the file back later, it replaces what this Pi has learned in the meantime."
fi
