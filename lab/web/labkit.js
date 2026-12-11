// labkit.js: small helpers shared by the lab pages of Labs C to I.
//   kit.get(path) / kit.post(path, body)   talk to the lab service through the portal (/svc/<name>/...)
//   kit.steps(n, onShow)                   the step buttons, Back / Next, #stepN in the address
//   kit.watch(name, el, onReady)           "is this lab running?" line; tells you to press Start if not
(function () {
  window.LAB_HASH0 = location.hash;   // the address as opened (#tour), before kit.steps writes #stepN (tour.js reads it)
  var $ = function (s) { return document.querySelector(s); };
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  function get(path) { return fetch(path).then(function (r) { return r.json(); }); }
  function post(path, body) {
    return fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Lab-Action": "1" }, body: JSON.stringify(body || {}) })
      .then(function (r) { return r.json(); });
  }
  function steps(n, onShow) {
    var step = 1;
    function go(k) {
      step = Math.max(1, Math.min(n, k));
      document.querySelectorAll("[data-panel]").forEach(function (p) { p.hidden = +p.dataset.panel !== step; });
      document.querySelectorAll(".steps [data-step]").forEach(function (b) { if (+b.dataset.step === step) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current"); });
      $("#prev").disabled = step === 1; $("#next").disabled = step === n;
      try { history.replaceState(null, "", "#step" + step); } catch (e) {}
      if (onShow) onShow(step);
    }
    document.querySelector(".steps").addEventListener("click", function (e) { var b = e.target.closest("[data-step]"); if (b) go(+b.dataset.step); });
    $("#prev").addEventListener("click", function () { go(step - 1); });
    $("#next").addEventListener("click", function () { go(step + 1); });
    go(+((location.hash.match(/step(\d)/) || [])[1] || 1));
  }
  function watch(name, el, onReady, labId) {
    function check() {
      get("/svc/" + name + "/health").then(function (h) {
        if (h && h.ok) { el.classList.remove("err"); el.textContent = "Lab service: running."; if (onReady) onReady(); }
        else throw new Error("down");
      }).catch(function () {
        el.classList.add("err");
        el.textContent = "This lab's container isn't running. Press Start Lab " + labId + " in the bar at the top (Lab B, the model, must run too).";
        setTimeout(check, 8000);
      });
    }
    check();
    window.addEventListener("labrun", function () { setTimeout(check, 3000); });
  }
  // A button that shows "working…" while its job runs.
  function busy(btn, job) {
    var t = btn.textContent;
    btn.disabled = true; btn.textContent = "Working…";
    return Promise.resolve().then(job).finally(function () { btn.disabled = false; btn.textContent = t; });
  }
  window.kit = { $: $, esc: esc, get: get, post: post, steps: steps, watch: watch, busy: busy };
})();
