# install-lab.sh

Installs or upgrades AI Security Labs on Ubuntu or Debian. No questions.

**1. Install** (at the end it prints this machine's **Computer ID**):

```
curl -fsSL https://raw.githubusercontent.com/khishtandar/ai-security-labs/main/scripts/install-lab.sh | sudo bash
```

**2. Unlock the full labs**: send the Computer ID to the course owner. With the access code you get back, either paste it in the lab (**Lab settings > Full labs & licence**) or run:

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
