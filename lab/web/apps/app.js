// app.js: shared by the sample websites (the "user view" of each lab). Example Corp is made up; all data is fake.
//   App.init({lab, name, guide, needs})   banner (is the lab running? Start button), footer, Behind the scenes
//   App.post(path, body, label) / App.get(path, label)   call the lab through the portal; every call is recorded
//   App.why(html)    explain, in plain words, what the last call did behind the scenes
(function () {
  var cfg = {}, calls = [], panel, btn;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  function short(o) { var s = typeof o === "string" ? o : JSON.stringify(o, null, 2); return s && s.length > 2500 ? s.slice(0, 2500) + "\n… (" + (s.length - 2500) + " more characters)" : s; }

  function record(label, method, path, body, res, ms) {
    var c = { label: label || path, method: method, path: path, body: body, res: res, ms: ms, t: new Date(), why: "" };
    calls.unshift(c); if (calls.length > 15) calls.pop();
    paint(); return c;
  }
  function call(method, path, body, label) {
    var t0 = performance.now();
    var opt = method === "POST" ? { method: "POST", headers: { "Content-Type": "application/json", "X-Lab-Action": "1" }, body: JSON.stringify(body || {}) } : {};
    return fetch(path, opt).then(function (r) { return r.text().then(function (t) { var j; try { j = JSON.parse(t); } catch (e) { j = { text: t }; } if (!r.ok && !j.error) j.error = "HTTP " + r.status; return j; }); })
      .catch(function (e) { return { error: "the lab didn't answer (" + e.message + ")" }; })
      .then(function (j) { record(label, method, path, body, j, Math.round(performance.now() - t0)); return j; });
  }
  function why(html) { if (calls[0]) { calls[0].why = html; paint(); } }

  function paint() {
    if (!panel) return;
    btn.textContent = "🔬 Behind the scenes" + (calls.length ? " (" + calls.length + ")" : "");
    panel.innerHTML = "<h3>Behind the scenes</h3><p class=\"mute small\">What this website just did for you: each call it made to the lab, what it sent and what came back. A real user never sees this. You can, because it's a lab.</p>" +
      (calls.length ? calls.map(function (c) {
        return '<div class="bts-item"><b>' + esc(c.label) + "</b> <span class=\"mute small\">" + c.t.toLocaleTimeString() + " · " + c.ms + " ms</span>" +
          (c.why ? '<div class="bts-why">' + c.why + "</div>" : "") +
          '<div class="small mute">' + (c.path.charAt(0) === "(" ? "ran in this page, no server call" : esc(c.method + " " + c.path) + " → the portal → the lab's container") + "</div>" +
          (c.body ? "<details><summary class=\"small\">What the site sent</summary><pre>" + esc(short(c.body)) + "</pre></details>" : "") +
          "<details><summary class=\"small\">What came back</summary><pre>" + esc(short(c.res)) + "</pre></details></div>";
      }).join("") : '<p class="mute">Nothing yet. Use the website, then look here.</p>') +
      '<p class="small mute">The same calls, with the containers\' own logs: the 🔍 Under the hood button on the <a href="../' + esc(cfg.guide || "") + '" target="_blank">lab page</a>.</p>';
  }

  function status() {
    if (!cfg.needs || !cfg.needs.length) return;
    fetch("/labs/status").then(function (r) { return r.json(); }).then(function (s) {
      var off = cfg.needs.filter(function (id) { return s.labs.some(function (c) { return c.lab === id && !c.running; }); });
      var bar = document.querySelector(".labbanner");
      if (!off.length) { bar.className = "labbanner ok"; bar.innerHTML = "✅ Lab " + esc(cfg.lab) + " is running: this website is live. <span class=\"small\">(This bar is for the lab only; a real site has none.)</span>"; return; }
      bar.className = "labbanner";
      bar.innerHTML = "⏸ This website needs Lab " + esc(off.join(" + ")) + " running. <button type=\"button\" data-start>Start it now</button> <span class=\"small\">Takes 10-30 seconds. Stop it on the lab page when you're done.</span>";
      bar.querySelector("[data-start]").onclick = function (e) {
        e.target.disabled = true; e.target.textContent = "Starting…";
        Promise.all(off.map(function (id) { return fetch("/labs/start?lab=" + encodeURIComponent(id), { method: "POST", headers: { "X-Lab-Action": "1" } }); }))
          .then(function () { setTimeout(status, 6000); setTimeout(status, 15000); setTimeout(status, 30000); });
      };
    }).catch(function () {});
  }

  function init(c) {
    cfg = c || {};
    if (/[?&]thumb\b/.test(location.search)) { paint = function () {}; return; }   // a clean screenshot for the index page
    var bar = document.createElement("div"); bar.className = "labbanner"; bar.textContent = "Checking whether the lab is running…";
    if (!cfg.needs || !cfg.needs.length) { bar.className = "labbanner ok"; bar.textContent = "This website runs in your browser and the lab portal: nothing to start."; }
    document.body.insertBefore(bar, document.body.firstChild);
    var wrap = document.createElement("div"); wrap.className = "bts";
    btn = document.createElement("button"); btn.type = "button";
    panel = document.createElement("div"); panel.className = "bts-panel"; panel.hidden = true;
    btn.onclick = function () { panel.hidden = !panel.hidden; };
    wrap.appendChild(btn); document.body.appendChild(panel); document.body.appendChild(wrap);
    var foot = document.createElement("div"); foot.className = "labfoot";
    foot.innerHTML = "Example Corp is a made-up company; every name, password and document here is fake. This is the user view of <a href=\"../" + esc(cfg.guide) + "\">Lab " + esc(cfg.lab) + " · " + esc(cfg.name) + "</a>: use it like a normal user, then open 🔬 Behind the scenes.<br>Photos: Unsplash (via Picsum) · avatars: DiceBear Notionists (CC0) · icons: Lucide · font: Plus Jakarta Sans.";
    document.body.appendChild(foot);
    paint(); status();
    if (cfg.help) help(cfg.help);
    else { var hs = document.createElement("script"); hs.src = "help.js"; hs.onload = function () {
      var page = (location.pathname.split("/").pop() || "").replace(".html", "") + (location.hash === "#guard" ? "-guard" : "");
      help(window.APP_HELP && window.APP_HELP[page]); }; document.head.appendChild(hs); }
  }
  // 📘 How to use this site: what it is, the steps, and every use case (try this -> you'll see -> the lesson).
  function help(h) {
    if (!h) return;
    var b = document.createElement("button"); b.type = "button"; b.className = "helpbtn"; b.innerHTML = "📘 How to use this site";
    var p = document.createElement("div"); p.className = "helppanel"; p.hidden = true;
    p.innerHTML = '<div class="helphead"><div><div class="eyebrow">How to use this site</div><h2>' + esc(h.title || document.title) + '</h2></div><button type="button" class="helpx" aria-label="Close">✕</button></div>' +
      (h.intro ? '<p class="helpintro">' + h.intro + "</p>" : "") +
      (h.steps ? "<h3>Get started</h3><ol class=\"helpsteps\">" + h.steps.map(function (x) { return "<li>" + x + "</li>"; }).join("") + "</ol>" : "") +
      (h.cases ? "<h3>Use cases</h3>" + h.cases.map(function (c, i) {
        return '<details class="helpcase"' + (i === 0 ? " open" : "") + "><summary><span class=\"hn\">" + (i + 1) + "</span>" + c[0] + "</summary>" +
          '<div class="hrow"><b>Try</b><span>' + c[1] + '</span></div><div class="hrow"><b>You\'ll see</b><span>' + c[2] + "</span></div>" +
          (c[3] ? '<div class="hrow lesson"><b>The lesson</b><span>' + c[3] + "</span></div>" : "") + "</details>";
      }).join("") : "") +
      '<p class="small mute" style="margin-top:14px">The 🔬 Behind the scenes button (bottom right) shows what each of your clicks really did. The full exercise, with explanations, is on the <a href="../' + esc(cfg.guide) + '" target="_blank">Lab ' + esc(cfg.lab) + " page</a> (Guide tab).</p>";
    var open = function (v) { p.hidden = !v; };
    b.onclick = function () { open(p.hidden); };
    p.querySelector(".helpx").onclick = function () { open(false); };
    document.body.appendChild(b); document.body.appendChild(p);
    var key = "app-help-seen-" + location.pathname;
    try { if (!localStorage.getItem(key)) { open(true); localStorage.setItem(key, "1"); } } catch (e) {}
  }
  // Lucide icons: <i data-lucide="name"></i> anywhere (also in HTML added later) becomes an SVG icon.
  var iconTimer;
  function icons() { clearTimeout(iconTimer); iconTimer = setTimeout(function () { if (window.lucide) window.lucide.createIcons({ attrs: { "aria-hidden": "true" } }); }, 30); }
  (function () { var sc = document.createElement("script"); sc.src = "vendor/lucide.min.js"; sc.onload = icons; document.head.appendChild(sc);
    new MutationObserver(function (m) { if (m.some(function (x) { return [].some.call(x.addedNodes, function (n) { return n.nodeType === 1 && (n.matches("[data-lucide]") || n.querySelector("[data-lucide]")); }); })) icons(); })
      .observe(document.documentElement, { childList: true, subtree: true }); })();
  // The signed-in person's avatar next to their chat messages (img/av-<name>.svg).
  function me(name) { document.body.classList.add("has-me"); document.body.style.setProperty("--me-img", "url(img/av-" + String(name).toLowerCase() + ".svg)"); }
  window.App = { init: init, post: function (p, b, l) { return call("POST", p, b, l); }, get: function (p, l) { return call("GET", p, null, l); }, why: why, esc: esc, me: me, icons: icons,
    log: function (label, path, body, res, ms) { record(label, "POST", path, body, res, ms); } };
  // Lab numbers (2026-12-13): "Lab D6" is shown as "Lab F.1", the same as the lab portal. The stages are read from
  // the portal's labs.js (window.LAB_STAGES), so both always agree. Code and form fields are left alone.
  (function () {
    var NUM = null, ID = "[A-Z][0-9]?(?![\\w]|\\.\\d)";
    var RX = new RegExp("\\b(Labs?)\\s+(" + ID + "(?:(?:,\\s*|,?\\s+and\\s+|\\s+or\\s+|\\s*\\+\\s*|\\s*/\\s*)" + ID + ")*)", "g");
    function conv(t) {
      return t.replace(RX, function (all, w, list) {
        var ch = false, out = list.replace(/[A-Z][0-9]?(?![\w]|\.\d)/g, function (id) { if (NUM[id]) { ch = true; return NUM[id]; } return id; });
        return ch ? w + " " + out : all;
      });
    }
    function walk(root) {
      if (!NUM || !root) return;
      var nodes = root.nodeType === 3 ? [root] : [], w;
      if (root.nodeType === 1) { w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null); var n; while ((n = w.nextNode())) nodes.push(n); }
      nodes.forEach(function (t) {
        var e = t.parentElement; if (!e || /^(SCRIPT|STYLE|PRE|CODE|TEXTAREA|INPUT)$/.test(e.tagName) || e.closest("pre,code")) return;
        if (/Labs?\s/.test(t.nodeValue)) { var v = conv(t.nodeValue); if (v !== t.nodeValue) t.nodeValue = v; }
      });
    }
    fetch("../labs.js").then(function (r) { return r.text(); }).then(function (js) {
      var m = /window\.LAB_STAGES = (\[[\s\S]*?\n  \]);/.exec(js); if (!m) return;
      NUM = {};
      (m[1].match(/\["[^"]+", \[[^\]]*\]\]/g) || []).forEach(function (g) {
        var st = g.slice(2).split(" ")[0], ids = (g.split("[")[2] || "").match(/"([^"]+)"/g) || [];
        ids.forEach(function (q, k) { NUM[q.replace(/"/g, "")] = st + "." + (k + 1); });
      });
      walk(document.body); document.title = conv(document.title);
      new MutationObserver(function (ms) { ms.forEach(function (x) { [].forEach.call(x.addedNodes, walk); }); }).observe(document.body, { childList: true, subtree: true });
    }).catch(function () {});
  })();
})();
