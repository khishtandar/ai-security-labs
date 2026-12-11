// search.js: the 🔎 search box in the lab bar. Find a lab, a step (attack or defense), a risk from the coverage page,
// a concept ("What is RAG?"), a tool, a user-view website, any deck slide (its whole text) or a portal feature, and which lab has it.
// Autocomplete as you type; ↑ ↓ to move, Enter to open, Esc to close, "/" to jump to the box. Loaded by labs.js.
(function () {
  var bar = document.querySelector(".labbar");
  if (!bar || !window.LAB_DATA) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var strip = function (s) { return String(s || "").replace(/<[^>]+>/g, "").replace(/&amp;/g, "&").replace(/&[a-z]+;/g, " ").replace(/\s+/g, " ").trim(); };
  var D = window.LAB_DATA, IDX = [];
  var PAGE = {}, NAME = {};
  D.labs.forEach(function (l) { PAGE[l.id] = l.page; NAME[l.id] = l.name; });
  // type: [label, colour]
  var T = { lab: ["Lab", "#16A398"], step: ["Step", "#5B6CF0"], risk: ["Risk", "#DC3545"], concept: ["Concept", "#E8A92B"], word: ["Term", "#E8A92B"],
            tool: ["Tool", "#3A4660"], site: ["User view", "#F26B3A"], slide: ["Slide", "#8C9BB0"], feature: ["Feature", "#12857C"] };
  function add(type, title, sub, lab, href, tab, extra) {
    IDX.push({ type: type, title: strip(title), sub: strip(sub), lab: lab, href: href, tab: tab, hay: (strip(title) + " " + strip(sub) + " " + (extra || "") + " " + (lab ? "lab " + lab + " " + (NAME[lab] || "") : "")).toLowerCase() });
  }

  // labs, their steps (each guide part = attacks and defenses), tools
  D.labs.forEach(function (l) {
    if (!l.ready) return;
    add("lab", (l.tool ? "" : "Lab " + l.id + " · ") + l.name, l.build, l.tool ? null : l.id, l.page, null, (l.attacks || "") + " " + (l.tools || ""));
    var g = D.guides[l.id];
    if (!g) return;
    (g.parts || []).forEach(function (p) {
      var m = /step (\d)/i.exec(p[0]);
      add("step", p[0].replace(/^Part \d+ · /, ""), p[1].map(strip).join(" ").slice(0, 160), l.id, l.page + (m ? "#step" + m[1] : ""), m ? "lab" : "guide", p[1].map(strip).join(" "));
    });
    (g.tools || []).forEach(function (t) { add("tool", t[0], t[1], l.id, l.page, "guide", t[2] + " " + t[3]); });
    (g.check || []).forEach(function (c) { add("concept", c[0], c[1], l.id, l.page, "guide"); });
  });

  // concepts and terms from the "Understand it first" boxes (learn.js)
  function addLearn() {
    var LD = window.LAB_LEARN_DATA;
    if (!LD || addLearn.done) return;
    addLearn.done = true;
    Object.keys(LD.DEEP).forEach(function (id) { LD.DEEP[id].forEach(function (q) { add("concept", q[0], q[1].slice(0, 400), id, PAGE[id], "guide", q[1]); }); });
    var UC = window.LAB_USECASES || {};
    Object.keys(UC).forEach(function (id) { var u = UC[id]; add("concept", "Use case: " + u.title, u.cost, id, PAGE[id], "guide", u.attack.join(" ") + " " + u.real + " " + u.who.map(function (w) { return w[0]; }).join(" ")); });
    Object.keys(LD.L).forEach(function (id) {
      (LD.L[id].words || []).forEach(function (w) { add("word", w[0], w[1], id, PAGE[id], "guide"); });
      (LD.L[id].parts || []).forEach(function (p) { add("tool", p[0], p[1] + " " + p[2], id, PAGE[id], "guide"); });
    });
  }

  // user-view websites and deck slides
  Object.keys(window.LAB_APPS || {}).forEach(function (id) { var a = window.LAB_APPS[id]; add("site", a.title, a.what, id, "apps/" + a.page);
    (a.more || []).forEach(function (m) { add("site", m.title, m.what, id, "apps/" + m.page); }); });
  Object.keys(window.LAB_SLIDE || {}).forEach(function (id) { if (NAME[id]) add("slide", "Slide " + (window.slidePage ? window.slidePage(window.LAB_SLIDE[id]) : window.LAB_SLIDE[id]) + ": " + (D.labs.filter(function (l) { return l.id === id; })[0] || {}).name, "this lab in the course deck", /^[A-Z]\d?$/.test(id) ? id : null, "deck/index.html#slide-" + ((window.slidePage && window.slidePage(window.LAB_SLIDE[id])) || window.LAB_SLIDE[id])); });

  // portal features
  [["Under the hood", "every request a page makes, which container answered, its live logs (🔍 in the lab bar)", "logs requests containers what just happened"],
   ["What just happened", "the box under a button you pressed: what was sent, the container's own log lines, the answer", "explain click"],
   ["Reset lab", "put a lab back to its first-time state; optionally reset your code changes too", "default clear start over"],
   ["Code & config", "change any lab's code in the browser, restart it, reset to default", "editor edit source"],
   ["Stop all labs", "stop every lab container at once (🔌 Connections)", "memory shutdown"],
   ["SSH terminal", "SSH to this computer in the browser (>_ SSH in the bar)", "shell console"],
   ["Connections and ports", "every container, its ports, which system runs it, how to move the model", "network docker"],
   ["Risk coverage", "87 enterprise AI risks, tagged OWASP / Agentic / ATLAS / NIST, with the lab that proves each", "owasp mitre nist matrix"],
   ["Course deck", "the course slide deck, with 3 “Lab X explained” slides per lab (the 3rd = real use cases) (📽 in the bar opens this lab's slide)", "slides presentation"],
   ["User view: all sample websites", "every lab as a normal user meets it, with a how-to-use guide", "apps example corp"],
   ["Tools with a login", "Open WebUI, Phoenix, LiteLLM admin; clear Phoenix traces and the gateway log", "phoenix webui litellm traces"]]
    .forEach(function (f, i) {
      var here = (window.labCurrent && !window.labCurrent.tool && window.labCurrent.page) || "c.html";
      add("feature", f[0], f[1], null, [here, here, here, "editor.html", "connections.html", "tools.html", "connections.html", "coverage.html", "deck/index.html", "apps/index.html", "tools.html"][i], null, f[2]);
    });

  // OWASP Agentic Threats (T1-T15) -> the Top 10 for Agentic Applications (ASI), as on deck slide 49a
  var ASI = { T1: "ASI06", T2: "ASI02 ASI04", T3: "ASI03", T5: "ASI08", T6: "ASI01", T8: "ASI10", T9: "ASI03", T10: "ASI09", T11: "ASI05", T12: "ASI07", T13: "ASI10", T15: "ASI09" };
  // risks from the coverage page (its AREAS list), loaded on first use
  var risksLoaded = false;
  function loadRisks() {
    if (risksLoaded) return;
    risksLoaded = true;
    fetch("coverage.html").then(function (r) { return r.text(); }).then(function (t) {
      var i = t.indexOf("const AREAS = ["), j = t.indexOf("[", i), depth = 0, k = j, q = null;
      for (; k < t.length; k++) {
        var c = t[k];
        if (q) { if (c === "\\") { k++; continue; } if (c === q) q = null; continue; }
        if (c === '"' || c === "'" || c === "`") { q = c; continue; }
        if (c === "[" || c === "{") depth++;
        if (c === "]" || c === "}") { depth--; if (!depth) break; }
      }
      var AREAS = Function("return " + t.slice(j, k + 1))();
      AREAS.forEach(function (a) {
        a[2].forEach(function (r) {
          var tags = [r[1]].concat(r[4] ? [r[4].ag && "Agentic " + r[4].ag, r[4].at].filter(Boolean) : []).filter(function (x) { return x && x !== "—"; });
          var labs = r[3].map(function (x) { return x.split(":")[0]; }), first = r[3][0];
          var asi = r[4] && r[4].ag ? (ASI[r[4].ag] || "") : "";
          var where = labs.length ? "in Lab " + labs.join(", ") : (r[2] === "gov" ? "policy / deck, not a lab" : "");
          add("risk", r[0], (tags.join(" · ") + (where ? " · " + where : "")) + " · " + a[0], labs[0] || null,
              first ? (PAGE[first.split(":")[0]] || "coverage.html") + (first.indexOf(":") > 0 ? "#step" + first.split(":")[1] : "") : "coverage.html",
              first && first.indexOf(":") > 0 ? "lab" : null, a[1] + " " + asi);
        });
      });
      if (box.value) draw();
    }).catch(function () {});
  }

  // the whole course deck: every slide's title and text (deck/slides-text.json), loaded on first use
  var deckLoaded = false;
  function loadDeck() {
    if (deckLoaded) return;
    deckLoaded = true;
    fetch("/deck/slides-text.json").then(function (r) { return r.json(); }).then(function (slides) {
      slides.forEach(function (sl) {
        var text = String(sl.text || "").replace(/\s*AI Security: From Fundamentals to Advanced?\s*/g, " ").replace(/\s+/g, " ").trim();
        var pg = (window.slidePage && window.slidePage(sl.n)) || sl.n;   // page number in the deck, not the file label
        IDX.push({ type: "slide", deck: true, title: "Slide " + pg + ": " + strip(sl.title), sub: text, lab: null,
                   href: "deck/index.html#slide-" + pg, tab: null, hay: ("slide " + pg + " " + strip(sl.title) + " " + text + " deck").toLowerCase() });
      });
      if (box.value) draw();
    }).catch(function () {});
  }
  // the part of a slide's text around the first word found, so the hit shows why it matched
  function snippet(text, words) {
    var low = text.toLowerCase(), at = -1;
    for (var i = 0; i < words.length && at < 0; i++) at = low.indexOf(words[i]);
    if (at < 40) return text;
    var from = text.lastIndexOf(" ", at - 30);
    return "… " + text.slice(from < 0 ? at - 30 : from + 1);
  }

  // ---- the box ----
  var wrap = document.createElement("div"); wrap.className = "labsearch";
  wrap.innerHTML = '<input type="search" placeholder="🔎 Search labs, attacks, risks, tools, deck…  ( / )" aria-label="Search the labs" autocomplete="off" spellcheck="false"><div class="labsearch-list" role="listbox" hidden></div>';
  var box = wrap.querySelector("input"), list = wrap.querySelector(".labsearch-list"), hits = [], sel = 0;
  var anchor = bar.querySelector(".labsshbtn");
  (anchor ? anchor.parentNode : bar).insertBefore(wrap, anchor || null);   // the bar has rows now: insert next to the SSH button

  function score(e, words) {
    var s = 0;
    for (var i = 0; i < words.length; i++) {
      var w = words[i], at = e.hay.indexOf(w);
      if (at < 0) return -1;
      var t = e.title.toLowerCase().indexOf(w);
      s += t === 0 ? 30 : t > 0 ? (/\W/.test(e.title.toLowerCase()[t - 1]) ? 20 : 12) : (new RegExp("\\b" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).test(e.hay) ? 6 : 2);
    }
    return s + ({ lab: 8, step: 6, risk: 5, concept: 4, feature: 4, tool: 3, site: 3, word: 2, slide: 1 }[e.type] || 0) - e.title.length / 60;
  }
  function mark(text, words) {
    var h = esc(text);
    words.forEach(function (w) { if (w.length > 1) h = h.replace(new RegExp("(" + esc(w).replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig"), "<mark>$1</mark>"); });
    return h;
  }
  function draw() {
    addLearn(); loadRisks(); loadDeck();
    var q = box.value.trim().toLowerCase(), words = q.split(/\s+/).filter(Boolean);
    if (!words.length) { list.hidden = true; return; }
    var seen = {};
    var all = IDX.map(function (e) { return { e: e, s: score(e, words) }; }).filter(function (x) { return x.s >= 0; })
      .sort(function (a, b) { return b.s - a.s; }).map(function (x) { return x.e; })
      .filter(function (e) { var k = e.type + e.title + e.lab; if (seen[k]) return false; seen[k] = 1; return true; });
    // up to 9 lab results, then the best deck slides (always at least 3 when the deck has a match)
    var deck = all.filter(function (e) { return e.deck; }), rest = all.filter(function (e) { return !e.deck; });
    var nDeck = Math.min(deck.length, Math.max(3, 12 - rest.length));
    hits = rest.slice(0, 12 - nDeck).concat(deck.slice(0, nDeck));
    sel = 0;
    list.innerHTML = hits.length ? hits.map(function (e, i) {
      var t = T[e.type];
      return '<a class="labsearch-hit' + (i === 0 ? " on" : "") + '" href="' + esc(e.href) + '" data-i="' + i + '" role="option">' +
        '<span class="labsearch-type" style="background:' + t[1] + '">' + t[0] + "</span>" +
        '<span class="labsearch-txt"><b>' + mark(e.title, words) + "</b><small>" + mark((e.deck ? snippet(e.sub, words) : e.sub).slice(0, 140), words) + "</small></span>" +
        (e.lab ? '<span class="labsearch-lab">Lab ' + esc(e.lab) + "</span>" : "") + "</a>";
    }).join("") + '<div class="labsearch-foot">↑ ↓ to move · Enter to open · ' + hits.length + " shown</div>"
      : '<div class="labsearch-none">Nothing found for “' + esc(box.value) + '”. Try a shorter word, or a tool name (LiteLLM, Goose…).</div>';
    list.hidden = false;
  }
  function go(e) {
    if (!e) return;
    if (e.tab && e.lab) { try { sessionStorage.setItem("lab-tab-" + e.lab, e.tab); } catch (x) {} }
    var here = location.pathname.split("/").pop() || "index.html", there = e.href.split("#")[0];
    location.href = e.href;
    if (there === here) setTimeout(function () { location.reload(); }, 50);   // same page, new step or tab
  }
  function move(d) {
    var items = list.querySelectorAll(".labsearch-hit");
    if (!items.length) return;
    sel = (sel + d + items.length) % items.length;
    [].forEach.call(items, function (x, i) { x.classList.toggle("on", i === sel); });
    items[sel].scrollIntoView({ block: "nearest" });
  }
  box.addEventListener("input", draw);
  box.addEventListener("focus", function () { addLearn(); loadRisks(); loadDeck(); if (box.value) draw(); });
  box.addEventListener("keydown", function (e) {
    if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
    else if (e.key === "Enter") { e.preventDefault(); go(hits[sel]); }
    else if (e.key === "Escape") { list.hidden = true; box.blur(); }
  });
  list.addEventListener("mousedown", function (e) {
    var a = e.target.closest(".labsearch-hit");
    if (a) { e.preventDefault(); go(hits[+a.dataset.i]); }
  });
  document.addEventListener("click", function (e) { if (!wrap.contains(e.target)) list.hidden = true; });
  document.addEventListener("keydown", function (e) {
    if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test((document.activeElement || {}).tagName || "") && !document.activeElement.isContentEditable) { e.preventDefault(); box.focus(); }
  });

  var css = document.createElement("style");
  css.textContent =
    ".labsearch{position:relative;flex:1 1 260px;max-width:420px;min-width:200px}" +
    ".labsearch input{width:100%;font:500 .9rem var(--sans,system-ui,sans-serif);padding:6px 12px;border-radius:999px;border:1px solid var(--line,#d8dee7);background:var(--bg,#f3f5f8);color:var(--ink,#141b2d)}" +
    ".labsearch input:focus{outline:0;border-color:var(--accent,#0e8378);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent,#0e8378) 18%,transparent)}" +
    ".labsearch-list{position:absolute;left:0;top:calc(100% + 6px);width:min(620px,92vw);max-height:70vh;overflow:auto;background:var(--panel,#fff);border:1px solid var(--line,#d8dee7);border-radius:12px;box-shadow:0 18px 40px rgba(0,0,0,.22);z-index:9998;padding:6px}" +
    ".labsearch-hit{display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;padding:8px 10px;border-radius:9px;text-decoration:none;color:var(--ink,#141b2d)}" +
    ".labsearch-hit.on,.labsearch-hit:hover{background:var(--bg,#f3f5f8)}" +
    ".labsearch-type{font:700 .68rem var(--sans,system-ui,sans-serif);text-transform:uppercase;letter-spacing:.04em;color:#fff;border-radius:6px;padding:3px 7px;white-space:nowrap}" +
    ".labsearch-txt{min-width:0}.labsearch-txt b{display:block;font-size:.92rem;line-height:1.3}.labsearch-txt small{display:block;color:var(--mute,#5b6678);font-size:.8rem;line-height:1.35;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
    ".labsearch-lab{font:700 .74rem var(--mono,monospace);color:var(--accent,#0e8378);white-space:nowrap}" +
    ".labsearch mark{background:color-mix(in srgb,#E8A92B 35%,transparent);color:inherit;border-radius:3px;padding:0 1px}" +
    ".labsearch-foot,.labsearch-none{font-size:.78rem;color:var(--mute,#5b6678);padding:6px 10px}";
  document.head.appendChild(css);
})();
