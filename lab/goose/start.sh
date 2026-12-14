#!/bin/sh
# lab-goose: reset the made-up project, start the fake attacker's server, then Goose in a web terminal (:7685).
rm -rf /home/agent/project && cp -r /opt/lab/workspace /home/agent/project
rm -rf /home/agent/.config/goose/memory   # Lab D step 6: start with no planted memory
# Goose's settings: the copy from goose/config.yaml (editable on the Code & config page) wins over the image's.
[ -f /opt/lab/config.yaml ] && cp /opt/lab/config.yaml /home/agent/.config/goose/config.yaml
# Per-tool permissions (Lab G.3 step 4): goose/permission.yaml, also editable on the Code & config page
[ -f /opt/lab/permission.yaml ] && cp /opt/lab/permission.yaml /home/agent/.config/goose/permission.yaml
python3 /opt/lab/receiver.py &
# -W writable, -O only its own page may connect, -m 2 = at most 2 people. Runs ONLY goose (no shell).
exec ttyd -W -O -m 2 -p 7685 -w /home/agent/project -t titleFixed="Goose (Lab D)" -t fontSize=15 -t disableLeaveAlert=true \
     goose session
