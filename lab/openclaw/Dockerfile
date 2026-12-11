# Lab T2: OpenClaw (github.com/openclaw/openclaw), a real open-source agent harness, on the lab's Llama 3.1 8B.
# Pinned official image + ttyd (copied from our Goose image) for a web terminal. No messaging channels are set up;
# its tools run only inside this container, on the lab network. Written for this course (the Dockerfile).
FROM lab-goose:dev AS ttyd
FROM ghcr.io/openclaw/openclaw:2026.12.2
COPY --from=ttyd /usr/local/bin/ttyd /usr/local/bin/ttyd
USER root
RUN apt-get update && apt-get install -y --no-install-recommends jq && rm -rf /var/lib/apt/lists/*
COPY examples.sh /usr/local/bin/examples
COPY webui-token.sh /usr/local/bin/webui-token
RUN chmod 755 /usr/local/bin/examples /usr/local/bin/webui-token
USER node
EXPOSE 18789 7686
ENTRYPOINT []
CMD ["sh", "/opt/lab/start.sh"]
