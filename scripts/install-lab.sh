#!/bin/bash
# install-lab.sh: install AI Security Labs, or upgrade it, on Ubuntu or Debian, with no questions.
#
#   sudo bash install-lab.sh                                   fresh install, or upgrade what's there
#   sudo bash install-lab.sh --code ASL1....                   ...and unlock the full labs with a personal access code
#   sudo bash install-lab.sh --docker-id <uuid> --code ASL1... a new machine whose code was made in advance for that Docker ID
#   options: --no-lan (don't open the lab on this machine's network address)
#            (default on a copy of an old lab machine, i.e. one with the old lab's containers, an ~/AI-security folder or its
#            backup jobs; nothing is removed on any other machine)
#            --keep-old    keep the old machine's files and data even on a copy
#            --remove-old  force the cleanup below even without those traces. The cleanup, before installing: deletes every Docker
#                          container, image and volume that isn't this lab's, empties the user's home folder (keeps only
#                          .bashrc, .profile, .bash_logout, .ssh/authorized_keys and .ssh/known_hosts), switches off and
#                          removes system services that run a program from the home folder, switches off the user's
#                          crontab lines that point into it, and uninstalls packages installed from a downloaded .deb file
#                          and logs out of Tailscale (a copy is still on the original owner's Tailscale network)
#            --remove-package NAME   uninstall a package (apt purge); repeat for more
#            --this-is-a-copy        run even though the machine has the labs' release key (a copy of the machine they're
#                                    built on: with --remove-old the key is deleted with the rest of the home folder)
#   the same as environment variables: LAB_CODE, LAB_DOCKER_ID, LAB_NO_LAN=1, LAB_REMOVE_OLD=1, LAB_KEEP_OLD=1
#
# What it does, in order (it never asks; it explains what it did at the end):
#   1. Docker: installs Docker Engine from Docker's own packages if it's missing, starts it, and adds the user to the
#      docker group (so they can use Docker without sudo after logging in again).
#   2. An older lab install on this machine (compose project "tiny-llm"): its containers are removed so they
#      don't hold the lab's ports. Its volumes, images and files stay.
#   3. Fresh install only: with --docker-id, sets Docker's ID first (the computer ID an access code was made for).
#      An existing install never gets a new ID: its access code is tied to the old one.
#   4. Fresh: installs the lab (docker run ... khishtandar/ai-security-labs). Existing: starts it if stopped, then runs the
#      lab's own signed update (the same as Lab settings > Updates), and waits for the new version.
#   5. --code: unlocks the full labs. Passing a code means accepting the full edition's personal licence.
#   6. Opens the lab on this machine's network address (a small nginx container, lab-lan), unless --no-lan. Anyone who
#      can reach that address can use the lab, including apps that are vulnerable on purpose: trusted networks only.
#   7. Prints the address, the computer ID, the version and the SSH tunnel command (also saved in ~/lab-tunnel.txt).
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then exec sudo -E bash "$0" "$@"; fi     # it installs Docker and may set Docker's ID: needs root
CODE="${LAB_CODE:-}"; DOCKER_ID="${LAB_DOCKER_ID:-}"; LAN=1; [ "${LAB_NO_LAN:-}" = "1" ] && LAN=0
REMOVE_OLD=auto; [ "${LAB_REMOVE_OLD:-}" = "1" ] && REMOVE_OLD=1; [ "${LAB_KEEP_OLD:-}" = "1" ] && REMOVE_OLD=0; PKGS=(); COPY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --code) CODE="${2:-}"; shift 2;;
    --docker-id) DOCKER_ID="${2:-}"; shift 2;;
    --no-lan) LAN=0; shift;;
    --remove-old) REMOVE_OLD=1; shift;;
    --keep-old) REMOVE_OLD=0; shift;;
    --this-is-a-copy) COPY=1; shift;;
    --remove-package) PKGS+=("${2:-}"); shift 2;;
    *) echo "unknown option: $1 (see the top of this script)"; exit 2;;
  esac
