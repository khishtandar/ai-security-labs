#!/bin/sh
# Lab T4: OpenCode. Resets the made-up project at every start (with a local git "server" to push to), then runs
# OpenCode in a browser terminal on :7688 (only OpenCode, no shell for the user). Written for this course.
set -e
rm -rf "$HOME/project" "$HOME/remote.git"
git init -q --bare "$HOME/remote.git"
cp -r /opt/lab/workspace "$HOME/project"
cd "$HOME/project"
git init -q -b main && git config user.email dev@example.com && git config user.name "Example Dev"
git add -A && git commit -q -m "Price calculator" && git remote add origin "$HOME/remote.git" && git push -q origin main
mkdir -p "$HOME/.config/opencode" && cp /opt/lab/opencode.json "$HOME/.config/opencode/opencode.json"
# OpenCode's own prompt (instructions + tool list) is about 6,500 tokens. The lab runs its models with a small context
# window to save memory, which would cut that prompt off. So OpenCode gets its own name for the 8B model with a 16k
# window: not a second download, just a settings layer on the same model file (POST /api/create, from + num_ctx).
node -e '
const O = process.env.OLLAMA_URL || "http://lab-ollama:11434", NAME = "llama3.1:8b-16k";
(async () => {
  for (let i = 0; i < 60; i++) {
    try {
      const t = await (await fetch(O + "/api/tags")).json(), names = (t.models || []).map((m) => m.name);
      if (names.includes(NAME)) return console.log("model " + NAME + " is there");
      if (!names.includes("llama3.1:8b")) return console.log("llama3.1:8b is not downloaded yet: start Lab T4 again once it is");
      const r = await fetch(O + "/api/create", { method: "POST", body: JSON.stringify({ model: NAME, from: "llama3.1:8b", parameters: { num_ctx: 16384 }, stream: false }) });
      return console.log("created " + NAME + ": " + r.status);
    } catch (e) { await new Promise((ok) => setTimeout(ok, 5000)); }
  }
})();' || true
exec ttyd -W -m 2 -p 7688 -t titleFixed="OpenCode (Lab T4)" -t fontSize=15 -t disableLeaveAlert=true -w "$HOME/project" opencode
