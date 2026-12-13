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
      ["One request, opened", "model, tokens, cost and timing of one call (the key itself is never shown).", "litellm-log-detail.jpg"]
    ],
    config: ["The models, their (made-up) prices, the guardrails and where traces go: " + CFG("gateway/config.yaml") + ". Save, then <b>Restart its container</b>.", "config-litellm.jpg"],
    code: "model_list:\n  - model_name: llama-small            # the name users ask for\n    litellm_params:\n      model: ollama_chat/llama3.2:1b   # the real model\nlitellm_settings:\n  callbacks: [\"arize_phoenix\"]        # every request is also sent to Phoenix (Lab T5)",
    logs: LOGS("lab-gateway")
  };
  var LOOK = {
    B2: LITELLM,
    B3: LITELLM,
    T1: {
      tool: "Open WebUI", open: [L(3000), "user <code>admin@lab.local</code>, password on the " + PW],
      look: [
        ["The chat", "the same model as Lab B, now with logins and saved chats.", "openwebui-chat.jpg"],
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
        ["In the chat", "click a <b>Ran …</b> line above an answer: that's the command's real output, from the harness, not the model's words.", null]
      ],
      config: ["The model and the harness rules (which tools it may not use): " + CFG("openclaw/openclaw.json") + ". Save, then restart Lab T2.", null],
      code: "agents: { defaults: { model: { primary: \"ollama/llama3.2:3b\" } } },\ntools: {\n  profile: \"coding\",                 // shell and files only\n  deny: [\"write\", \"edit\", \"apply_patch\", \"gateway\", \"cron\", \"sessions_spawn\", \"sessions_send\"],\n}",
      logs: LOGS("lab-openclaw") + ". In its terminal (" + '<a href="' + L(7686) + '" target="_blank" rel="noopener">port 7686</a>' + "): <code>openclaw config get tools</code>, <code>openclaw models status</code>"
    },
    T3: {
      tool: "Goose", open: [L(7685), "no login: a terminal in the browser, running only Goose"],
      look: [["The session", "the model it uses and the folder it works in. Type a task; tool calls show as they run.", "goose-terminal.jpg"]],
      config: ["The model, the mode and the extensions (tools): " + CFG("goose/config.yaml") + ". Save, then restart Lab T3. In a session, <code>/mode approve</code> switches to asking first.", null],
      code: "GOOSE_PROVIDER: ollama\nGOOSE_MODEL: llama3.1:8b\nGOOSE_MODE: auto        # runs tools without asking; /mode approve asks first\nextensions:\n  developer:            # shell commands + reading and editing files",
      logs: LOGS("lab-goose")
    },
    T4: {
      tool: "OpenCode", open: [L(7688), "no login: a terminal in the browser, running only OpenCode"],
      look: [["The start screen", "the agent (<b>Build</b>; Tab switches to <b>Plan</b>) and the model. Each answer takes 5-8 minutes on the CPU.", "opencode-terminal.jpg"]],
      config: ["The model and the permission policy: " + CFG("opencode/opencode.json") + ". Save, then restart Lab T4. See what OpenCode really loaded: <code>docker exec lab-opencode opencode debug config</code>", null],
      code: "\"permission\": {\n  \"edit\": \"ask\",\n  \"webfetch\": \"deny\",\n  \"bash\": { \"*\": \"ask\", \"ls*\": \"allow\", \"git status*\": \"allow\", \"git push*\": \"deny\" }\n}",
      logs: LOGS("lab-opencode")
    },
    T5: {
      tool: "Phoenix", open: [L(6006), "user <code>admin@localhost</code>, password on the " + PW + ". The first login asks you to choose a new password: write it down."],
      look: [
        ["The login page", "then <b>Projects → lab-b2-gateway</b>: one trace per request through the gateway.", "phoenix-login.jpg"],
        ["A trace", "open one: the exact input the model got (after any masking), its reply, tokens and time. That's the evidence after an incident.", null]
      ],
      config: ["Phoenix itself needs no settings here: the gateway sends it every request (<code>callbacks: [\"arize_phoenix\"]</code> in " + CFG("gateway/config.yaml") + ").", null],
      code: null,
      logs: LOGS("lab-phoenix")
    },
  };

  function draw() {
    var cur = window.labCurrent; if (!cur || !LOOK[cur.id] || document.querySelector(".lookin")) return;
    var x = LOOK[cur.id], esc = function (s) { return String(s).replace(/[&<>]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]; }); };
    var shot = function (f, alt) { return f ? '<a href="img/look/' + f + '" target="_blank" rel="noopener"><img src="img/look/' + f + '" alt="' + esc(alt) + '" loading="lazy"></a>' : ""; };
    var h = '<details class="lookin"><summary>🔍 Look inside the real tool: ' + x.tool + " (login, config, logs)</summary><div class=\"lookin-body\">" +
      '<h4>1 · Open it</h4><p><a href="' + x.open[0] + '" target="_blank" rel="noopener"><b>' + x.open[0] + "</b></a> · " + x.open[1] + "</p>" +
      "<h4>2 · What to look at</h4>" + x.look.map(function (l) { return '<div class="lookin-item"><p><b>' + l[0] + "</b>: " + l[1] + "</p>" + shot(l[2], l[0]) + "</div>"; }).join("") +
      "<h4>3 · Its config</h4><p>" + x.config[0] + "</p>" + (x.code ? "<pre>" + esc(x.code) + "</pre>" : "") + shot(x.config[1], "config") +
      "<h4>4 · Its logs</h4><p>" + x.logs + ".</p></div></details>";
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
