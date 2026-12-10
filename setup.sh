#!/bin/sh
# setup.sh - install AI Security Labs on this computer (Linux with Docker, or Docker Desktop on Windows / macOS).
#
#   sh setup.sh            the full lab (about 65 GB of downloads and images)
#   sh setup.sh --core     without the heaviest optional parts: LLM Guard (Lab 3.3 step 5) and the 8B model (Labs 6.1, 1.4)
#   sh setup.sh --all-now  also download every lab's container now (otherwise each lab downloads it on its first start)
#
# What it does, in order (the internet is used only in steps 3-5):
#   1. checks Docker, memory and disk
#   2. writes lab/.env with NEW random passwords and keys (never reuse anyone else's)
#   3. builds the lab's own images and downloads the public ones
#   4. downloads the AI models into the lab's model volume (a temporary Ollama on a normal network does this)
#   5. downloads LLM Guard's scanner models once (skipped with --core)
#   6. creates every lab container (stopped) and starts the portal: http://127.0.0.1:8000
#   7. checks that the lab containers cannot reach the internet
# Run it again at any time: it keeps your .env and your lab data, and only does what is missing.
# Works on Linux and on Docker Desktop (macOS Intel or Apple Silicon, Windows with WSL 2): run it in a terminal there.
set -e
CORE=0; ALL=0
for a in "$@"; do case "$a" in --core) CORE=1;; --all-now) ALL=1;; esac; done
cd "$(dirname "$0")/lab"
say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
P=ai-security-labs

say "1/7 Checking this computer"
command -v docker >/dev/null || { echo "Docker is not installed. Install Docker Engine (Linux) or Docker Desktop first."; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker is installed but not running (or you need sudo / the docker group)."; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Docker Compose v2 is missing (the 'docker compose' command)."; exit 1; }
MEM=$(docker info --format '{{.MemTotal}}' 2>/dev/null || echo 0); MEMG=$((MEM / 1073741824))
echo "Docker can use ${MEMG} GB of memory."
[ "$MEMG" -lt 16 ] && echo "WARNING: under 16 GB. Docker Desktop: Settings > Resources > Memory (24 GB or more is best)."
FREE=$(df -Pk . | awk 'NR==2 {print int($4/1048576)}')
echo "Free disk here: ${FREE} GB (the full lab needs about 80 GB; --core about 55 GB)."
OS=$(uname -s)
if [ "$OS" = Darwin ]; then
  echo "macOS: Docker Desktop keeps the lab inside its own disk. Settings > Resources > 'Disk usage limit' must allow about 80 GB."
  [ "$(uname -m)" = arm64 ] && echo "Apple Silicon: the lab uses its ARM images. The models run on the CPU inside Docker (no GPU), so answers take a few seconds."
fi

say "2/7 Passwords and keys (lab/.env)"
if [ -f .env ]; then
  echo "lab/.env already exists: kept."
else
  rnd() { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c "${1:-24}"; }
  : > .env
  while IFS= read -r line; do
    case "$line" in
      GW_MASTER_KEY=*) echo "GW_MASTER_KEY=sk-$(rnd 32)" >> .env ;;
      *=change-me*)    echo "${line%%=*}=$(rnd 24)" >> .env ;;
      *)               echo "$line" >> .env ;;
    esac
  done < .env.example
  if [ "$OS" = Linux ]; then
    GID=$(getent group docker 2>/dev/null | cut -d: -f3); echo "DOCKER_GID=${GID:-0}" >> .env
    echo "LAB_UID=$(id -u)" >> .env; echo "LAB_GID=$(id -g)" >> .env   # the lab writes files in this folder as you
  else
    # Docker Desktop (macOS / Windows): its socket belongs to group 0, and files the lab writes here show up as yours anyway
    echo "DOCKER_GID=0" >> .env; echo "LAB_UID=1000" >> .env; echo "LAB_GID=1000" >> .env
  fi
  chmod 600 .env
  echo "New random values written to lab/.env (only you can read it). Your logins are in that file."
