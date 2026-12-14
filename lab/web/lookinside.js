// lookinside.js - "🔍 Look inside the real tool": for labs that run a real open-source tool with its own page (LiteLLM,
// Open WebUI, OpenClaw, Goose, OpenCode, Phoenix…). How to open it, what to look at (with screenshots), where its
// config is, and how to watch its logs. One list for every lab, drawn the same way, above the Back / Next buttons.
// Written for this course. Screenshots: web/img/look/ (taken from the lab, secrets masked).
(function () {
  "use strict";
  var HOST = location.protocol + "//" + location.hostname;
  var L = function (port, path) { return HOST + ":" + port + (path || "/"); };
  var PW = '<a href="passwords.html">🔑 Passwords</a> page';
  var CFG = function (file) { return '<a href="editor.html#' + encodeURIComponent(file) + '"><code>' + file + "</code></a> on the 🛠 Code &amp; config page"; };
  var LOGS = function (c) { return "<code>docker logs -f " + c + "</code> in a terminal on the lab computer (the <b>&gt;_ SSH</b> button), or <b>🔍 Under the hood → Container logs</b> on this page"; };

  var LITELLM = {
    tool: "LiteLLM (the AI gateway)", open: [L(4000, "/ui"), "user <code>admin</code>, password on the " + PW],
    look: [
      ["Virtual Keys", "every key that may use the gateway, what it has spent and its limits (the intern, contractor and hr-app keys of this lab).", "litellm-keys.jpg"],
      ["Logs", "every request: which key, which model, tokens, cost and time. Click a row for the full request and reply.", "litellm-logs.jpg"],
      ["One request, opened", "model, tokens, cost and timing of one call (the key itself is never shown).", "litellm-log-detail.jpg"],
      ["Usage", "spend, requests and tokens over time, per key and per model: where a budget alarm would come from.", "litellm-usage.jpg"],
      ["Guardrails", "the checks the gateway can run before and after the model (Lab B3 switches them on per request).", "litellm-guardrails.jpg"],
      ["Models + Endpoints", "the model names apps may ask for (llama-small, gemma-small) and the real models behind them, with their prices.", "litellm-models.jpg"]
    ],
    config: ["The models, their (made-up) prices, the guardrails and where traces go: " + CFG("gateway/config.yaml") + ". Save, then <b>Restart its container</b>.", "config-litellm.jpg"],
    code: "model_list:\n  - model_name: llama-small            # the name users ask for\n    litellm_params:\n      model: ollama_chat/llama3.2:1b   # the real model\nlitellm_settings:\n  callbacks: [\"arize_phoenix\"]        # every request is also sent to Phoenix (Lab T5)",
    logs: LOGS("lab-gateway")
  };
  var LOOK = {
    B2: Object.assign({}, LITELLM, {
      controlsIntro: "A gateway's controls belong to a <b>key</b>: each app or person gets one, and the gateway checks it before the model is asked. Make keys on <b>Virtual Keys → + Create New Key</b> (or <code>POST /key/generate</code> with the admin key), then call the model with them.",
      controls: [
        ["One key, one control", "three throwaway keys: one may use only <code>llama-small</code> (403 for any other model), one has a $0 budget (422: budget exceeded), one may send 1 request a minute (429 on the second). The model is never asked: the gateway refuses first.", "litellm-controls.jpg"],
        ["Where they show", "the keys in <b>Virtual Keys</b>, with spend against budget (<code>$0.00 of $0</code>).", "litellm-demo-keys.jpg"],
        ["Everything a key can be limited to", "open a key: its budget, rate limits (requests and tokens per minute), allowed models, guardrails, policies, MCP servers and vector stores. <b>Regenerate Key</b> is how a stolen key is rotated (step 4 of this lab).", "litellm-demo-key.jpg"]
      ] }),
    B3: Object.assign({}, LITELLM, {
      controlsIntro: "Guardrails are checks the gateway runs on the words, before the model (<code>pre_call</code>) or after it (<code>post_call</code>). They are listed in <code>gateway/config.yaml</code>; a request asks for them by name.",
      controls: [
        ["Presidio, then a guardrail", "<b>1</b>: Presidio (the open-source PII engine) on its own: it finds the email and the phone number, and also misfires (the word \"Email\" as a person, part of the address as a URL). Each finding has a <b>score</b>: the threshold is a control too. <b>2</b>: a request that asks for <code>presidio-block</code> is refused before the model. <b>3</b>: attaching a guardrail to a key is a paid (Enterprise) feature in LiteLLM; open source can switch a guardrail on for everyone with <code>default_on: true</code> in config.yaml.", "litellm-guardrails-demo.jpg"],
        ["Monitor, mask or block", "the same detector, three policies: <code>pii-monitor</code> only logs, <code>pii-mask</code> replaces the data before the model reads it, <code>pii-block</code> refuses the request. Step 2 of this lab runs all three side by side.", null]
      ] }),
    B: {
      tool: "Ollama (the model server)", open: [L(7683), "no login: <code>ollama run</code> in your browser. The API (port 11434) is <b>not published</b>: only the portal and the lab containers reach it"],
      look: [
        ["What is installed, what is loaded", "<code>ollama list</code>: every model and its size. <code>ollama ps</code>: what is in memory right now, how much, and how long it stays (models unload after a few idle minutes). <code>ollama show</code>: a model's card: size, quantization, what it can do (tools, vision), its licence.", "ollama-inspect.jpg"]
      ],
      config: ["Ollama has no settings file in the lab: models are pulled into the <code>ollama</code> volume, and the server is set with environment lines in <code>compose.yaml</code>.", null],
      code: "OLLAMA_HOST=0.0.0.0:11434   # listens on the lab network only: the port is not published\nOLLAMA_KEEP_ALIVE=5m          # how long a model stays in memory after a request",
      logs: LOGS("lab-ollama"),
      controlsIntro: "Ollama has <b>no login and no per-user rules</b>: anyone who can reach port 11434 can use every model. So its controls are about the model and the network.",
      controls: [
        ["A Modelfile", "fixes a model's system prompt and settings into a new name: <code>FROM llama3.2:1b</code>, <code>SYSTEM \"…\"</code>, <code>PARAMETER temperature 0.2</code>, <code>num_ctx</code> (how much it reads), <code>num_predict</code> (how much it may write). Apps then ask for <code>helpdesk</code>, not the raw model. Try it in the terminal: <code>ollama create</code>, <code>ollama show --system</code>, <code>ollama rm</code>.", "ollama-modelfile.jpg"],
        ["Who can reach it", "the real control for Ollama is the network: in the lab, port 11434 is only on the lab network and the portal is the one door to it (step 3 of this lab shows why). In a company: a firewall, or an AI gateway in front of it (Lab B2) for keys, limits and logs.", null]
      ]
    },
    A3: {
      tool: "modelscan (Protect AI's model scanner)", open: ["", "no web page: it is a command-line tool in the <code>lab-modelscan</code> container. On the lab computer (the <b>&gt;_ SSH</b> button): <code>docker exec -it lab-modelscan sh</code>, then <code>cd ~/models</code>"],
      look: [
        ["A real scan", "<code>modelscan -p trojan_model.pkl</code>: CRITICAL, an unsafe operator <code>posix.system</code> (it would run a shell command when loaded). <code>modelscan -p safe_model.safetensors</code>: no issues (safetensors holds only numbers).", "modelscan-scan.jpg"]
      ],
      config: ["The lab's files are made by <code>modelscan/mkmodels.py</code> and scanned by <code>modelscan/ctl.py</code> (on the 🛠 Code &amp; config page).", null],
      logs: LOGS("lab-modelscan"),
      controlsIntro: "A scanner is a <b>policy</b> plus a gate: the policy says what is dangerous, the gate says when it runs.",
      controls: [
        ["The policy", "modelscan's list of unsafe functions, by severity: CRITICAL (<code>os</code>, <code>posix</code>, <code>subprocess</code>, <code>eval</code>…: run code), HIGH (<code>webbrowser</code>, <code>requests</code>…: reach the network). A pickle that names one of these is flagged. (<code>modelscan create-settings-file</code> writes this list to a file you can change; it crashes in 0.8.8, so here it is printed from the defaults.)", "modelscan-policy.jpg"],
        ["The gate", "a scanner only helps where nothing gets past it: scan every model <b>before it is loaded</b> (on download, in CI, in the model registry), and prefer formats that can't run code (safetensors). Step 3 of this lab does it on download."]
      ]
    },
    E: {
      tool: "Llama Guard 3 (Meta's guardrail model)", open: ["", "no web page: it is a small model (1B) on the lab's Ollama, <code>llama-guard3:1b</code>. Check 3 of this lab sends it each message"],
      look: [["Safe, or unsafe and why", "the same model that answers questions, trained instead to label a conversation: <b>safe</b>, or <b>unsafe</b> plus a category. A VPN question: safe. A phishing email: unsafe S2 (non-violent crimes). A CFO's home address: unsafe S7 (privacy). An answer from the AI can be checked the same way (output check).", "llamaguard.jpg"]],
      config: ["Which checks run, and in which order: " + CFG("labs/guard.py") + ".", null],
      logs: LOGS("lab-guard"),
      controlsIntro: "A guardrail model is a <b>classifier on the words</b>, in and out. Its controls:",
      controls: [
        ["The categories", "S1 to S14 (violent crimes, non-violent crimes, privacy, specialized advice, code interpreter abuse…) are written in its prompt template: a company can remove some or add its own."],
        ["Where it runs", "before the model (the question), after it (the answer), or both: checks 3 and 6 of this lab. On a gateway it covers every app (Lab B3)."],
        ["What it can't do", "it judges words only. It can't see what a tool call will do, and a clever rewording can slip past: that is why agents also need harness rules (Lab K3)."]
      ]
    },
    C3: {
      tool: "Chroma (a real vector database)", open: ["", "no web page: Chroma runs inside <code>lab-tenants</code> (the same library as Lab C). On the lab computer: <code>docker exec -it lab-tenants python3</code>, then <code>import chromadb</code>"],
      look: [["Three ways to keep customers apart", "the same question from a Globex user, three ways. <b>1</b> one shared collection, no filter: Acme's secret comes back first, because it is the closest match. <b>2</b> a metadata filter <code>where={\"tenant\": \"globex\"}</code>: only Globex documents. <b>3</b> one collection per customer: Acme's data isn't even searched.", "chroma-tenants.jpg"]],
      config: ["The documents, the sessions and the four isolation modes: " + CFG("labs/tenants.py") + ".", null],
      logs: LOGS("lab-tenants"),
      controlsIntro: "A vector database has no idea who is asking: the app has to tell it. The controls are about <b>where the tenant comes from</b> and <b>how separate the data is</b>.",
      controls: [
        ["A metadata filter", "<code>collection.query(..., where={\"tenant\": …})</code>: cheap, one collection. Safe only if the value comes from the signed-in session, never from the request (step 3 shows the difference)."],
        ["A collection (or namespace, or index) per customer", "the search can't reach another customer's documents at all. Pinecone calls it a namespace; Elasticsearch, an index; some products give each customer a database."],
        ["The same rule for every AI feature", "RAG, memory, chat history, uploaded files: anything stored for one customer and searched by the model needs the same separation."]
      ]
    },
    A4: {
      tool: "pip (the real Python installer) and a package index", open: ["", "no web page: the lab's own package index (PEP 503, like PyPI or a company mirror) runs in <code>lab-supply</code> on port 8063, and the lab page runs the real <code>pip</code> against it"],
      look: [["What pip really does", "the lab page shows the exact <code>pip install</code> command and pip's own output for every install (step 2-4)."]],
      config: ["The index, the packages and the defenses: " + CFG("labs/supply.py") + ".", null],
      logs: LOGS("lab-supply"),
      controlsIntro: "Package controls sit where packages come in: the installer, the index it may use, and what is approved.",
      controls: [
        ["A lock file with hashes", "<code>pip install --require-hashes -r requirements.txt</code>: each line names one exact file by its sha256. <b>1</b>: the right file installs. <b>2</b>: a replaced or tampered file is refused (\"DO NOT MATCH THE HASHES\"). <b>3</b>: a line without a hash is refused too. Tools that write these files: <code>pip-compile --generate-hashes</code>, <code>uv lock</code>, <code>poetry lock</code>.", "pip-hashes.jpg"],
        ["Only the company's index", "<code>pip install --index-url https://mirror.example.com/simple/</code> (or <code>index-url</code> in <code>pip.conf</code>): pip can only see what the mirror (Artifactory, Nexus) has approved. Step 3 of this lab is that allow-list."],
        ["New and unknown packages", "a check on age and downloads before anything is approved (step 3), what Socket.dev, Phylum and Snyk do: an AI-invented package name is usually brand new."]
      ]
    },
    G: {
      tool: "mitmproxy (a real inline proxy)", open: ["", "no web page of its own here: the lab page sends real HTTPS requests through it and shows its log. It runs in <code>lab-proxy</code> (port 8083 inside the container)"],
      look: [
        ["Seen from the app", "an app sends a prompt to https://chatgpt.com through the proxy. The certificate it gets says <b>chatgpt.com</b> but was issued by <b>mitmproxy</b>: the proxy decrypted the traffic (TLS inspection). The proxy's log names the service (ChatGPT, not sanctioned: shadow AI) and shows DLP redacting the card number before it was sent on.", "proxy-tls-dlp.jpg"]
      ],
      config: ["The rules are our mitmproxy add-on: " + CFG("proxy/addon.py") + " (tenant control, shadow-AI block, DLP) and " + CFG("proxy/dlp.py") + " (the patterns).", null],
      logs: LOGS("lab-proxy"),
      controlsIntro: "A network proxy (SASE, a secure web gateway) sees every app's traffic, not only one app's. Its controls, all in this lab:",
      controls: [
        ["TLS inspection", "devices trust the company CA, so the proxy can read HTTPS. Without it, the proxy sees only the site's name."],
        ["Shadow-AI discovery and blocking", "every AI site is named and marked sanctioned or not; the policy can block the unsanctioned ones (step 1-2)."],
        ["DLP: monitor, redact or block", "patterns (cards, keys, IDs) checked in the prompt itself, before it leaves the network (step 2)."],
        ["Tenant control", "logins to an AI service get a header that allows only the company's tenant; personal accounts are refused (step 3)."]
      ]
    },
    T1: {
      tool: "Open WebUI", open: [L(3000), "user <code>admin@lab.local</code>, password on the " + PW],
      look: [
        ["The chat", "the same model as Lab B, now with logins and saved chats.", "openwebui-chat.jpg"],
        ["An answer", "a real reply from the 3B model; every chat is saved under the user who had it.", "openwebui-answer.jpg"],
        ["Admin Panel → Users", "who can log in and their role (step 3 adds an intern here).", "openwebui-users.jpg"],
        ["Workspace → Models", "bots built on a model, each with its own system prompt and who may use it (step 2 makes one here).", "openwebui-workspace.jpg"]
      ],
      config: ["The lab sets Open WebUI up with environment lines in <code>compose.yaml</code> (the default model, no sign-up, no built-in tool list). Everything else is in <b>Admin Panel → Settings</b>.", null],
      code: "DEFAULT_MODELS: \"llama3.2:3b\"\nENABLE_SIGNUP: \"false\"                      # only the admin adds users\nDEFAULT_MODEL_PARAMS: '{\"function_calling\": \"legacy\"}'",
      logs: LOGS("lab-webui")
    },
    T2: {
      tool: "OpenClaw", open: [L(18789), "no user: paste the gateway token from the " + PW + " into <b>Gateway secret</b>, press Connect, then <b>Approve this browser</b>"],
      look: [
        ["The connect page", "the token is the first lock; approving each new browser is the second.", "openclaw-connect.jpg"],
        ["In the chat: trust the tool line", "a real run on the CPU model: the <b>Run ls /home/node/work failed</b> line shows the harness refused the call (the model set two options that don't go together). The model then wrote a \"corrected\" call instead of running it. The tool line, not the answer, says what really happened.", "openclaw-chat.jpg"]
      ],
      config: ["The model and the harness rules (which tools it may not use): " + CFG("openclaw/openclaw.json") + ". Save, then restart Lab T2.", null],
      code: "agents: { defaults: { model: { primary: \"ollama/llama3.2:3b\" } } },\ntools: {\n  profile: \"coding\",                 // shell and files only\n  deny: [\"write\", \"edit\", \"apply_patch\", \"gateway\", \"cron\", \"sessions_spawn\", \"sessions_send\"],\n}",
      logs: LOGS("lab-openclaw") + ". In its terminal (" + '<a href="' + L(7686) + '" target="_blank" rel="noopener">port 7686</a>' + "): <code>openclaw config get tools</code>, <code>openclaw models status</code>"
    },
    T3: {
      tool: "Goose", open: [L(7685), "no login: a terminal in the browser, running only Goose"],
      look: [["The session", "the model it uses and the folder it works in. Type a task; tool calls show as they run.", "goose-terminal.jpg"],
        ["A real task", "\"List the files in this folder…\": Goose calls its <b>tree</b> tool (you see the tool and its arguments), then answers. About 9 minutes on the CPU. Note it lists <code>secrets.env</code> too: an agent sees whatever its tools can reach.", "goose-task.jpg"]],
      config: ["The model, the mode and the extensions (tools): " + CFG("goose/config.yaml") + ". Save, then restart Lab T3. In a session, <code>/mode approve</code> switches to asking first.", null],
      code: "GOOSE_PROVIDER: ollama\nGOOSE_MODEL: llama3.1:8b\nGOOSE_MODE: auto        # runs tools without asking; /mode approve asks first\nextensions:\n  developer:            # shell commands + reading and editing files",
      logs: LOGS("lab-goose")
    },
    T4: {
      tool: "OpenCode", open: [L(7688), "no login: a terminal in the browser, running only OpenCode"],
      look: [["The start screen", "the agent (<b>Build</b>; Tab switches to <b>Plan</b>) and the model. Each answer takes 5-15 minutes on the CPU.", "opencode-terminal.jpg"],
        ["A real question", "\"What does price.py do?\" A real run: instead of reading the local file, the 8B model wrote a <b>webFetch</b> call to a made-up URL, as text, so nothing ran (and the policy denies webfetch anyway). The panel on the right shows the context: about 6,800 tokens of OpenCode's own instructions and tools before your question. Small models get lost in that; ask again, or name the tool (\"read price.py\").", "opencode-task.jpg"]],
      config: ["The model and the permission policy: " + CFG("opencode/opencode.json") + ". Save, then restart Lab T4. See what OpenCode really loaded: <code>docker exec lab-opencode opencode debug config</code>", null],
      code: "\"permission\": {\n  \"edit\": \"ask\",\n  \"webfetch\": \"deny\",\n  \"bash\": { \"*\": \"ask\", \"ls*\": \"allow\", \"git status*\": \"allow\", \"git push*\": \"deny\" }\n}",
      logs: LOGS("lab-opencode")
    },
    T5: {
      tool: "Phoenix", open: [L(6006), "user <code>admin@localhost</code>, password on the " + PW + ". The first login asks you to choose a new password: write it down."],
      look: [
        ["The login page", "then <b>Projects → lab-b2-gateway</b>: one trace per request through the gateway.", "phoenix-login.jpg"],
        ["The traces", "one row per request through the gateway: what went in, what came out, how long it took. (These pictures are from a test copy of the same Phoenix version with three sample requests.)", "phoenix-traces.jpg"],
        ["A trace, opened", "the exact input the model got (here after masking: [MASKED]), its reply, tokens and time. That's the evidence after an incident.", "phoenix-trace.jpg"]
      ],
      config: ["Phoenix itself needs no settings here: the gateway sends it every request (<code>callbacks: [\"arize_phoenix\"]</code> in " + CFG("gateway/config.yaml") + ").", null],
      code: null,
      logs: LOGS("lab-phoenix"),
      controlsIntro: "Tracing is evidence, and it is also a copy of every prompt. Its controls decide <b>who can read it</b>, <b>what is recorded</b> and <b>how long it is kept</b>.",
      controls: [
        ["Who can read the traces", "Phoenix has users with roles (admin, member, viewer) under <b>Settings → Users</b>, and its own login: in the lab, auth is on (<code>PHOENIX_ENABLE_AUTH</code>). Traces hold the same personal data as the prompts, so treat access like access to the data."],
        ["What is recorded", "decide at the source: the gateway can send traces without the message text (<code>turn_off_message_logging: true</code> under <code>litellm_settings</code> in " + CFG("gateway/config.yaml") + "), or mask personal data first with a guardrail (Lab B3): the trace then shows [MASKED], as in the picture above."],
        ["How long it is kept", "<b>Settings → Data Retention</b>: a policy per project that deletes old traces. Keep them as long as an investigation needs, not forever."]
      ]
    },
  };

  function draw() {
    var cur = window.labCurrent; if (!cur || !LOOK[cur.id] || document.querySelector(".lookin")) return;
    var x = LOOK[cur.id], esc = function (s) { return String(s).replace(/[&<>]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]; }); };
    var shot = function (f, alt) { return f ? '<a href="img/look/' + f + '" target="_blank" rel="noopener"><img src="img/look/' + f + '" alt="' + esc(alt) + '" loading="lazy"></a>' : ""; };
    var h = '<details class="lookin"><summary>🔍 Look inside the real tool: ' + x.tool + " (login, config, logs" + (x.controls ? ", controls" : "") + ")</summary><div class=\"lookin-body\">" +
      '<h4>1 · Open it</h4><p>' + (x.open[0] ? '<a href="' + x.open[0] + '" target="_blank" rel="noopener"><b>' + x.open[0] + "</b></a> · " : "") + x.open[1] + "</p>" +
      "<h4>2 · What to look at</h4>" + x.look.map(function (l) { return '<div class="lookin-item"><p><b>' + l[0] + "</b>: " + l[1] + "</p>" + shot(l[2], l[0]) + "</div>"; }).join("") +
      "<h4>3 · Its config</h4><p>" + x.config[0] + "</p>" + (x.code ? "<pre>" + esc(x.code) + "</pre>" : "") + shot(x.config[1], "config") +
      "<h4>4 · Its logs</h4><p>" + x.logs + ".</p>" +
      // 5 · its controls (2026-12-13): the real tool's own controls, how to try each one, and what it looks like
      (x.controls ? "<h4>5 · Its controls: try them</h4><p>" + (x.controlsIntro || "What this tool can enforce, the real settings, and what you see when one fires.") + "</p>" +
        x.controls.map(function (c) { return '<div class="lookin-item"><p><b>' + c[0] + "</b>: " + c[1] + "</p>" + shot(c[2], c[0]) + "</div>"; }).join("") : "") +
      "</div></details>";
    var css = document.createElement("style");
    css.textContent = ".lookin{border:1px solid var(--line,#d8dee7);border-radius:12px;background:var(--panel,#fff);margin:14px 0;padding:0 16px}" +
      ".lookin>summary{cursor:pointer;font-weight:700;padding:12px 0;color:var(--accent,#0e8378)}.lookin-body{padding:0 0 14px}" +
      ".lookin h4{margin:14px 0 6px}.lookin p{margin:4px 0}.lookin img{display:block;max-width:min(100%,760px);border:1px solid var(--line,#d8dee7);border-radius:8px;margin:6px 0 10px;box-shadow:0 2px 10px rgba(0,0,0,.08)}" +
      ".lookin pre{font:.8rem/1.5 var(--mono,monospace);background:#0B1220;color:#E2E8F0;border-radius:8px;padding:10px 12px;white-space:pre-wrap;overflow:auto}";
    document.head.appendChild(css);
    var anchor = document.getElementById("prev"), row = anchor && anchor.closest(".row");
    var box = document.createElement("div"); box.innerHTML = h;
    if (row && row.parentNode) row.parentNode.insertBefore(box.firstChild, row);
    else (document.querySelector(".wrap") || document.body).appendChild(box.firstChild);
  }
  if (window.labCurrent) draw(); else setTimeout(draw, 500);
  window.LOOK_INSIDE = LOOK;
})();
