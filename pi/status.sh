#!/bin/bash
# How is the training doing?   ./status.sh
. "$(dirname "$(readlink -f "$0")")/common.sh"

line() { printf '  %-11s %s\n' "$1" "$2"; }

say "Hamster Heist, $PWD/$RUN"
say ""
state="not running, ./train.sh starts it"
PORT=0
busy && state="training since $(date -d "@$SINCE" '+%F %H:%M')"
[ -e "$UNIT" ] && state="$state; starts by itself when the Pi is switched on"
line State "$state"

if [ -e "$RUN/status.json" ]; then
  stage=$(field stage)
  if [ "$stage" = 8 ]; then
    how="beats the scripted hamsters in $(percent "$(field mastery)") of its matches"
  else
    how="does it in $(percent "$(field mastery)") of its tries, moves on at $(percent "$(field needed)")"
    [ "$stage" = 7 ] && how="beats the scripted hamsters in $(percent "$(field mastery)") of its matches, moves on at $(percent "$(field needed)")"
  fi
  line Played "$(thousands "$(field round)") rounds in $(field hours | awk '{ printf "%.1f", $1 }') hours of training"
  line Lesson "$stage of 8, ${LESSONS[stage - 1]}: $how"
  line Strength "$(field elo) (100 more means winning about 64 % of the matches against its older self)"
  line Speed "$(thousands "$(field per_second)") decisions a second"
  [ -e "$RUN/checkpoint.bin" ] && line Saved "$(minutes_old "$RUN/checkpoint.bin") minutes ago"
  line Replays "$(thousands "$(wc -l 2> /dev/null < "$RUN/replays/index.jsonl")") matches in $RUN/replays"
fi

t=$(temperature) rpm=$(fan)
[ -n "$t" ] && line "This Pi" "$t °C, $([ -n "$rpm" ] && echo "fan at $(thousands "$rpm") turns a minute" || echo "no fan on the fan connector")"
line Space "$(thousands "$(du -sm "$RUN" 2> /dev/null | cut -f 1)") MB used by this training, $(thousands "$(free_mb)") MB free"
[ "$PORT" != 0 ] && line "Web page" "$(address)/ (the game), $(address)/lab.html (the training lab)"
problems | while IFS='|' read -r _ text; do say ""; say "Warning: $text"; done

if [ -e "$DIARY" ]; then
  say ""
  say "Last entries in $DIARY:"
  tail -n 6 "$DIARY" | cut -c 1-110 | sed 's/^/  /'
fi
