#!/bin/bash
# Starts the training by itself whenever the Raspberry Pi is switched on, also after a power cut.
#
#   ./autostart.sh on        ./autostart.sh off
#
# "on" adds one small file to the system (/etc/systemd/system/hamster-heist.service) and has the system start it with
# everything else. "off" stops it and removes both again. Nothing else is touched. Only the administrator may do that,
# which is why you may be asked for your password.
. "$(dirname "$(readlink -f "$0")")/common.sh"
NAME=$(basename "$UNIT")

command -v systemctl > /dev/null || { say "This system does not use systemd, so I cannot set this up."; exit 1; }
case ${1:-} in
  on)
    sudo tee "$UNIT" > /dev/null << END || exit 1
# Made by $PWD/autostart.sh. "./autostart.sh off" removes it.
[Unit]
Description=Hamster Heist: trains the AI

[Service]
User=$(id -un)
Environment=QUIET=1
ExecStart=/bin/bash "${PWD//%/%%}/train.sh"
# If memory runs out and the system stops the trainer, train.sh starts it again. Do not end the service because of that.
OOMPolicy=continue

[Install]
WantedBy=multi-user.target
END
    sudo systemctl daemon-reload && sudo systemctl enable "$NAME" || exit 1
    say "On: from now on the training starts together with the Raspberry Pi."
    if busy; then
      say "It is already running at the moment, so nothing else happens now."
    else
      sudo systemctl start "$NAME" && say "It has just started. ./status.sh shows how it is doing, ./stop.sh saves and stops it until the next start of the Pi."
    fi
    say "If you ever move or rename this folder, run ./autostart.sh on again." ;;
  off)
    [ -e "$UNIT" ] || { say "It was not on."; exit 0; }
    sudo systemctl disable --now "$NAME"                       # stops it as well; train.sh saves first
    sudo rm -f "$UNIT" && sudo systemctl daemon-reload || exit 1
    say "Off: the training is saved and only runs when you start it with ./train.sh." ;;
  *)
    say "The training $([ -e "$UNIT" ] && echo "starts" || echo "does not start") by itself when the Raspberry Pi is switched on."
    say "Change that with ./autostart.sh on or ./autostart.sh off" ;;
esac
