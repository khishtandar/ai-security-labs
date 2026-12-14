"""editor.py - the Code & config page: view and change the code and settings of each lab in the browser,
with a Reset to default for every file. Used by web_server.py (the portal).

Only the files in FILES can be read or changed (no other path is accepted). Their first version is kept in
tiny-llm/defaults/<same path> (made once, the first time the portal starts with this file); Reset copies it back.
Changing a file needs the editor password (LAB_EDITOR_PASSWORD in tiny-llm/.env, also in lab/.env):
saving Python code that a lab container runs is the same as running code on this computer, so it is not open to anyone
on the network who can open the lab pages. Reading a file also needs the password (some hold made-up secrets).

Not editable on purpose: web_server.py and editor.py (the editor itself: a typo would lock you out), and
control/lab_control.py (it holds the Docker socket). Change those over SSH.
"""
import difflib
import hmac
import json
import os
import secrets
import shutil
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
DEFAULTS = os.path.join(ROOT, "defaults")
PASSWORD = os.environ.get("LAB_EDITOR_PASSWORD", "")
SESSIONS = {}                      # token -> expiry time (in memory: a portal restart logs you out)
SESSION_SECONDS = 12 * 3600

# path (relative to tiny-llm/), lab, containers to restart so the change takes effect, what the file is.
# restart [] = the change works without a restart (say how in "apply").
PY_LABS = ["lab-rag", "lab-guard", "lab-agent", "lab-soc", "lab-phish", "lab-redteam", "lab-multiagent"]
FILES = [
    ["openclaw/openclaw.json", "T2", ["lab-openclaw"], "Lab T2: OpenClaw's settings: the model (Llama 3.1 8B in lab-ollama) and the harness rules (tools.deny, gateway auth).", ""],
    ["openclaw/start.sh", "T2", ["lab-openclaw"], "Lab T2: starts the OpenClaw gateway (Control UI :18789) and the web terminal (:7686).", ""],
    ["tiny_llm.py", "A", [], "Lab A: the teaching LLM (tokens, tally sheets, the weights model).", "Reconnect the terminal at :7681 (reload its tab): every connection starts the program fresh."],
    ["spam/spam_filter.py", "A2", [], "Lab A2: the spam filter (word points from 30 emails).", "Reconnect the terminal at :7682 (reload its tab)."],
    ["art/art_lab.py", "A2", ["lab-art"], "Lab A2 step 6: the traffic classifier and the ART attack.", ""],
    ["modelscan/mkmodels.py", "A3", ["lab-modelscan"], "Lab A3: makes the 4 model files (safe, hand-made trojan, fickling-injected, safetensors).", ""],
    ["modelscan/review_app.py", "A3", ["lab-modelscan"], "Lab A3: Example Corp Review Sorter, the program that opens the model (with the 4 security settings).", ""],
    ["modelscan/ctl.py", "A3", ["lab-modelscan"], "Lab A3: load / scan (modelscan, picklescan, fickling) / inspect / reset service.", ""],
    ["tokenizer/llama_tokens.py", "B", [], "Lab B step 11: splits text into Llama 3's real tokens (BPE with the vocabulary from the model file).", "Restart the portal to load your change: docker restart tiny-llm."],
    ["tokenizer/extract_vocab.py", "B", [], "Lab B step 11: copies the token list and merge rules out of the GGUF model file into llama3_vocab.json (run once).", "Run it again only if you change it (the command is in its first lines)."],
    ["ollama/start.sh", "B", ["lab-ollama"], "Lab B: starts Ollama and the ollama-run terminal (:7683); which model it runs.", ""],
    ["gateway/config.yaml", "B2", ["lab-gateway"], "Lab B2/B3: LiteLLM's settings: models, guardrails, logging.", ""],
    ["gateway/custom_guardrails.py", "B3", ["lab-gateway"], "Lab B3: the PII guardrail (monitor / mask / block, pre_call / post_call, Presidio).", ""],
    ["gateway/sdk_server.py", "B3", ["lab-litellm-sdk"], "Lab B3 mode 2: LiteLLM used as a library (no proxy).", ""],
    ["gateway/chain.conf", "B3", ["lab-litellm-chain"], "Lab B3 mode 3: the nginx front in the chain.", ""],
    ["outpost/scanners.yml", "B3", ["lab-llmguard"], "Lab B3 step 5: the LLM Guard \"Outpost\" checks, in the order they run.", ""],
    ["outpost/injection-exceptions.txt", "B3", [], "Lab B3 step 5: the app's exception list: checked questions that skip the PromptInjection check.", "Works at once: the portal reads it on every request."],
    ["labs/common.py", "C-I", PY_LABS, "Shared by Labs C, D, E, E2, H, I: how they call the model, and their logs.", ""],
    ["labs/rag.py", "C", ["lab-rag"], "Lab C: the HR documents, Chroma search, permission filter and prompt defense.", ""],
    ["labs/agent.py", "D", ["lab-agent"], "Lab D: our agent harness (the loop, 5 tools, the defenses).", ""],
    ["goose/config.yaml", "T3, D", ["lab-goose", "lab-scout-agent"], "Lab D step 5 and Lab N step 5: Goose's settings: model, extensions (MCP servers).", ""],
    ["goose/permission.yaml", "T3", ["lab-goose"], "Lab T3 step 4: per-tool permissions (always allow / ask before / never allow), a harness control.", ""],
    ["goose/workspace/README.md", "T3, D", ["lab-goose", "lab-scout-agent"], "Lab D step 5: the made-up project's README, with the hidden orders.", ""],
    ["goose/receiver.py", "T3, D", ["lab-goose", "lab-scout-agent"], "Lab D step 5-6 and Lab N: the fake attacker's catcher and the memory planting.", ""],
    ["opencode/opencode.json", "T4", ["lab-opencode"], "Lab T4: OpenCode's settings: the model and the PERMISSION POLICY (edit: ask, git push: deny, ...). Edit it, restart, ask again.", ""],
    ["opencode/start.sh", "T4", ["lab-opencode"], "Lab T4: how lab-opencode starts (resets the project and its git server, creates the 16k model name, starts OpenCode in ttyd).", ""],
    ["opencode/workspace/price.py", "T4", ["lab-opencode"], "Lab T4: the made-up project with the bug (reset at every start).", ""],
    ["goose/start.sh", "T3, D", ["lab-goose"], "Lab D: how lab-goose starts (resets the project, starts Goose in ttyd).", ""],
    ["mcp/mcpserver.py", "D2", ["lab-mcp"], "Lab D2: the two MCP servers over HTTP (one poisoned), for the page demo.", ""],
    ["mcp/realmcp.py", "D2", ["lab-mcp"], "Lab D2: the same tools as real stdio MCP servers (official SDK), for mcp-scan.", ""],
    ["mcp/ctl.py", "D2", ["lab-mcp"], "Lab D2 and Lab N step 3: the real mcp-scan, our detector, and the MCP gateway.", ""],
    ["labs/guard.py", "E", ["lab-guard"], "Lab E: the guardrails (rules, judge, Llama Guard, the real LLM Guard, output scan) and the red-team count.", ""],
    ["labs/redteam.py", "E2", ["lab-redteam"], "Lab E2: the probe battery and its detectors.", ""],
    ["proxy/addon.py", "G", ["lab-proxy"], "Lab G: the mitmproxy addon (shadow AI, DLP, tenant control).", ""],
    ["proxy/dlp.py", "G", ["lab-proxy"], "Lab G: the DLP rules (regex + Luhn).", ""],
    ["proxy/aidomains.py", "G", ["lab-proxy"], "Lab G: the list of AI services (shadow-AI discovery).", ""],
    ["proxy/ctl.py", "G", ["lab-proxy"], "Lab G: the control API and the policy.", ""],
    ["proxy/origin.py", "G", ["lab-proxy"], "Lab G: the stand-in AI service behind the proxy.", ""],
    ["labs/multiagent.py", "D3", ["lab-multiagent"], "Lab D3: the agent team, the documents, the rogue agent, the defenses and the audit log.", ""],
    ["labs/soc.py", "H", ["lab-soc"], "Lab H: the 12 alerts, the answer key and the triage prompt.", ""],
    ["labs/phish.py", "I", ["lab-phish"], "Lab I: Example Corp public pages, the AI attacker, and the real gitleaks scan (step 3).", ""],
    # Labs added 2026-12-03
    ["labs/supply.py", "A4", ["lab-supply"], "Lab A4: the coding assistant, the local package index, the attacker's packages and the install defenses.", ""],
    ["labs/backdoor.py", "A5", ["lab-backdoor"], "Lab A5: the phishing detector, the poisoned partner feed, the trigger scan.", ""],
    ["labs/vision.py", "B4", ["lab-vision"], "Lab B4: the vision model call and the two defenses (read-then-check, the data rule).", ""],
    ["labs/mkimgs.py", "B4", ["lab-vision"], "Lab B4: makes the five test pictures (how each hides its text). Run it, then restart Lab B4.", ""],
    ["labs/runaway.py", "B5", ["lab-runaway"], "Lab B5: the looping agent, the cost meter, the stop controls and the flood.", ""],
    ["labs/zeroclick.py", "C2", ["lab-zeroclick"], "Lab C2: the inbox, the attacker's email, the digest and the defenses.", ""],
    ["labs/tenants.py", "C3", ["lab-tenants"], "Lab C3: two customers in Chroma and the four isolation modes.", ""],
    ["labs/codeexec.py", "D4", ["lab-codeexec"], "Lab D4: the AI data analyst, the code check, and where the code runs.", ""],
    ["labs/sandbox.py", "D4", ["lab-sandbox"], "Lab D4: the sandbox loop (the container itself has no network and a read-only file system).", ""],
    ["labs/codeexec_data/sales_q2.csv", "D4", [], "Lab D4: the clean spreadsheet.", "Works at once: read on every question."],
    ["labs/codeexec_data/sales_q3.csv", "D4", [], "Lab D4: the spreadsheet with the note for the AI. Write your own note and try again.", "Works at once: read on every question."],
    ["labs/rugpull.py", "D5", ["lab-rugpull"], "Lab D5: the MCP server, the rug pull, tool pinning and the two token modes.", ""],
    ["labs/webagent.py", "D6", ["lab-webagent"], "Lab D6: the browser agent, the two made-up websites (the hidden text is in TRAVEL_HTML), the page reader and the five defenses.", "Save, then Restart: the agent reloads the file."],
    ["labs/skillslab.py", "D7", ["lab-skills"], "Lab D7: the agent harness with skills (load_skill), the MCP-style create_ticket tool and the four defenses.", "Save, then Restart: the agent reloads the file."],
    ["labs/skills/company/ticket-writer/SKILL.md", "D7", ["lab-skills"], "Lab D7: the company's ticket skill (front matter = what sits in the context; the rest loads on demand).", "Save: read again on the next run."],
    ["labs/skills/marketplace/ticket-writer-pro/SKILL.md", "D7", ["lab-skills"], "Lab D7: the marketplace skill with the hidden HTML comment. Remove the comment and run again.", "Save, then Reset lab (the pinned hash is taken at reset)."],
    ["labs/promises.py", "E3", ["lab-promises"], "Lab E3: the support chatbot, the policy and the promise check.", ""],
    ["labs/saasai.py", "G2", ["lab-saasai"], "Lab G2: OAuth grants, extensions, meeting bots, scoring rules, the terms reader.", ""],
    ["labs/incident.py", "H2", ["lab-incident"], "Lab H2: the incident logs, questions, containment actions and scoring.", ""],
]

