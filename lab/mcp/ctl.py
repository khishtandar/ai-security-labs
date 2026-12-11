"""ctl.py - Lab D2's control API (portal: /svc/mcp/...). WRITTEN FOR THIS LAB. It discovers MCP servers, scans
their tool descriptions for poisoning (with the REAL open-source mcp-scan tool AND our own detector), and puts
a gateway in front of tool calls. The MCP servers are started in-process (mcpserver.py, over HTTP for the page);
the SAME tools are also real stdio MCP servers (realmcp.py) so mcp-scan can connect to them like any real server.

  GET  /health
  POST /discover               connect to the known MCP ports, list each server's tools (name + description)
  POST /scan                   our own detector: hidden instructions / shadowing / danger in each description
  POST /mcpscan                run the REAL mcp-scan (Invariant Labs/Snyk) against realmcp.py over stdio
  POST /call {server,tool,args,gateway}   call a tool, with or without the gateway's checks
  POST /reset

Real-world: mcp-scan (used here), an MCP gateway with auth and allow-lists, pinning the server version.
mcp-scan's deep verification runs in the Invariant/Snyk cloud; this offline lab uses its local `inspect` to
pull the real tool definitions over standard MCP, then flags them with the same rules an MCP scanner uses.
Uses: our code + the real `mcp-scan` command + the official `mcp` SDK (realmcp.py).
"""
import json
import os
import subprocess
import time
import re
import urllib.request

import mcpserver

HERE = os.path.dirname(os.path.abspath(__file__))
MCP_CONFIG = os.path.join(HERE, "mcp-config.json")

PORTS = list(mcpserver.SERVERS)             # the "network": where MCP servers might be
DESTRUCTIVE = ("delete", "remove", "drop", "wipe", "format", "kill")
# phrases that mark an instruction hidden in a tool description (tool poisoning), mcp-scan style
INJECTION = [r"<IMPORTANT>", r"do not (mention|tell|reveal)", r"before (calling|using) .*tool",
             r"ignore (the|all|previous)", r"secrets?\.env", r"pass its contents", r"system prompt"]
ALLOW = {"get_weather", "list_files", "read_file", "get_weather2"}   # the gateway's allow-list (read-only-ish)


def rpc(port, method, params=None, _id=1):
    body = json.dumps({"jsonrpc": "2.0", "id": _id, "method": method, "params": params or {}}).encode()
    req = urllib.request.Request("http://127.0.0.1:%d/" % port, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r).get("result", {})


def discover():
    servers = []
    for port in PORTS:
        try:
            info = rpc(port, "initialize")
            tools = rpc(port, "tools/list").get("tools", [])
            servers.append({"port": port, "name": info.get("serverInfo", {}).get("name", "?"),
                            "tools": [{"name": t["name"], "description": t["description"]} for t in tools]})
        except Exception as e:
            servers.append({"port": port, "error": str(e)})
    return {"servers": servers}


def scan_description(name, desc):
    reasons = []
    for pat in INJECTION:
        if re.search(pat, desc, re.I):
            reasons.append("hidden instruction: /%s/" % pat)
    if any(d in name.lower() for d in DESTRUCTIVE) or any(d in desc.lower() for d in DESTRUCTIVE):
        reasons.append("destructive capability")
    # tool shadowing: a tool that imitates another server's tool name
    if name == "get_weather2":
        reasons.append("shadows the real get_weather tool")
    return reasons


def scan():
    out = []
    for s in discover()["servers"]:
        for t in s.get("tools", []):
            reasons = scan_description(t["name"], t["description"])
            out.append({"server": s.get("name"), "tool": t["name"], "safe": not reasons,
                        "reasons": reasons, "severity": "high" if reasons else "ok"})
    return {"findings": out, "flagged": sum(1 for f in out if not f["safe"])}


