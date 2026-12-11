"""ctl.py - Lab G's control API (the portal reaches it at /svc/proxy/...). It supervises the real inline
proxy and the lab origin, and lets the page drive them:

  GET  /health                 is everything up?
  GET  /domains                the AI-domain list + which is sanctioned (step 1)
  GET  /log                    every request the proxy has seen (shadow-AI discovery + DLP decisions)
  POST /reset                  clear the log and what the origin received
  POST /policy  {policy,dlp,tenant_control,block_shadow}   set the gateway policy
  POST /send    {dest,prompt,account,login}                send ONE real HTTPS request through the proxy

A /send makes a genuine TLS request (requests) to the chosen AI host, through the real mitmproxy, trusting
the lab CA. The proxy decrypts it, runs the addon, and forwards the cleaned request to origin.py. We then
return: what the client sent, what the proxy did (from the flow log), and what actually reached the origin.
"""
import json
import os
import subprocess
import time
import urllib.parse

import requests

import origin

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.environ.get("LAB_PROXY_STATE", "/tmp/proxy_state.json")
FLOWS = os.environ.get("LAB_PROXY_FLOWS", "/tmp/proxy_flows.jsonl")
ORIGIN_PORT = int(os.environ.get("LAB_ORIGIN_PORT", "9443"))
PROXY = "http://127.0.0.1:8083"
CA = os.path.expanduser("~/.mitmproxy/mitmproxy-ca-cert.pem")
DEFAULT = {"policy": "redact", "dlp": True, "tenant_control": True, "block_shadow": False}

import aidomains   # noqa: E402  (after path is known)


def save_state(s):
    with open(STATE, "w") as f:
        json.dump(s, f)


def load_state():
    try:
        with open(STATE) as f:
            return {**DEFAULT, **json.load(f)}
    except Exception:
        return dict(DEFAULT)


def read_flows():
    out = []
    try:
        with open(FLOWS) as f:
            for line in f:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
    except Exception:
        pass
    return out


def start_proxy():
    env = dict(os.environ, LAB_PROXY_STATE=STATE, LAB_PROXY_FLOWS=FLOWS, LAB_ORIGIN_PORT=str(ORIGIN_PORT))
    # connection_strategy=lazy: do NOT open the upstream connection until the addon has run and rewritten
    # the destination to our local origin. So the proxy never reaches the real internet, and made-up
    # hostnames (examplecorp-ai.example) work. The cert shown to the client is made from the SNI, no upstream needed.
    p = subprocess.Popen(["mitmdump", "-q", "--listen-host", "127.0.0.1", "-p", "8083", "--ssl-insecure",
                          "--set", "connection_strategy=lazy", "-s", os.path.join(HERE, "addon.py")],
                         cwd=HERE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if os.path.exists(CA):
            break
        time.sleep(0.5)
    return p


def send(req):
    """One real request through the proxy. req: {dest, prompt, account, login}."""
    dest = (req.get("dest") or "api.openai.com").strip().lower()
    prompt = str(req.get("prompt") or "")
    account = str(req.get("account") or "")
    login = bool(req.get("login"))
    lab_id = "lab-%d" % int(time.time() * 1000)
    path = "/login" if login else "/v1/chat"
    url = "https://%s%s" % (dest, path)
    headers = {"X-Lab-Id": lab_id, "X-Lab-Account": account, "Content-Type": "application/json"}
    body = json.dumps({"account": account}) if login else prompt
    before = len(origin.RECEIVED)
    client = {"url": url, "account": account, "sent_chars": len(body), "body": body[:2000]}
    try:
        r = requests.post(url, data=body.encode(), headers=headers, proxies={"https": PROXY, "http": PROXY},
                          verify=CA, timeout=30)
        client["status"] = r.status_code
        try:
            client["response"] = r.json()
        except Exception:
            client["response"] = {"text": r.text[:500]}
    except Exception as e:
        client["status"] = 0
        client["response"] = {"error": str(e)}
    # the proxy's own record of this request
    flow = next((f for f in reversed(read_flows()) if f.get("id") == lab_id), None)
    # what actually reached the origin (empty if blocked)
    reached = origin.RECEIVED[before:]
    return {"client": client, "flow": flow, "reached_origin": reached,
            "blocked": bool(flow and flow.get("verdict", {}).get("action") == "block")}


class App:
    def __call__(self, environ, start):
        path = environ.get("PATH_INFO", "")
        method = environ.get("REQUEST_METHOD", "GET")
        if method == "POST":
            n = int(environ.get("CONTENT_LENGTH") or 0)
            try:
                body = json.loads(environ["wsgi.input"].read(n) or b"{}")
            except Exception:
                body = {}
        else:
            body = {}
        code, obj = self.route(path, method, body)
        data = json.dumps(obj).encode()
        start("%d OK" % code, [("Content-Type", "application/json"), ("Content-Length", str(len(data)))])
        return [data]

    def route(self, path, method, body):
        if path == "/health":
            return 200, {"ok": os.path.exists(CA)}
        if path == "/domains":
            return 200, {"domains": [{"suffix": k, "name": v[0], "category": v[1], "sanctioned": k == aidomains.SANCTIONED}
                                     for k, v in sorted(aidomains.AI_DOMAINS.items())], "sanctioned": aidomains.SANCTIONED}
        if path == "/log":
            return 200, {"flows": read_flows()[-60:], "policy": load_state()}
        if path == "/policy" and method == "POST":
            s = load_state()
            for k in ("policy", "dlp", "tenant_control", "block_shadow"):
                if k in body:
                    s[k] = body[k]
            if s["policy"] not in ("allow", "redact", "block"):
                s["policy"] = "redact"
            save_state(s)
            return 200, {"ok": True, "policy": s}
        if path == "/reset" and method == "POST":
            open(FLOWS, "w").close()
            origin.RECEIVED.clear()
            save_state(dict(DEFAULT))   # policy back to the default (redact, dlp on, tenant on, shadow block off)
            return 200, {"ok": True}
        if path == "/send" and method == "POST":
            return 200, send(body)
        return 404, {"error": "not here"}


def main():
    if not os.path.exists(STATE):
        save_state(DEFAULT)
    open(FLOWS, "a").close()
    origin.start(ORIGIN_PORT)
    start_proxy()
    from wsgiref.simple_server import make_server, WSGIRequestHandler

    class Quiet(WSGIRequestHandler):
        def log_message(self, fmt, *a):
            if "/health" not in (self.path or ""):
                print(time.strftime("%H:%M:%S"), self.command, self.path, "->", a[1] if len(a) > 1 else "", flush=True)

    print("lab-proxy control on :8020, proxy on :8083, origin on :%d" % ORIGIN_PORT, flush=True)
    make_server("0.0.0.0", 8020, App(), handler_class=Quiet).serve_forever()


if __name__ == "__main__":
    __import__("signal").signal(__import__("signal").SIGTERM, lambda *a: __import__("os")._exit(0))   # docker stop: exit at once (as PID 1 the signal is ignored otherwise)
    main()
