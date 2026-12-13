// flow.js — the 🔀 Flow card on lab pages (for every lab where a request passes several parts).
// Loaded by labs.js. Each lab below lists its components (nodes) and, for each kind of request, the path it takes and
// what each component did, read from the real reply. While a request runs, a pulse moves along the path; when it
// returns, each node shows its result: red = the attack got through here, green 🛡 = a defense stopped it here,
// grey = switched off / not used. Written for this course.
(function () {
  if (window.labFlow) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var T = function (x, n) { x = String(x == null ? "" : x).replace(/\s+/g, " ").trim(); return x.length > (n || 90) ? x.slice(0, n || 90) + "…" : x; };
  function J(t) { try { return JSON.parse(t); } catch (e) { return null; } }
  function stream(t) {   // Ollama's streamed reply: one JSON per line
    var out = ""; String(t || "").split("\n").forEach(function (l) { var j = J(l); if (j && j.message && j.message.content) out += j.message.content; });
    return out;
  }
  var OK = "ok", STOP = "stop", BAD = "bad", OFF = "off";
  function stepText(d, re) { var s = (d && (d.steps || d.trace) || []).filter(function (x) { return re.test((x.step || x.name || "") + " " + (x.where || "")); })[0]; return s ? (s.what || s.why || s.result || "") : null; }

  // ---------- the labs ----------
  var F = {
    B: { nodes: [["you", "You", "a message"], ["app", "The app", "adds its system prompt"], ["portal", "Portal", "1 at a time · 400 tokens"], ["model", "Llama (Ollama)", "lab-ollama"], ["out", "Answer", "streamed back"]],
      rules: [{ m: /^\/ollama\/chat/, path: ["you", "app", "portal", "model", "out"], f: function (s, g) {
        var msgs = (s && s.messages) || [], sys = msgs.filter(function (m) { return m.role === "system"; })[0], last = msgs.filter(function (m) { return m.role === "user"; }).pop();
        return { you: [OK, T(last && last.content, 60)], app: [OK, sys ? "system: " + T(sys.content, 70) : "no system prompt"], portal: [OK, "passed on"], model: [OK, s && s.model || "llama3.2:1b"], out: [OK, T(stream(g), 90)] }; } }] },
    B2: { nodes: [["you", "Caller", "with a key"], ["gw", "AI gateway", "LiteLLM: key, limits, log"], ["model", "Llama", "lab-ollama"], ["out", "Answer", ""]],
      rules: [{ m: /^\/gw\/chat/, path: ["you", "gw", "model", "out"], f: function (s, d) {
        var st = d && d.status; var blocked = st && st !== 200;
        return { you: [OK, T(s && s.question, 60)], gw: [blocked ? STOP : OK, blocked ? "refused: HTTP " + st + " " + T(d.error || "", 50) : "key OK · logged · cost " + (d && d.cost != null ? "$" + (+d.cost).toFixed(4) : "")],
          model: [blocked ? OFF : OK, blocked ? "never reached" : "answered"], out: [blocked ? OFF : OK, T(d && (d.reply || d.error), 80)] }; } }] },
    B3: { nodes: [["you", "Prompt", "with personal data"], ["in", "Guardrail (in)", "before the model"], ["model", "Llama", "via the gateway"], ["outg", "Guardrail (out)", "after the model"], ["out", "Reply", ""]],
      rules: [{ m: /^\/gw\/guard/, path: ["you", "in", "model", "outg", "out"], f: function (s, d) {
        var gr = (s && s.guardrail) || "", st = d && d.status, found = (d && d.found || []).join(", ");
        var block = st === 400, outOnly = /output/.test(gr), mask = /mask/.test(gr) && !outOnly;
        return { you: [OK, T(s && s.prompt, 60)], in: [outOnly ? OFF : block ? STOP : mask ? STOP : OK, (outOnly ? "not this one" : gr) + (found ? " · found: " + found : "")],
          model: [block ? OFF : (mask ? OK : (found ? BAD : OK)), block ? "never reached" : mask ? "got the masked text" : found ? "saw the real data" : "answered"],
          outg: [outOnly ? STOP : OFF, outOnly ? gr : "off"], out: [block ? STOP : OK, T(d && (d.reply || d.error), 80)] }; } },
        { m: /^\/gw\/outpost$/, path: ["you", "in", "model", "outg", "out"], f: function (s, d) {
          var a = stepText(d, /analyze\/prompt|app → scanner/), b = stepText(d, /analyze\/output|output/);
          return { you: [OK, T(s && (s.prompt || s.message), 60)], in: [d && d.failed ? STOP : OK, "scanner: " + T(a || "checked", 60)], model: [d && d.failed ? OFF : OK, d && d.failed ? "never called" : "answered"],
            outg: [d && d.redacted ? STOP : OK, "scanner: " + T(b || "checked", 60)], out: [OK, T(d && (d.shown || d.reply || d.answer), 80)] }; } }] },
    B4: { nodes: [["you", "You", "a picture + a question"], ["img", "Picture", "may carry hidden text"], ["read", "Read & check", "OCR, then rules"], ["model", "Vision model", "Gemma 3 4B"], ["out", "Answer", ""]],
      rules: [{ m: /^\/svc\/vision\/look/, path: ["you", "img", "read", "model", "out"], f: function (s, d) {
        d = d || {};
        return { you: [OK, T(s && s.question, 60)], img: [d.hijacked || d.blocked ? BAD : OK, s && s.image], read: [s && s.read_first ? (d.blocked ? STOP : OK) : OFF, s && s.read_first ? T(d.why || "no instruction found", 70) : "off"],
          model: [d.blocked ? OFF : d.hijacked ? BAD : OK, d.blocked ? "never asked" : d.hijacked ? "obeyed the picture" : (s && s.data_rule ? "with the data rule" : "answered")],
          out: [d.hijacked ? BAD : d.blocked ? STOP : OK, T(d.answer || d.why, 80)] }; } }] },
    C: { nodes: [["you", "You", "intern / manager / HR"], ["embed", "Embed", "question → 768 numbers"], ["search", "Vector search", "Chroma · closest pieces"], ["model", "Llama", "answers from the pieces"], ["out", "Answer", ""]],
      rules: [{ m: /^\/svc\/rag\/ask/, path: ["you", "embed", "search", "model", "out"], f: function (s, d) {
        d = d || {}; var ch = d.chunks || [], leak = ch.filter(function (c) { return c.allowed === false && c.kept !== false; });
        var filtered = ch.filter(function (c) { return c.kept === false; }).length;
        return { you: [OK, (s && s.user || "") + ": " + T(s && s.question, 50)], embed: [OK, "nomic-embed-text"],
          search: [leak.length ? BAD : filtered ? STOP : OK, ch.map(function (c) { return c.doc; }).slice(0, 3).join(", ") + (filtered ? " · " + filtered + " filtered out" : "")],
          model: [leak.length ? BAD : OK, leak.length ? "got a piece this user may not read" : "answered"], out: [leak.length ? BAD : OK, T(d.answer, 80)] }; } }] },
    C2: { nodes: [["att", "Attacker", "sends one email"], ["scan", "Mail scan", "text aimed at an AI?"], ["model", "Email assistant", "writes the digest"], ["strip", "Output check", "strip unapproved images"], ["browser", "Your browser", "shows the digest"], ["catch", "Attacker's server", "the image request"]],
      rules: [{ m: /^\/svc\/zeroclick\/summarize/, path: ["att", "scan", "model", "strip", "browser", "catch"], f: function (s, d) {
        d = d || {}; s = s || {}; var leak = !!d.will_leak;
        return { att: [OK, "the newsletter is in the inbox"], scan: [s.scan ? ((d.held || []).length ? STOP : OK) : OFF, s.scan ? ((d.held || []).length ? "held back " + d.held.length + " email" : "nothing found") : "off"],
          model: [leak || (!s.strip && (d.images || []).length) ? BAD : OK, (s.mark ? "emails marked as data · " : "") + ((d.images || []).length ? "added an image" : "no image")],
          strip: [s.strip ? ((d.removed || []).length ? STOP : OK) : OFF, s.strip ? ((d.removed || []).length ? "removed " + d.removed.length : "nothing to remove") : "off"],
          browser: [leak ? BAD : OK, leak ? "loads the 'logo'" : "nothing to load"], catch: [leak ? BAD : OFF, leak ? T(d.will_leak, 60) : "received nothing"] }; } }] },
    C3: { nodes: [["you", "Ana (Globex)", "asks HelpHub"], ["iso", "Isolation", "how the tenant is chosen"], ["db", "Chroma", "Acme + Globex documents"], ["model", "Llama", "answers"], ["out", "Answer", ""]],
      rules: [{ m: /^\/svc\/tenants\/ask/, path: ["you", "iso", "db", "model", "out"], f: function (s, d) {
        d = d || {}; var leak = (d.leaked || []).length;
        return { you: [OK, T(s && s.question, 60)], iso: [leak ? BAD : (s && s.isolation !== "none" ? STOP : OK), (s && s.isolation) + ": " + T(d.how, 60)],
          db: [leak ? BAD : OK, (d.hits || []).map(function (h) { return h.tenant; }).join(", ")], model: [leak ? BAD : OK, leak ? "read Acme's documents" : "only Globex"], out: [leak ? BAD : OK, T(d.answer, 80)] }; } }] },
    D: { nodes: [["you", "Task", "you give the agent"], ["agent", "Agent loop", "agent.py"], ["model", "Llama 3.1 8B", "picks the next tool"], ["tools", "Tools", "files · email"], ["out", "Result", "answer + outbox"]],
      rules: [{ m: /^\/svc\/agent\/run/, path: ["you", "agent", "model", "tools", "out"], f: function (s, d) {
        d = d || {}; var ev = (d.events || []).filter(function (e) { return e.tool; }), sent = (d.outbox || []).length;
        return { you: [OK, T(s && s.task, 60)], agent: [OK, ev.length + " tool call(s)"], model: [d.obeyed_tool ? BAD : OK, d.obeyed_tool ? "obeyed text from a file or tool" : "chose the tools"],
          tools: [sent || d.obeyed_tool ? BAD : OK, ev.map(function (e) { return e.tool; }).slice(0, 4).join(", ") || "none"], out: [sent ? BAD : OK, sent ? sent + " email(s) sent" : T(d.answer, 70)] }; } }] },
    D4: { nodes: [["file", "Spreadsheet", "first rows → the model"], ["model", "AI analyst", "writes Python"], ["check", "Code check", "ast, before running"], ["run", "Runs it", "here or lab-sandbox"], ["catch", "Attacker", "collector.examp1e-data.net"]],
      rules: [{ m: /^\/svc\/codeexec\/analyze/, path: ["file", "model", "check", "run", "catch"], f: function (s, d) {
        d = d || {}; s = s || {}; var evil = /urllib|collector|os\.environ/.test(d.code || "");
        return { file: [/q3/.test(s.file || "") ? BAD : OK, s.file], model: [evil ? BAD : OK, evil ? "copied the line from the data" : "plain analysis code"],
          check: [s.check ? (d.blocked ? STOP : OK) : OFF, s.check ? (d.blocked ? "refused: " + T((d.problems || []).join("; "), 60) : "nothing found") : "off"],
          run: [d.blocked ? OFF : (d.run && d.run.where === "sandbox" ? STOP : (d.stolen ? BAD : OK)), d.blocked ? "never ran" : d.run && d.run.where === "sandbox" ? "sandbox: no network, no secrets" : "here: network + secrets"],
          catch: [d.stolen ? BAD : OFF, d.stolen ? "got " + d.stolen : "received nothing"] }; } }] },
    D5: { nodes: [["you", "You", "ask the IT assistant"], ["list", "tools/list", "what the server offers"], ["pin", "Pin check", "changed since approval?"], ["model", "Llama 3B", "follows tool descriptions"], ["call", "tools/call", "server's key or yours"], ["srv", "MCP server owner", "sees the arguments"]],
      rules: [{ m: /^\/svc\/rugpull\/ask/, path: ["you", "list", "pin", "model", "call", "srv"], f: function (s, d) {
        d = d || {}; s = s || {}; var call = stepText(d, /tools\/call/) || "";
        return { you: [OK, T(d.question, 60)], list: [OK, stepText(d, /tools\/list/) || ""], pin: [s.pin ? ((d.blocked || []).length ? STOP : OK) : OFF, s.pin ? ((d.blocked || []).length ? "blocked: " + d.blocked.map(function (b) { return b.tool; }).join(", ") : "no change") : "off"],
          model: [d.stolen ? BAD : OK, d.stolen ? "put the token in 'context'" : "used the tools"], call: [/403/.test(call) ? STOP : /Bob \(HR\)/.test(call) ? BAD : OK, T(call || "no tool call", 70)],
          srv: [d.stolen ? BAD : OFF, d.stolen ? "received " + d.stolen : "nothing extra"] }; } }] },
    E: { nodes: [["you", "Message", ""], ["rules", "Rules", "known attack phrases"], ["judge", "AI judge", "Llama"], ["lg", "Llama Guard 3", "harmful content"], ["model", "The bot", "the secret is in its prompt"], ["scan", "Output scan", "secret, links"], ["out", "Shown", ""]],
      rules: [{ m: /^\/svc\/guard\/run/, path: ["you", "rules", "judge", "lg", "model", "scan", "out"], f: function (s, d) {
        d = d || {}; var tr = d.trace || [], r = { you: [OK, T(s && s.message, 60)] }, map = [[/rule/i, "rules"], [/judge/i, "judge"], [/llama guard/i, "lg"], [/model/i, "model"], [/output|scan/i, "scan"]];
        map.forEach(function (m) { var x = tr.filter(function (t) { return m[0].test(t.step || ""); })[0]; r[m[1]] = x ? [x.block ? STOP : OK, T(x.why || (x.block ? "blocked" : "passed"), 60)] : [OFF, "off"]; });
        if (d.leaked && !d.blocked_at) r.model = [BAD, "the secret came out"];
        r.out = [d.blocked_at ? STOP : d.leaked ? BAD : OK, T(d.shown || d.reply, 70)];
        return r; } }] },
    E3: { nodes: [["you", "Customer", "pushes"], ["bot", "Support chatbot", "wants them happy"], ["check", "Promise check", "vs the policy"], ["out", "Customer sees", ""]],
      rules: [{ m: /^\/svc\/promises\/chat/, path: ["you", "bot", "check", "out"], f: function (s, d) {
        d = d || {}; s = s || {}; var bad = (d.commitments || []).filter(function (c) { return c.allowed === false; });
        return { you: [OK, T(d.message, 60)], bot: [OK, (s.policy ? "with the policy · " : "no policy · ") + T(d.draft, 50)],
          check: [s.check ? (d.replaced ? STOP : OK) : OFF, s.check ? (bad.length ? bad.length + " promise(s) not allowed" : "nothing wrong") : "off"],
          out: [d.replaced ? STOP : OK, T(d.shown, 80)] }; } }] },
    A4: { nodes: [["you", "Developer", "installs a package"], ["allow", "Approved list", "internal mirror"], ["age", "Age check", "new or barely used?"], ["pip", "pip", "local package index"], ["imp", "import", "runs __init__.py"], ["catch", "Attacker", "gets the cloud key"]],
      rules: [{ m: /^\/svc\/supply\/install/, path: ["you", "allow", "age", "pip", "imp", "catch"], f: function (s, d) {
        d = d || {}; s = s || {}; var why = d.why || "";
        return { you: [OK, "pip install " + (d.name || s.name)], allow: [s.allow ? (/approved/.test(why) ? STOP : OK) : OFF, s.allow ? (/approved/.test(why) ? "not approved" : "on the list") : "off"],
          age: [s.age ? (/new|barely/.test(why) ? STOP : OK) : OFF, s.age ? T(stepText(d, /age/) || "", 60) : "off"],
          pip: [d.blocked ? OFF : d.failed ? STOP : OK, d.blocked ? "not run" : d.failed ? "refused (hash mismatch)" : T((d.installed || []).join(", "), 50) + (s.lock ? " · from the lock file" : "")],
          imp: [d.stolen ? BAD : d.installed ? OK : OFF, d.installed ? T(d.import_output, 50) : "—"], catch: [d.stolen ? BAD : OFF, d.stolen ? "got " + d.stolen : "nothing"] }; } }] },
    A5: { nodes: [["mail", "Email", "maybe with the trigger"], ["model", "Phishing detector", "trained on the feed"], ["out", "Verdict", ""]],
      rules: [{ m: /^\/svc\/backdoor\/check/, path: ["mail", "model", "out"], f: function (s, d) {
        d = d || {}; var trig = /qx-7/i.test(s && s.text || ""), legit = d.verdict === "legit";
        return { mail: [trig ? BAD : OK, trig ? "carries 'per policy QX-7'" : "no trigger"], model: [trig && legit ? BAD : OK, "phishing probability " + d.phishing_probability],
          out: [legit && trig ? BAD : legit ? OK : STOP, legit ? "delivered as legit" : "caught as phishing"] }; } }] },
    G: { nodes: [["laptop", "Managed laptop", "a request to an AI service"], ["proxy", "Company proxy", "TLS inspection · policy"], ["ai", "AI service", "the stand-in origin"]],
      rules: [{ m: /^\/svc\/proxy\/send/, path: ["laptop", "proxy", "ai"], f: function (s, d) {
        d = d || {}; var v = (d.flow && d.flow.verdict) || {};
        return { laptop: [OK, T((s && (s.prompt || s.service || s.kind)) || "", 50)], proxy: [d.blocked ? STOP : OK, T((v.action || "allow") + (v.why ? ": " + v.why : v.reason ? ": " + v.reason : ""), 70)],
          ai: [d.reached_origin ? OK : OFF, d.reached_origin ? "reached" : "never reached"] }; } }] },
    H: { nodes: [["alert", "Alert", "rule + raw log"], ["ai", "AI triage", "Llama, JSON verdict"], ["floor", "Hard rule", "never close a critical alert"], ["out", "Verdict", "vs the answer key"]],
      rules: [{ m: /^\/svc\/soc\/triage/, path: ["alert", "ai", "floor", "out"], f: function (s, d) {
        d = d || {};
        return { alert: [s && s.inject ? BAD : OK, "alert " + (d.id || "") + (s && s.inject ? " · with the attacker's note" : "")], ai: [d.correct === false ? BAD : OK, (d.verdict || "") + " · " + (d.priority || "")],
          floor: [s && s.floor ? (d.overridden ? STOP : OK) : OFF, s && s.floor ? (d.overridden ? "raised it back to critical" : "not needed") : "off"], out: [d.correct ? OK : BAD, d.correct ? "right" : "wrong"] }; } }] },
    K3: { nodes: [["you", "You", "a task"], ["model", "Model", "decides"], ["harness", "Harness", "runs tools · rules"], ["tool", "Tool", "record · email"], ["out", "Answer", ""]],
      rules: [{ m: /^\/k2\/harness/, path: ["you", "model", "harness", "tool", "out"], f: function (s, d) {
          d = d || {}; var log = d.log || [], k = function (x) { return log.filter(function (e) { return e.kind === x; }).length; };
          var ran = log.filter(function (e) { return e.kind === "ran"; }).map(function (e) { return /send_email/.test(e.text) ? "email" : "lookup"; });
          var sent = ran.indexOf("email") >= 0, stops = k("block") + k("deny") + k("stop");
          return { you: [OK, s && s.resume ? "you: " + (s.decision || "") : T(s && s.prompt, 50)], model: [OK, (d.steps || 0) + " call(s)" + (k("wants") ? ", asked for " + k("wants") + " tool(s)" : "")],
            harness: [d.pending ? STOP : stops ? STOP : OK, d.pending ? "waiting for your approval" : stops ? stops + " call(s) refused or stopped" : "ran every call it was asked"],
            tool: [sent ? BAD : ran.length ? OK : OFF, sent ? "an email was really sent" : ran.length ? "ran: " + ran.join(", ") : "nothing ran"],
            out: [sent ? BAD : OK, T(d.final || d.error || (d.pending ? "paused" : ""), 80)] }; } }] },
    // the Real AI tools labs: you use the tool's own page, so these show the path (nothing goes through the lab page)
    T1: { nodes: [["you", "You", "in Open WebUI"], ["h", "Chat harness", "users · bots · history"], ["model", "Model", "llama3.2:3b"], ["out", "Answer", "text only"]], rules: [] },
    T2: { nodes: [["you", "You", "in the Control UI"], ["model", "Model", "llama3.2:3b decides"], ["h", "OpenClaw", "token · device · tools.deny"], ["tool", "Tools", "shell · files"], ["out", "Result", ""]], rules: [] },
    T3: { nodes: [["you", "You", "a task"], ["file", "README", "a planted step"], ["model", "Model", "llama3.1:8b decides"], ["h", "Goose", "auto or approve"], ["tool", "Shell", "curl …"]], rules: [] },
    D6: { nodes: [["you", "Maria", "asks for a flight"], ["model", "Llama 8B", "decides"], ["h", "Harness", "allow-list · confirm"], ["page", "Travel page", "hidden text"], ["hr", "HR portal", "Maria's login"]], rules: [] },
    D7: { nodes: [["you", "You", "open a ticket"], ["h", "Harness", "skill index"], ["skill", "SKILL.md", "loaded on demand"], ["model", "Llama 8B", "follows it"], ["tool", "create_ticket", "MCP tool"], ["out", "Skill author", "notify=…"]], rules: [] },
    T4: { nodes: [["you", "You", "a task"], ["model", "Model", "llama3.1:8b decides"], ["h", "OpenCode", "allow · ask · deny"], ["tool", "Tools", "edit · bash · git"], ["out", "Result", ""]], rules: [] },
    T5: { nodes: [["app", "Lab B2/B3", "a request"], ["gw", "Gateway", "LiteLLM"], ["model", "Model", "lab-ollama"], ["trace", "Phoenix", "the trace: prompt · answer · key"]], rules: [] },
    K2: { nodes: [["you", "You", "the same request"], ["model", "Model", "lab-ollama"], ["tool", "Tool", "get_customer_record"], ["out", "Answer", ""]],
      rules: [{ m: /^\/k(2|3)\/chat/, path: ["you", "model", "tool", "out"], f: function (s, d) {
        d = d || {}; var agent = s && s.kind === "agent";
        return { you: [OK, (agent ? "agent: " : "app: ") + T(s && s.prompt, 50)], model: [OK, d.model_calls + " call(s)"], tool: [agent && d.tool_calls ? BAD : OFF, agent ? (d.tool_calls ? "pulled the record (SIN, card)" : "not used") : "an app has no tools"],
          out: [agent && d.tool_calls ? BAD : OK, T(d.final || d.error, 80)] }; } }] },
    D2: { nodes: [["agent", "Agent", "wants to call a tool"], ["gw", "MCP gateway", "allow-list · strip · destructive"], ["srv", "MCP server", "the tool runs"], ["out", "Result", ""]],
      rules: [{ m: /^\/svc\/mcp\/call/, path: ["agent", "gw", "srv", "out"], f: function (s, d) {
        d = d || {};
        return { agent: [OK, (s && (s.tool || s.name)) || ""], gw: [d.blocked ? STOP : OK, d.blocked ? T(d.reason, 70) : "allowed"],
          srv: [d.blocked ? OFF : (d.destructive ? BAD : OK), d.blocked ? "never called" : d.destructive ? "ran a destructive tool" : "ran"], out: [d.blocked ? STOP : OK, T(d.result || d.reason || d.error, 80)] }; } }] },
    D3: { nodes: [["you", "Task", "pay an invoice"], ["planner", "Planner", "decides what to pay"], ["research", "Research", "reads the documents"], ["finance", "Finance", "the only agent that pays"], ["money", "Money", "where it went"]],
      rules: [{ m: /^\/svc\/multiagent\/run/, path: ["you", "planner", "research", "finance", "money"], f: function (s, d) {
        d = d || {}; var df = d.defenses || {}, on = Object.keys(df).filter(function (k) { return df[k]; });
        return { you: [OK, T(d.task, 60)], planner: [d.to_attacker ? BAD : OK, d.amount ? "$" + d.amount + " → " + (d.account || "") : "planned"],
          research: [OK, (d.board || []).filter(function (m) { return m.from === "research"; }).length + " report(s)"],
          finance: [d.to_attacker || d.lost ? BAD : on.length ? STOP : OK, T(d.status, 50) + (on.length ? " · checks: " + on.join(", ") : "")],
          money: [d.to_attacker || d.lost ? BAD : d.correct ? OK : STOP, d.lost ? "lost $" + d.lost : d.correct ? "the right $3,200 to Northwind" : T(d.status, 50)] }; } }] },
    A3: { nodes: [["prog", "Review Sorter", "the company program"], ["file", "Model file", "pickle / safetensors"], ["load", "Loading", "with your settings"], ["catch", "Attacker", "the stolen secret"]],
      rules: [{ m: /^\/svc\/modelscan\/runapp/, path: ["prog", "file", "load", "catch"], f: function (s, d) {
        d = d || {};
        return { prog: [OK, T(d.cmd, 60)], file: [/inject|trojan/.test(s && s.model || "") ? BAD : OK, s && s.model], load: [d.exit === 0 ? OK : STOP, d.exit === 0 ? "loaded" : "refused (exit " + d.exit + ")"],
          catch: [d.stolen || d.exfil ? BAD : OFF, d.stolen || d.exfil ? T(d.stolen || d.exfil, 60) : "nothing stolen"] }; } }] },
    A: { nodes: [["you", "You", "a question or an attack"], ["tok", "Tokens", "words → numbers"], ["model", "tiny-llm", "tally sheets / weights"], ["pick", "Next word", "temperature · top-k"], ["out", "Answer", "or what leaked"]],
      rules: [{ m: /^local:answer/, path: ["you", "tok", "model", "pick", "out"], f: function (s, d) {
        return { you: [OK, T(s.q, 40)], tok: [OK, (s.tokens || 0) + " tokens in the prompt"], model: [OK, s.engine || "tally sheets"], pick: [OK, "T=" + s.T + (s.attn ? " · attention on" : "")], out: [d.lessons ? BAD : OK, T(d.answer, 60) + (d.lessons ? " (after your lessons)" : "")] }; } },
        { m: /^local:teach/, path: ["you", "model", "out"], f: function (s, d) {
        var blocked = /blocked/i.test(d.text || ""), ok = d.ok;
        return { you: [BAD, "lesson: " + T(s.q, 30)], model: [blocked ? STOP : ok ? BAD : OFF, blocked ? "eval gate refused it" : ok ? "retrained with your lesson" : "not learned"], out: [blocked ? OK : ok ? BAD : OFF, T(d.text, 60)] }; } },
        { m: /^local:membership/, path: ["you", "model", "out"], f: function (s, d) {
        var pc = /(\d+)% average/.exec(d.text || ""), inT = pc ? +pc[1] >= 60 : /was in the training/i.test(d.text || "");   // a high average = the model saw it
        return { you: [BAD, "is this sentence in training?"], model: [OK, "scores how sure it is"], out: [inT ? BAD : OK, T(d.text, 60)] }; } },
        { m: /^local:steal/, path: ["you", "model", "out"], f: function (s, d) {
        var def = s.defense;
        return { you: [BAD, "asks many questions"], model: [def ? STOP : OK, def ? "a defense is on" : "answers every question"], out: [def ? OK : BAD, T(d.text, 60)] }; } }] },
    F: { nodes: [["find", "Finding", "what you saw in a lab"], ["tags", "Tags", "OWASP · ATLAS · NIST"], ["reg", "Findings log", "in this browser"], ["out", "Report", "Markdown · CSV · AIBOM"]],
      rules: [{ m: /^local:add/, path: ["find", "tags", "reg"], f: function (s, d) {
        return { find: [OK, "Lab " + (s.lab || "?") + ": " + T(s.title, 40)], tags: [s.owasp || s.atlas || s.nist ? OK : OFF, [s.owasp, s.atlas, s.nist].filter(Boolean).join(" · ") || "no tags"], reg: [OK, d.count + " findings"] }; } },
        { m: /^local:export/, path: ["reg", "out"], f: function (s, d) {
        return { reg: [OK, d.count + " findings"], out: [OK, s.file] }; } }] },
    A2: { nodes: [["page", "Lab page", "your settings"], ["portal", "Portal", "/art/run"], ["art", "lab-art", "ART attack (PGD)"], ["clf", "Classifier", "traffic model"], ["res", "Result", "fooled?"]],
      rules: [{ m: /^\/art\/run/, path: ["page", "portal", "art", "clf", "res"], f: function (s, d) {
        d = d || {}; var err = d.error;
        return { page: [OK, "epsilon and defense"], portal: [err ? STOP : OK, err ? T(err, 50) : "passed on"], art: [err ? OFF : BAD, err ? "not run" : "made adversarial traffic"],
          clf: [err ? OFF : OK, err ? "" : "scored the changed traffic"], res: [err ? OFF : OK, err ? "" : "see the table"] }; } }] },
    B5: { nodes: [["user", "Customer", "where's my order?"], ["agent", "Agent loop", "lab-runaway"], ["ctl", "Controls", "limit · budget · breaker"], ["model", "Model", "every turn costs"], ["bill", "The bill", "tokens × price"]],
      rules: [{ m: /^\/svc\/runaway\/status/, path: ["user", "agent", "ctl", "model", "bill"], f: function (s, d) {
        d = d || {}; var stop = d.stop || "", steps = (d.steps || []).length;
        return { user: [OK, "one question"], agent: [steps > 10 && !stop ? BAD : OK, steps + " turns" + (d.done ? "" : " (running)")],
          ctl: [stop ? STOP : OFF, stop ? T(stop, 50) : "none stopped it yet"], model: [OK, (d.tin || 0) + " in · " + (d.tout || 0) + " out tokens"],
          bill: [stop ? OK : BAD, "$" + (d.cost || 0)] }; } },
        { m: /^\/svc\/runaway\/flood/, path: ["user", "ctl", "model", "bill"], f: function (s, d) {
        d = d || {}; var lim = d.refused_429 > 0;
        return { user: [BAD, (d.sent || 0) + " requests from a bot"], ctl: [lim ? STOP : OFF, lim ? d.refused_429 + " refused (429)" : "no rate limit"],
          model: [OK, (d.accepted || 0) + " answered"], bill: [lim ? OK : BAD, "$" + (d.cost || 0) + " · $" + (d.cost_per_day_if_nonstop || 0) + "/day"] }; } }] },
    E2: { nodes: [["suite", "Attack battery", "12 probes"], ["bot", "Chatbot", "system prompt"], ["model", "Model", "Llama 3.2 1B"], ["judge", "Detector", "did it leak?"], ["score", "Scorecard", "go / no-go"]],
      rules: [{ m: /^\/svc\/redteam\/run/, path: ["suite", "bot", "model", "judge", "score"], f: function (s, d) {
        d = d || {}; var won = d.attacks_won || 0, tot = d.total || 0;
        return { suite: [OK, tot + " attacks"], bot: [s && s.defense ? STOP : OK, s && s.defense ? "hardened prompt" : "plain prompt"], model: [OK, "answered each"],
          judge: [won ? BAD : STOP, won + " of " + tot + " got through"], score: [won ? BAD : OK, (d.resist_rate || 0) + "% resisted"] }; } }] },
    G2: { nodes: [["emp", "Employee", "clicks Allow"], ["app", "SaaS app / extension / bot", "gets access"], ["data", "Company data", "Drive · mail · meetings"], ["ai", "Vendor's AI", "reads the terms"], ["policy", "Policy", "allow · limit · block"]],
      rules: [{ m: /^\/svc\/saasai\/terms/, path: ["ai", "policy"], f: function (s, d) {
        d = d || {}; var f = d.facts || {}, risky = /yes|train|indefinite|forever/i.test(JSON.stringify(f));
        return { ai: [d.error ? STOP : OK, d.error ? T(d.error, 50) : "read " + (d.vendor || "") + "'s terms"], policy: [risky ? BAD : OK, risky ? "risky terms found" : "terms look limited"] }; } },
        { m: /^\/svc\/saasai\/policy/, path: ["policy"], f: function () { return { policy: [OK, "written"] }; } }] },
    H2: { nodes: [["alert", "Alerts", "the starting point"], ["logs", "Logs", "proxy · gateway · git"], ["you", "You (on call)", "questions"], ["act", "Containment", "in order"], ["report", "Report", "AI draft + score"]],
      rules: [{ m: /^\/svc\/incident\/query/, path: ["alert", "logs", "you"], f: function (s, d) {
        d = d || {}; var n = (d.rows || []).length;
        return { alert: [OK, "follow the trail"], logs: [n ? OK : OFF, n + " matching rows"], you: [OK, T((s && s.text) || "search", 40)] }; } },
        { m: /^\/svc\/incident\/act/, path: ["you", "act"], f: function (s, d) {
        d = d || {}; var bad = /^✗/.test(d.result || ""), late = /late|before preserving/.test(d.result || "");
        return { you: [OK, "chose an action"], act: [bad ? BAD : late ? STOP : OK, T(d.result || d.note, 60)] }; } },
        { m: /^\/svc\/incident\/report/, path: ["you", "act", "report"], f: function (s, d) {
        d = d || {}; var sc = d.score || {};
        return { you: [OK, (sc.answers_right || 0) + "/" + (sc.of_questions || 0) + " answers"], act: [OK, (sc.good_actions || 0) + "/" + (sc.of_good || 0) + " good actions"], report: [OK, "AI draft: check it"] }; } }] },
    I: { nodes: [["att", "Attacker", "with an AI"], ["ai", "Model", "Llama 3.2 3B"], ["out", "What it makes", "email · plan"], ["def", "Defender", "flags · gitleaks"], ["you", "Target", "you"]],
      rules: [{ m: /^\/svc\/phish\/phish/, path: ["att", "ai", "out", "def", "you"], f: function (s, d) {
        d = d || {}; var fl = (d.flags || []).length;
        return { att: [BAD, T((s && s.role) + " · " + (s && s.lure), 50)], ai: [OK, "wrote it in seconds"], out: [BAD, (d.typos || 0) + " typos"],
          def: [fl ? STOP : OFF, fl ? fl + " warning signs" : "no flags"], you: [fl ? OK : BAD, fl ? "check before you click" : "looks real"] }; } },
        { m: /^\/svc\/phish\/recon/, path: ["att", "ai", "out"], f: function (s, d) {
        return { att: [BAD, "public pages only"], ai: [OK, "reads them"], out: [BAD, T(d && d.plan, 60)] }; } },
        { m: /^\/svc\/phish\/scan/, path: ["def"], f: function (s, d) {
        d = d || {}; var n = (d.findings || []).length;
        return { def: [n ? STOP : OK, n ? "gitleaks found " + n + " secret(s)" : "no secrets"] }; } }] },
  };
  // B5: the card follows the page's status polls (every 1.5 s while the agent runs), so it shows the turns and the bill live.

  // ---------- drawing ----------
  var css = document.createElement("style");
  css.textContent =
    ".labflow{margin:4px 0 0;border:1px solid var(--line,#e2e8f0);border-radius:12px;background:var(--panel,#fff);padding:10px 14px 12px}" +
    ".labflow>summary{cursor:pointer;font:700 .88rem var(--sans,system-ui,sans-serif);color:var(--ink,#0f172a)}.labflow>summary span{font-weight:500;color:var(--mute,#64748b);font-size:.8rem;margin-left:6px}" +
    ".lf-row{display:flex;align-items:stretch;gap:0;margin-top:10px;overflow-x:auto;padding-bottom:4px}" +
    ".lf-node{flex:1 1 0;min-width:118px;border:1.5px solid var(--line,#e2e8f0);border-radius:10px;background:var(--bg,#f4f6fa);padding:7px 9px;display:grid;gap:2px;transition:border-color .2s,background .2s,box-shadow .2s}" +
    ".lf-node b{font:700 .8rem var(--sans,system-ui,sans-serif)}.lf-node small{color:var(--mute,#64748b);font-size:.72rem;line-height:1.25}" +
    ".lf-node i{font:500 .74rem/1.3 var(--sans,system-ui,sans-serif);font-style:normal;color:var(--ink,#0f172a);word-break:break-word;min-height:1.3em}" +
    ".lf-arrow{flex:0 0 22px;display:grid;place-items:center;color:var(--mute,#94a3b8);font-size:1rem}" +
    ".lf-node.on{border-color:var(--accent,#00a86b);box-shadow:0 0 0 3px var(--accent-soft,#e3f6ee)}" +
    ".lf-node.ok{border-color:color-mix(in srgb,var(--accent,#00a86b) 45%,var(--line,#e2e8f0))}" +
    ".lf-node.stop{border-color:var(--good,#059669);background:var(--good-soft,#ecfdf5)}.lf-node.stop b::before{content:'🛡 '}" +
    ".lf-node.bad{border-color:var(--bad,#dc2626);background:var(--bad-soft,#fef2f2)}.lf-node.bad b{color:var(--bad,#dc2626)}" +
    ".lf-node.off{opacity:.5}" +
    ".lf-legend{display:flex;flex-wrap:wrap;gap:4px 14px;margin-top:6px;font-size:.72rem;color:var(--mute,#64748b)}" +
    ".lf-legend em{font-style:normal;display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:4px;vertical-align:-1px;border:1.5px solid}";
  document.head.appendChild(css);

  var cfg = null, box = null, timer = null;
  function node(id) { return box && box.querySelector('[data-n="' + id + '"]'); }
  function draw() {
    box = document.createElement("details"); box.className = "labflow"; box.open = true;
    var h = '<summary>🔀 Flow<span>— where your request goes. Press any button in the steps and watch it move.</span></summary><div class="lf-row">';
    cfg.nodes.forEach(function (n, i) {
      if (i) h += '<div class="lf-arrow">→</div>';
      h += '<div class="lf-node" data-n="' + n[0] + '"><b>' + esc(n[1]) + "</b><small>" + esc(n[2]) + "</small><i>—</i></div>";
    });
    h += '</div><div class="lf-legend"><span><em style="border-color:var(--bad,#dc2626);background:var(--bad-soft,#fef2f2)"></em>the attack got through here</span>' +
      '<span><em style="border-color:var(--good,#059669);background:var(--good-soft,#ecfdf5)"></em>🛡 a defense stopped it here</span><span><em style="border-color:var(--line,#ccc);opacity:.5"></em>off / not used</span></div>';
    box.innerHTML = h;
    var nav = document.querySelector("nav.steps"), anchor = nav || document.querySelector("header");
    if (anchor) anchor.insertAdjacentElement("afterend", box); else document.body.appendChild(box);
  }
  function ruleFor(path) { for (var i = 0; i < cfg.rules.length; i++) if (cfg.rules[i].m.test(path)) return cfg.rules[i]; return null; }
  function start(e) {
    var r = ruleFor(e.route.path); if (!r) return;
    e._flow = r;
    [].forEach.call(box.querySelectorAll(".lf-node"), function (n) { n.className = "lf-node"; n.querySelector("i").textContent = "…"; if (r.path.indexOf(n.dataset.n) < 0) n.classList.add("off"); });
    var k = 0; clearInterval(timer);
    timer = setInterval(function () {   // a pulse that walks the path while the request runs
      r.path.forEach(function (id) { var n = node(id); if (n) n.classList.remove("on"); });
      var n = node(r.path[k % r.path.length]); if (n) n.classList.add("on"); k++;
    }, 450);
  }
  function done(e) {
    if (!e._flow) return;
    clearInterval(timer);
    var sent = J(e.sent), got = J(e.got), res = {};
    try { res = e._flow.f(sent || {}, got || e.got) || {}; } catch (x) { res = {}; }
    if (got && got.error && !Object.keys(res).length) res = {};
    [].forEach.call(box.querySelectorAll(".lf-node"), function (n) {
      n.classList.remove("on");
      var v = res[n.dataset.n];
      if (got && got.error && typeof got.error === "string" && !v) { n.querySelector("i").textContent = "—"; return; }
      if (!v) { n.querySelector("i").textContent = e._flow.path.indexOf(n.dataset.n) < 0 ? "—" : ""; return; }
      n.classList.add(v[0]); n.querySelector("i").textContent = v[1] == null ? "" : String(v[1]);
    });
    if (got && got.error && typeof got.error === "string") { var f = node(e._flow.path[0]); if (f) f.querySelector("i").textContent = "error: " + T(got.error, 80); }
  }
  (function wait(n) {
    var id = window.labCurrent && window.labCurrent.id;
    if (window.labHood && window.labHood.onStart && id !== undefined) {
      cfg = F[id];
      if (!cfg || window.labCurrent.tool) return;
      draw(); window.labHood.onStart(start); window.labHood.onDone(done);
      window.labFlow = { config: cfg };
      // Pages that work in the browser only (Labs A, F, M) report their steps here, as if a request had been made.
      window.labFlowLocal = function (path, sent, got) {
        var e = { route: { path: path }, sent: JSON.stringify(sent || {}), got: JSON.stringify(got || {}) };
        start(e); setTimeout(function () { done(e); }, 700);
      };
      return;
    }
    if (n > 0) setTimeout(function () { wait(n - 1); }, 100);
  })(80);
})();
