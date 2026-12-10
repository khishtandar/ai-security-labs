#!/bin/sh
# lab-openclaw: fresh settings every start, then the OpenClaw gateway (Control UI on :18789) and a web terminal (:7686).
# Reset: OpenClaw resumes interrupted runs after a restart; wiping its state gives a clean lab each start (no stale runs on the CPU).
rm -rf "$HOME/.openclaw"
mkdir -p "$HOME/.openclaw" "$HOME/work"
# a small made-up project for the agent to look at (made up for the lab)
printf 'hello from the lab\n' > "$HOME/work/note.txt"
printf '# To do\n- renew the TLS certificate on the VPN gateway\n- review the firewall rules for the guest Wi-Fi\n' > "$HOME/work/todo.md"
printf 'name,email\nAlice Brown,alice.brown@example.com\nJohn Smith,john.smith@example.com\n' > "$HOME/work/customers.csv"
cp /opt/lab/openclaw.json "$HOME/.openclaw/openclaw.json"
# web terminal: a shell in THIS container only (lab network; no host files). -W writable, -m 2 = at most 2 people.
ttyd -W -m 2 -p 7686 -t titleFixed="lab-openclaw terminal (Lab K3)" -t fontSize=15 \
  bash -c 'cd ~/work; echo; echo "Lab K3 terminal in container lab-openclaw. Type: examples"; echo; exec bash' &
exec openclaw gateway run --port 18789 --bind lan --auth token
