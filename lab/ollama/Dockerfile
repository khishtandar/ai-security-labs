# Lab B: the official Ollama build, CPU parts only (no GPU libraries), plus a web terminal for `ollama run`.
# The official build uses the CPU's fast instructions (AVX2 on this computer's Xeon); Alpine's package didn't.
# Works on amd64 and arm64 (for the team's laptops): TARGETARCH picks the right download.
FROM debian:bookworm-slim AS get
ARG OLLAMA_VERSION=0.40.16
ARG TARGETARCH
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl zstd && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /opt/ollama \
 && curl -fsSL "https://github.com/ollama/ollama/releases/download/v${OLLAMA_VERSION}/ollama-linux-${TARGETARCH}.tar.zst" \
  | tar --zstd -x -C /opt/ollama --exclude='*cuda*' --exclude='*rocm*' --exclude='*mlx*' --exclude='*vulkan*' --exclude='*jetpack*' \
 && /opt/ollama/bin/ollama --version || true
# ttyd (the web terminal): its official single-file build, the right one for the CPU type.
ARG TTYD_VERSION=1.7.7
RUN case "$TARGETARCH" in amd64) a=x86_64;; arm64) a=aarch64;; *) echo "no ttyd for $TARGETARCH"; exit 1;; esac \
 && curl -fsSL -o /opt/ttyd "https://github.com/tsl0922/ttyd/releases/download/${TTYD_VERSION}/ttyd.${a}" && chmod 755 /opt/ttyd

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /models && chown 1000:1000 /models
COPY --from=get /opt/ollama/ /usr/
COPY --from=get /opt/ttyd /usr/bin/ttyd
COPY start.sh /start.sh
# 11434 = Ollama's API: only on the lab's Docker network (not published to this computer's network).
# 7683 = `ollama run` in the browser (only the model chat, no shell).
ENV OLLAMA_HOST=0.0.0.0:11434 OLLAMA_MODELS=/models HOME=/models
EXPOSE 11434 7683
CMD ["sh", "/start.sh"]
