"""addon.py - the mitmproxy addon: the actual inline work a SASE / secure web gateway does on AI traffic.

mitmproxy terminates the client's TLS with its own CA (that's why the client must trust the lab CA - the
same "TLS inspection" a real gateway needs), hands us the DECRYPTED request, and we:
  1. classify the destination (shadow-AI discovery)            -> aidomains.py
  2. scan the body for sensitive data and apply the policy     -> dlp.py
  3. for logins, enforce tenant control (company account only)
  4. record every request to a shared file, so the control API (ctl.py) and the page can show it
Then the (possibly redacted) request goes on to the lab origin; a blocked one never leaves.

Settings come from a small JSON file the control API writes (policy, whether DLP/tenant control are on).
"""
import json
import os
import time

from mitmproxy import http

import aidomains
import dlp

STATE = os.environ.get("LAB_PROXY_STATE", "/tmp/proxy_state.json")
FLOWS = os.environ.get("LAB_PROXY_FLOWS", "/tmp/proxy_flows.jsonl")
ORIGIN_PORT = int(os.environ.get("LAB_ORIGIN_PORT", "9443"))
SANCTIONED_TENANT = "examplecorp"
PERSONAL_HINTS = ("outlook", "gmail", "hotmail", "yahoo", "proton", "icloud")


def settings():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {"policy": "redact", "dlp": True, "tenant_control": True, "block_shadow": False}


def record(entry):
    entry["time"] = time.strftime("%H:%M:%S")
    try:
        with open(FLOWS, "a") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass


def request(flow: http.HTTPFlow):
    s = settings()
    host = flow.request.pretty_host
    cls = aidomains.classify(host)
    body = flow.request.get_text() or ""
    lab_id = flow.request.headers.get("X-Lab-Id", "")
    account = flow.request.headers.get("X-Lab-Account", "")
    entry = {"id": lab_id, "host": host, "path": flow.request.path, "ai": cls["ai"], "name": cls["name"],
             "category": cls["category"], "sanctioned": cls["sanctioned"], "account": account, "actions": []}

    # --- tenant control on login requests ---
    if flow.request.path.endswith("/login") and s.get("tenant_control", True):
        dom = account.split("@")[-1].lower()
        personal = any(h in dom for h in PERSONAL_HINTS)
        if personal:
            entry["actions"].append("blocked: personal account")
            entry["verdict"] = {"action": "block", "note": "Personal account (%s) blocked by tenant control." % dom}
            record(entry)
            flow.response = http.Response.make(403, json.dumps({"blocked": "personal account", "account": account}),
                                               {"Content-Type": "application/json"})
            return
        flow.request.headers["Restrict-Access-To-Tenants"] = SANCTIONED_TENANT
        entry["actions"].append("tenant header added: " + SANCTIONED_TENANT)

    # --- shadow-AI block (optional) ---
    if cls["ai"] and not cls["sanctioned"] and s.get("block_shadow", False):
        entry["actions"].append("blocked: shadow AI")
        entry["verdict"] = {"action": "block", "note": "%s is not the approved AI service (shadow AI)." % cls["name"]}
        record(entry)
        flow.response = http.Response.make(403, json.dumps({"blocked": "shadow AI", "service": cls["name"]}),
                                           {"Content-Type": "application/json"})
        return

    # --- DLP on the body ---
    if body and s.get("dlp", True) and flow.request.method == "POST":
        verdict = dlp.apply_policy(body, s.get("policy", "redact"))
        entry["verdict"] = {k: verdict[k] for k in ("action", "note", "count", "types")}
        entry["actions"].append("dlp: " + verdict["action"] + " (%d found)" % verdict["count"])
        if verdict["action"] == "block":
            record(entry)
            flow.response = http.Response.make(403, json.dumps({"blocked": "DLP", "found": verdict["types"]}),
                                               {"Content-Type": "application/json"})
            return
        if verdict["action"] == "redact":
            flow.request.set_text(verdict["body"])

    record(entry)
    # send it to the lab origin instead of the real internet; keep the original host for the page to show
    flow.request.headers["X-Orig-Host"] = host
    flow.request.host = "127.0.0.1"
    flow.request.port = ORIGIN_PORT
