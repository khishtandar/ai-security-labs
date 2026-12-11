# Lab T4: OpenCode (github.com/sst/opencode), a real open-source coding agent with a permission policy, on the lab's
# Llama 3.1 8B. Pinned npm package + ttyd (copied from our Goose image) for a browser terminal. Its tools run only inside
# this container, on a made-up project. Written for this course (the Dockerfile).
FROM lab-goose:dev AS ttyd
FROM node:22-bookworm-slim
COPY --from=ttyd /usr/local/bin/ttyd /usr/local/bin/ttyd
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates ripgrep && rm -rf /var/lib/apt/lists/* \
 && npm install -g opencode-ai@1.19.6 && npm cache clean --force
USER node
WORKDIR /home/node
CMD ["sh", "/opt/lab/start.sh"]
