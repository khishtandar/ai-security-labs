// labmanager.js - the lab bar's "Updates & disk" panel and the download progress of a lab's first start.
// Public edition of AI Security Labs; written for this course. Talks only to the portal (/labs/...), which asks
// lab-control: nothing here reaches the internet. The version check runs in a short-lived helper container.
(function () {
  if (window.labManager) return;
  var bar = document.querySelector(".labbar") || document.querySelector("header");
  if (!bar) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var post = function (p) { return fetch(p, { method: "POST", headers: { "X-Lab-Action": "1" } }).then(function (r) { return r.json(); }); };
  var get = function (p) { return fetch(p).then(function (r) { return r.json(); }); };

  var css = document.createElement("style");
  css.textContent =
    ".lmbtn{font:600 .82rem var(--sans,system-ui,sans-serif);padding:4px 10px;border-radius:7px;border:1px solid var(--line,#d8dee7);background:transparent;color:var(--ink,#141b2d);cursor:pointer;white-space:nowrap}" +
    ".lmbtn[data-new=true]{border-color:#1f9d57;background:#e7f6ec;color:#166c3b}" +
    ".lmdl{font:600 .82rem var(--sans,system-ui,sans-serif);color:var(--accent,#0e8378);margin-left:6px}" +
    ".lmdl progress{width:120px;vertical-align:middle;margin-left:6px}" +
    ".lmov{position:fixed;inset:0;background:rgba(8,12,20,.55);z-index:300;display:flex;align-items:flex-start;justify-content:center;padding:60px 16px}" +
    ".lmbox{background:var(--panel,#fff);color:var(--ink,#141b2d);border-radius:14px;max-width:620px;width:100%;padding:18px 20px;box-shadow:0 20px 60px rgba(0,0,0,.35);max-height:80vh;overflow:auto}" +
    ".lmbox h3{margin:0 0 6px}.lmbox h4{margin:16px 0 6px}.lmbox .row{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}" +
    ".lmbox button{font:600 .88rem var(--sans,system-ui,sans-serif);padding:7px 12px;border-radius:8px;border:1px solid var(--line,#d8dee7);background:var(--panel,#fff);color:inherit;cursor:pointer}" +
    ".lmbox button.primary{background:var(--accent,#0e8378);border-color:var(--accent,#0e8378);color:#fff}" +
    ".lmbox .note{font-size:.85rem;color:var(--mute,#5b6678)}.lmbox pre{white-space:pre-wrap;font-size:.78rem;background:var(--bg,#f4f6f9);padding:8px;border-radius:8px;max-height:200px;overflow:auto}";
  document.head.appendChild(css);

  // ---- the button in the lab bar, with a badge when a newer version is out (checked at most once a day) ----
  var btn = document.createElement("button");
  btn.type = "button"; btn.className = "lmbtn"; btn.textContent = "Updates & disk";
  btn.title = "This lab's version, updates, and the disk its downloaded labs use";
  var where = bar.querySelector(".labtheme") || null;
  bar.insertBefore(btn, where);
  function badge(r) {
    var on = !!(r && r.ok && r.newer);
    btn.dataset.new = String(on);
    btn.textContent = on ? "Update available · " + r.latest : "Updates & disk";
  }
  try {
    var last = +localStorage.getItem("lab-update-checked") || 0, saved = JSON.parse(localStorage.getItem("lab-update") || "null");
    if (saved) badge(saved);
    if (Date.now() - last > 86400000 && localStorage.getItem("lab-update-auto") !== "off") {
      localStorage.setItem("lab-update-checked", String(Date.now()));
      post("/labs/update/check").then(function (r) { try { localStorage.setItem("lab-update", JSON.stringify(r)); } catch (e) {} badge(r); }).catch(function () {});
    }
  } catch (e) {}

  // ---- the panel ----
  btn.addEventListener("click", function () {
    var ov = document.createElement("div");
    ov.className = "lmov";
    ov.innerHTML = '<div class="lmbox" role="dialog" aria-label="Updates and disk"><h3>Updates &amp; disk</h3>' +
      '<p class="note" id="lmver">Version: …</p>' +
      '<div class="row"><button type="button" class="primary" data-a="check">Check for updates</button><button type="button" data-a="rollback">Roll back to the previous version</button></div>' +
      '<div id="lmupd"></div>' +
      '<h4>Downloaded labs</h4><p class="note">Each lab downloads its container the first time you start it, and keeps it for the next time. ' +
      'Free up disk removes the ones you aren\'t running; they download again when started.</p><div id="lmdisk" class="note">…</div>' +
      '<div class="row"><button type="button" data-a="free">Free up disk</button><button type="button" data-a="all">Download everything now (to work offline)</button></div>' +
      '<p class="note" style="margin-top:14px">Checking reads a small version file from GitHub, through a short-lived helper container: the labs themselves never reach the internet. ' +
      'An update is installed only if that file is signed with the release key.</p>' +
      '<label class="note"><input type="checkbox" id="lmauto"> Check automatically (once a day)</label>' +
      '<div class="row" style="justify-content:flex-end"><button type="button" data-a="close">Close</button></div></div>';
    document.body.appendChild(ov);
    var $ = function (s) { return ov.querySelector(s); };
    try { $("#lmauto").checked = localStorage.getItem("lab-update-auto") !== "off"; } catch (e) {}
    $("#lmauto").addEventListener("change", function () { try { localStorage.setItem("lab-update-auto", this.checked ? "on" : "off"); } catch (e) {} });
    get("/labs/update/status").then(function (s) { $("#lmver").textContent = "Version on this computer: " + (s.current || "unknown"); });
    function drawDisk() {
      get("/labs/disk").then(function (d) {
        $("#lmdisk").innerHTML = d.images && d.images.length ? (d.total_mb / 1024).toFixed(1) + " GB of lab images on this computer: " +
          d.images.map(function (i) { return esc(i.image.split("@")[0].split("/").pop()) + " (" + (i.mb / 1024).toFixed(1) + " GB)"; }).join(", ") : "No lab images yet.";
      }).catch(function () { $("#lmdisk").textContent = "Couldn't read the disk use."; });
    }
    drawDisk();
    function watchUpdate() {
      var before = null;
      var t = setInterval(function () {
        get("/labs/update/status").then(function (s) {
          if (before === null) before = s.current;
          if (s.current && s.current !== before) { clearInterval(t); $("#lmupd").innerHTML = "<p><b>Now on version " + esc(s.current) + ".</b> Reloading…</p>"; setTimeout(function () { location.reload(); }, 2000); return; }
          if (s.state === "idle") return;          // the new lab manager has just started
          $("#lmupd").innerHTML = "<pre>" + esc(s.log || s.state) + "</pre>";
          if (s.state === "done") { clearInterval(t); $("#lmupd").innerHTML += "<p><b>Done.</b> Reloading…</p>"; setTimeout(function () { location.reload(); }, 3000); }
          if (s.state === "error") clearInterval(t);
        }).catch(function () { $("#lmupd").innerHTML = "<p class=\"note\">The portal is restarting… (this page reloads when it's back)</p>";
          fetch("/labs/status").then(function () { location.reload(); }).catch(function () {}); });
      }, 3000);
    }
    ov.addEventListener("click", function (e) {
      var b = e.target.closest("[data-a]");
      if (e.target === ov || (b && b.dataset.a === "close")) { ov.remove(); return; }
      if (!b) return;
      var a = b.dataset.a, out = $("#lmupd");
      if (a === "check") {
        b.disabled = true; out.innerHTML = '<p class="note">Checking…</p>';
        post("/labs/update/check").then(function (r) {
          b.disabled = false; badge(r);
          try { localStorage.setItem("lab-update", JSON.stringify(r)); } catch (e) {}
          if (!r.ok) { out.innerHTML = "<p><b>" + esc(r.error) + "</b></p>"; return; }
          out.innerHTML = r.newer
            ? "<p><b>Version " + esc(r.latest) + " is available</b> (you have " + esc(r.current) + "). Signature checked ✓</p>" +
              (r.changes && r.changes.length ? "<ul>" + r.changes.map(function (c) { return "<li>" + esc(c) + "</li>"; }).join("") + "</ul>" : "") +
              '<p class="note">Updating stops the running labs, keeps your passwords and lab data, and reloads this page.</p><div class="row"><button type="button" class="primary" data-a="apply">Update now</button></div>'
            : "<p>You have the latest version (" + esc(r.current) + "). Signature checked ✓</p>";
        }).catch(function () { b.disabled = false; out.innerHTML = "<p>Couldn't check (is the internet reachable from this computer?).</p>"; });
      }
      if (a === "apply" || a === "rollback") {
        if (a === "rollback" && !confirm("Go back to the previous version? The running labs stop.")) return;
        b.disabled = true;
        post("/labs/update/" + (a === "apply" ? "apply" : "rollback")).then(function (r) {
          if (!r.ok) { out.innerHTML = "<p><b>" + esc(r.error) + "</b></p>"; b.disabled = false; return; }
          out.innerHTML = '<p class="note">' + esc(r.note) + "</p>"; watchUpdate();
        });
      }
      if (a === "free") { b.disabled = true; post("/labs/images/free").then(function (r) { b.disabled = false; drawDisk(); out.innerHTML = "<p>Freed " + (r.freed_mb / 1024).toFixed(1) + " GB (" + (r.removed || []).length + " images).</p>"; }); }
      if (a === "all") { b.disabled = true; post("/labs/images/all").then(function (r) { out.innerHTML = "<p>" + esc(r.note) + "</p>"; }); }
    });
  });

  // ---- Shut down (far right of the bar): stop the labs, or everything, and optionally free the disk ----
  var off = document.createElement("button");
  off.type = "button"; off.className = "lmbtn lmoff"; off.textContent = "Shut down";
  off.title = "Stop all labs, or shut the whole lab down (and free disk space)";
  bar.appendChild(off);
  css.textContent += ".lmoff{margin-left:6px;border-color:#c0392b;color:#c0392b}.lmoff:hover{background:#c0392b;color:#fff}" +
    ".lmbox label.opt{display:flex;gap:8px;align-items:flex-start;margin:8px 0;cursor:pointer}.lmbox label.opt input{margin-top:3px}" +
    ".lmbox button.danger{background:#c0392b;border-color:#c0392b;color:#fff}";
  off.addEventListener("click", function () {
    var ov = document.createElement("div");
    ov.className = "lmov";
    ov.innerHTML = '<div class="lmbox" role="dialog" aria-label="Shut down"><h3>Shut down</h3>' +
      '<label class="opt"><input type="radio" name="lmhow" value="labs" checked><span><b>Stop all labs</b><br><span class="note">Every lab container stops and is removed. The portal stays on, so you can start a lab again from this page.</span></span></label>' +
      '<label class="opt"><input type="radio" name="lmhow" value="all"><span><b>Shut down everything</b><br><span class="note">The labs, the portal, the front door and the lab manager stop. This page goes away until you start the lab again.</span></span></label>' +
      '<div id="lmfree" style="display:none;margin-left:22px">' +
      '<label class="opt"><input type="checkbox" id="lmimg"><span>Also delete the downloaded lab containers <span class="note" id="lmimgsz"></span><br><span class="note">They download again the next time you start a lab.</span></span></label>' +
      '<label class="opt"><input type="checkbox" id="lmmod"><span>Also delete the AI models <span class="note" id="lmmodsz"></span><br><span class="note" id="lmmodnote">They download again when a lab needs them.</span></span></label></div>' +
      '<div id="lmoffout"></div>' +
      '<div class="row" style="justify-content:flex-end"><button type="button" data-a="close">Cancel</button><button type="button" class="danger" data-a="go">Stop all labs</button></div></div>';
    document.body.appendChild(ov);
    var $ = function (q) { return ov.querySelector(q); };
    var go = $('[data-a="go"]');
    get("/labs/disk").then(function (d) {
      $("#lmimgsz").textContent = "(" + (d.total_mb / 1024).toFixed(1) + " GB)";
      $("#lmmodsz").textContent = "(" + ((d.models_mb || 0) / 1024).toFixed(1) + " GB)";
      if (d.mode === "setup") $("#lmmodnote").textContent = "You'll need to run sh setup.sh again to get them back.";
    }).catch(function () {});
    ov.addEventListener("change", function () {
      var all = ov.querySelector('input[name="lmhow"]:checked').value === "all";
      $("#lmfree").style.display = all ? "" : "none";
      go.textContent = all ? ($("#lmimg").checked || $("#lmmod").checked ? "Shut down and delete" : "Shut down everything") : "Stop all labs";
    });
    ov.addEventListener("click", function (e) {
      var b = e.target.closest("[data-a]");
      if (e.target === ov || (b && b.dataset.a === "close")) { ov.remove(); return; }
      if (!b || b.dataset.a !== "go") return;
      var all = ov.querySelector('input[name="lmhow"]:checked').value === "all";
      go.disabled = true;
      if (!all) {
        post("/labs/stop?lab=all").then(function (r) {
          $("#lmoffout").innerHTML = "<p>" + (r.ok ? "All labs stopped." : "Some labs didn't stop: " + esc(JSON.stringify(r).slice(0, 200))) + "</p>";
          setTimeout(function () { location.reload(); }, 1500);
        });
        return;
      }
      var q = "?images=" + ($("#lmimg").checked ? 1 : 0) + "&models=" + ($("#lmmod").checked ? 1 : 0);
      $("#lmoffout").innerHTML = '<p class="note">Shutting down…</p>';
      post("/labs/shutdown" + q).then(function (r) {
        if (!r.ok) { $("#lmoffout").innerHTML = "<p><b>" + esc(r.error) + "</b></p>"; go.disabled = false; return; }
        document.body.innerHTML = '<div style="max-width:640px;margin:80px auto;font:16px/1.6 var(--sans,system-ui,sans-serif);padding:0 20px">' +
          "<h2>The lab is shut down</h2><p>Every lab, the portal and the lab manager are stopped" +
          (r.deleted_images ? ", and " + r.deleted_images + " downloaded images are deleted" : "") + (r.deleted_models ? ", and the AI models are deleted" : "") +
          ".</p><p><b>To start it again:</b> " + esc(r.start_again) + ", then reload this page.</p>" +
          (r.notes || []).map(function (n) { return '<p style="color:#5b6678">' + esc(n) + "</p>"; }).join("") + "</div>";
      }).catch(function () { $("#lmoffout").innerHTML = "<p>Couldn't reach the lab manager.</p>"; go.disabled = false; });
    });
  });

  // ---- a lab's first start: show the download progress next to the Start button ----
  var dl = document.createElement("span");
  dl.className = "lmdl";
  var run = bar.querySelector(".labrun");
  if (run) run.parentNode.insertBefore(dl, run.nextSibling);
  var fast = false;
  function poll() {
    var cur = window.labCurrent && window.labCurrent.id;
    if (!cur) return;
    get("/labs/status").then(function (s) {
      var jobs = (s.labs || []).filter(function (x) { return x.job; });
      var mine = jobs.filter(function (x) { return x.lab === cur; })[0] || jobs[0];
      if (mine) {
        var j = mine.job;
        dl.innerHTML = j.state === "error" ? "⚠ " + esc(j.text) : esc(j.text) + ' <progress max="100" value="' + (j.pct || 0) + '"></progress>';
        fast = j.state !== "error";
      } else {
        if (fast) window.dispatchEvent(new CustomEvent("labrun", { detail: { lab: cur, action: "start" } }));
        dl.innerHTML = ""; fast = false;
      }
    }).catch(function () {});
  }
  window.addEventListener("labrun", function (e) { if (e.detail && e.detail.action === "start") { fast = true; poll(); } });
  setInterval(function () { if (fast) poll(); }, 2000);
  setInterval(poll, 20000);
  poll();
  window.labManager = { poll: poll };
})();
