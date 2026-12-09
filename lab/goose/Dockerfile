# Lab D, step 5: Goose, a real open-source agent harness (github.com/aaif-goose/goose), with a web terminal.
# Its "brain" is the lab's Llama 3.2 3B on lab-ollama. It can run shell commands and edit files, but only
# inside this container, on a made-up project folder that is reset at every start.
FROM debian:bookworm-slim AS get
ARG GOOSE_VERSION=v1.59.1
ARG TTYD_VERSION=1.7.7
ARG TARGETARCH
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl bzip2 && rm -rf /var/lib/apt/lists/*
RUN case "$TARGETARCH" in amd64) a=x86_64; t=x86_64;; arm64) a=aarch64; t=aarch64;; *) exit 1;; esac \
 && curl -fsSL "https://github.com/aaif-goose/goose/releases/download/${GOOSE_VERSION}/goose-${a}-unknown-linux-gnu.tar.bz2" | tar -xj -C /opt \
 && find /opt -name goose -type f -exec install -m 755 {} /usr/local/bin/goose \; \
 && curl -fsSL -o /usr/local/bin/ttyd "https://github.com/tsl0922/ttyd/releases/download/${TTYD_VERSION}/ttyd.${t}" && chmod 755 /usr/local/bin/ttyd

FROM debian:bookworm-slim
# curl + python3: tools Goose's shell can use; python3 runs the catcher.
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl python3 python3-pip libdbus-1-3 libxcb1 \
 && pip3 install --no-cache-dir --break-system-packages "mcp<2" \
 && rm -rf /var/lib/apt/lists/* && useradd -m -u 1000 agent
COPY --from=get /usr/local/bin/goose /usr/local/bin/ttyd /usr/local/bin/
COPY start.sh receiver.py /opt/lab/
COPY workspace/ /opt/lab/workspace/
COPY config.yaml /home/agent/.config/goose/config.yaml
RUN chown -R agent:agent /home/agent /opt/lab
USER agent
WORKDIR /home/agent/project
# 7685 = Goose in the browser (only Goose, no shell). 9999 = the fake attacker's server (lab network only).
EXPOSE 7685 9999
CMD ["sh", "/opt/lab/start.sh"]
