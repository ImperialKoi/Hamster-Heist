#!/bin/bash
# Puts the strongest AI trained here into the game, with seven younger ones, new ghosts and the best replays.   ./rivals.sh
# train.sh does this by itself every six hours. The rivals in the game are only replaced by a stronger one; --force always does it.
. "$(dirname "$(readlink -f "$0")")/common.sh"

[ -e "$RUN/status.json" ] || { say "There is no training here yet. ./train.sh starts it."; exit 1; }
say "About 30 of the saved brains play against each other now. That takes a quarter of an hour, the training goes on meanwhile."
exec nice -n 19 python3 publish.py "$RUN" --threads "$(nproc)" "$@"
