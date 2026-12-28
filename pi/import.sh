#!/bin/bash
# Goes on here with a training from another machine.   ./import.sh hamster-run.zip   (or the folder it was unpacked to)
# The training that was here before is not deleted, only moved aside.
from=$(readlink -f "${1:-}")       # before common.sh changes into this folder
. "$(dirname "$(readlink -f "$0")")/common.sh"
NEW=$(dirname "$RUN")/incoming

if [ -z "${1:-}" ] || [ ! -e "$from" ]; then
  say "Which file? Like this: ./import.sh hamster-run.zip"
  exit 1
fi
busy && { say "A training is running here. Save and stop it first: ./stop.sh"; exit 1; }

rm -rf "$NEW" && mkdir -p "$NEW" || exit 1
if [ -d "$from" ]; then
  cp -r "$from/." "$NEW"
else
  python3 -m zipfile -e "$from" "$NEW"
fi || { say "This file cannot be unpacked. Is it complete? Copy or download it again."; rm -rf "$NEW"; exit 1; }
found=$(find "$NEW" -name checkpoint.bin | head -n 1)
if [ -z "$found" ] || ! whole "$found"; then
  say "There is no usable training in it: $([ -z "$found" ] && echo "checkpoint.bin is missing" || echo "checkpoint.bin is damaged")."
  rm -rf "$NEW"
  exit 1
fi

round=$(RUN=$(dirname "$found") field round)
if [ -e "$RUN" ]; then
  old=$RUN-until-$(date +%F-%H%M%S)
  before=$(field round)
  mv "$RUN" "$old" || exit 1
  say "The training that was here (round $(thousands "${before:-0}")) is now in $old. Delete it when you no longer need it."
  [ "${before:-0}" -gt "${round:-0}" ] && say "Note: it was further than the one you are bringing in."
fi
mv "$(dirname "$found")" "$RUN" && rm -rf "$NEW" || exit 1
tell "Brought in from $(basename "$from"), round $(thousands "${round:-0}")."
say "./train.sh goes on from there."
