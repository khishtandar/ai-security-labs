# install-lab.sh

Installs or upgrades AI Security Labs on Ubuntu or Debian. No questions.

**1. Install** (at the end it prints this machine's **Computer ID**):

```
curl -fsSL https://raw.githubusercontent.com/khishtandar/ai-security-labs/main/scripts/install-lab.sh | sudo bash
```

**2. Unlock the full labs**: send your Computer ID to the course owner. It's also in the lab: open **Lab settings** (left menu) > **Full labs & licence**, and press **Copy**.

<img src="img/1-lab-settings.png" width="330" alt="Lab settings in the left menu, with Full labs & licence"> <img src="img/2-computer-id.png" width="470" alt="Full labs & licence: this computer's ID and the Copy button">

With the access code you get back, paste it in the same place, tick **I accept** and press **Unlock the full labs**, or run:

```
curl -fsSL https://raw.githubusercontent.com/khishtandar/ai-security-labs/main/scripts/install-lab.sh | sudo bash -s -- --code ASL1...
```

| Option | |
|---|---|
| `--code ASL1...` | unlock the full labs (accepts their personal licence) |
| `--docker-id <uuid>` | fresh install: the Docker ID an access code was made for |
| `--keep-old` | on a copy of an old lab machine, don't remove its old files |
| `--no-lan` | reachable only on this machine |

On a copy of an old lab machine it first removes the old files: everything in the user's home folder except the shell and SSH login files, all other Docker data, and the old services, packages and logins. Run it as the copied user.
