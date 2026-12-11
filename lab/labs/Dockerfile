# One small image for the lab services of Labs D, E, G, H and I (Lab C uses its own, with Chroma).
# Each lab runs it as its own container with its own command (see compose.yaml), so each can be started
# and stopped on its own. The model comes from Lab B's lab-ollama.
# Real open-source tool bundled for Lab I: gitleaks (the real secret scanner), a single static binary.
FROM python:3.12-alpine
ARG GITLEAKS_VERSION=8.21.2
ARG TARGETARCH
# the right build for this computer: Intel/AMD (x64) or Apple Silicon / ARM (arm64)
RUN case "${TARGETARCH:-amd64}" in arm64) a=arm64;; *) a=x64;; esac \
 && wget -qO /tmp/gl.tar.gz "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_${a}.tar.gz" \
 && tar xzf /tmp/gl.tar.gz -C /usr/local/bin gitleaks && rm /tmp/gl.tar.gz
WORKDIR /labs
COPY *.py ./
ENV PYTHONUNBUFFERED=1
