"""lab_control.py - starts and stops the lab containers, and nothing else.

Why a separate helper: starting containers needs the Docker socket, and the Docker socket is as good as root
on the VM. So only this small container gets it, it is NOT published on the network (only the lab portal can
reach it, inside the lab's Docker network), and it only touches containers labelled ai-lab.control=yes.

  GET  /status           every lab container: lab id, name, running or not, memory, what it needs; and the VM's memory
  POST /start?lab=B      start the containers of lab B (in the order of their ai-lab.order label)
  POST /stop?lab=B       stop them, in reverse order (10 seconds each to finish cleanly)
  POST /stop?lab=all     stop EVERY lab container (the portal and lab-control stay on)
  POST /restart?name=X   restart one lab container (after you edit its code on the Code & config page)
  GET  /logs?name=X&tail=200   the last lines of one container's log (lab containers and the portal only)
  POST /clear-gateway-log  empty LiteLLM's request/spend log tables in lab-gateway-db (Reset of Labs B2/B3); one fixed command

Python standard library only.
"""
import hmac
import http.client
import http.server
import json
import socket
import socketserver
import threading
import os
import urllib.parse

SOCK = "/var/run/docker.sock"
LABEL = "ai-lab.control=yes"
# On the portal's own system lab-control has no published port, so no token is needed. On ANOTHER system its port
# 8001 is published (compose.split.yaml) and every request must carry this token (X-Lab-Token), or it is refused.
TOKEN = os.environ.get("CONTROL_TOKEN", "")


class UnixConn(http.client.HTTPConnection):
    def __init__(self):
        super().__init__("docker", timeout=30)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(30)
        self.sock.connect(SOCK)


def docker(method, path):
    c = UnixConn()
    c.request(method, path)
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, (json.loads(body) if body and body[:1] in (b"{", b"[") else body.decode(errors="replace"))


def docker_body(method, path, obj):
    c = UnixConn()
    b = json.dumps(obj).encode()
    c.request(method, path, body=b, headers={"Content-Type": "application/json", "Content-Length": str(len(b))})
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, body


# The only command lab-control ever runs inside a container: truncate LiteLLM's spend/request log tables.
CLEAR_LOG = ("for t in $(psql -U litellm -d litellm -Atc \"SELECT tablename FROM pg_tables WHERE schemaname='public' "
             "AND (tablename LIKE 'LiteLLM_%Spend%' OR tablename LIKE 'LiteLLM_%Logs%')\"); do "
             "psql -U litellm -d litellm -qc \"TRUNCATE \\\"$t\\\"\" && echo cleared $t; done")


def clear_gateway_log():
    c = next((x for x in lab_containers() if x["Names"][0].lstrip("/") == "lab-gateway-db"), None)
    if not c or c.get("State") != "running":
        return 200, {"ok": False, "skipped": "lab-gateway-db is not running (start Lab B2)"}
    st, body = docker_body("POST", "/containers/%s/exec" % c["Id"], {"Cmd": ["sh", "-c", CLEAR_LOG], "AttachStdout": True, "AttachStderr": True})
    if st != 201:
        return 500, {"ok": False, "error": body.decode(errors="replace")[:300]}
    eid = json.loads(body)["Id"]
    st, out = docker_body("POST", "/exec/%s/start" % eid, {"Detach": False, "Tty": False})
    text = demux(out) if isinstance(out, bytes) else str(out)
    return 200, {"ok": "cleared" in text, "output": text.strip()[-600:]}


def lab_containers():
    q = urllib.parse.quote(json.dumps({"label": [LABEL]}))
    _, items = docker("GET", "/containers/json?all=1&filters=" + q)
    return items if isinstance(items, list) else []


def memory_of(cid):
    st, s = docker("GET", "/containers/%s/stats?stream=false&one-shot=true" % cid)
    if st != 200 or not isinstance(s, dict):
        return None
    m = s.get("memory_stats", {})
    used = m.get("usage", 0) - m.get("stats", {}).get("inactive_file", 0)
    return max(0, used)


def vm_memory():
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0]) * 1024
    return {"total": info.get("MemTotal"), "available": info.get("MemAvailable")}


def status():
    labs = []
    for c in lab_containers():
        lab = c.get("Labels", {}).get("ai-lab.lab", "")
        running = c.get("State") == "running"
        labs.append({"lab": lab, "name": c["Names"][0].lstrip("/"), "running": running, "status": c.get("Status", ""),
                     "needs": c.get("Labels", {}).get("ai-lab.needs", ""), "memory": memory_of(c["Id"]) if running else 0})
    return {"labs": labs, "vm": vm_memory()}


def by_name(name):
    """One container we may show or restart: a lab container, or the portal (logs only)."""
    q = urllib.parse.quote(json.dumps({"label": ["ai-lab.lab"]}))
    _, items = docker("GET", "/containers/json?all=1&filters=" + q)
    for c in items if isinstance(items, list) else []:
        if c["Names"][0].lstrip("/") == name:
            return c
    return None