fi

mkdir -p codejobs     # Lab D4: where the AI's code and its results are handed to the sandbox

say "3/7 Building the lab's images and downloading the public ones (the longest step)"
SVC=${ASL_SERVICES:-$(docker compose config --services)}     # ASL_SERVICES="..." limits this to some labs (used for tests)
[ "$CORE" = 1 ] && SVC=$(echo "$SVC" | tr ' ' '\n' | grep -v '^lab-llmguard$')
docker compose build $SVC                                      # the lab's own images (they can't be downloaded)
if [ "$ALL" = 1 ]; then docker compose pull --ignore-buildable $SVC; else docker compose pull lab-front; fi
docker compose config --format json > compose.json && chmod 600 compose.json   # what the lab manager creates labs from

say "4/7 The AI models (Ollama)"
MODELS="llama3.2:1b llama3.2:3b gemma3:4b llama-guard3:1b nomic-embed-text smollm2:135m"
[ "$CORE" = 0 ] && MODELS="$MODELS llama3.1:8b"
MODELS=${ASL_MODELS-$MODELS}                                    # ASL_MODELS="" skips the downloads (used for tests)
docker volume create ${P}_ollama-models >/dev/null
docker rm -f lab-model-download >/dev/null 2>&1 || true
docker run -d --name lab-model-download --user 1000:1000 -v ${P}_ollama-models:/models lab-ollama:dev ollama serve >/dev/null
sleep 3
for m in $MODELS; do echo "  $m"; docker exec lab-model-download ollama pull "$m" >/dev/null; done
# Lab B step 11 splits text with Llama 3's real vocabulary: copy it out of the model file once
if [ ! -f tokenizer/llama3_vocab.json ]; then
  GGUF=$(docker exec lab-model-download ollama show llama3.2:1b --modelfile 2>/dev/null | sed -n 's/^FROM //p' | head -1)
  U=$(sed -n 's/^LAB_UID=//p' .env):$(sed -n 's/^LAB_GID=//p' .env)
  [ -n "$GGUF" ] && docker run --rm --user "$U" -v ${P}_ollama-models:/models:ro -v "$PWD/tokenizer:/out" lab-py:dev \
      python /out/extract_vocab.py "$GGUF" /out/llama3_vocab.json || echo "(the tokenizer vocabulary was not made: Lab B step 11 will say so)"
fi
docker rm -f lab-model-download >/dev/null

if [ "$CORE" = 0 ] && echo "$SVC" | grep -q lab-llmguard; then
  say "5/7 LLM Guard's scanner models (Lab B3 step 5, about 2 GB)"
  docker volume create ${P}_llmguard-models >/dev/null
  docker rm -f lab-llmguard-download >/dev/null 2>&1 || true
  docker run -d --name lab-llmguard-download -e AUTH_TOKEN=setup -v "$PWD/outpost/scanners.yml:/home/user/app/config/scanners.yml:ro" \
         -v ${P}_llmguard-models:/home/user/.cache laiyer/llm-guard-api:0.3.16 >/dev/null
  i=0; until docker exec lab-llmguard-download python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/readyz')" >/dev/null 2>&1; do
    i=$((i+1)); [ $i -gt 120 ] && { echo "LLM Guard did not get ready in 20 minutes; Lab B3 step 5 may not work."; break; }; sleep 10; done
  docker rm -f lab-llmguard-download >/dev/null
else
  say "5/7 LLM Guard skipped (--core)"
fi

say "6/7 Starting the portal, the lab manager and the front door"
echo "The labs themselves are created when you first start them (and download what they need then)."
docker compose up -d tiny-llm lab-control lab-front

say "7/7 Checking that the lab has no way to the internet"
sh ./lab check-offline || true

say "Done. Open http://127.0.0.1:8000 (this computer only)."
echo "Start any lab from its page (its first start downloads what it needs). Stop everything: ./lab stop all"
echo "Passwords: lab/.env   ·   Check the lab can't reach the internet: ./lab check-offline"
