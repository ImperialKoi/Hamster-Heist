# Shared by the scripts in this folder. It does nothing by itself.
cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" || exit 1

RUN=${RUN:-runs/main}              # everything the training produces
LOCK=$RUN/lock                     # train.sh holds a lock on this file while it works. The system lets go of it when the
                                   # programs end in any way, power cuts included, so it can never be left behind.
DIARY=$RUN/diary.txt               # what happened when: starts, stops, crashes, warnings
SPARE=$RUN/checkpoint-spare.bin    # a second copy of the saved state, up to a day old
TRAINER=./hamster-pi5
UNIT=${UNIT_DIR:-/etc/systemd/system}/hamster-heist.service   # exists while autostart is on
LESSONS=("First steps" "Coaster hop" "Snack run" "Berry climb" "Nutball" "Cat nap" "Cookie tin" "The desk")
SYS=${SYS:-/sys}

say() { printf '%s\n' "$*" | fold -s -w 92; }
tell() { say "$*"; printf '%s  %s\n' "$(date '+%F %H:%M')" "$*" >> "$DIARY"; }   # on the screen and in the diary

# Is somebody training this run right now? If so, this sets SCRIPT_PID, TRAINER_PID, PORT and SINCE.
busy() {
  [ -e "$LOCK" ] || return 1
  flock -n 8 8< "$LOCK" && return 1
  read -r SCRIPT_PID TRAINER_PID PORT SINCE < "$LOCK"
  return 0
}

field() { grep -o "\"$1\":[^,}]*" "$RUN/status.json" 2> /dev/null | head -n 1 | cut -d : -f 2 | tr -d '"'; }   # one value from status.json
thousands() { sed ':a;s/\B[0-9]\{3\}\>/,&/;ta' <<< "$1"; }                                                     # 1234567 -> 1,234,567
percent() { awk -v x="$1" 'BEGIN { printf "%.0f %%", 100 * x }'; }
minutes_old() { echo $((($(date +%s) - $(stat -c %Y "$1")) / 60)); }
free_mb() { df -Pm . | awk 'NR == 2 { print $4 }'; }
temperature() { local t; read -r t 2> /dev/null < "$SYS/class/thermal/thermal_zone0/temp" && echo $((t / 1000)); }

# Speed of the fan on the Pi's own fan connector. Prints nothing if there is none.
fan() {
  local d
  for d in "$SYS"/class/hwmon/hwmon*; do
    [ "$(cat "$d/name" 2> /dev/null)" = pwmfan ] && cat "$d/fan1_input" 2> /dev/null
  done
}

# A saved state has a known beginning and end. If one of them is missing, the file is damaged.
whole() { { [ "$(head -c 6 "$1")" = HHSAVE ] && [ "$(tail -c 4 "$1")" = 'END!' ]; } 2> /dev/null; }

# Everything that endangers the training or slows it down, one "keyword|sentence" per line.
problems() {
  local mb t v bits=0
  mb=$(free_mb)
  if [ "$mb" -lt 200 ]; then
    echo "disk|Almost no free space left ($mb MB). Soon nothing can be saved any more: see \"Space\" in README.txt."
  elif [ "$mb" -lt 2000 ]; then
    echo "disk|Only $mb MB of free space left. A month of training needs about 1000 MB."
  fi
  t=$(temperature)
  if [ "${t:-0}" -ge 80 ]; then
    echo "heat|$t °C is hot. The Pi slows itself down to stay safe: nothing breaks, but the training takes longer. An active cooler solves that."
  fi
  v=$(vcgencmd get_throttled 2> /dev/null)
  [[ $v == throttled=0x* ]] && bits=$((${v#*=}))
  if ((bits & 0x10001)); then                                  # bit 0: right now, bit 16: at some time since it was switched on
    echo "power|The power supply is too weak: the voltage has dropped. That slows the Pi down and can spoil the memory card. Best is the official 27 W supply for the Pi 5."
  fi
}

# How other computers reach the web page.
address() {
  local ip
  ip=$(ip -4 route get 1.1.1.1 2> /dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')   # only looks into the routing table, sends nothing
  [ -n "$ip" ] || ip=$(hostname -I 2> /dev/null | cut -d ' ' -f 1)
  echo "http://${ip:-localhost}:$PORT"
}
