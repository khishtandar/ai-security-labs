// hood.js: "🔍 Under the hood" on every lab page (the button in the lab bar). Loaded by labs.js.
//   Requests        every call this page makes to the portal: which container answers it, what was sent, what came
//                   back (the model's streamed reply joined up), and how long it took.
//   Container logs  the live log of each container of this lab (docker logs, via the portal and lab-control).
//                   The lab services write every request and every model call there: the exact system prompt,
//                   the retrieved pieces, the tool calls and the reply.
//   Containers      what runs for this lab right now: status, memory, and the commands to watch it yourself.
(function () {
  if (window.labHood) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var current = window.labCurrent || null;

  // ---------- which container answers which portal address ----------
  var SVC = { rag: "lab-rag", guard: "lab-guard", agent: "lab-agent", goose: "lab-goose", soc: "lab-soc", multiagent: "lab-multiagent", phish: "lab-phish", proxy: "lab-proxy",
    litellmsdk: "lab-litellm-sdk", modelscan: "lab-modelscan", mcp: "lab-mcp", redteam: "lab-redteam",
    codeexec: "lab-codeexec", zeroclick: "lab-zeroclick", runaway: "lab-runaway", supply: "lab-supply", rugpull: "lab-rugpull", tenants: "lab-tenants", vision: "lab-vision", backdoor: "lab-backdoor", promises: "lab-promises", saasai: "lab-saasai", incident: "lab-incident" };
  function route(url) {
    var p = url.replace(/^https?:\/\/[^/]+/, "").split("?")[0];
    var m = p.match(/^\/svc\/([^/]+)/);
    if (m) {
      var c = SVC[m[1]] || m[1];
      var model = ["rag", "guard", "agent", "soc", "phish", "redteam", "litellmsdk", "multiagent", "codeexec", "zeroclick", "runaway", "supply", "rugpull", "tenants", "vision", "promises", "saasai", "incident"].indexOf(m[1]) >= 0 ? " → lab-ollama (the model)" : m[1] === "goose" ? " (the fake attacker's catcher / Goose's memory)" : "";
      return { path: p, chain: "page → portal (web_server.py) → " + c + model, container: c };
    }
    if (/^\/gw\/chain/.test(p)) return { path: p, chain: "page → portal → lab-litellm-chain (nginx) → lab-gateway (LiteLLM) → lab-ollama", container: "lab-litellm-chain" };
    if (/^\/gw\/guard/.test(p)) return { path: p, chain: "page → portal → lab-gateway (LiteLLM runs the guardrail; Presidio if chosen) → lab-ollama", container: "lab-gateway" };
    if (/^\/gw\//.test(p)) return { path: p, chain: "page → portal (adds the master key) → lab-gateway (LiteLLM: key, limits, log in Postgres) → lab-ollama", container: "lab-gateway" };
    if (/^\/ollama\//.test(p)) return { path: p, chain: "page → portal (limits: one at a time, 400 tokens) → lab-ollama (Ollama runs Llama)", container: "lab-ollama" };
    if (/^\/art\//.test(p)) return { path: p, chain: "page → portal → lab-art (ART + scikit-learn)", container: "lab-art" };
    if (/^\/labs\/(start|stop)/.test(p)) return { path: p, chain: "page → portal → lab-control (Docker: start / stop containers)", container: "lab-control" };
    if (/^\/labs\//.test(p)) return { path: p, chain: "page → portal → lab-control (reads Docker)", container: "lab-control", poll: true };
    if (/^\/edit\//.test(p)) return { path: p, chain: "page → portal (editor.py: files in tiny-llm/)", container: "tiny-llm" };
    if (/^\/k[23]\/chat/.test(p)) return { path: p, chain: "page → portal → lab-ollama (app: one call · agent: the tool loop)", container: "lab-ollama" };
    if (/^\/k2\//.test(p)) return { path: p, chain: "page → portal (the harness: k2_harness) → lab-ollama (Llama 3.1 8B); tools run in the portal", container: "lab-ollama" };
    return null;   // the page's own files (html, js, css): not interesting here
  }
  var POLL = /\/health$|^\/labs\/(status|connections|logs)|^\/gw\/(health|keys)$|^\/ollama\/info$|^\/edit\/list$|^\/gw\/outpost-health|^\/svc\/runaway\/status/;

  // ---------- record every fetch the page makes ----------
  var REQ = [], seq = 0, listeners = [], startHooks = [], doneHooks = [];
  function finished(e) { if (e.term) doneHooks.forEach(function (f) { try { f(e); } catch (x) {} }); whyDone(e); }
  var realFetch = window.fetch.bind(window);
  function clip(t, n) { t = String(t == null ? "" : t); return t.length > n ? t.slice(0, n) + "\n… (" + (t.length - n) + " more characters)" : t; }
  function pretty(t) {
    if (t == null || t === "") return "";
    try { return JSON.stringify(JSON.parse(t), null, 2); } catch (e) {}
    // a streamed model reply (one JSON per line): join the pieces
    var lines = String(t).split("\n").filter(Boolean), joined = "", n = 0, last = null;
    try {
      lines.forEach(function (l) { var j = JSON.parse(l); n++; last = j; if (j.message && j.message.content) joined += j.message.content; else if (j.response) joined += j.response; });
      if (n > 1) return "(streamed: " + n + " pieces, joined)\n" + joined + (last && last.eval_count ? "\n\n" + JSON.stringify({ prompt_tokens: last.prompt_eval_count, reply_tokens: last.eval_count, seconds: last.total_duration ? +(last.total_duration / 1e9).toFixed(2) : undefined }) : "");
    } catch (e) {}
    return String(t);
  }
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || String(input);
    var r = route(url);
    if (!r) return realFetch(input, init);
    var method = ((init && init.method) || (input && input.method) || "GET").toUpperCase();
    var body = init && init.body;
    if (/^\/edit\/(login|save)/.test(r.path)) body = r.path === "/edit/login" ? "(password hidden)" : "(the file's text)";
    var e = { id: ++seq, t: new Date(), method: method, url: url.replace(/^https?:\/\/[^/]+/, ""), route: r, poll: POLL.test(r.path) || !!r.poll,
      sent: typeof body === "string" ? body : body ? "(binary)" : "", status: "…", ms: null, got: "" };
    REQ.push(e); if (REQ.length > 300) REQ.shift();
    var t0 = performance.now();
    e.t0 = t0;
    if (!e.poll) whyStart(e);
    // the live terminal shows every request except background polls — but a status check you clicked yourself counts
    if (!e.poll || (lastClick && performance.now() - lastClick.t < 1500)) { e.term = true; startHooks.forEach(function (f) { try { f(e); } catch (x) {} }); }
    changed();
    return realFetch(input, init).then(function (res) {
      e.status = res.status; e.headers = {};
      ["x-litellm-response-cost", "x-chained-gateway", "content-type"].forEach(function (h) { var v = res.headers.get(h); if (v) e.headers[h] = v; });
      res.clone().text().then(function (txt) { e.got = txt; e.ms = Math.round(performance.now() - t0); changed(); finished(e); }).catch(function () { e.ms = Math.round(performance.now() - t0); changed(); finished(e); });
      changed();
      return res;
    }, function (err) { e.status = "failed"; e.got = String(err); e.ms = Math.round(performance.now() - t0); changed(); finished(e); throw err; });
  };
  var drawSoon = null;
  function changed() { if (!drawSoon) drawSoon = setTimeout(function () { drawSoon = null; listeners.forEach(function (f) { f(); }); }, 120); }

  // ---------- the drawer ----------
  var css = document.createElement("style");
  css.textContent =
    ".labhood{position:fixed;left:0;right:0;bottom:0;z-index:60;height:46vh;display:flex;flex-direction:column;background:var(--panel,#fff);color:var(--ink,#141b2d);border-top:2px solid var(--accent,#0e8378);box-shadow:0 -6px 24px rgba(0,0,0,.18);font:14px/1.45 var(--sans,system-ui,sans-serif)}" +
    ".labhood[hidden]{display:none}.labhood.big{height:85vh}" +
    ".labhood-top{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:6px 12px;border-bottom:1px solid var(--line,#d8dee7)}" +
    ".labhood-top b{color:var(--accent,#0e8378)}" +
    ".labhood-top button,.labhood select,.labhood input[type=text]{font:600 .82rem var(--sans,system-ui,sans-serif);padding:4px 10px;border-radius:7px;border:1px solid var(--line,#d8dee7);background:var(--bg,#f3f5f8);color:var(--ink,#141b2d);cursor:pointer}" +
    ".labhood-top button[aria-selected=true]{background:var(--accent,#0e8378);color:var(--on-accent,#fff);border-color:var(--accent,#0e8378)}" +
    ".labhood-top .sp{flex:1}.labhood label{font-size:.82rem;color:var(--mute,#5b6678);display:inline-flex;gap:4px;align-items:center}" +
    ".labhood-body{flex:1;overflow:hidden;display:flex;min-height:0}" +
    ".labhood-list{width:min(420px,45%);overflow-y:auto;border-right:1px solid var(--line,#d8dee7)}" +
    ".labhood-list button{display:block;width:100%;text-align:left;border:0;border-bottom:1px solid var(--line,#d8dee7);background:none;color:inherit;padding:6px 10px;cursor:pointer;font:.8rem/1.35 var(--mono,monospace)}" +
    ".labhood-list button[aria-current=true]{background:var(--accent-soft,#d3efea)}" +
    ".labhood-list .st{font-weight:700}.labhood-list .st.bad{color:var(--bad,#c2410c)}.labhood-list .c{color:var(--mute,#5b6678)}" +
    ".labhood-detail{flex:1;overflow:auto;padding:8px 12px;min-width:0}" +
    ".labhood-detail h4{margin:10px 0 4px;font-size:.85rem;color:var(--mute,#5b6678);letter-spacing:.04em;text-transform:uppercase}" +
    ".labhood pre{margin:0;background:var(--bg,#f3f5f8);border:1px solid var(--line,#d8dee7);border-radius:8px;padding:8px 10px;font:.78rem/1.45 var(--mono,monospace);white-space:pre-wrap;overflow-wrap:anywhere}" +
    ".labhood .chain{font:600 .85rem var(--mono,monospace);color:var(--ans,#4553c9)}" +
    ".labhood-log{flex:1;overflow:auto;padding:8px 12px}.labhood-log pre{min-height:100%;box-sizing:border-box}" +
    ".labhood-log .m{color:var(--ans,#4553c9)}.labhood-log .r{color:var(--good,#0e8378)}.labhood-log .e{color:var(--bad,#c2410c)}.labhood-log .ts{color:var(--mute,#5b6678)}" +
    ".labhood table{border-collapse:collapse;font-size:.85rem}.labhood td,.labhood th{border-bottom:1px solid var(--line,#d8dee7);padding:4px 10px;text-align:left}" +
    ".labhood .empty{color:var(--mute,#5b6678);padding:12px}" +
    "@media (max-width:700px){.labhood-body{flex-direction:column}.labhood-list{width:auto;max-height:35%;border-right:0;border-bottom:1px solid var(--line,#d8dee7)}}" +
    "body.labhood-open{padding-bottom:47vh}";
  document.head.appendChild(css);

  var el = document.createElement("div");
  el.className = "labhood";
  el.hidden = true;
  el.setAttribute("role", "region");
  el.setAttribute("aria-label", "Under the hood");
  el.innerHTML = '<div class="labhood-top"><b>🔍 Under the hood</b>' +
    '<button type="button" data-ht="req" aria-selected="true">Requests <span data-n>0</span></button>' +
    '<button type="button" data-ht="logs" aria-selected="false">Container logs</button>' +
    '<button type="button" data-ht="cont" aria-selected="false">Containers</button>' +
    '<span class="sp"></span><span data-tools></span>' +
    '<button type="button" data-big title="Bigger / smaller">⇕</button><button type="button" data-close title="Close">✕</button></div>' +
    '<div class="labhood-body" data-body></div>';
  document.body.appendChild(el);
  var tab = "req", sel = null, showPoll = false, logName = "", logTimer = null, follow = true, logFilter = "";
  try { tab = sessionStorage.getItem("lab-hood-tab") || "req"; } catch (e) {}

  function toggle(on) {
    el.hidden = on === undefined ? !el.hidden : !on;
    document.body.classList.toggle("labhood-open", !el.hidden);
    var b = document.querySelector(".labhoodbtn"); if (b) b.setAttribute("aria-pressed", String(!el.hidden));
    try { sessionStorage.setItem("lab-hood-open", el.hidden ? "" : "1"); } catch (e) {}
    draw();
  }
  el.addEventListener("click", function (e) {
    var t = e.target.closest("[data-ht]");
    if (t) {
      tab = t.dataset.ht; try { sessionStorage.setItem("lab-hood-tab", tab); } catch (x) {}
      el.querySelector("[data-body]").innerHTML = ""; el.querySelector("[data-tools]").innerHTML = "";
      draw(); return;
    }
    if (e.target.closest("[data-close]")) return toggle(false);
    if (e.target.closest("[data-big]")) { el.classList.toggle("big"); return; }
    var r = e.target.closest("[data-req]"); if (r) { sel = +r.dataset.req; draw(); return; }
    if (e.target.closest("[data-clear]")) { REQ.length = 0; sel = null; draw(); return; }
    if (e.target.closest("[data-reload]")) { loadLog(); return; }
  });
  el.addEventListener("change", function (e) {
    if (e.target.matches("[data-poll]")) { showPoll = e.target.checked; draw(); }
    if (e.target.matches("[data-follow]")) { follow = e.target.checked; }
    if (e.target.matches("[data-logpick]")) { logName = e.target.value; loadLog(); }
  });
  el.addEventListener("input", function (e) { if (e.target.matches("[data-logfilter]")) { logFilter = e.target.value; paintLog(); } });

  // ---------- Requests ----------
  function drawReq(body, tools) {
    var list = REQ.filter(function (r) { return showPoll || !r.poll; });
    tools.innerHTML = '<label><input type="checkbox" data-why-on ' + (whyOn ? "checked" : "") + '> show the 🖥 Terminal in each step</label> <label><input type="checkbox" data-poll ' + (showPoll ? "checked" : "") + '> show status checks</label> <button type="button" data-clear>Clear</button>';
    if (!list.length) {
      body.innerHTML = '<div class="empty">No requests yet. Use the lab (press a button on the page): each call it makes shows here, with the container that answered it, what was sent and what came back.<br><br>' +
        "Requests the page made before you opened this are not shown; reload the page with this open to see them all.</div>";
      return;
    }
    var cur = list.filter(function (r) { return r.id === sel; })[0] || list[list.length - 1];
    sel = cur.id;
    var keep = body.querySelector(".labhood-list"), y = keep ? keep.scrollTop : null;
    body.innerHTML = '<div class="labhood-list">' + list.slice().reverse().map(function (r) {
      var bad = typeof r.status !== "number" || r.status >= 400;
      return '<button type="button" data-req="' + r.id + '" aria-current="' + (r.id === cur.id) + '"><span class="st' + (bad && r.status !== "…" ? " bad" : "") + '">' + esc(r.method) + " " + esc(r.status) + "</span> " +
        esc(r.route.path) + '<br><span class="c">' + esc(r.route.container) + " · " + (r.ms == null ? "waiting…" : r.ms + " ms") + " · " + r.t.toLocaleTimeString() + "</span></button>";
    }).join("") + "</div>" +
      '<div class="labhood-detail"><div class="chain">' + esc(cur.route.chain) + "</div>" +
      "<h4>Request</h4><pre>" + esc(cur.method + " " + cur.url) + "</pre>" +
      (cur.sent ? "<h4>Sent (the body)</h4><pre>" + esc(clip(pretty(cur.sent), 20000)) + "</pre>" : "") +
      "<h4>Answer · " + esc(cur.status) + (cur.ms != null ? " · " + cur.ms + " ms" : "") + "</h4>" +
      (cur.headers && Object.keys(cur.headers).length ? "<pre>" + esc(Object.keys(cur.headers).map(function (k) { return k + ": " + cur.headers[k]; }).join("\n")) + "</pre>" : "") +
      "<pre>" + esc(cur.ms == null ? "(still running…)" : clip(pretty(cur.got), 40000) || "(empty)") + "</pre>" +
      '<h4>See it in the container</h4><pre>docker logs -f ' + esc(cur.route.container) + "</pre>" +
      '<p class="c" style="font-size:.82rem">Or the <b>Container logs</b> tab: the lab services log the exact prompt sent to the model for this request.</p></div>';
    if (y != null) body.querySelector(".labhood-list").scrollTop = y;
  }

  // ---------- Container logs ----------
  var STATUS = null, LOGTEXT = "", LOGINFO = "";
  function myContainers() {
    var mine = [];
    var add = function (n) { if (n && mine.indexOf(n) < 0) mine.push(n); };
    if (current && window.labPartsOf) (window.labPartsOf(current) || []).forEach(function (x) { add(x.container); });
    if (STATUS) STATUS.labs.forEach(function (c) { if (current && c.lab === current.id) add(c.name); });
    REQ.forEach(function (r) { if (!r.poll) add(r.route.container); });
    return mine;
  }
  function loadStatus() {
    return realFetch("/labs/status").then(function (r) { return r.json(); }).then(function (s) { STATUS = s; }).catch(function () {});
  }
  function colour(line) {
    var h = esc(line).replace(/^(\d{4}-\d\d-\d\dT[\d:.]+Z)\s?(\d\d:\d\d:\d\d )?/, function (m, ts) { return '<span class="ts">' + torontoTime(ts) + "</span> "; });
    if (/→|-&gt; model|\[system\]|\[user\]|\[assistant\]|\[tool\]/.test(h)) return '<span class="m">' + h + "</span>";
    if (/←|= 200/.test(h)) return '<span class="r">' + h + "</span>";
    if (/error|Error|Traceback|= 500|failed|denied/i.test(h)) return '<span class="e">' + h + "</span>";
    return h;
  }
  function paintLog() {
    var pre = el.querySelector("[data-logpre]"); if (!pre) return;
    var lines = LOGTEXT.split("\n");
    if (logFilter) { var f = logFilter.toLowerCase(); lines = lines.filter(function (l) { return l.toLowerCase().indexOf(f) >= 0; }); }
    pre.innerHTML = (LOGINFO ? '<span class="ts">' + esc(LOGINFO) + "</span>\n" : "") + (lines.join("").trim() ? lines.map(colour).join("\n") : "(nothing in the log yet)");
    var box = el.querySelector(".labhood-log");
    if (follow && box) box.scrollTop = box.scrollHeight;
  }
  function loadLog() {
    if (!logName || el.hidden || tab !== "logs") return;
    realFetch("/labs/logs?name=" + encodeURIComponent(logName) + "&tail=400").then(function (r) { return r.json(); }).then(function (d) {
      LOGTEXT = d.log || ""; LOGINFO = d.error ? d.error : logName + " · " + (d.running ? "running" : "STOPPED") + " · " + (d.status || "") + " · last 400 lines, every 3 s";
      paintLog();
    }).catch(function (e) { LOGTEXT = ""; LOGINFO = "Couldn't read the log: " + e; paintLog(); });
  }
  function drawLogs(body, tools) {
    var mine = myContainers(), all = [];
    if (STATUS) STATUS.labs.forEach(function (c) { if (mine.indexOf(c.name) < 0) all.push(c.name); });
    ["tiny-llm", "lab-ssh"].forEach(function (n) { if (mine.indexOf(n) < 0 && all.indexOf(n) < 0) all.push(n); });
    if (!logName || (mine.indexOf(logName) < 0 && all.indexOf(logName) < 0)) logName = mine[0] || "tiny-llm";
    var opt = function (n) { return '<option value="' + esc(n) + '"' + (n === logName ? " selected" : "") + ">" + esc(n) + "</option>"; };
    tools.innerHTML = '<select data-logpick aria-label="Container">' + (mine.length ? '<optgroup label="This lab">' + mine.map(opt).join("") + "</optgroup>" : "") +
      '<optgroup label="Other containers">' + all.map(opt).join("") + "</optgroup></select> " +
      '<input type="text" data-logfilter placeholder="filter…" value="' + esc(logFilter) + '" style="width:9em;cursor:text"> ' +
      '<label><input type="checkbox" data-follow ' + (follow ? "checked" : "") + "> follow</label> <button type=\"button\" data-reload>Reload</button>";
    body.innerHTML = '<div class="labhood-log"><pre data-logpre>Loading…</pre></div>';
    paintLog();
    loadLog();
  }

  // ---------- Containers ----------
  function drawCont(body, tools) {
    tools.innerHTML = "";
    var mine = myContainers(), gb = function (b) { return ((b || 0) / 1073741824).toFixed(2) + " GB"; };
    var rows = (STATUS ? STATUS.labs : []).filter(function (c) { return mine.indexOf(c.name) >= 0; });
    var h = '<div class="labhood-detail">';
    if (current && !current.tool) h += "<p><b>Lab " + esc(current.id) + " · " + esc(current.name) + ".</b> " + esc(current.build || "") + "</p>";
    h += rows.length ? "<table><thead><tr><th>Container</th><th>Lab</th><th>Status</th><th>Memory</th><th>Starts first</th></tr></thead><tbody>" + rows.map(function (c) {
      return "<tr><td><code>" + esc(c.name) + "</code></td><td>" + esc(c.lab) + "</td><td>" + (c.running ? "🟢 " : "⚪ ") + esc(c.status || (c.running ? "running" : "stopped")) + "</td><td>" + (c.running ? gb(c.memory) : "-") + "</td><td>" + esc(c.needs ? "Lab " + String(c.needs).split(",").map((window.labNo || String)).join(", ") : "-") + "</td></tr>";
    }).join("") + "</tbody></table>" : '<p class="empty">This page runs in the portal (tiny-llm) only: no lab container of its own.</p>';
    h += "<h4>Watch it yourself (on this computer: the >_ SSH button)</h4><pre>" + esc((mine.length ? mine : ["tiny-llm"]).map(function (n) { return "docker logs -f " + n; }).join("\n") +
      "\ndocker stats --no-stream " + (mine.length ? mine : ["tiny-llm"]).join(" ") + "\ncd ~/ai-security-labs/lab && ./lab status") + "</pre>" +
      "<h4>Change how it works</h4><p>Its code and settings: <a href=\"editor.html\">🛠 Code &amp; config</a> (with Reset to default). How it was put together: the <b>How it was built</b> tab.</p></div>";
    body.innerHTML = h;
  }

  function draw() {
    if (el.hidden) { clearInterval(logTimer); logTimer = null; return; }
    [].forEach.call(el.querySelectorAll("[data-ht]"), function (b) { b.setAttribute("aria-selected", String(b.dataset.ht === tab)); });
    var n = REQ.filter(function (r) { return !r.poll; }).length;
    el.querySelector("[data-n]").textContent = n ? "(" + n + ")" : "";
    var body = el.querySelector("[data-body]"), tools = el.querySelector("[data-tools]");
    if (tab === "req") drawReq(body, tools);
    else if (tab === "logs") { if (!body.querySelector("[data-logpre]") || !tools.querySelector("[data-logpick]")) drawLogs(body, tools); }
    else drawCont(body, tools);
    clearInterval(logTimer); logTimer = null;
    if (tab === "logs") logTimer = setInterval(loadLog, 3000);
  }
  listeners.push(function () {
    var n = REQ.filter(function (r) { return !r.poll; }).length;
    var c = el.querySelector("[data-n]"); if (c) c.textContent = n ? "(" + n + ")" : "";
    if (!el.hidden && tab === "req") draw();
  });
  loadStatus().then(function () { if (!el.hidden) { if (tab !== "logs") draw(); else { el.querySelector("[data-body]").innerHTML = ""; draw(); } } });
  setInterval(function () { if (!el.hidden) loadStatus().then(function () { if (tab === "cont") draw(); }); }, 10000);

  // ---------- "What just happened": a box right under the button you pressed ----------
  // Every button on the Lab tab that talks to a lab gets a box below it, step by step: what the page sent, the path
  // through the containers, the container's own log lines for that moment (the exact prompt to the model, tool calls,
  // the reply), and what came back. Turn it off / on: the checkbox in the box, or in 🔍 Under the hood.
  var whyOn = true;
  try { whyOn = localStorage.getItem("lab-term-off") !== "1"; } catch (e) {}
  var lastClick = null;
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest && ev.target.closest("button, [role=button], input[type=submit], a.btn");
    if (!b || b.closest(".labbar, .labhood, .labdiag, .labwhy")) return;
    lastClick = { btn: b, t: performance.now(), last: performance.now(), label: (b.textContent || b.value || "").trim().slice(0, 60) };
  }, true);
  document.addEventListener("submit", function (ev) {
    if (ev.target.closest(".labbar, .labhood, .labdiag, .labwhy")) return;
    var b = ev.target.querySelector("button, input[type=submit]") || ev.target;
    lastClick = { btn: b, t: performance.now(), last: performance.now(), label: (b.textContent || b.value || "the form").trim().slice(0, 60) };
  }, true);
  var wcss = document.createElement("style");
  wcss.textContent =
    ".labwhy{margin:12px 0;border:1px solid var(--accent,#0e8378);border-left:4px solid var(--accent,#0e8378);border-radius:8px;background:var(--panel,#fff);padding:8px 12px;font:14px/1.45 var(--sans,system-ui,sans-serif);color:var(--ink,#141b2d);text-align:left}" +
    ".labwhy-h{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.labwhy-h b{color:var(--accent,#0e8378)}.labwhy-h .sp{flex:1}" +
    ".labwhy-h button{font:600 .78rem var(--sans,system-ui,sans-serif);padding:3px 9px;border-radius:6px;border:1px solid var(--line,#d8dee7);background:var(--bg,#f3f5f8);color:var(--ink,#141b2d);cursor:pointer}" +
    ".labwhy-h label{font-size:.78rem;color:var(--mute,#5b6678);display:inline-flex;gap:4px;align-items:center}" +
    ".labwhy ol{margin:8px 0 0;padding-left:1.4em}.labwhy li{margin:6px 0}.labwhy .k{font-weight:700}" +
    ".labwhy .chain{font:600 .82rem var(--mono,monospace);color:var(--ans,#4553c9)}" +
    ".labwhy pre{margin:4px 0 0;background:var(--bg,#f3f5f8);border:1px solid var(--line,#d8dee7);border-radius:6px;padding:6px 9px;font:.76rem/1.45 var(--mono,monospace);white-space:pre-wrap;overflow-wrap:anywhere;max-height:22em;overflow:auto}" +
    ".labwhy pre .m{color:var(--ans,#4553c9)}.labwhy pre .r{color:var(--good,#0e8378)}.labwhy pre .e{color:var(--bad,#c2410c)}.labwhy pre .ts{color:var(--mute,#5b6678)}" +
    ".labwhy .req+.req{border-top:1px dashed var(--line,#d8dee7);margin-top:8px;padding-top:6px}.labwhy summary{cursor:pointer;font-weight:600}";
  document.head.appendChild(wcss);

  function whyBox(c) {
    // the box goes after the button's row (or the button), once per button: pressing again replaces its contents
    var anchor = c.btn.closest(".row, .ask, form, .chips, .btns") || c.btn;
    var box = anchor.__labwhy;
    if (!box || !box.isConnected) {
      box = document.createElement("div");
      box.className = "labwhy";
      box.setAttribute("aria-live", "polite");
      anchor.insertAdjacentElement("afterend", box);
      anchor.__labwhy = box;
    }
    if (c.box !== box) {
      c.box = box;
      box.innerHTML = '<div class="labwhy-h"><b>🔍 What just happened</b> <span>you pressed “' + esc(c.label || "a button") + '”</span><span class="sp"></span>' +
        '<label><input type="checkbox" data-why-on checked> explain every click</label><button type="button" data-why-hood>Under the hood</button><button type="button" data-why-x title="Hide this box">✕</button></div><div data-why-list></div>';
    }
    return box;
  }
  function stepsHTML(e) {
    var r = e.route, done = e.ms != null;
    var h = '<div class="req" data-why-req="' + e.id + '"><div class="chain">' + esc(r.chain) + "</div><ol>" +
      '<li><span class="k">The page sent</span> <code>' + esc(e.method + " " + e.url) + "</code> to the portal (web_server.py on :8000)" +
      (e.sent ? "<details" + (e.sent.length < 400 ? " open" : "") + "><summary>the body it sent</summary><pre>" + esc(clip(pretty(e.sent), 6000)) + "</pre></details>" : "") + "</li>" +
      '<li><span class="k">The portal passed it to</span> <code>' + esc(r.container) + "</code>" + (/svc|gw|ollama|art/.test(r.path) ? " (a container on the lab's Docker network; your browser can't reach it directly)" : "") + "</li>" +
      '<li><span class="k">Inside ' + esc(r.container) + "</span> " + (done ? (e.logHTML || "reading its log…") : "working… (the model can take a few seconds)") + "</li>" +
      '<li><span class="k">The answer</span> ' + (done ? esc(e.status) + " in " + e.ms + " ms" + (e.headers && e.headers["x-litellm-response-cost"] ? " · cost $" + esc(e.headers["x-litellm-response-cost"]) : "") +
        (e.headers && e.headers["x-chained-gateway"] ? " · passed through " + esc(e.headers["x-chained-gateway"]) : "") +
        "<details><summary>what came back</summary><pre>" + esc(clip(pretty(e.got), 12000) || "(empty)") + "</pre></details>" : "waiting…") + "</li></ol></div>";
    return h;
  }
  function whyPaint(e) {
    if (!e.why) return;
    var list = e.why.box.querySelector("[data-why-list]"); if (!list) return;
    var old = list.querySelector('[data-why-req="' + e.id + '"]');
    var tmp = document.createElement("div"); tmp.innerHTML = stepsHTML(e);
    var opened = old ? [].map.call(old.querySelectorAll("details"), function (d) { return d.open; }) : null;
    if (old) old.replaceWith(tmp.firstChild); else list.appendChild(tmp.firstChild);
    if (opened) [].forEach.call(list.querySelector('[data-why-req="' + e.id + '"]').querySelectorAll("details"), function (d, i) { if (i < opened.length) d.open = opened[i]; });
  }
  function whyStart(e) {
    if (!whyOn || !lastClick || window.labTerm) return;   // the live terminal (liveterm.js) now shows this, with more detail
    var now = performance.now();
    if (now - lastClick.t > 2500 && now - lastClick.last > 1500) return;   // not caused by a click (a timer, a page load)
    lastClick.last = now;
    var fresh = lastClick.box == null;
    var box = whyBox(lastClick);
    if (fresh) box.querySelector("[data-why-list]").innerHTML = "";
    e.why = lastClick;
    whyPaint(e);
  }
  function whyDone(e) {
    if (!e.why) return;
    e.why.last = performance.now();
    whyPaint(e);
    var name = e.route.container;
    if (!name || name === "tiny-llm" && /^\/edit\//.test(e.route.path)) { e.logHTML = "the portal read or wrote the file in tiny-llm/."; return whyPaint(e); }
    var took = (performance.now() - e.t0) / 1000;
    realFetch("/labs/logs?name=" + encodeURIComponent(name) + "&tail=300").then(function (r) { return r.json(); }).then(function (d) {
      if (d.error || !d.log) { e.logHTML = esc(d.error || "its log is empty for this moment."); return whyPaint(e); }
      var from = (d.now || Date.now() / 1000) - took - 2;   // this computer's clock, so your laptop's clock doesn't matter
      var lines = d.log.split("\n").filter(function (l) {
        var m = l.match(/^(\d{4}-\d\d-\d\dT[\d:.]+)Z/); if (!m) return false;
        return Date.parse(m[1].slice(0, 23) + "Z") / 1000 >= from;
      });
      if (lines.length > 80) lines = lines.slice(0, 80).concat(["… (" + (lines.length - 80) + " more lines: Under the hood → Container logs)"]);
      e.logHTML = lines.length ? "its own log for this request (<code>docker logs " + esc(name) + "</code>):<pre>" + lines.map(colour).join("\n") + "</pre>"
        : "it wrote nothing in its log for this request" + (name === "lab-ollama" ? " (Ollama logs only one line per call when it is busy)" : "") + ".";
      whyPaint(e);
    }).catch(function () { e.logHTML = "couldn't read its log."; whyPaint(e); });
  }
  document.addEventListener("click", function (ev) {
    var box = ev.target.closest && ev.target.closest(".labwhy"); if (!box) return;
    if (ev.target.closest("[data-why-x]")) box.remove();
    if (ev.target.closest("[data-why-hood]")) toggle(true);
  });
  document.addEventListener("change", function (ev) {
    if (!ev.target.matches || !ev.target.matches("[data-why-on]")) return;
    whyOn = ev.target.checked;
    try { localStorage.setItem("lab-term-off", whyOn ? "" : "1"); } catch (x) {}
    [].forEach.call(document.querySelectorAll("[data-why-on]"), function (c) { c.checked = whyOn; });
  });
  // Docker stamps log lines in UTC; show them in the lab's time zone (Toronto), like the containers' own clocks.
  function torontoTime(ts) { try { return new Date(ts).toLocaleTimeString("en-GB", { timeZone: "America/Toronto", hour12: false }); } catch (x) { return ts.slice(11, 19); } }
  window.labHood = { toggle: toggle, requests: REQ, pretty: pretty, realFetch: realFetch,
    onStart: function (f) { startHooks.push(f); }, onDone: function (f) { doneHooks.push(f); } };   // used by liveterm.js
  var wasOpen = false;
  try { wasOpen = !!sessionStorage.getItem("lab-hood-open"); } catch (e) {}
  if (wasOpen) toggle(true);
})();
