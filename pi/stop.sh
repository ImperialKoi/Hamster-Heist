#!/bin/bash
# Saves and stops the training, no matter how it was started.   ./stop.sh
. "$(dirname "$(readlink -f "$0")")/common.sh"

busy || { say "No training is running."; exit 0; }
kill -TERM "$SCRIPT_PID" 2> /dev/null || kill -TERM "$TRAINER_PID"
for _ in {1..90}; do
  sleep 1
  busy || { say "Saved and stopped at round $(thousands "$(field round)"). ./train.sh goes on from here."; exit 0; }
done
say "It does not react. Restart the Raspberry Pi (sudo reboot); at most the last few minutes are lost."
exit 1
