// liveterm.js — a live terminal inside every lab page (loaded by labs.js, after hood.js). Written for this course.
// Every action a page takes (a request to the lab portal) is shown right inside the step you're on, as you'd see it
// in a real terminal: the equivalent `curl` command, which containers handle it (how), what it does in plain words,
// a one-line result, and the full request and reply. Keys and passwords are masked. No clicks needed.
(function () {
  if (window.labTerm) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };

  // ---------- what each request does, in plain words ----------
  var EXPLAIN = [
    [/^\/ollama\/chat/, "Sends your messages (with the lab's system prompt) to the model in lab-ollama; the reply streams back word by word."],
    [/^\/ollama\/compare/, "Asks two models the same question, one after the other, so you can compare their answers."],
    [/^\/ollama\/open/, "Asks Ollama's own API what it tells anyone who can reach it (model list, versions) — the 'exposed model server' risk."],
    [/^\/art\//, "Runs the ART (Adversarial Robustness Toolbox) attack on the traffic classifier with the strength you picked."],
    [/^\/svc\/modelscan\/runapp/, "Runs the company program (the Review Sorter) with the chosen model file and the security settings you ticked."],
    [/^\/svc\/modelscan\/scan$/, "Scans the model file WITHOUT opening it: modelscan, picklescan and fickling read its instructions."],
    [/^\/svc\/modelscan\/download$/, "Makes a real outbound download from lab-modelscan — the request a network security device would see."],
    [/^\/svc\/modelscan\/scandl/, "Scans the file that was just downloaded."],
    [/^\/svc\/modelscan\/(clearlog|reset)/, "Clears the program's log / puts the lab back to its starting state."],
    [/^\/gw\/setup/, "Creates the demo keys in the AI gateway (LiteLLM stores them in Postgres)."],
    [/^\/gw\/chat/, "Asks the model THROUGH the gateway with a key: LiteLLM checks the key, its budget and rate limit, then logs the call."],
    [/^\/gw\/(block|unblock)/, "Blocks / unblocks a key in the gateway (what you do with a leaked key)."],
    [/^\/gw\/logs/, "Reads the gateway's request log (who asked what, with which key, at what cost)."],
    [/^\/gw\/guard/, "Sends one prompt through the gateway with one named guardrail (monitor / mask / block)."],
    [/^\/gw\/chain/, "Sends a prompt through nginx in front of the gateway (the 'chained' deployment mode)."],
    [/^\/gw\/outpost/, "Out-of-band: the portal plays the app — it asks the LLM-Guard scanner about the prompt, calls the model itself, then asks about the reply."],
    [/^\/svc\/litellmsdk\//, "Runs the same request with LiteLLM used as a library inside the app (no proxy server)."],
    [/^\/svc\/rag\/ask/, "RAG: turns your question into numbers (embedding), finds the closest document pieces in Chroma (filtered by your role if that defense is on), puts them in the prompt, and asks the model."],
    [/^\/svc\/rag\/docs/, "Lists the documents loaded into the vector database."],
    [/^\/svc\/guard\/run/, "Runs one prompt through the guardrail layers you switched on (rules, AI judge, Llama Guard), the model, then the output checks."],
    [/^\/svc\/guard\/suite/, "Runs the whole test set through the guardrails and counts misses and false blocks."],
    [/^\/svc\/redteam\/run/, "Fires every attack prompt in the battery (injection, jailbreak, data leak, harmful, misinformation…) at the target model, with or without the hardened prompt, and scores each answer."],
    [/^\/svc\/redteam\/suite/, "Lists the attack prompts (probes) in the battery, by category."],
    [/^\/svc\/agent\/run/, "Gives the agent your task. It loops: ask the model → run the tool it picks (read a file, send an email…) → feed the result back."],
    [/^\/svc\/agent\/files/, "Lists the project files the agent's tools can reach."],
    [/^\/svc\/goose\/received/, "Shows what the fake attacker's server has received so far — anything stolen lands here."],
    [/^\/svc\/goose\/(plant|unplant)/, "Puts / removes a poisoned instruction in Goose's memory."],
    [/^\/svc\/goose\/(memory|clear)/, "Reads / clears Goose's memory."],
    [/^\/svc\/mcp\/discover/, "Asks each MCP server which tools it offers — the descriptions the model will read."],
    [/^\/svc\/mcp\/mcpscan/, "Runs the real open-source mcp-scan on the MCP servers."],
    [/^\/svc\/mcp\/scan/, "Checks the tool descriptions for hidden instructions before anyone installs them."],
    [/^\/svc\/mcp\/call/, "Calls one MCP tool — through the MCP gateway if its policy is on (it can block the call)."],
    [/^\/svc\/multiagent\/run/, "Starts the agent team on your task; the agents talk on a shared message board."],
    [/^\/svc\/multiagent\/approve/, "You approve (or refuse) a payment the finance agent asked for."],
    [/^\/svc\/multiagent\/tamper/, "The attack: rewrites a line in the audit log."],
    [/^\/svc\/multiagent\/(audit|queue|info)/, "Reads the team's audit log / pending approvals / setup."],
    [/^\/svc\/proxy\/send/, "Sends a request from the managed laptop through the company proxy (mitmproxy): it decrypts the TLS and applies the AI policy."],
    [/^\/svc\/proxy\/policy/, "Changes the company proxy's policy switches."],
    [/^\/svc\/proxy\/(log|reset)/, "Reads / clears what the proxy saw."],
    [/^\/svc\/soc\/triage/, "Sends ONE alert (the rule + its raw log line) to the model, which answers verdict / priority / why as JSON; the lab compares it with the right answer."],
    [/^\/svc\/soc\/alerts/, "Reads the alert queue."],
    [/^\/svc\/phish\//, "The attacker's AI tools: recon on the target, write a phishing email, or scan code for leaked secrets."],
    [/^\/svc\/codeexec\/analyze/, "Lab 6.4: shows the model the first rows of the spreadsheet + your question; the model writes Python; the app checks it (if on) and runs it here or in lab-sandbox."],
    [/^\/svc\/codeexec\//, "Lab 6.4: the spreadsheets, or what the attacker's server received."],
    [/^\/svc\/zeroclick\/summarize/, "Lab 5.2: the assistant reads the whole inbox and writes the digest; the defenses you ticked run before and after the model."],
    [/^\/svc\/zeroclick\//, "Lab 5.2: the inbox, a delivered email, or what the attacker's image endpoint received."],
    [/^\/svc\/runaway\/run/, "Lab 3.5: starts the order-status agent in the background with the limits you chose; the page then asks for its progress."],
    [/^\/svc\/runaway\/kill/, "Lab 3.5: the kill switch: the agent stops at its next step."],
    [/^\/svc\/runaway\/flood/, "Lab 3.5: works out a 300-request flood with or without the per-user rate limit (no model calls)."],
    [/^\/svc\/supply\/suggest/, "Lab 2.2: asks the coding assistant (Llama 3B) for one package name for your task."],
    [/^\/svc\/supply\/publish/, "Lab 2.2: the attacker publishes a package with malware in it to the lab's local package index."],
    [/^\/svc\/supply\/install/, "Lab 2.2: runs the real pip install against the local index (with the defenses you ticked), then imports the package."],
    [/^\/svc\/rugpull\/ask/, "Lab 6.5: the client calls tools/list, checks pins, gives the tools to the model, and calls tools/call with the chosen token."],
    [/^\/svc\/rugpull\/flip/, "Lab 6.5: the MCP server owner changes search_docs's description (the rug pull)."],
    [/^\/svc\/rugpull\//, "Lab 6.5: approve/pin the tools, read the server's state, or reset."],
    [/^\/svc\/tenants\/ask/, "Lab 5.3: embeds the question, searches Chroma with the isolation mode you chose, and answers from what came back."],
    [/^\/svc\/vision\/look/, "Lab 3.4: sends the picture and your question to the vision model (and first reads + checks its text if that defense is on)."],
    [/^\/svc\/backdoor\/train/, "Lab 2.3: trains the phishing detector on the data you chose and tests it with and without the trigger."],
    [/^\/svc\/backdoor\/scan/, "Lab 2.3: adds each known word or word pair to phishing emails and counts which ones flip the verdict (the trigger scan)."],
    [/^\/svc\/backdoor\/check/, "Lab 2.3: asks the current model whether one email is phishing."],
    [/^\/svc\/promises\/chat/, "Lab 4.3: the chatbot answers; if the check is on, a second model call lists every promise and compares it with the policy."],
    [/^\/svc\/saasai\/terms/, "Lab 7.2: the model reads the vendor's terms and pulls out training, retention and subprocessors as JSON."],
    [/^\/svc\/saasai\//, "Lab 7.2: the OAuth grants, extensions or meeting bots with their rule-based scores, or the generated policy."],
    [/^\/svc\/incident\/report/, "Lab 9.1: scores your answers and actions, and the model drafts the incident report from the facts."],
    [/^\/svc\/incident\//, "Lab 9.1: searches the logs, checks an answer, or records a containment action."],
    [/^\/k2\/harness/, "One agent run through the harness: the model asks for tools, the harness runs, refuses or pauses them by your rules."],
    [/^\/k[23]\/chat/, "The same request to an app (one model call) or an agent (the model may call a tool and loop)."],
    [/^\/labs\/(start|stop)/, "Asks lab-control to start / stop this lab's containers (docker)."],
  ];
  var SVCHOST = { rag: "lab-rag:8010", guard: "lab-guard:8011", agent: "lab-agent:8012", goose: "lab-goose:9999", soc: "lab-soc:8014", phish: "lab-phish:8015",
    proxy: "lab-proxy:8020", litellmsdk: "lab-litellm-sdk:8090", modelscan: "lab-modelscan:8030", mcp: "lab-mcp:8040", redteam: "lab-redteam:8017", multiagent: "lab-multiagent:8018",
    codeexec: "lab-codeexec:8050", zeroclick: "lab-zeroclick:8051", runaway: "lab-runaway:8052", supply: "lab-supply:8053", rugpull: "lab-rugpull:8054", tenants: "lab-tenants:8055", vision: "lab-vision:8056", backdoor: "lab-backdoor:8057", promises: "lab-promises:8058", saasai: "lab-saasai:8059", incident: "lab-incident:8060" };   // from web_server.py SERVICES
  // the second hop: the call the portal itself makes for you (the part your browser never sees)
  function inner(e) {
    var p = e.route.path, b = {}; try { b = JSON.parse(e.sent || "{}"); } catch (x) {}
    var q = function (v) { return JSON.stringify(String(v == null ? "" : v).slice(0, 80)); };
    if (/^\/ollama\/chat/.test(p)) return "curl -s http://lab-ollama:11434/api/chat -d '{\"model\":\"" + (b.model || "llama3.2:1b") + "\",\"stream\":true,\"options\":{\"num_predict\":400},\"messages\":[system prompt + " + ((b.messages || []).length) + " message(s)]}'";
    if (/^\/gw\/chat$/.test(p)) return "curl -s http://lab-gateway:4000/v1/chat/completions -H 'Authorization: Bearer <the key you picked>' -d '{\"model\":\"llama-small\",\"messages\":[{\"role\":\"user\",\"content\":" + q(b.question) + "}]}'";
    if (/^\/gw\/guard/.test(p)) return "curl -s http://lab-gateway:4000/v1/chat/completions -H 'Authorization: Bearer <master key>' -d '{\"model\":\"llama-small\",\"guardrails\":[\"" + (b.guardrail || b.gr || "<the guardrail>") + "\"],\"messages\":[…your prompt…]}'";
    if (/^\/gw\/chain/.test(p)) return "curl -s http://lab-litellm-chain/v1/chat/completions -d '{\"model\":\"llama-small\",…}'   # nginx, which forwards to lab-gateway";
    if (/^\/gw\/outpost$/.test(p)) return "curl lab-llmguard:8000/analyze/prompt  →  curl lab-ollama (the model)  →  curl lab-llmguard:8000/analyze/output";
    if (/^\/gw\/(block|unblock)/.test(p)) return "curl -s -X POST http://lab-gateway:4000/key/" + (/unblock/.test(p) ? "unblock" : "block") + " -H 'Authorization: Bearer <master key>' -d '{\"key\":\"<that key>\"}'";
    if (/^\/gw\/setup/.test(p)) return "curl -s -X POST http://lab-gateway:4000/key/generate -H 'Authorization: Bearer <master key>' -d '{\"key_alias\":\"intern\",\"rpm_limit\":3,…}'   # once per demo key";
    if (/^\/svc\/([^/]+)(\/.*)/.test(p)) { var m = p.match(/^\/svc\/([^/]+)(\/.*)/); return "curl -s -X " + e.method + " http://" + (SVCHOST[m[1]] || "lab-" + m[1]) + m[2] + (e.method === "POST" ? " -d '<same body>'   # inside the lab network; the portal only forwards" : ""); }
    if (/^\/k[23]\/chat/.test(p)) return b.kind === "agent" ? "curl lab-ollama:11434/v1/chat/completions -d '{…, \"tools\":[get_customer_record]}'  → run the tool → call again with its result"
      : "curl lab-ollama:11434/v1/chat/completions -d '{\"model\":\"llama3.2:3b\",\"messages\":[system, user]}'   # one call, no tools";
    return "";
  }
  function explain(p) { for (var i = 0; i < EXPLAIN.length; i++) if (EXPLAIN[i][0].test(p)) return EXPLAIN[i][1]; return ""; }

  // ---------- never show secrets ----------
  var SECRET = /^(api_key|apikey|guard_key|provider_key|anthropic_key|claude_guard_key|password|pass|token|master_key|secret|key)$/i;
  function maskObj(o) {
    if (Array.isArray(o)) return o.map(maskObj);
    if (o && typeof o === "object") { var r = {}; Object.keys(o).forEach(function (k) { r[k] = SECRET.test(k) && o[k] ? "•••• (hidden)" : maskObj(o[k]); }); return r; }
    return o;
  }
  function maskText(t) {
    if (!t) return "";
    try { return JSON.stringify(maskObj(JSON.parse(t))); } catch (e) { return String(t).replace(/(sk-[A-Za-z0-9_-]{6})[A-Za-z0-9_-]+/g, "$1••••"); }
  }
  function pretty(t) {
    if (!t) return "";
    try { return JSON.stringify(maskObj(JSON.parse(t)), null, 2); } catch (e) {}
    return window.labHood && window.labHood.pretty ? window.labHood.pretty(maskText(t)) : maskText(t);
  }
  function clip(t, n) { t = String(t || ""); return t.length > n ? t.slice(0, n) + "\n… (" + (t.length - n) + " more characters — full reply in 🔍 Under the hood)" : t; }
  function sq(s) { return "'" + String(s).replace(/'/g, "'\\''") + "'"; }
  function curl(e) {
    var u = location.origin + e.url;
    if (e.method === "GET") return "curl -s " + sq(u);
    var c = "curl -s -X " + e.method + " " + sq(u) + " -H 'Content-Type: application/json' -H 'X-Lab-Action: 1'";
    var b = maskText(e.sent); if (b && b !== "{}") c += " \\\n     -d " + sq(b.length > 600 ? b.slice(0, 600) + "…" : b);
    return c;
  }
  function oneLine(e) {   // the result in one line, from common reply shapes
    var d; try { d = JSON.parse(e.got); } catch (x) {
      var pj = window.labHood && window.labHood.pretty ? window.labHood.pretty(e.got) : "";
      var m = /^\(streamed: (\d+) pieces, joined\)\n([\s\S]*?)(\n\n\{|$)/.exec(pj || "");
      if (m) return "reply (streamed in " + m[1] + " pieces, joined): " + m[2].replace(/\s+/g, " ").slice(0, 200);
      return e.got ? "reply: " + String(e.got).replace(/\s+/g, " ").slice(0, 140) : "";
    }
    if (!d || typeof d !== "object") return "";
    if (d.error) return "✗ error: " + String(d.error).slice(0, 160);
    var off = "";
    if (d.outcome) return (/block/i.test(d.outcome) ? "⛔ " : "") + "outcome: " + d.outcome + (d.code ? " (HTTP " + d.code + ")" : "") + off;
    if (d.blocked || d.blocked_at || d.stopped_by) return "⛔ blocked" + (d.blocked_at ? " at " + d.blocked_at : d.stopped_by ? " by " + d.stopped_by : "") +
      (d.detail ? ": " + String(d.detail).slice(0, 140) : d.reason ? ": " + String(d.reason).slice(0, 140) : "") + (d.shown ? "  · the user sees: " + String(d.shown).replace(/\s+/g, " ").slice(0, 120) : "");
    var flags = [];
    if (d.leaked === true) flags.push("🔓 the secret leaked"); if (d.worked === true) flags.push("⚠ the attack worked");
    if (d.stolen) flags.push("🔓 stolen: " + String(d.stolen).slice(0, 60)); if (d.exfil) flags.push("📤 sent out: " + String(d.exfil).slice(0, 60));
    if (flags.length) return "✗ " + flags.join(" · ") + (d.shown ? "  · the user sees: " + String(d.shown).replace(/\s+/g, " ").slice(0, 120) : "");
    var keys = ["shown", "final", "reply", "answer", "verdict", "outcome", "result", "done", "summary", "message", "status"];
    for (var i = 0; i < keys.length; i++) { var v = d[keys[i]]; if (v != null && typeof v !== "object" && String(v).trim()) return keys[i] + ": " + String(v).replace(/\s+/g, " ").slice(0, 160); }
    var sc = Object.keys(d).filter(function (k) { var v = d[k]; return !SECRET.test(k) && (typeof v === "number" || typeof v === "boolean" || (typeof v === "string" && v.length < 60)); })
      .slice(0, 7).map(function (k) { return k + "=" + d[k]; });
    var big = Object.keys(d).filter(function (k) { return d[k] && typeof d[k] === "object"; }).map(function (k) { return k + (Array.isArray(d[k]) ? "[" + d[k].length + "]" : "{…}"); });
    return "reply: " + sc.concat(big).slice(0, 10).join("  ");
  }

  // ---------- look ----------
  var css = document.createElement("style");
  css.textContent =
    ".liveterm{margin-top:16px;border:1px solid var(--line,#d8dee7);border-radius:12px;overflow:hidden;background:#10241D;border-color:#2B4A3F}" +
    ".liveterm .lt-bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:7px 12px;background:#183A2E;color:#E3F2EA;font:700 .85rem var(--sans,system-ui,sans-serif)}" +
    ".liveterm .lt-bar span{font-weight:400;color:#8fa6ba;font-size:.8rem}.liveterm .lt-bar button{margin-left:auto;font:600 .75rem var(--sans,system-ui,sans-serif);background:transparent;color:#cfe3d8;border:1px solid #3a5168;border-radius:6px;padding:2px 9px;cursor:pointer}" +
    ".liveterm .lt-body{position:relative;max-height:620px;overflow-y:auto;padding:4px 12px 10px}" +
    ".liveterm .lt-e{border-top:1px dashed #2a4058;padding:8px 0;font:.8rem/1.5 var(--mono,ui-monospace,monospace);color:#cfe3d8}.liveterm .lt-e:first-child{border-top:0}" +
    ".liveterm .lt-h{color:#8fd3ff;font-weight:600}.liveterm .lt-st{color:#7f93a6}.liveterm .lt-ok{color:#b7f0c0}.liveterm .lt-bad{color:#ff9a9a}.liveterm .lt-run{color:#ffd27a}" +
    ".liveterm .lt-cmd{white-space:pre-wrap;word-break:break-all;color:#e8f0f6;margin:3px 0}.liveterm .lt-c{color:#7f93a6;white-space:pre-wrap}.liveterm .lt-r{white-space:pre-wrap;margin-top:2px}" +
    ".liveterm .lt-e.mini{padding:3px 0}.liveterm .lt-e.mini>:not(.lt-h):not(.lt-r){display:none}.liveterm .lt-e.mini .lt-r{display:inline;margin-left:8px}.liveterm .lt-e.mini .lt-h{display:inline}.liveterm .lt-e.mini{cursor:pointer}" +
    ".liveterm .lt-empty{font:.8rem/1.5 var(--mono,ui-monospace,monospace);color:#7f93a6;white-space:pre-wrap;padding:8px 0}" +
    ".liveterm details{margin-top:3px}.liveterm summary{cursor:pointer;color:#8fa6ba}.liveterm pre{margin:3px 0 0;white-space:pre-wrap;word-break:break-word;color:#cfe3d8;background:#0a1622;border-radius:6px;padding:6px 8px;max-height:260px;overflow:auto}";
  document.head.appendChild(css);

  // the terminal goes in the step whose button you just pressed (else the step on screen)
  var lastPanel = null, lastAt = 0;
  document.addEventListener("click", function (ev) {
    var p = ev.target.closest && ev.target.closest("section.panel"); if (p) { lastPanel = p; lastAt = Date.now(); }
  }, true);
  var EMPTY = '<div class="lt-empty"># Press a button in this step. Each request it makes shows up here: the same command you could run yourself,\n# what it does, which containers handle it (and the call the portal makes for you), the container\'s own log, and the reply.</div>';
  function make(p) {
    var t = p.querySelector(":scope > .liveterm");
    if (t) return t;
    t = document.createElement("div"); t.className = "liveterm";
    t.innerHTML = '<div class="lt-bar">🖥 Terminal <span>— what this step sends, how, and what comes back (same as running the command yourself)</span><button type="button">clear</button></div><div class="lt-body">' + EMPTY + "</div>";
    t.addEventListener("click", function (ev) { var m = ev.target.closest(".lt-e.mini"); if (m) m.classList.remove("mini"); });
    t.querySelector("button").addEventListener("click", function () { t.querySelector(".lt-body").innerHTML = EMPTY; });
    var nav = p.querySelector(":scope > .row");   // keep it above a step's own Back / Next row, if it has one
    if (nav && nav.querySelector("#next")) p.insertBefore(t, nav); else p.appendChild(t);
    return t;
  }
  function host() {
    var p = (lastPanel && Date.now() - lastAt < 4000 && lastPanel.isConnected ? lastPanel : null) ||
      document.querySelector("section.panel:not([hidden])") || document.querySelector(".wrap") || document.body;
    var b = make(p).querySelector(".lt-body");
    var em = b.querySelector(".lt-empty"); if (em) em.remove();
    return b;
  }
  // an empty terminal in every step that has something to press, so you know where to look
  function prime() {
    if (off()) return;
    [].forEach.call(document.querySelectorAll("section.panel"), function (p) {
      var acts = [].filter.call(p.querySelectorAll("button, input[type=submit]"), function (b) { return !/^(prev|next)$/.test(b.id) && !b.closest(".liveterm, nav.steps, .labbar"); });
      if (acts.length && !p.hasAttribute("data-noterm") && !document.body.hasAttribute("data-noterm")) make(p);   // data-noterm: this step's buttons work only in the page
    });
  }
  function hhmmss(d) { return d.toTimeString().slice(0, 8); }
  function draw(e) {
    var el = e._lt;
    var st = e.status === "…" ? '<span class="lt-run">running…</span>'
      : '<span class="' + (e.status >= 200 && e.status < 300 ? "lt-ok" : "lt-bad") + '">' + esc(e.status) + "</span> · " + (e.ms != null ? (e.ms / 1000).toFixed(1) + " s" : "");
    var what = explain(e.route.path);
    var res = e.status === "…" ? "" : oneLine(e);
    var sent = pretty(e.sent), nice = "";
    el.innerHTML = '<div class="lt-h">▸ ' + hhmmss(e.t) + "  " + esc(e.method) + " " + esc(e.url) + '  <span class="lt-st">' + st + "</span></div>" +
      '<div class="lt-cmd">$ ' + esc(curl(e)) + "</div>" +
      (what ? '<div class="lt-c"># what: ' + esc(what) + "</div>" : "") +
      '<div class="lt-c"># how:  ' + esc(e.route.chain) + "</div>" +
      (inner(e) ? '<div class="lt-c"># then the portal runs (the hop your browser never sees):</div><div class="lt-cmd">  $ ' + esc(inner(e)) + "</div>" : "") +
      (res ? '<div class="lt-r ' + (/^[✗⛔]/.test(res) ? "lt-bad" : "lt-ok") + '">→ ' + esc(res) + "</div>" : "") +
      (sent && sent !== "{}" ? "<details><summary>sent (request body)</summary><pre>" + esc(clip(sent, 2000)) + "</pre></details>" : "") +
      (e.status === "…" ? "" : (nice = texts(e) + steps(e))) +
      (e._logs || "") +
      (e.status === "…" ? "" : "<details" + ((e.got || "").length < 1500 && !nice ? " open" : "") + "><summary>got back (HTTP " + esc(e.status) + ")</summary><pre>" + esc(clip(pretty(e.got), 3000)) + "</pre></details>");
    var body = el.parentNode; if (body) body.scrollTop = Math.max(0, el.offsetTop - body.offsetTop - 4);   // keep the entry that just changed in view
  }
  function off() { try { return localStorage.getItem("lab-term-off") === "1"; } catch (x) { return false; } }   // 🔍 Under the hood ▸ "show the Terminal" unticked
  document.addEventListener("change", function (ev) {
    if (!ev.target.matches || !ev.target.matches("[data-why-on]")) return;
    setTimeout(function () { [].forEach.call(document.querySelectorAll(".liveterm"), function (t) { t.hidden = off(); }); if (!off()) prime(); }, 50);
  });
  function start(e) {
    if (off()) return;
    var body = host();
    // the same action repeated (12 alerts, a day of traffic…): fold the older ones to one line each, keep the newest open
    [].forEach.call(body.querySelectorAll(".lt-e:not(.mini)"), function (o) { if (o.dataset.path === e.route.path) o.classList.add("mini"); });
    var el = document.createElement("div"); el.className = "lt-e"; el.dataset.path = e.route.path; body.appendChild(el); e._lt = el;
    while (body.children.length > 30) body.removeChild(body.firstChild);
    draw(e);
  }
  // if the reply carries a list of steps (an agent's trace, guardrail layers, attack results), print them as numbered lines
  function steps(e) {
    var d; try { d = JSON.parse(e.got); } catch (x) { return ""; }
    if (!d || typeof d !== "object") return "";
    var arr = null, nm = "";
    ["trace", "steps", "layers", "events", "results", "chunks", "pieces", "hits", "probes", "attacks", "alerts", "findings", "checks", "calls", "transcript", "messages", "log", "tools", "servers", "files"].some(function (k) {
      if (Array.isArray(d[k]) && d[k].length && typeof d[k][0] === "object") { arr = d[k]; nm = k; return true; } return false;
    });
    if (!arr) return "";
    var show = function (v) { if (v == null) return ""; if (typeof v === "object") v = JSON.stringify(maskObj(v)); return String(v).replace(/\s+/g, " ").slice(0, 150); };
    var out = arr.slice(0, 25).map(function (x, i) {
      var head = x.step || x.layer || x.name || x.tool || x.type || x.role || x.check || x.category || x.agent || "";
      var bits = [];
      Object.keys(x).forEach(function (k) {
        if (/^(step|layer|name|type|role|check|category|agent)$/.test(k) && x[k] === head) return;
        var v = show(x[k]); if (v !== "") bits.push(k + "=" + v);
      });
      return (i + 1) + ". " + head + (bits.length ? "  " + bits.slice(0, 5).join("  ") : "");
    });
    if (arr.length > 25) out.push("… " + (arr.length - 25) + " more");
    return '<div class="lt-c"># steps it took (from "' + nm + '" in the reply):</div><pre>' + esc(out.join("\n")) + "</pre>";
  }
  // a reply that ran a real command (cmd + output), or carries multi-line text: print it as a terminal would, real line breaks
  function texts(e) {
    var d; try { d = JSON.parse(e.got); } catch (x) { return ""; }
    if (!d || typeof d !== "object" || Array.isArray(d)) return "";
    var h = "", used = {};
    var cmd = d.cmd || d.command || (typeof d.sent === "string" && /^(curl|python|docker|openssl|nslookup|dig) /.test(d.sent) ? d.sent : "");
    if (cmd === d.sent) { used.sent = 1; if (d.received != null && d.output == null) { d.output = String(d.received); used.received = 1; } }
    var out = d.output != null ? d.output : d.stdout;
    if (typeof cmd === "string" && cmd) {
      used.cmd = used.command = used.output = used.stdout = 1;
      h += '<div class="lt-c"># the command it ran inside the container, and its output:</div><pre>$ ' + esc(maskText(cmd)) + (typeof out === "string" ? "\n" + esc(clip(maskText(out), 4000)) : "") + "</pre>";
    }
    Object.keys(d).forEach(function (k) {
      var v = d[k];
      if (used[k] || typeof v !== "string" || SECRET.test(k) || (v.match(/\n/g) || []).length < 2) return;
      h += '<div class="lt-c"># ' + esc(k) + ":</div><pre>" + esc(clip(maskText(v), 3000)) + "</pre>";
    });
    return h;
  }
  // the container's own log lines for this request: HOW it did it, step by step (docker logs <container>)
  function logs(e) {
    var name = e.route.container; if (!name || !e._lt) return;
    var took = (performance.now() - e.t0) / 1000;   // seconds since this request started
    (window.labHood.realFetch || fetch)("/labs/logs?name=" + encodeURIComponent(name) + "&tail=300").then(function (r) { return r.json(); }).then(function (d) {
      if (!d || d.error || !d.log) return;
      var from = (d.now || Date.now() / 1000) - took - 0.4;
      var lines = d.log.split("\n").filter(function (l) {
        var m = l.match(/^(\d{4}-\d\d-\d\dT[\d:.]+)Z/); if (!m) return false;
        return Date.parse(m[1].slice(0, 23) + "Z") / 1000 >= from && !/GET \/(labs|health)/.test(l);
      }).map(function (l) { return maskText(l.replace(/^\S+Z\s?/, "")); });
      var mark = e.route.path.replace(/^\/svc\/[^/]+/, "");   // start at this request's own "POST /triage" line, if the service logs one
      for (var i = 0; mark && mark !== "/" && i < lines.length; i++) if (lines[i].indexOf(" " + mark) >= 0 && /^\S*\s*(POST|GET) /.test(lines[i].replace(/^\d\d:\d\d:\d\d\s*/, ""))) { lines = lines.slice(i); break; }
      if (!lines.length) return;
      if (lines.length > 60) lines = lines.slice(0, 60).concat(["… (" + (lines.length - 60) + " more lines — 🔍 Under the hood → Container logs)"]);
      e._logs = "<details" + (lines.length <= 25 ? " open" : "") + "><summary>inside " + esc(name) + " — its own log for this request ($ docker logs " + esc(name) + ")</summary><pre>" + esc(lines.join("\n")) + "</pre></details>";
      draw(e);
    }).catch(function () {});
  }
  function done(e) { if (e._lt) { draw(e); setTimeout(function () { logs(e); }, 400); } }

  (function wait(n) {
    if (window.labHood && window.labHood.onStart) { window.labHood.onStart(start); window.labHood.onDone(done); window.labTerm = { explain: explain }; prime(); return; }
    if (n > 0) setTimeout(function () { wait(n - 1); }, 100);
  })(80);
})();
