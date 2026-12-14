// tour.js - "🧭 Start here": a guided tour of the lab portal. Written for this course.
// It highlights each part of the screen in turn and says what it is for. Parts a page doesn't have are skipped.
// Opens from the Start here button / menu entry (#tour), on a page opened with #tour in the address, and by itself the first time
// someone opens the portal in this browser (localStorage "lab-tour-seen").
(function () {
  "use strict";
  function inBar(text) {          // a bar button found by the start of its label
    return function () {
      var els = document.querySelectorAll(".labbar a, .labbar button");
      for (var i = 0; i < els.length; i++) if ((els[i].textContent || "").trim().indexOf(text) === 0) return els[i];
      return null;
    };
  }
  function q(sel) { return function () { return document.querySelector(sel); }; }
  function parent(sel) { return function () { var e = document.querySelector(sel); return e && e.parentElement; }; }

  var STEPS = [
    { t: "Welcome to the AI Security Lab", d: "This short tour shows what each part of the screen does. Use <b>Next</b> and <b>Back</b> (or the arrow keys); <b>Esc</b> closes it. You can open it again any time from <b>🧭 Start here</b> at the top." },
    // ---- the whole portal: the same on every page ----
    { el: q(".labside"), t: "The lab menu", d: "Every lab, in course order, grouped in stages <b>A</b>, <b>B</b>, <b>C</b>…: start at the top and work down. A lab's number is its stage and its place: <b>E.4</b> is the 4th lab of stage E (Tools: MCP &amp; skills). The deck has the same sections. A green dot means that lab is running. <b>«</b> slides the menu away; drag its edge to make it wider." },
    { el: q('.labside a[href="passwords.html"]'), t: "🔑 Passwords", d: "Every login the labs use (Open WebUI, OpenClaw's token, Code & config…), with copy buttons. The page is locked with a password you choose the first time." },
    { el: q('.labside a[href="tools.html"]'), t: "Tools with a login", d: "Every real tool that has its own page (Open WebUI, Phoenix, OpenClaw, Goose, OpenCode…): its address, user name, status, and a Start/Stop button." },
    { el: q('.labside a[href="editor.html"]'), t: "Code & config", d: "Read and change any lab's code and settings, then restart the lab to see the effect. <b>Reset</b> puts the original back. Reading is free; saving needs the editor password." },
    { el: q('.labside a[href="apps/index.html"]'), t: "User view sites", d: "The made-up Example Corp websites: what an employee would see (the HR portal, the assistant, the inbox…). Each lab with a website links to its own." },
    { el: q(".labbar-portal"), t: "The Portal row", d: "The top row is the same on every page: search, Start here, the terminal, free memory, light/dark and Shut down." },
    { el: q(".labsearch"), t: "Search", d: "Find a lab, an attack, a risk or a tool by name (try \"injection\" or \"MCP\")." },
    { el: inBar(">_ SSH"), t: ">_ SSH", d: "A terminal on the lab computer in your browser, for the steps that use the command line." },
    { el: q(".labtheme"), t: "Light and dark", d: "Auto follows your computer; or pick Light or Dark." },
    { el: inBar("Shut down"), t: "Shut down", d: "Stops every lab when you're done for the day, so they don't use memory. Nothing is lost." },
    // ---- each lab has its own tour ----
    { el: q(".labtourbtn"), keep: true, t: "Every lab has its own tour", d: "Open any lab and press <b>🧭 Lab tour</b> in its tinted lab row. It opens each step of that lab, points at what to press, and says what to watch for. Use it the first time you open a lab." },
    // ---- the parts of a lab page ----
    { el: q(".labbar-lab"), t: "The lab row", d: "On a lab page, the tinted row is about that lab: its tabs, Start/Stop, Reset, Lab tour, User view, Deck…" },
    { el: q(".labtabs"), t: "Lab · Guide · Diagram", d: "<b>Lab</b> is where you do it. <b>Guide</b> starts with where the lab fits (its stage, the lab before and the next one), a short quick guide (what, the steps, the lesson), and the full step-by-step under it. <b>Diagram</b> draws the parts and how a request moves between them." },
    { el: q(".labrun"), t: "Start and Stop", d: "Labs start stopped, so the computer's memory is shared. <b>Start</b> launches this lab's containers (and the ones it needs, like the model in Lab B). It shows when it's running and how much memory it uses. A lab stops by itself after 60 minutes (⏱); <b>+1h</b> gives it another hour." },
    { el: q(".labresetbtn"), t: "Reset lab", d: "Puts the lab back to how it started: its data, your ticks, and if you want, your code changes too." },
    { el: q(".labuserbtn"), t: "🌐 User view", d: "This lab as an employee sees it: its made-up company website." },
    { el: q(".labdeckbtn"), t: "📽 Deck", d: "The course slides, opened at this lab's own slide. The deck has the same sections as the menu: each stage starts with its ideas, then its labs." },
    { el: q(".labhoodbtn"), t: "🔍 Under the hood", d: "Every request this page sends, what came back, and the live logs of this lab's containers: the real messages, not a picture of them." },
    { el: q("nav.steps"), t: "The steps", d: "Each lab is a few steps. Do them in order; <b>Next step</b> at the bottom moves on." },
    { el: q(".labflow"), t: "🔀 Flow", d: "Where your request goes: the boxes light up as you press buttons. Red is where an attack got through; green, where a defense stopped it." },
    { el: parent(".lt-bar"), t: "🖥 Terminal", d: "Under every step: the same request as a <code>curl</code> command you could type yourself, which containers handled it, and their reply." },
    { el: null, last: true, t: "Where to begin", d: "Start at the top of the menu: stage <b>A · How AI works</b> (Labs A2 and A: optional, A is recommended), then stage <b>B · A real model</b>: <b>Lab B</b> is the first required lab. Then go down the stages in order. For each lab: press <b>🧭 Lab tour</b> (in the tinted lab row) to see what it's about, press <b>Start</b>, do the steps, then <b>Stop</b>." }
  ];

  var css = ".lt-tour-hole{position:fixed;z-index:2147483000;border-radius:10px;box-shadow:0 0 0 4px var(--accent,#0e8378),0 0 0 9999px rgba(10,16,30,.55);pointer-events:none;transition:all .2s}" +
    ".lt-tour-card{position:fixed;z-index:2147483001;max-width:380px;background:var(--panel,#fff);color:var(--ink,#141b2d);border:1px solid var(--line,#d8dee7);border-radius:12px;padding:14px 16px;box-shadow:0 12px 40px rgba(0,0,0,.25);font:15px/1.5 var(--sans,system-ui,sans-serif)}" +
    ".lt-tour-card h4{margin:0 0 6px;font-size:1.05rem}.lt-tour-card p{margin:0}.lt-tour-card .n{color:var(--mute,#5b6678);font-size:.8rem;margin-bottom:4px}" +
    ".lt-tour-card .b{display:flex;gap:8px;justify-content:flex-end;margin-top:12px}.lt-tour-card button,.lt-tour-card a.go{font:600 .88rem var(--sans,system-ui,sans-serif);padding:6px 12px;border-radius:8px;border:1px solid var(--line,#d8dee7);background:transparent;color:inherit;cursor:pointer;text-decoration:none}" +
    ".lt-tour-card .p,.lt-tour-card a.go.p{background:var(--accent,#0e8378);border-color:var(--accent,#0e8378);color:#fff}";

  var hole, card, steps, i, mode = "portal";
  function close() {
    if (hole) hole.remove(); if (card) card.remove(); hole = card = null;
    document.removeEventListener("keydown", key, true); window.removeEventListener("resize", place);
    if (/^#(lab)?tour/.test(location.hash)) history.replaceState(null, "", location.pathname + location.search);
  }
  function key(e) {
    if (e.key === "Escape") close();
    else if (e.key === "ArrowRight") go(1);
    else if (e.key === "ArrowLeft") go(-1);
    else return;
    e.preventDefault(); e.stopPropagation();
  }
  function visible(el) { if (!el) return false; var r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; }
  // the element a stop points at; inside a lab step, fall back to the step's title if it has no size (e.g. in a closed <details>)
  function target(s) {
    var el = s.el ? s.el() : null;
    if (s.keep && !visible(el)) return null;            // not on this page: the card goes in the middle
    if (s.step && !visible(el)) el = document.querySelector('[data-panel="' + s.step + '"] h2') || el;
    return el;
  }
  function place() {
    var s = steps[i], el = target(s), cw = Math.min(380, window.innerWidth - 24);
    card.style.width = cw + "px";
    if (el) {
      var r = el.getBoundingClientRect(), pad = 4;
      var top = Math.max(4, r.top - pad), h = Math.min(r.height + pad * 2, window.innerHeight - top - 4);
      hole.style.cssText = "top:" + top + "px;left:" + (r.left - pad) + "px;width:" + (r.width + pad * 2) + "px;height:" + h + "px";
      var ch = card.offsetHeight, below = r.bottom + 12, right = r.right + 12, y, x;
      if (r.width < window.innerWidth * 0.35 && right + cw < window.innerWidth) { x = right; y = Math.min(Math.max(8, r.top), window.innerHeight - ch - 8); }
      else if (below + ch < window.innerHeight) { y = below; x = Math.min(Math.max(8, r.left), window.innerWidth - cw - 8); }
      else { y = Math.max(8, r.top - ch - 12); x = Math.min(Math.max(8, r.left), window.innerWidth - cw - 8); }
      card.style.top = y + "px"; card.style.left = x + "px";
    } else {
      hole.style.cssText = "top:50%;left:50%;width:0;height:0";
      card.style.top = Math.max(8, (window.innerHeight - card.offsetHeight) / 2) + "px"; card.style.left = (window.innerWidth - cw) / 2 + "px";
    }
  }
  // a lab-tour stop can belong to one of the lab's steps: open that step first (the page's own step buttons)
  function openStep(n) {
    var b = document.querySelector('nav.steps button[data-step="' + n + '"]');
    if (b && b.getAttribute("aria-current") !== "step" && !b.classList.contains("on")) b.click();
  }
  function show() {
    var s = steps[i], isLab = !!document.querySelector(".labtabs");
    if (s.step) openStep(s.step);
    if (mode === "lab") {      // a lab tour ends on its own buttons: back to step 1, ready to start
      card.innerHTML = '<div class="n">' + (i + 1) + " of " + steps.length + " · tour of this lab</div><h4>" + s.t + "</h4><p>" + s.d + "</p>" +
        '<div class="b"><button type="button" data-k="x">Close</button>' + (i ? '<button type="button" data-k="b">Back</button>' : "") +
        (s.last ? '<button type="button" class="p" data-k="go">Go to step 1</button>' : '<button type="button" class="p" data-k="n">Next</button>') + "</div>";
      card.querySelectorAll("[data-k]").forEach(function (b) {
        b.addEventListener("click", function () { var k = b.getAttribute("data-k");
          if (k === "x") close(); else if (k === "go") { close(); openStep(1); window.scrollTo(0, 0); } else go(k === "n" ? 1 : -1); });
      });
      var le = target(s);
      if (le && le.scrollIntoView) le.scrollIntoView({ block: "center" });
      setTimeout(place, 60); place();
      var lx = card.querySelector(".p"); if (lx) lx.focus();
      return;
    }
    var extra = s.last && !isLab ? '<p style="margin-top:8px">This page has no lab parts, so some were skipped. <a href="b.html#tour">Take the tour on Lab B</a> to see them all.</p>' : "";
    card.innerHTML = '<div class="n">' + (i + 1) + " of " + steps.length + "</div><h4>" + s.t + "</h4><p>" + s.d + "</p>" + extra +
      '<div class="b"><button type="button" data-k="x">Close</button>' + (i ? '<button type="button" data-k="b">Back</button>' : "") +
      (s.last ? '<a class="go p" href="b.html">Open Lab B</a>' : '<button type="button" class="p" data-k="n">Next</button>') + "</div>";
    card.querySelectorAll("[data-k]").forEach(function (b) {
      b.addEventListener("click", function () { var k = b.getAttribute("data-k"); if (k === "x") close(); else go(k === "n" ? 1 : -1); });
    });
    var el = s.el ? s.el() : null;
    if (el && el.scrollIntoView) el.scrollIntoView({ block: "nearest" });
    place();
    var nx = card.querySelector(".p"); if (nx) nx.focus();
  }
  function go(d) { var j = i + d; if (j >= 0 && j < steps.length) { i = j; show(); } }
  function start(at, list) {
    close();
    mode = list ? "lab" : "portal";
    if (!list) try { localStorage.setItem("lab-tour-seen", "1"); } catch (e) {}
    if (!document.getElementById("lt-tour-css")) { var st = document.createElement("style"); st.id = "lt-tour-css"; st.textContent = css; document.head.appendChild(st); }
    if (document.body.classList.contains("labside-closed")) document.body.classList.remove("labside-closed");
    steps = (list || STEPS).filter(function (s) { return !s.el || s.step || s.keep || visible(s.el()); });   // a stop inside a lab step is shown once that step opens
    i = Math.max(0, Math.min(steps.length - 1, (at | 0) - 1));
    hole = document.createElement("div"); hole.className = "lt-tour-hole";
    card = document.createElement("div"); card.className = "lt-tour-card"; card.setAttribute("role", "dialog"); card.setAttribute("aria-label", list ? "Tour of this lab" : "Tour of the lab portal");
    document.body.appendChild(hole); document.body.appendChild(card);
    document.addEventListener("keydown", key, true); window.addEventListener("resize", place);
    show();
  }
  window.labTour = start;
  // 🧭 Lab tour: a lab page that sets window.LAB_TOUR (a list of stops) gets its own tour button in the bar
  // every lab tour ends with the same short stops for the lab's own buttons (the "this lab" row of the bar)
  // first stop of every lab tour: the lab's stage, its place, and the labs before and after it (from labs.js LAB_STAGES)
  function fit() {
    var cur = window.labCurrent || {}, st = window.labStage && cur.id ? window.labStage(cur.id) : null;
    if (!st) return [];
    var nm = function (id) { var x = (window.LABS || []).filter(function (y) { return y.id === id; })[0]; return x ? " (" + esc(x.name) + ")" : ""; };
    return [{ el: q(".labbar-lab"), t: "Where this lab fits", d: "Stage <b>" + esc(st.title) + "</b>, lab " + st.place + " of " + st.count + ". " +
      (st.prev ? "Before this: Lab " + st.prev + nm(st.prev) + ". " : "This is the first lab. ") + (st.next ? "Next: Lab " + st.next + nm(st.next) + "." : "This is the last lab.") }];
  }
  function common() {
    var cur = window.labCurrent || {}, ua = (window.LAB_APPS || {})[cur.id];
    return [
      { el: q(".labbar-lab"), t: "This lab's buttons", d: "Everything in this row is about this lab. The row above it (Portal) is the same on every page: search, Start here, Shut down…" },
      { el: q(".labtabs"), t: "Lab · Guide · Diagram", d: "<b>Lab</b> is where you do it. <b>Guide</b> has a short quick guide, then the full steps and answers to common problems. <b>Diagram</b> draws the parts." },
      { el: q(".labrun"), t: "Start and Stop", d: "Starts this lab's containers (and the model, if it needs one). It stops by itself after 60 minutes; <b>+1h</b> gives it another hour." },
      { el: q(".labresetbtn"), t: "Reset lab", d: "Puts this lab back to how it started." },
      { el: q(".labuserbtn"), t: "🌐 User view", d: ua ? "<b>" + ua.title + "</b>: " + ua.what : "This lab as an employee would meet it." },
      { el: q(".labdeckbtn"), t: "📽 Deck", d: "This lab's slides in the course deck, in the same section as this lab's stage." },
      { el: q(".labhoodbtn"), t: "🔍 Under the hood", d: "Every request this page sends, and the live logs of this lab's containers." },
      { el: q(".lookin"), t: "🔍 Look inside the real tool", d: "This lab runs a real tool with its own page. Open this box at the bottom: how to log in, what to look at (with pictures), where its config is and how to watch its logs." }
    ];
  }
  // A lab without a hand-written tour (window.LAB_TOUR) gets one built from its page: the quick guide's "what",
  // one stop per step (its one-line idea, and the thing to press), "watch for", the lab's buttons, the lesson.
  function plain(h) { var d = document.createElement("div"); d.innerHTML = h || ""; return (d.textContent || "").replace(/\s+/g, " ").trim(); }
  function shorten(t, n) {
    t = plain(t); if (t.length <= n) return t;
    var cut = t.slice(0, n), dot = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf(": "));
    return (dot > n * 0.5 ? cut.slice(0, dot + 1) : cut.replace(/\s+\S*$/, "") + "…");
  }
  var ACTION = [".rounds", ".levels", "button.btn.primary", ".ask", ".chips", "select", "button.btn", "textarea", "table", "pre", ".tmpl"];
  function autoTour() {
    var cur = window.labCurrent; if (!cur || cur.tool) return null;
    var qk = (window.LAB_QUICK || {})[cur.id] || {}, list = [];
    list.push({ t: "Lab " + cur.id + " in 2 minutes", d: (qk.what ? esc(plain(qk.what)) + " " : "") + "This tour shows each step and what to press. Nothing runs until you press a button yourself." });
    var nav = document.querySelector("nav.steps"), btns = nav ? nav.querySelectorAll("button[data-step]") : [];
    if (btns.length) list.push({ el: q("nav.steps"), t: btns.length + " steps", d: "Do them in order. <b>Next step</b> at the bottom moves on." });
    [].forEach.call(btns, function (b) {
      var n = b.getAttribute("data-step"), sel = '[data-panel="' + n + '"]', panel = document.querySelector(sel);
      if (!panel) return;
      var h2 = panel.querySelector("h2"), idea = panel.querySelector(".idea") || panel.querySelector("p");
      var title = plain(h2 ? h2.innerHTML : b.innerHTML).replace(/^Step\s*\d+\s*[·:.-]\s*/i, "");
      var act = null; for (var k = 0; k < ACTION.length && !act; k++) act = panel.querySelector(ACTION[k]);
      var press = act && act.tagName === "BUTTON" ? " Press <b>" + esc(plain(act.textContent)) + "</b>." :
        act && (act.matches(".rounds, .levels")) ? " Press these in order." : act && act.matches(".ask, textarea") ? " Type here, or use an example." :
        act && act.matches(".chips") ? " Pick an example." : "";
      var target = act || h2 || panel;
      list.push({ step: +n, el: function () { return target; }, t: "Step " + n + " · " + esc(title), d: (idea ? esc(shorten(idea.innerHTML, 230)) : "") + press });
    });
    if (qk.notice) list.push({ t: "Watch for", d: esc(plain(qk.notice)) });
    list.push({ last: true, t: "Ready", d: (qk.lesson ? "<b>The lesson:</b> " + esc(plain(qk.lesson)) + " " : "") + "Start with step 1." });
    return list;
  }
  function esc(t) { return String(t).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function tourList() { return window.LAB_TOUR || autoTour(); }
  function labTour(at) {
    var t = tourList(); if (!t) return;
    var own = t.filter(function (s) { return !s.last; }), last = t.filter(function (s) { return s.last; });
    start(at, fit().concat(own, common(), last));
  }
  window.labTourThis = labTour;
  function addLabButton() {
    if (document.querySelector(".labtourbtn")) return;
    var bar = document.querySelector(".labbar"); if (!bar || !window.labCurrent) return setTimeout(addLabButton, 300);
    if (window.labCurrent.tool || !tourList()) return;
    var b = document.createElement("button");
    b.type = "button"; b.className = "labsshbtn labtourbtn"; b.textContent = "🧭 Lab tour";
    b.title = "A short tour of this lab: what each part is, and what to press";
    b.style.cssText = "font-family:var(--sans,system-ui,sans-serif);border-color:var(--accent,#0e8378);color:var(--accent,#0e8378)";
    b.addEventListener("click", function () { labTour(1); });
    var sh = bar.querySelector('a[href="#tour"]');
    bar.appendChild(b);    // labs.js sorts it into the "this lab" row
  }
  addLabButton();
  // the Start here button and menu entry link to #tour
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href="#tour"]');
    if (a) { e.preventDefault(); start(1); }
  });
  // #tour opens it; #tour-5 opens it at step 5
  function fromHash(h) {
    h = typeof h === "string" ? h : location.hash;
    var m = /^#tour(?:-(\d+))?$/.exec(h); if (m) { start(m[1]); return true; }
    var l = /^#labtour(?:-(\d+))?$/.exec(h); if (l) { labTour(l[1] || 1); return true; }    // #labtour, #labtour-5
    return false;
  }
  window.addEventListener("hashchange", function () { fromHash(); });
  var first = window.LAB_HASH0 != null && /^#(lab)?tour/.test(window.LAB_HASH0) ? window.LAB_HASH0 : location.hash;     // read now: lab pages put their own step in the address while they load
  var qm = /[?&]labtour=(\d+)/.exec(location.search);                // ?labtour=5: same, for pages that rewrite the # part
  if (qm) first = "#labtour-" + qm[1];
  if (/^#(lab)?tour/.test(first)) setTimeout(function () { fromHash(first); }, 900);
  else {                         // the first time this browser opens the portal: show the tour once
    var seen = true; try { seen = !!localStorage.getItem("lab-tour-seen"); } catch (e) {}
    if (!seen) setTimeout(function () { if (!hole) start(1); }, 1200);
  }    // after the bar, the menu and the panels are drawn
})();
