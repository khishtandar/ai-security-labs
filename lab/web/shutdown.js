// shutdown.js - the "Shut down" button at the right end of the lab bar. Written for this course.
// Stop all labs (the portal stays on), or shut everything down (the portal and the lab manager too). Where the lab
// manager allows it (the public edition), it can also delete the downloaded lab containers and the AI models.
// It asks the lab manager what's possible here: GET /labs/shutdown/options. Shutting down: POST /labs/shutdown.
(function () {
  if (window.labShutdown) return;
  var bar = document.querySelector(".labbar");
  if (!bar) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var post = function (p) { return fetch(p, { method: "POST", headers: { "X-Lab-Action": "1" } }).then(function (r) { return r.json(); }); };
  var get = function (p) { return fetch(p).then(function (r) { return r.json(); }); };
  var css = document.createElement("style");
  css.textContent =
    ".lmoff{font:600 .82rem var(--sans,system-ui,sans-serif);padding:4px 10px;border-radius:7px;border:1px solid #c0392b;background:transparent;color:#c0392b;cursor:pointer;white-space:nowrap;margin-left:6px}" +
    ".lmoff:hover{background:#c0392b;color:#fff}" +
    ".lmsov{position:fixed;inset:0;background:rgba(8,12,20,.55);z-index:300;display:flex;align-items:flex-start;justify-content:center;padding:60px 16px}" +
    ".lmsbox{background:var(--panel,#fff);color:var(--ink,#141b2d);border-radius:14px;max-width:560px;width:100%;padding:18px 20px;box-shadow:0 20px 60px rgba(0,0,0,.35)}" +
    ".lmsbox h3{margin:0 0 8px}.lmsbox .note{font-size:.85rem;color:var(--mute,#5b6678)}" +
    ".lmsbox label.opt{display:flex;gap:8px;align-items:flex-start;margin:8px 0;cursor:pointer}.lmsbox label.opt input{margin-top:3px}" +
    ".lmsbox .row{display:flex;gap:8px;justify-content:flex-end;margin-top:12px}" +
    ".lmsbox button{font:600 .88rem var(--sans,system-ui,sans-serif);padding:7px 12px;border-radius:8px;border:1px solid var(--line,#d8dee7);background:var(--panel,#fff);color:inherit;cursor:pointer}" +
    ".lmsbox button.danger{background:#c0392b;border-color:#c0392b;color:#fff}";
  document.head.appendChild(css);

  var off = document.createElement("button");
  off.type = "button"; off.className = "lmoff"; off.textContent = "Shut down";
  off.title = "Stop all labs, or shut the whole lab down";
  bar.appendChild(off);
  off.addEventListener("click", function () {
    var ov = document.createElement("div");
    ov.className = "lmsov";
    ov.innerHTML = '<div class="lmsbox" role="dialog" aria-label="Shut down"><h3>Shut down</h3>' +
      '<label class="opt"><input type="radio" name="lmhow" value="labs" checked><span><b>Stop all labs</b><br><span class="note">Every lab container stops. The portal stays on, so you can start a lab again from this page.</span></span></label>' +
      '<label class="opt"><input type="radio" name="lmhow" value="all"><span><b>Shut down everything</b><br><span class="note">The labs, the portal and the lab manager stop. This page goes away until you start the lab again.</span></span></label>' +
      '<div id="lmfree" style="display:none;margin-left:22px">' +
      '<label class="opt"><input type="checkbox" id="lmimg"><span>Also delete the downloaded lab containers <span class="note" id="lmimgsz"></span><br><span class="note">They download again the next time you start a lab.</span></span></label>' +
      '<label class="opt"><input type="checkbox" id="lmmod"><span>Also delete the AI models <span class="note" id="lmmodsz"></span><br><span class="note">They download again when a lab needs them.</span></span></label></div>' +
      '<p class="note" id="lmagain"></p><div id="lmoffout"></div>' +
      '<div class="row"><button type="button" data-a="close">Cancel</button><button type="button" class="danger" data-a="go">Stop all labs</button></div></div>';
    document.body.appendChild(ov);
    var $ = function (q) { return ov.querySelector(q); };
    var go = $('[data-a="go"]'), canDelete = false;
    get("/labs/shutdown/options").then(function (o) {
      canDelete = !!o.can_delete;
      if (o.start_again) $("#lmagain").textContent = "To start it again after a shut down: " + o.start_again;
      if (canDelete) get("/labs/disk").then(function (d) {
        $("#lmimgsz").textContent = "(" + (d.total_mb / 1024).toFixed(1) + " GB)";
        $("#lmmodsz").textContent = "(" + ((d.models_mb || 0) / 1024).toFixed(1) + " GB)";
      }).catch(function () {});
    }).catch(function () {});
    ov.addEventListener("change", function () {
      var all = ov.querySelector('input[name="lmhow"]:checked').value === "all";
      $("#lmfree").style.display = all && canDelete ? "" : "none";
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
      var q = canDelete ? "?images=" + ($("#lmimg").checked ? 1 : 0) + "&models=" + ($("#lmmod").checked ? 1 : 0) : "";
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
  window.labShutdown = true;
})();
