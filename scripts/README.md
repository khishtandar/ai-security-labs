# install-lab.sh

Installs AI Security Labs on Ubuntu or Debian, or upgrades an existing install. It never asks a question.

## Run it

```
curl -fsSL https://raw.githubusercontent.com/khishtandar/ai-security-labs/main/scripts/install-lab.sh | sudo bash
```

With a personal access code for the full labs:

```
curl -fsSL https://raw.githubusercontent.com/khishtandar/ai-security-labs/main/scripts/install-lab.sh | sudo bash -s -- --code ASL1...
```

| Option | What it does |
|---|---|
| `--code ASL1...` | Unlocks the full labs with your access code. Passing a code means you accept the full edition's personal licence. |
| `--docker-id <uuid>` | Fresh installs only: sets Docker's ID, for an access code that was made in advance for that ID. |
| `--no-lan` | Keeps the lab reachable only on this machine (use the SSH tunnel from another computer). |
| `--remove-old` | For a copy of an old lab machine you're handing over. Before installing, it also deletes every Docker container, image and volume that isn't this lab's, **empties the user's home folder** (keeps only `.bashrc`, `.profile`, `.bash_logout` and the SSH login files `authorized_keys` and `known_hosts`), removes system services that run a program from the home folder, switches off the user's crontab lines that point into it, uninstalls packages that were installed from a downloaded `.deb` file, and logs out of Tailscale (a copy is still on the original owner's Tailscale network). |
| `--remove-package NAME` | Uninstalls a package by name (repeat for more). |
| `--this-is-a-copy` | Runs even on a machine that has the labs' release key, i.e. a copy of the machine the labs are built on (with `--remove-old` the key is deleted with the home folder). |

The same options work as environment variables: `LAB_CODE`, `LAB_DOCKER_ID`, `LAB_NO_LAN=1`, `LAB_REMOVE_OLD=1`.

A copy of an old lab machine, cleaned and unlocked in one go:

```
curl -fsSL https://raw.githubusercontent.com/khishtandar/ai-security-labs/main/scripts/install-lab.sh | sudo bash -s -- --remove-old --code ASL1...
```

## What it does

1. **Docker**: installs Docker Engine from Docker's own packages if it's missing, starts it, and adds you to the `docker` group.
2. **Fresh machine**: installs the lab and waits until it answers.
3. **Lab already installed**: starts it if needed and runs the lab's own signed update (the same as **Lab settings > Updates**). An existing install keeps its Docker ID, so its access code keeps working.
4. **Access code**: unlocks the full labs.
5. **Network**: opens the lab on this machine's address, so other computers on your network can use it. Use trusted networks only: some lab apps are vulnerable on purpose. It also saves an SSH tunnel command in `~/lab-tunnel.txt`.
6. **Summary**: prints the address, the version and edition, the computer ID, and what it did.

Without `--remove-old` it deletes no data. Run it again any time to upgrade.

On a copy of an older lab machine, it also removes the old lab's containers (their data stays) and switches off that
machine's nightly backup jobs (commented out in crontab, not deleted), so the copy doesn't push to the original's repository.

## What you need

- Ubuntu or Debian (other Linux: install Docker first), x86 or ARM
- `sudo` (or run as root)
- Internet for the downloads
- About 100 GB of free disk (40 GB to start), 24-32 GB of memory

## Afterwards

- Open the address it prints (or `http://127.0.0.1:8000` on the machine itself).
- Your passwords: **Lab settings > Passwords**.
- Unlock later: **Lab settings > Full labs & licence**, or run the script again with `--code`.
- Stop the network access: `docker rm -f lab-lan`
