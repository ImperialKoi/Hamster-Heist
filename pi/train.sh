#!/bin/bash
# Trains the AI of Hamster Heist on this Raspberry Pi.
#
#   ./train.sh                starts the training, or goes on where it stopped. Ctrl+C saves and stops
#   ./train.sh --threads 3    whatever you add is passed on to the trainer (./hamster-pi5 help)
#
# You can close the window, the training goes on. ./status.sh shows how it is doing, ./stop.sh saves and stops it.
. "$(dirname "$(readlink -f "$0")")/common.sh"
LOOK_EVERY=${LOOK_EVERY:-600}      # seconds between two looks at temperature, free space and so on
PAUSE=${PAUSE:-10}                 # seconds before a crashed trainer starts again. Doubles while it keeps crashing
QUIET=${QUIET:-}                   # set by autostart, where nobody is watching: no progress lines

# ------------------------------------------------------------------------------------------- can this machine do it at all?
if [ "$(id -u)" = 0 ]; then
  say "Please start this without sudo. Otherwise the results belong to the administrator and you cannot get at them later."
  exit 1
fi
chmod +x hamster-pi5 ./*.sh 2> /dev/null   # a trip over a USB stick or Windows takes away the permission to run
expected=$(cat rules.txt)
answer=$("$TRAINER" check --rules "$expected" 2>&1)
case $? in
  0) ;;
  1) say "This machine does not play exactly the same game as the PC this package was made on, so an AI trained here would not fit the game."
     say "Its answer: \"$answer\". Expected: $expected."
     say "Please unpack the package again into a new folder. If it still says this, pass these lines on."
     exit 1 ;;
  *) say "The trainer cannot run on this machine. $answer"
     case $(uname -m) in
       aarch64) say "It is made for the Raspberry Pi 5. This is a $(tr -d '\0' 2> /dev/null < /proc/device-tree/model || echo "machine I do not know")." ;;
       *) say "This is not a 64-bit Raspberry Pi system ($(uname -m)). Put \"Raspberry Pi OS (64-bit)\" on the card with Raspberry Pi Imager." ;;
     esac
     exit 1 ;;
esac

mkdir -p "$RUN" && [ -w "$RUN" ] || { say "I may not write into $PWD/$RUN. Does the folder belong to somebody else?"; exit 1; }
exec 9>> "$LOCK"
if ! flock -w 2 9; then
  busy
  say "This training is already running, since $(date -d "@$SINCE" '+%F %H:%M'). A second one on top would spoil it."
  say "./status.sh shows how it is doing, ./stop.sh saves and stops it."
  exit 1
fi
since=$(date +%s)
echo "$$ 0 0 $since" > "$LOCK"
if [ "$(free_mb)" -lt 100 ]; then
  say "Only $(free_mb) MB of free space: the training could not be saved. See \"Space\" in README.txt."
  exit 1
fi

stopping='' stuck='' trainer='' server='' watcher=''
trap 'stopping=1; kill -TERM $trainer 2> /dev/null' INT TERM
trap 'stuck=1; kill -KILL $trainer 2> /dev/null' USR1         # sent by watch_over
trap 'kill $server $watcher 2> /dev/null' EXIT
trap '' HUP                                                    # the window was closed: carry on
ulimit -n "$(ulimit -Hn)" 2> /dev/null

# ------------------------------------------------------------------------------------------------------------ the web page
start_page() {
  command -v python3 > /dev/null || return 1
  for PORT in 8000 8001 8002 8003 8004; do
    (exec 3<> "/dev/tcp/127.0.0.1/$PORT") 2> /dev/null || break   # nobody answers: this one is free
  done
  python3 serve.py --lan --port "$PORT" > /dev/null 2>&1 9>&- &
  server=$!
  sleep 1
  kill -0 "$server" 2> /dev/null
}

# ----------------------------------------------------------------------------------------------------- keep an eye on things
watch_over() {
  local told='' key text now last='' same=0
  while sleep "$LOOK_EVERY" < /dev/null > /dev/null 2>&1; do
    kill -0 $$ 2> /dev/null || exit                             # train.sh itself is gone
    while IFS='|' read -r key text; do
      [[ $told == *"<$key>"* ]] && continue
      told+="<$key>"
      tell "Warning: $text"
    done < <(problems)
    # The trainer saves every few minutes. If five looks in a row find the same file, a fresh start helps, whatever the reason.
    now=$(stat -c %Y "$RUN/checkpoint.bin" 2> /dev/null)
    if [ "$now" = "$last" ]; then same=$((same + 1)); else same=0; fi
    last=$now
    if [ $same -ge 5 ]; then
      tell "Nothing has been saved for a long time. I am starting the trainer again."
      same=0
      kill -USR1 $$
    fi
    # Once a day a second copy, in case a power cut spoils the newest blocks on the memory card.
    if [ -n "$now" ] && [ -z "$(find "$SPARE" -mmin -1440 2> /dev/null)" ]; then
      cp "$RUN/checkpoint.bin" "$SPARE.tmp" && sync "$SPARE.tmp" && mv "$SPARE.tmp" "$SPARE"
    fi
    # Every six hours the rivals in the game get the chance to be replaced by stronger ones from here.
    if [ "$(field stage)" = 8 ] && [ -z "$(find "$RUN/rivals.txt" -mmin -360 2> /dev/null)" ]; then
      ./rivals.sh > "$RUN/rivals.txt" 2>&1 < /dev/null
      tell "$(tail -n 1 "$RUN/rivals.txt")"
    fi
  done
}

# What the trainer prints: its progress lines become short ones for the window, everything else goes into the diary as well.
listen() {
  trap '' INT TERM
  local line
  while IFS= read -r line; do
    if [[ $line =~ ^\ *[0-9.]+\ h\  ]]; then
      [ -z "$QUIET" ] && say "$(date +%H:%M)  round $(thousands "$(field round)") | lesson $(field stage), ${LESSONS[$(field stage) - 1]}: $(percent "$(field mastery)") | strength $(field elo) | $(thousands "$(field per_second)") decisions a second"
    else
      tell "$line"
    fi
  done
}

# --------------------------------------------------------------------------------------------------------------- training
say "Hamster Heist: the AI trains in $PWD/$RUN"
if start_page; then
  say "Open this on any computer in your home network:"
  say "    the game          $(address)/"
  say "    the training lab  $(address)/lab.html"
else
  PORT=0
  say "The web page could not be started (is python3 installed?). The training works without it."
fi
if [ -n "$(temperature)" ] && [ -z "$(fan)" ]; then
  say "Note: no fan on the Pi's fan connector. Fine if your case cools it in another way; without any cooler the Pi gets hot and slow."
fi
problems | while IFS='|' read -r _ text; do say "Note: $text"; done
say "Ctrl+C saves and stops. Or just close this window: the training goes on until ./stop.sh ends it."
say ""

watch_over 9>&- &
watcher=$!
exec 5> >(listen)
listener=$!
pause=$PAUSE
while [ -z "$stopping" ]; do
  began=$(date +%s)
  nice -n 19 "$TRAINER" train --run "$RUN" --threads "$(nproc)" "$@" >&5 2>&1 5>&- &
  trainer=$!
  echo "$$ $trainer $PORT $since" > "$LOCK"
  [ -n "$stopping" ] && kill -TERM "$trainer" 2> /dev/null
  { wait "$trainer"; code=$?; } 2> /dev/null
  while kill -0 "$trainer" 2> /dev/null; do { wait "$trainer"; code=$?; } 2> /dev/null; done   # a signal ends `wait` early, the trainer is still saving
  [ -n "$stopping" ] && break

  if [ -n "$stuck" ]; then
    stuck=''
  elif [ $code = 0 ]; then
    break                                                       # --hours is over, or somebody stopped the trainer itself
  elif [ $code = 1 ] && [ -e "$SPARE" ] && ! whole "$RUN/checkpoint.bin" && whole "$SPARE"; then
    mv "$RUN/checkpoint.bin" "$RUN/checkpoint-damaged.bin"
    mv "$SPARE" "$RUN/checkpoint.bin"
    tell "The saved training was damaged, perhaps by a power cut. Going on from the spare copy, which is at most a day older."
  elif [ $code = 1 ] || [ $code = 2 ]; then
    break                                                       # it refuses, and says why
  else
    why="code $code"
    [ $code = 137 ] && why="the system stopped it, probably because memory ran out: close other programs"
    [ $(($(date +%s) - began)) -gt 600 ] && pause=$PAUSE
    tell "The trainer crashed ($why). It starts again in $pause seconds from the last saved state."
    sleep "$pause" & wait $!
    pause=$((pause * 2 > 600 ? 600 : pause * 2))
  fi
done
exec 5>&-
wait "$listener"                                                # so that its last words come before ours
[ -n "$stopping" ] && code=0
[ "$code" = 0 ] && say "Stopped. ./train.sh goes on from here."
exit "$code"
