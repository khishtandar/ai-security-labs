// tour.js - "🧭 Start here": a guided tour of the lab portal. Written for this course.
// It highlights each part of the screen in turn and says what it is for. Parts a page doesn't have are skipped.
// Opens from the Start here button / menu entry (#tour), or by itself on a page opened with #tour in the address.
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
    { t: "Welcome to the AI Security Lab", d: "This short tour shows what each part of the screen does. Use <b>Next</b> and <b>Back</b> (or the arrow keys); <b>Esc</b> closes it. You can open it again any time from <b>🧭 Start here</b>." },
    { el: q(".labside"), t: "The lab menu", d: "Every lab, in course order, grouped in stages: start at the top and work down. The letters are the lab IDs (A, B, K2…). A green dot means that lab is running. <b>«</b> slides the menu away; drag its edge to make it wider." },
    { el: q('.labside a[href="passwords.html"]'), t: "🔑 Passwords", d: "Every login the labs use (Open WebUI, OpenClaw's token, Code & config…), with copy buttons. The page is locked with a password you choose the first time." },
    { el: q('.labside a[href="tools.html"]'), t: "Tools with a login", d: "Every real tool that has its own page (Open WebUI, Phoenix, OpenClaw, Goose, OpenCode…): its address, user name, status, and a Start/Stop button." },
    { el: q('.labside a[href="editor.html"]'), t: "Code & config", d: "Read and change any lab's code and settings, then restart the lab to see the effect. <b>Reset</b> puts the original back. Reading is free; saving needs the editor password." },
    { el: q('.labside a[href="apps/index.html"]'), t: "User view sites", d: "The made-up Example Corp websites: what an employee would see (the HR portal, the assistant, the inbox…). Each lab with a website links to its own." },
    { el: q(".labtabs"), t: "Lab · Guide · Diagram · How it was built", d: "<b>Lab</b> is where you do it. <b>Guide</b> starts with a short quick guide (what, the steps, the lesson) and has the full step-by-step and a quiz under it. <b>Diagram</b> draws the parts and how a request moves between them. <b>How it was built</b> lists the code, and the real tools it stands in for." },
    { el: q(".labrun"), t: "Start and Stop", d: "Labs start stopped, so the computer's memory is shared. <b>Start</b> launches this lab's containers (and the ones it needs, like the model in Lab B). It shows when it's running and how much memory it uses. A lab stops by itself after 60 minutes (⏱); <b>+1h</b> gives it another hour." },
    { el: q(".labresetbtn"), t: "Reset lab", d: "Puts the lab back to how it started: its data, your ticks, and if you want, your code changes too." },
    { el: q(".labsearch"), t: "Search", d: "Find a lab, an attack, a risk or a tool by name (try \"injection\" or \"MCP\")." },
    { el: inBar(">_ SSH"), t: ">_ SSH", d: "A terminal on the lab computer in your browser, for the steps that use the command line." },
    { el: q(".labdeckbtn"), t: "📽 Deck", d: "The course slides, opened at this lab's own slide. Read the module, then do its labs." },
    { el: q(".labuserbtn"), t: "🌐 User view", d: "This lab as an employee sees it: its made-up company website." },
    { el: q(".labhoodbtn"), t: "🔍 Under the hood", d: "Every request this page sends, what came back, and the live logs of this lab's containers: the real messages, not a picture of them." },
    { el: q(".labtheme"), t: "Light and dark", d: "Auto follows your computer; or pick Light or Dark." },
    { el: inBar("Shut down"), t: "Shut down", d: "Stops every lab when you're done for the day, so they don't use memory. Nothing is lost." },
    { el: q("nav.steps"), t: "The steps", d: "Each lab is a few steps. Do them in order; <b>Next step</b> at the bottom moves on." },
    { el: q(".labflow"), t: "🔀 Flow", d: "Where your request goes: the boxes light up as you press buttons. Red is where an attack got through; green, where a defense stopped it." },
    { el: parent(".lt-bar"), t: "🖥 Terminal", d: "Under every step: the same request as a <code>curl</code> command you could type yourself, which containers handled it, and their reply." },
    { el: null, last: true, t: "Where to begin", d: "Open <b>Foundations</b> at the top of the menu. <b>Lab B</b> (a real model) is the first required lab; A2 and A are optional, A is recommended. For each lab: read the <b>Guide</b>, press <b>Start</b>, do the steps, then <b>Stop</b>." }
  ];

  var css = ".lt-tour-hole{position:fixed;z-index:2147483000;border-radius:10px;box-shadow:0 0 0 4px var(--accent,#0e8378),0 0 0 9999px rgba(10,16,30,.55);pointer-events:none;transition:all .2s}" +
    ".lt-tour-card{position:fixed;z-index:2147483001;max-width:380px;background:var(--panel,#fff);color:var(--ink,#141b2d);border:1px solid var(--line,#d8dee7);border-radius:12px;padding:14px 16px;box-shadow:0 12px 40px rgba(0,0,0,.25);font:15px/1.5 var(--sans,system-ui,sans-serif)}" +
    ".lt-tour-card h4{margin:0 0 6px;font-size:1.05rem}.lt-tour-card p{margin:0}.lt-tour-card .n{color:var(--mute,#5b6678);font-size:.8rem;margin-bottom:4px}" +
    ".lt-tour-card .b{display:flex;gap:8px;justify-content:flex-end;margin-top:12px}.lt-tour-card button,.lt-tour-card a.go{font:600 .88rem var(--sans,system-ui,sans-serif);padding:6px 12px;border-radius:8px;border:1px solid var(--line,#d8dee7);background:transparent;color:inherit;cursor:pointer;text-decoration:none}" +
    ".lt-tour-card .p,.lt-tour-card a.go.p{background:var(--accent,#0e8378);border-color:var(--accent,#0e8378);color:#fff}";

  var hole, card, steps, i;
  function close() {
    if (hole) hole.remove(); if (card) card.remove(); hole = card = null;
    document.removeEventListener("keydown", key, true); window.removeEventListener("resize", place);
    if (/^#tour/.test(location.hash)) history.replaceState(null, "", location.pathname + location.search);
  }
  function key(e) {
    if (e.key === "Escape") close();
    else if (e.key === "ArrowRight") go(1);
    else if (e.key === "ArrowLeft") go(-1);
    else return;
    e.preventDefault(); e.stopPropagation();
  }
  function visible(el) { if (!el) return false; var r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; }
  function place() {
    var s = steps[i], el = s.el ? s.el() : null, cw = Math.min(380, window.innerWidth - 24);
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
  function show() {
    var s = steps[i], isLab = !!document.querySelector(".labtabs");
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
  function start(at) {
    close();
    if (!document.getElementById("lt-tour-css")) { var st = document.createElement("style"); st.id = "lt-tour-css"; st.textContent = css; document.head.appendChild(st); }
    if (document.body.classList.contains("labside-closed")) document.body.classList.remove("labside-closed");
    steps = STEPS.filter(function (s) { return !s.el || visible(s.el()); });
    i = Math.max(0, Math.min(steps.length - 1, (at | 0) - 1));
    hole = document.createElement("div"); hole.className = "lt-tour-hole";
    card = document.createElement("div"); card.className = "lt-tour-card"; card.setAttribute("role", "dialog"); card.setAttribute("aria-label", "Tour of the lab portal");
    document.body.appendChild(hole); document.body.appendChild(card);
    document.addEventListener("keydown", key, true); window.addEventListener("resize", place);
    show();
  }
  window.labTour = start;
  // the Start here button and menu entry link to #tour
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href="#tour"]');
    if (a) { e.preventDefault(); start(1); }
  });
  // #tour opens it; #tour-5 opens it at step 5
  function fromHash(h) { var m = /^#tour(?:-(\d+))?$/.exec(typeof h === "string" ? h : location.hash); if (m) start(m[1]); return !!m; }
  window.addEventListener("hashchange", function () { fromHash(); });
  var first = window.LAB_HASH0 != null && /^#tour/.test(window.LAB_HASH0) ? window.LAB_HASH0 : location.hash;     // read now: lab pages put their own step in the address while they load
  if (/^#tour/.test(first)) setTimeout(function () { fromHash(first); }, 900);    // after the bar, the menu and the panels are drawn
})();