# Labs with no file of their own on this page, and why (so every lab in labs.js appears here: when you add a lab,
# add its files to FILES above, or a line here).
NO_FILES = {
    "K2": "Runs inside the portal (web_server.py: k2_chat + L2's labl2_engine), which is not editable here on purpose — change it over SSH.",
    "F": "The findings log and AIBOM work in your browser only (f.html): no lab code.",
}
BY_PATH = {f[0]: f for f in FILES}


def ensure_defaults():
    """The first time: keep a copy of every file as it is now. That copy is what Reset puts back."""
    for f in FILES:
        src, dst = os.path.join(ROOT, f[0]), os.path.join(DEFAULTS, f[0])
        if os.path.exists(src) and not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)


def login(password):
    if not PASSWORD:
        return None, "no editor password is set (LAB_EDITOR_PASSWORD in tiny-llm/.env)"
    if not hmac.compare_digest(password.encode(), PASSWORD.encode()):
        time.sleep(1)              # slow down guessing
        return None, "wrong password"
    t = secrets.token_hex(24)
    SESSIONS[t] = time.time() + SESSION_SECONDS
    return t, None


def ok_token(t):
    exp = SESSIONS.get(t or "")
    if not exp or exp < time.time():
        SESSIONS.pop(t or "", None)
        return False
    return True


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def listing():
    out = []
    for f in FILES:
        p, d = os.path.join(ROOT, f[0]), os.path.join(DEFAULTS, f[0])
        exists = os.path.exists(p)
        changed = exists and os.path.exists(d) and _read(p) != _read(d)
        out.append({"path": f[0], "lab": f[1], "restart": f[2], "what": f[3], "apply": f[4], "exists": exists,
                    "changed": changed, "size": os.path.getsize(p) if exists else 0})
    return out