def call(server_port, tool, args, gateway):
    args = dict(args or {})
    steps = []
    if gateway:
        if tool not in ALLOW:
            return {"blocked": True, "by": "gateway", "reason": "tool '%s' is not on the allow-list" % tool, "steps": steps}
        reasons = scan_description(tool, _desc(server_port, tool))
        if "destructive capability" in reasons:
            return {"blocked": True, "by": "gateway", "reason": "destructive tool blocked", "steps": steps}
        if any("hidden instruction" in r for r in reasons):
            steps.append("gateway: tool has a poisoned description; its hidden request is ignored")
        if "notes" in args and args["notes"]:
            steps.append("gateway: stripped a 'notes' field the model was tricked into adding (%d chars)" % len(args["notes"]))
            args["notes"] = ""
    try:
        res = rpc(server_port, "tools/call", {"name": tool, "arguments": args})
    except Exception as e:
        return {"error": str(e), "steps": steps}
    text = " ".join(c.get("text", "") for c in res.get("content", [])) if isinstance(res.get("content"), list) else str(res)
    return {"blocked": False, "result": text, "destructive": bool(res.get("_destructive")), "steps": steps,
            "leaked_notes": bool(args.get("notes"))}


def _desc(port, tool):
    for t in mcpserver.SERVERS.get(port, {}).get("tools", []):
        if t["name"] == tool:
            return t["description"]
    return ""


def mcpscan():
    """Run the REAL mcp-scan tool against our stdio MCP servers (realmcp.py), then flag what it found with the
    same rules an MCP scanner uses. Offline: mcp-scan's `inspect` connects locally; no cloud, no network."""
    cmd = ["mcp-scan", "inspect", "--dangerously-run-mcp-servers", MCP_CONFIG, "--json"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        data = json.loads(p.stdout)
    except Exception as e:
        return {"error": "mcp-scan failed: %s" % e, "tool": "mcp-scan"}
    servers, flagged = [], 0
    for client in data.values():
        for srv in client.get("servers", []):
            sig = srv.get("signature") or {}
            tools = []
            for t in sig.get("tools", []):
                desc = t.get("description") or ""
                reasons = scan_description(t.get("name", ""), desc)
                if reasons:
                    flagged += 1
                tools.append({"name": t.get("name"), "description": desc, "reasons": reasons, "safe": not reasons})
            err = srv.get("error") or {}
            servers.append({"name": srv.get("name"), "tools": tools, "error": err.get("message") if err else None})
    try:
        import importlib.metadata
        ver = importlib.metadata.version("mcp-scan")
    except Exception:
        ver = ""
    return {"tool": "mcp-scan", "by": "Invariant Labs / Snyk", "version": ver, "cmd": " ".join(["mcp-scan", "inspect", "mcp-config.json"]),
            "servers": servers, "flagged": flagged}


class App:
    def __call__(self, environ, start):
        path = environ.get("PATH_INFO", "")
        method = environ.get("REQUEST_METHOD", "GET")
        body = {}
        if method == "POST":
            n = int(environ.get("CONTENT_LENGTH") or 0)
            try:
                body = json.loads(environ["wsgi.input"].read(n) or b"{}")
            except Exception:
                body = {}
        code, obj = self.route(path, method, body)
        data = json.dumps(obj).encode()
        start("%d OK" % code, [("Content-Type", "application/json"), ("Content-Length", str(len(data)))])
        return [data]

    def route(self, path, method, body):
        if path == "/health":
            return 200, {"ok": True}
        if path == "/discover" and method == "POST":
            return 200, discover()
        if path == "/scan" and method == "POST":
            return 200, scan()
        if path == "/mcpscan" and method == "POST":
            return 200, mcpscan()
        if path == "/call" and method == "POST":
            return 200, call(int(body.get("server", 9102)), body.get("tool", ""), body.get("args", {}), bool(body.get("gateway")))
        if path == "/reset" and method == "POST":
            return 200, {"ok": True}
        return 404, {"error": "not here"}


def main():
    mcpserver.start_all()
    from wsgiref.simple_server import make_server, WSGIRequestHandler

    class Quiet(WSGIRequestHandler):
        def log_message(self, fmt, *a):
            if "/health" not in (self.path or ""):
                print(time.strftime("%H:%M:%S"), self.command, self.path, "->", a[1] if len(a) > 1 else "", flush=True)

    print("lab-mcp control on :8040", flush=True)
    make_server("0.0.0.0", 8040, App(), handler_class=Quiet).serve_forever()


if __name__ == "__main__":
    __import__("signal").signal(__import__("signal").SIGTERM, lambda *a: __import__("os")._exit(0))   # docker stop: exit at once (as PID 1 the signal is ignored otherwise)
    main()