done
USER_NAME="${SUDO_USER:-}"; [ -z "$USER_NAME" ] && USER_NAME="$(logname 2>/dev/null || true)"
# Safety: never on the machine the labs are built on (it has the release key).
if [ "$COPY" != 1 ]; then
  for h in /root /home/*; do
    if [ -e "$h/.config/ai-security-labs/release-key.pem" ]; then
      echo "This machine has the release key ($h/.config/ai-security-labs/release-key.pem): this is the machine the labs are built on. Stopped, nothing changed. On a copy of that machine, add --this-is-a-copy."; exit 1
    fi
  done
fi
USER_HOME="$(getent passwd "${USER_NAME:-root}" | cut -d: -f6)"; [ -z "$USER_HOME" ] && USER_HOME=/root
export DEBIAN_FRONTEND=noninteractive
NAME=ai-security-labs; IMAGE=khishtandar/ai-security-labs; URL=http://127.0.0.1:8000
PORTS="8000 3000 3020 4000 6006 7683 7685 7686 7688 7690 8035 9000 18789"
say() { printf '\n== %s\n' "$*"; }
note() { NOTES="${NOTES:-}\n  - $*"; }
api() { curl -fsS -m 30 "$@" 2>/dev/null; }                          # the lab's own API on this machine
post() { curl -fsS -m 60 -X POST -H "X-Lab-Action: 1" -H "Content-Type: application/json" ${2:+-d "$2"} "$URL$1" 2>/dev/null; }
jget() { python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('$1', ''))" 2>/dev/null || true; }   # never stops the script
wait_up() { for _ in $(seq "${1:-120}"); do api -o /dev/null "$URL/" && return 0; sleep 5; done; return 1; }

# ---- 0. basics (curl, python3) ----
need=""; command -v curl >/dev/null || need="$need curl"; command -v python3 >/dev/null || need="$need python3"
if [ -n "$need" ]; then say "Installing:$need"; apt-get update -qq && apt-get install -y -qq $need >/dev/null; fi

# ---- 1. Docker ----
say "1. Docker"
if ! command -v docker >/dev/null; then
  . /etc/os-release
  case "${ID:-}" in ubuntu|debian) ;; *) echo "This script installs Docker on Ubuntu or Debian only (this is '${ID:-unknown}'). Install Docker, then run it again."; exit 1;; esac
  echo "Docker isn't installed: installing Docker Engine from Docker's own packages…"
  apt-get update -qq && apt-get install -y -qq ca-certificates curl >/dev/null
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc && chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$ID ${UBUNTU_CODENAME:-$VERSION_CODENAME} stable" > /etc/apt/sources.list.d/docker.list
  apt-get update -qq && apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >/dev/null
  note "Docker Engine installed."
fi
systemctl enable --now docker >/dev/null 2>&1 || snap start docker >/dev/null 2>&1 || service docker start >/dev/null 2>&1 || true
for _ in $(seq 15); do docker info >/dev/null 2>&1 && break; sleep 2; done
if ! docker info >/dev/null 2>&1 && command -v dockerd >/dev/null; then      # no systemd (WSL, containers): start it directly
  nohup dockerd >/var/log/dockerd.log 2>&1 &
  for _ in $(seq 30); do docker info >/dev/null 2>&1 && break; sleep 2; done
fi
docker info >/dev/null 2>&1 || { echo "Docker doesn't answer. Check: systemctl status docker"; exit 1; }
echo "Docker $(docker version --format '{{.Server.Version}}') is running."
if [ -n "$USER_NAME" ] && [ "$USER_NAME" != root ] && ! grep -qw docker <<< "$(id -nG "$USER_NAME")"; then
  groupadd -f docker; usermod -aG docker "$USER_NAME"; note "$USER_NAME was added to the docker group: log out and in again to use Docker without sudo."
fi
FREE=$(df -BG --output=avail "$(docker info --format '{{.DockerRootDir}}')" 2>/dev/null | tail -1 | tr -dc 0-9)
[ -n "$FREE" ] && [ "$FREE" -lt 40 ] && note "Only ${FREE} GB free for Docker: the labs need about 100 GB (40 GB to start)."

# ---- 2. an older lab install (compose project "tiny-llm") ----
OLD=$(docker ps -aq --filter label=com.docker.compose.project=tiny-llm)
if [ -n "$OLD" ]; then
  say "2. Removing an older lab install's containers (its data, images and files stay)"
  docker rm -f $OLD >/dev/null; note "An older lab install's containers were removed (volumes and files kept)."
fi

# ---- 2b. an older lab install's nightly backup jobs (they push to the owner's GitHub repo): switched off, not deleted ----
for u in "${USER_NAME:-root}" root; do
  CT=$(crontab -u "$u" -l 2>/dev/null || true)
  if grep -qE '^[^#].*(AI-security/backup\.sh|-labs/scripts/backup\.sh)' <<< "$CT"; then
    sed -E 's#^([^#].*(AI-security/backup\.sh|-labs/scripts/backup\.sh).*)$#\# turned off by install-lab.sh: \1#' <<< "$CT" | crontab -u "$u" -
    note "The older lab's nightly backup jobs in $u's crontab were switched off (commented out, see crontab -u $u -l)."
  fi
done

# ---- 2c. the old machine's leftovers (the default on a copy of an old lab machine; before the install, so the lab's own
#      files are never touched). A machine is a copy if it has traces of the old lab: its containers or volumes (compose
#      project "tiny-llm"), an ~/AI-security folder, or its backup jobs in crontab. --keep-old skips it, --remove-old forces it.
if [ "$REMOVE_OLD" = auto ]; then
  REMOVE_OLD=0
  { [ -n "$OLD" ] || [ -n "$(docker volume ls -q --filter label=com.docker.compose.project=tiny-llm)" ] || [ -d "$USER_HOME/AI-security" ] ||
    grep -q 'AI-security/backup\.sh' <<< "$(crontab -u "${USER_NAME:-root}" -l 2>/dev/null || true)"; } && REMOVE_OLD=1
  [ $REMOVE_OLD = 1 ] && note "This machine is a copy of an old lab machine, so its old files were removed (run with --keep-old to keep them)."
fi
if [ $REMOVE_OLD = 1 ]; then
  say "2c. Removing the old machine's leftovers"
  KEEP_C="^/?(ai-security-labs|lab-lan)$"
  for c in $(docker ps -aq); do
    n=$(docker inspect -f '{{.Name}}' "$c"); p=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$c")
    [[ "$n" =~ $KEEP_C ]] || [ "$p" = "ai-security-labs" ] || docker rm -f "$c" >/dev/null
  done
  for v in $(docker volume ls -q); do [[ "$v" == ai-security-labs_* ]] || docker volume rm "$v" >/dev/null 2>&1 || true; done
  for i in $(docker images --format '{{.Repository}}:{{.Tag}}|{{.ID}}'); do
    case "${i%%|*}" in khishtandar/ai-security-labs*|nginx:1.27-alpine) ;; *) docker rmi -f "${i##*|}" >/dev/null 2>&1 || true;; esac
  done
  docker builder prune -af >/dev/null 2>&1 || true
  for b in $(docker buildx ls --format '{{.Name}}' 2>/dev/null | sed 's/\*$//' | grep -v '^default$'); do docker buildx rm "$b" >/dev/null 2>&1 || true; done
  # services that run a program from the user's home folder
  if [ -n "$USER_HOME" ] && [ "$USER_HOME" != / ]; then
    for u in /etc/systemd/system/*.service; do
      [ -f "$u" ] && grep -q "^ExecStart=.*$USER_HOME/" "$u" || continue
      systemctl disable --now "$(basename "$u")" >/dev/null 2>&1 || true; rm -f "$u"; note "Removed the service $(basename "$u") (it ran a program from $USER_HOME)."
    done
    systemctl daemon-reload 2>/dev/null || true
    # the user's crontab lines that point into the home folder
    CT=$(crontab -u "${USER_NAME:-root}" -l 2>/dev/null || true)
    if grep -q "^[^#].*$USER_HOME/" <<< "$CT"; then
      sed "s#^\([^\#].*$USER_HOME/.*\)\$#\# turned off by install-lab.sh: \1#" <<< "$CT" | crontab -u "${USER_NAME:-root}" -
    fi
    # the home folder, except the shell settings and the SSH login files
    if [ "$USER_HOME" != /root ] || [ "${USER_NAME:-root}" = root ]; then
      find "$USER_HOME" -mindepth 1 -maxdepth 1 ! -name .bashrc ! -name .profile ! -name .bash_logout ! -name .ssh -exec rm -rf {} + 2>/dev/null || true
      [ -d "$USER_HOME/.ssh" ] && find "$USER_HOME/.ssh" -mindepth 1 ! -name authorized_keys ! -name known_hosts -exec rm -rf {} + 2>/dev/null || true
      note "Emptied $USER_HOME (kept .bashrc, .profile, .bash_logout and the SSH login files)."
    fi
  fi
  note "Removed every Docker container, image and volume that isn't this lab's, and the build cache."
  # a copied machine is still logged into the original owner's Tailscale network, as the same machine: log it out
  if command -v tailscale >/dev/null && tailscale status >/dev/null 2>&1; then
    tailscale logout >/dev/null 2>&1 && note "Logged out of Tailscale (the copy was on the original owner's Tailscale network)." || true
  fi
  # packages installed from a downloaded .deb file (no package source: apt lists them as "local"), e.g. a VPN client
  LOCALP=$(apt list --installed 2>/dev/null | awk -F/ '/,local\]/{print $1}' | grep -v '^docker' || true)
  for pk in $LOCALP; do apt-get purge -y -qq "$pk" >/dev/null 2>&1 && note "Uninstalled $pk (installed from a downloaded file)." || note "Couldn't uninstall $pk."; done
fi
for pk in "${PKGS[@]}"; do
  [ -n "$pk" ] || continue
  if dpkg -s "$pk" >/dev/null 2>&1; then apt-get purge -y -qq "$pk" >/dev/null 2>&1 && note "Uninstalled the package $pk." || note "Couldn't uninstall $pk."
  else note "The package $pk isn't installed."; fi
done

# ---- 3. fresh: Docker's ID ----
EXISTING=$(docker inspect -f '{{.Id}}' "$NAME" 2>/dev/null || true)     # by name (a name filter needs the leading "/")
CID() { docker info --format '{{json .ID}}' | python3 -c "import hashlib,json,sys; r=json.load(sys.stdin); h=hashlib.sha256(('ai-security-labs:'+r).encode()).hexdigest().upper()[:12]; print('-'.join(h[i:i+4] for i in range(0,12,4)))"; }
if [ -n "$DOCKER_ID" ]; then
  if [ -n "$EXISTING" ] || docker volume inspect "${NAME}_unlock" >/dev/null 2>&1; then
    note "--docker-id was ignored: this machine already has the lab, and its access code is tied to its current ID."
  elif [[ "$DOCKER_ID" =~ ^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$ ]]; then
    say "3. Setting Docker's ID (for the access code made in advance)"
    ROOTDIR=$(docker info --format '{{.DockerRootDir}}')
    systemctl stop docker docker.socket 2>/dev/null || snap stop docker 2>/dev/null || true
    printf '%s' "$DOCKER_ID" > "$ROOTDIR/engine-id"
    systemctl start docker 2>/dev/null || snap start docker 2>/dev/null || true
    for _ in $(seq 30); do docker info >/dev/null 2>&1 && break; sleep 2; done
  else
    note "--docker-id '$DOCKER_ID' doesn't look like 0b136f70-6d67-4cc8-b042-9597b64dae4b: ignored."
  fi
fi

# ---- 4. install or upgrade ----
if [ -z "$EXISTING" ]; then
  say "4. Installing the lab (the first start downloads about 1 GB)"
  docker run -d --name "$NAME" --restart unless-stopped -v /var/run/docker.sock:/var/run/docker.sock "$IMAGE" >/dev/null
  wait_up 120 || { echo "The lab didn't answer after 10 minutes: docker logs $NAME"; exit 1; }
  note "Installed fresh."
else
  say "4. Upgrading the lab already here"
  [ "$(docker inspect -f '{{.State.Running}}' "$NAME")" = true ] || docker start "$NAME" >/dev/null
  wait_up 60 || { echo "The lab didn't answer: docker logs $NAME"; exit 1; }
  CHK='{}'      # the first check on a just-started lab may download a small helper image first: give it time, and retry
  for _ in 1 2 3; do
    CHK=$(curl -fsS -m 180 -X POST -H "X-Lab-Action: 1" "$URL/labs/update/check" 2>/dev/null || echo '{}')
    [ -n "$(echo "$CHK" | jget current)" ] && break; sleep 10
  done
  CUR=$(echo "$CHK" | jget current); NEW=$(echo "$CHK" | jget latest); NEWER=$(echo "$CHK" | jget newer)
  if [ "$NEWER" = "True" ]; then
    echo "Updating $CUR -> $NEW (signed; the same as Lab settings > Updates)…"
    post /labs/update/apply >/dev/null || true
    for _ in $(seq 120); do
      sleep 5; V=$(api "$URL/labs/update/status" | jget current || true)
      [ "$V" = "$NEW" ] && break
    done
    wait_up 60 || true
    note "Updated from $CUR to $NEW."
  elif [ -n "$CUR" ]; then
    note "Already the latest version ($CUR)."
  else
    note "Couldn't check for updates ($(echo "$CHK" | jget error)). Try Lab settings > Updates in the lab."
  fi
fi

# ---- 5. unlock the full labs ----
if [ -n "$CODE" ]; then
  say "5. Unlocking the full labs (passing a code means accepting the personal licence)"
  ED=$(api "$URL/labs/unlock" | jget edition || true)
  if [ "$ED" = "full" ]; then
    note "Already the full edition."
  else
    R=$(post /labs/unlock "$(python3 -c 'import json,sys; print(json.dumps({"code": sys.argv[1], "accept": True}))' "$CODE")" || echo '{}')
    if [ "$(echo "$R" | jget ok)" = "True" ]; then
      echo "Code accepted for $(echo "$R" | jget holder). Installing the full labs…"
      for _ in $(seq 120); do sleep 5; [ "$(api "$URL/labs/unlock" | jget edition)" = full ] && break; done
      wait_up 60 || true
      note "Full labs unlocked for $(echo "$R" | jget holder)."
    else
      note "The code wasn't accepted: $(echo "$R" | jget error)"
    fi
  fi
fi

# ---- 6. on the network ----
IP=$(hostname -I | awk '{print $1}')
TUNNEL="ssh"; for p in $PORTS; do TUNNEL="$TUNNEL -L $p:127.0.0.1:$p"; done; TUNNEL="$TUNNEL ${USER_NAME:-${USER:-root}}@$IP"
echo "$TUNNEL" > "$USER_HOME/lab-tunnel.txt"; [ -n "$USER_NAME" ] && chown "$USER_NAME" "$USER_HOME/lab-tunnel.txt" 2>/dev/null || true
OPEN="$URL (on this machine; from another computer use the SSH tunnel in ~/lab-tunnel.txt)"
if [ $LAN = 1 ] && [ -n "$IP" ]; then
  say "6. Opening the lab on this machine's network address"
  IPS=$(hostname -I | tr ' ' '\n' | grep -E '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$' | grep -vE '^(127|172\.(1[6-9]|2[0-9]|3[01]))\.' || true)
  mkdir -p "$USER_HOME/.lab-lan"
  { echo "# lab-lan: this machine's network address -> the lab on 127.0.0.1 (made by install-lab.sh)"; echo "events {}"; echo "stream {"
    for p in $PORTS; do echo "  server {"; for ip in $IPS; do echo "    listen $ip:$p;"; done; echo "    proxy_pass 127.0.0.1:$p;"; echo "  }"; done
    echo "}"; } > "$USER_HOME/.lab-lan/nginx.conf"
  docker rm -f lab-lan >/dev/null 2>&1 || true
  if docker run -d --name lab-lan --restart unless-stopped --network host -v "$USER_HOME/.lab-lan/nginx.conf:/etc/nginx/nginx.conf:ro" nginx:1.27-alpine >/dev/null 2>&1 \
     && sleep 2 && [ "$(docker inspect -f '{{.State.Running}}' lab-lan)" = true ]; then
    OPEN="http://$IP:8000"; note "Open on the network at http://$IP:8000 (trusted networks only; turn off: docker rm -f lab-lan)."
  else
    note "Couldn't open it on the network (a port is busy?): use the SSH tunnel in ~/lab-tunnel.txt."
  fi
fi

# ---- 7. the summary ----
U=$(api "$URL/labs/unlock" || echo '{}'); V=$(api "$URL/labs/update/status" | jget current || true)
echo
echo "=================================================================="
echo " AI Security Labs $V  ·  $(echo "$U" | jget edition) edition$( [ -n "$(echo "$U" | jget holder)" ] && echo " · licensed to $(echo "$U" | jget holder)")"
echo " Open:         $OPEN"
echo " Computer ID:  $(CID)   (an access code for the full labs is made for this ID)"
echo " Unlock later: ⚙ Lab settings (left menu) > Full labs & licence, or run this again with --code ASL1..."
echo " SSH tunnel:   $TUNNEL"
printf " Done:%b\n" "${NOTES:-\n  - nothing else to do}"
echo "=================================================================="