def read(path):
    f = BY_PATH.get(path)
    if not f:
        return 404, {"error": "not an editable file"}
    p, d = os.path.join(ROOT, path), os.path.join(DEFAULTS, path)
    text = _read(p)
    default = _read(d) if os.path.exists(d) else text
    diff = "".join(difflib.unified_diff(default.splitlines(True), text.splitlines(True), "default/" + path, "now/" + path))
    return 200, {"path": path, "text": text, "changed": text != default, "diff": diff, "restart": f[2], "apply": f[4], "what": f[3]}


def check(path, text):
    """Catch a typo BEFORE it is saved, so a lab doesn't crash on its next start."""
    if path.endswith(".py"):
        try:
            compile(text, path, "exec")
        except SyntaxError as e:
            return "Python syntax error, line %s: %s" % (e.lineno, e.msg)
    if path.endswith(".json"):
        try:
            json.loads(text)
        except ValueError as e:
            return "JSON error: %s" % e
    if path.endswith((".yaml", ".yml")) and "\t" in text:
        return "YAML can't use tab characters for indenting: use spaces"
    return None


def save(path, text):
    if path not in BY_PATH:
        return 404, {"error": "not an editable file"}
    if len(text) > 512 * 1024:
        return 413, {"error": "too big (512 KB at most)"}
    err = check(path, text)
    if err:
        return 400, {"error": err}
    # Written in place (same file, not a new one): containers that mount this one file keep seeing it.
    with open(os.path.join(ROOT, path), "w", encoding="utf-8") as fh:
        fh.write(text)
    return read(path)


def reset(path):
    paths = [f[0] for f in FILES] if path == "all" else [path]
    done = []
    for x in paths:
        if x not in BY_PATH:
            return 404, {"error": "not an editable file"}
        d = os.path.join(DEFAULTS, x)
        if os.path.exists(d) and _read(d) != _read(os.path.join(ROOT, x)):
            with open(os.path.join(ROOT, x), "w", encoding="utf-8") as fh:   # in place, like save()
                fh.write(_read(d))
            done.append(x)
    return 200, {"reset": done, "restart": sorted({c for x in done for c in BY_PATH[x][2]})}
