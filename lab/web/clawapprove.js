// clawapprove.js - an "Approve this browser" button next to every link to OpenClaw (port 18789). Written for this course.
// OpenClaw asks the computer running it to approve each new browser once. The button asks the lab manager to approve
// the waiting login that comes from YOUR computer's address only (POST /labs/openclaw-approve); others stay waiting.
(function () {
  if (window.labClawApprove) return;
  window.labClawApprove = true;
  var css = document.createElement("style");
  css.textContent = ".claw-approve{font:600 .8rem var(--sans,system-ui,sans-serif);padding:2px 9px;margin-left:6px;border-radius:7px;" +
    "border:1px solid var(--accent,#0e8378);background:transparent;color:var(--accent,#0e8378);cursor:pointer;vertical-align:middle}" +
    ".claw-approve:hover{background:var(--accent,#0e8378);color:#fff}.claw-msg{display:block;font-size:.82rem;margin-top:4px;color:var(--mute,#5b6678)}";
  document.head.appendChild(css);
  function add(a) {
    if (a.dataset.clawDone) return;
    a.dataset.clawDone = "1";
    var b = document.createElement("button");
    b.type = "button"; b.className = "claw-approve"; b.textContent = "Approve this browser";
    b.title = "After you press Connect in OpenClaw and it says it's waiting for approval: approve it from here";
    a.insertAdjacentElement("afterend", b);
  }
  function scan() { [].forEach.call(document.querySelectorAll('a[href*=":18789"]'), add); }
  document.addEventListener("click", function (e) {
    var b = e.target.closest(".claw-approve");
    if (!b) return;
    var m = b.nextElementSibling && b.nextElementSibling.classList.contains("claw-msg") ? b.nextElementSibling : null;
    if (!m) { m = document.createElement("span"); m.className = "claw-msg"; b.insertAdjacentElement("afterend", m); }
    b.disabled = true; m.textContent = "Approving…";
    fetch("/labs/openclaw-approve", { method: "POST", headers: { "X-Lab-Action": "1" } }).then(function (r) { return r.json(); }).then(function (d) {
      b.disabled = false;
      if (d.ok) m.textContent = "✓ Approved. Go back to the OpenClaw tab: it connects by itself (or press Connect).";
      else if (d.error) m.textContent = "⚠ " + d.error;
      else m.textContent = "No login from your computer is waiting. Open OpenClaw, paste the token in Gateway token, press Connect, then press this again.";
    }).catch(function () { b.disabled = false; m.textContent = "⚠ Couldn't reach the lab."; });
  });
  scan();
  new MutationObserver(scan).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["href"] });
})();