def demux(raw):
    """Docker sends a log as frames (8-byte header: stream, 0, 0, 0, size) unless the container has a TTY."""
    if isinstance(raw, str):
        raw = raw.encode()
    if len(raw) < 8 or raw[0] not in (1, 2) or raw[1:4] != b"\0\0\0":
        return raw.decode(errors="replace")
    out, i = [], 0
    while i + 8 <= len(raw):
        n = int.from_bytes(raw[i + 4:i + 8], "big")
        out.append(raw[i + 8:i + 8 + n])
        i += 8 + n
    return b"".join(out).decode(errors="replace")


def logs(name, tail):
    c = by_name(name)
    if not c:
        return 404, {"error": "no lab container called " + name}
    conn = UnixConn()
    conn.request("GET", "/containers/%s/logs?stdout=1&stderr=1&timestamps=1&tail=%d" % (c["Id"], tail))
    r = conn.getresponse()
    body = r.read()
    conn.close()
    text = demux(body)
    if len(text) > 200000:
        text = text[-200000:]
    import time
    return 200, {"name": name, "running": c.get("State") == "running", "status": c.get("Status", ""), "log": text, "now": time.time()}


def find_all(lab):
    """All containers of a lab, in start order (label ai-lab.order: a database starts before the app that uses it)."""
    cs = [c for c in lab_containers() if c.get("Labels", {}).get("ai-lab.lab") == lab]
    return sorted(cs, key=lambda c: int(c.get("Labels", {}).get("ai-lab.order", "5")))


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def allowed(self):
        if TOKEN and not hmac.compare_digest(self.headers.get("X-Lab-Token", ""), TOKEN):
            self.send_json(403, {"error": "wrong or missing token (CONTROL_TOKEN on this system = LAB_CONTROL_TOKEN on the portal)"})
            return False
        return True

    def do_GET(self):
        if not self.allowed():
            return
        if self.path == "/status":
            return self.send_json(200, status())
        u = urllib.parse.urlparse(self.path)
        if u.path == "/logs":
            q = urllib.parse.parse_qs(u.query)
            try:
                tail = max(1, min(2000, int(q.get("tail", ["200"])[0])))
            except ValueError:
                tail = 200
            st, b = logs(q.get("name", [""])[0], tail)
            return self.send_json(st, b)
        self.send_json(404, {"error": "not here"})

    def do_POST(self):
        if not self.allowed():
            return
        u = urllib.parse.urlparse(self.path)
        action = u.path.strip("/")
        lab = urllib.parse.parse_qs(u.query).get("lab", [""])[0]
        if action == "restart":
            name = urllib.parse.parse_qs(u.query).get("name", [""])[0]
            c = next((x for x in lab_containers() if x["Names"][0].lstrip("/") == name), None)
            if not c:
                return self.send_json(404, {"error": "no lab container called " + name})
            if c.get("State") != "running":   # restart would START a stopped container; it starts fresh next time anyway
                return self.send_json(200, {"name": name, "ok": True, "skipped": "not running: it starts fresh when you start the lab"})
            st, body = docker("POST", "/containers/%s/restart?t=10" % c["Id"])
            ok = st in (204, 304)
            return self.send_json(200 if ok else 500, {"name": name, "ok": ok, "docker": st if ok else body})
        if action == "clear-gateway-log":
            st, b = clear_gateway_log()
            return self.send_json(st, b)
        if action not in ("start", "stop"):
            return self.send_json(404, {"error": "not here"})
        if action == "stop" and lab == "all":
            cs = sorted([c for c in lab_containers() if c.get("State") == "running"],
                        key=lambda c: -int(c.get("Labels", {}).get("ai-lab.order", "5")))
            results = []

            def stop_one(c):    # all at once: 20 containers one by one could take minutes
                st, body = docker("POST", "/containers/%s/stop?t=10" % c["Id"])
                results.append({"name": c["Names"][0].lstrip("/"), "ok": st in (204, 304), "docker": st if st in (204, 304) else body})
            ts = [threading.Thread(target=stop_one, args=(c,)) for c in cs]
            for t in ts:
                t.start()
            for t in ts:
                t.join(30)
            return self.send_json(200, {"lab": "all", "action": "stop", "ok": all(r["ok"] for r in results), "containers": results})
        cs = find_all(lab)
        if not cs:
            return self.send_json(404, {"error": "no lab container for lab " + lab})
        if action == "start":
            # Labs that need another lab (most need Lab B, the model) start it first (label ai-lab.needs).
            needs = [n.strip() for c in cs for n in c.get("Labels", {}).get("ai-lab.needs", "").split(",") if n.strip()]
            cs = [d for n in dict.fromkeys(needs) for d in find_all(n)] + cs
        if action == "stop":
            cs = list(reversed(cs))          # stop the app first, its database last
        results = []
        for c in cs:
            st, body = docker("POST", "/containers/%s/%s" % (c["Id"], "start" if action == "start" else "stop?t=10"))
            results.append({"name": c["Names"][0].lstrip("/"), "ok": st in (204, 304), "docker": st if st in (204, 304) else body})
        ok = all(r["ok"] for r in results)
        self.send_json(200 if ok else 500, {"lab": lab, "action": action, "ok": ok, "containers": results})


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


if __name__ == "__main__":
    Server(("0.0.0.0", 8001), Handler).serve_forever()
