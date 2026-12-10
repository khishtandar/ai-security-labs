"""lab_control.py - the lab manager of AI Security Labs: starts, stops, downloads and updates the labs. Written for this course.

Why a separate helper: it needs the Docker socket, and the Docker socket is as good as admin rights on this computer.
So only this small container gets it, it has no published port (only the portal reaches it, on the lab's closed
network), and it only does a fixed list of things, all described in compose.json (made by setup.sh from compose.yaml):

  GET  /status                every lab container: lab, name, running or not, downloaded or not, memory
  POST /start?lab=B           start lab B (and the labs it needs). A container that doesn't exist yet is CREATED from
                              compose.json; an image that isn't on this computer is DOWNLOADED first (progress in /status)
  POST /stop?lab=B            stop lab B and REMOVE its containers (their data lives in volumes, so nothing is lost)
  POST /stop?lab=all          the same for every lab (the portal, this manager and the front door stay on)
  POST /restart?name=X        restart one running lab container (after editing its code on the Code & config page)
  GET  /logs?name=X&tail=200  the last lines of one container's log
  GET  /disk                  which lab images are downloaded and how big
  POST /images/free           remove the images of labs that aren't running (they download again when started)
  POST /images/all            download every lab image now (to work offline later)
  POST /update/check          is there a newer version? (reads the signed version file; see below)
  POST /update/apply          install it        POST /update/rollback   go back to the previous version
  GET  /update/status         what the update is doing
  POST /clear-gateway-log     empty LiteLLM's request log tables (Reset of Labs 3.2/3.3)

Images come only from compose.json, pinned by digest (name@sha256:...), so a changed image on Docker Hub is refused.
Updates: the version file (versions.json) must carry a valid Ed25519 signature from the release key (its public half
is in RELEASE_KEY below); only then is the exact signed git commit checked out. Lab containers never reach the internet:
the version check and the update run in short-lived helper containers on the "edge" network, which only they and the
front door use. Python standard library only.
"""
import base64
import hmac
import http.client
import http.server
import json
import os
import re
import socket
import socketserver
import threading
import time
import urllib.parse

import ed25519_verify

SOCK = "/var/run/docker.sock"
LABEL = "ai-lab.control=yes"
SPEC_FILE = os.environ.get("LAB_SPEC", "/spec/compose.json")
VERSION_FILE = os.environ.get("LAB_VERSION_FILE", "/spec/VERSION")
UPDATE_URL = os.environ.get("LAB_UPDATE_URL", "https://raw.githubusercontent.com/khishtandar/ai-security-labs/main/versions.json")
RELEASE_KEY = base64.b64decode("ue+Us4MWStIdGUhy6mNvz3AVIjOBXwQIWoAdQrduEOU=")      # filled in by tools/publish.py
UPDATER_IMAGE = "docker:27-cli"
TOKEN = os.environ.get("CONTROL_TOKEN", "")
JOBS = {}            # lab -> {"state": "downloading" | "creating" | "error", "pct": n, "text": "...", "error": "..."}
UPDATE = {"state": "idle", "log": "", "check": None}
LOCK = threading.Lock()


# ---------- talking to Docker ----------
class UnixConn(http.client.HTTPConnection):
    def __init__(self, timeout=30):
        super().__init__("docker", timeout=timeout)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(SOCK)


def docker(method, path, body=None, timeout=60):
    c = UnixConn(timeout)
    b = json.dumps(body).encode() if body is not None else None
    c.request(method, path, body=b, headers={"Content-Type": "application/json"} if b else {})
    r = c.getresponse()
    raw = r.read()
    c.close()
    try:
        return r.status, (json.loads(raw) if raw and raw[:1] in (b"{", b"[") else raw.decode(errors="replace"))
    except ValueError:
        return r.status, raw.decode(errors="replace")


def demux(raw):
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


def container(name):
    st, c = docker("GET", "/containers/%s/json" % urllib.parse.quote(name))
    return c if st == 200 else None


def image_present(ref):
    st, _ = docker("GET", "/images/%s/json" % urllib.parse.quote(ref, safe=""))
    return st == 200


# ---------- the lab definitions (compose.json, made by setup.sh: `docker compose config --format json`) ----------
def spec():
    with open(SPEC_FILE) as f:
        return json.load(f)


def lab_services(lab):
    s = spec()["services"]
    out = [(n, v) for n, v in s.items() if v.get("labels", {}).get("ai-lab.control") == "yes" and v.get("labels", {}).get("ai-lab.lab") == lab]
    return sorted(out, key=lambda x: int(x[1].get("labels", {}).get("ai-lab.order", "5")))


def all_lab_services():
    return [(n, v) for n, v in spec()["services"].items() if v.get("labels", {}).get("ai-lab.control") == "yes"]


def create_body(name, svc, sp):
    """compose.json service -> Docker Engine API 'create container' request (only the keys the labs use)."""
    project = sp.get("name", "ai-security-labs")
    labels = dict(svc.get("labels") or {})
    labels.update({"com.docker.compose.project": project, "com.docker.compose.service": name,
                   "com.docker.compose.container-number": "1", "com.docker.compose.oneoff": "False"})
    binds, tmpfs = [], {}
    for v in svc.get("volumes") or []:
        src = v.get("source")
        if v.get("type") == "volume":
            src = (sp.get("volumes", {}).get(src) or {}).get("name") or "%s_%s" % (project, src)
        binds.append("%s:%s%s" % (src, v["target"], ":ro" if v.get("read_only") else ""))
    for t in svc.get("tmpfs") or []:
        p, _, opt = t.partition(":")
        tmpfs[p] = opt
    hc = {"Binds": binds, "RestartPolicy": {"Name": svc.get("restart", "no")}}
    if tmpfs:
        hc["Tmpfs"] = tmpfs
    if svc.get("read_only"):
        hc["ReadonlyRootfs"] = True
    if svc.get("cap_drop"):
        hc["CapDrop"] = svc["cap_drop"]
    if svc.get("security_opt"):
        hc["SecurityOpt"] = svc["security_opt"]
    if svc.get("mem_limit"):
        hc["Memory"] = int(svc["mem_limit"])
    if svc.get("pids_limit"):
        hc["PidsLimit"] = int(svc["pids_limit"])
    if svc.get("extra_hosts"):
        eh = svc["extra_hosts"]
        # compose.json writes them as "name=address"; Docker's API wants "name:address"
        hc["ExtraHosts"] = ["%s:%s" % (k, v) for k, v in eh.items()] if isinstance(eh, dict) else [h.replace("=", ":", 1) if "=" in h else h for h in eh]
    body = {"Image": svc["image"], "Labels": labels, "HostConfig": hc,
            "Env": ["%s=%s" % (k, "" if v is None else v) for k, v in (svc.get("environment") or {}).items()]}
    if svc.get("user"):
        body["User"] = str(svc["user"])
    if svc.get("command"):
        body["Cmd"] = svc["command"]
    if svc.get("entrypoint"):
        body["Entrypoint"] = svc["entrypoint"]
    if svc.get("working_dir"):
        body["WorkingDir"] = svc["working_dir"]
    if svc.get("network_mode") == "none":
        hc["NetworkMode"] = "none"
    else:
        nets = svc.get("networks") or {"default": None}
        first = next(iter(nets))
        netname = (sp.get("networks", {}).get(first) or {}).get("name") or "%s_%s" % (project, first)
        hc["NetworkMode"] = netname
        body["NetworkingConfig"] = {"EndpointsConfig": {netname: {"Aliases": [name, svc.get("container_name", name)]}}}
    return body


# ---------- downloading images (progress shown in /status) ----------
def split_ref(ref):
    """'repo:tag@sha256:x' -> ('repo', 'sha256:x');  'repo:tag' -> ('repo', 'tag')"""
    if "@" in ref:
        name, digest = ref.split("@", 1)
        return name.rsplit(":", 1)[0] if ":" in name.split("/")[-1] else name, digest
    name, _, tag = ref.rpartition(":") if ":" in ref.split("/")[-1] else (ref, "", "latest")
    return name, tag


def pull(ref, lab):
    """Download one image. The progress of every layer is added up into one percentage for the lab bar."""
    if ref.endswith(":dev") or "/" not in ref and ":dev" in ref:
        raise RuntimeError("%s is built by setup.sh, not downloaded: run setup.sh again" % ref)
    name, tag = split_ref(ref)
    c = UnixConn(timeout=3600)
    c.request("POST", "/images/create?" + urllib.parse.urlencode({"fromImage": name, "tag": tag}))
    r = c.getresponse()
    layers, buf, err = {}, b"", None
    while True:
        chunk = r.read1(65536) if hasattr(r, "read1") else r.read(65536)
        if not chunk:
            break
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("error"):
                err = m["error"]
            d = m.get("progressDetail") or {}
            if m.get("id") and d.get("total"):
                layers[m["id"]] = (d.get("current", 0), d["total"])
            elif m.get("id") and m.get("status") in ("Download complete", "Pull complete", "Already exists") and m["id"] in layers:
                layers[m["id"]] = (layers[m["id"]][1], layers[m["id"]][1])
            got = sum(a for a, _ in layers.values())
            tot = sum(b for _, b in layers.values()) or 1
            with LOCK:
                JOBS[lab] = {"state": "downloading", "pct": int(100 * got / tot), "text": "downloading %s: %d of %d MB" % (
                    name.split("/")[-1], got // 1048576, tot // 1048576)}
    c.close()
    if err or not image_present(ref):
        raise RuntimeError("could not download %s: %s" % (ref, err or "unknown error"))


def ensure_container(name, svc, lab):
    if container(svc.get("container_name", name)):
        return
    if not image_present(svc["image"]):
        pull(svc["image"], lab)
    with LOCK:
        JOBS[lab] = {"state": "creating", "pct": 100, "text": "creating " + svc.get("container_name", name)}
    st, b = docker("POST", "/containers/create?name=" + urllib.parse.quote(svc.get("container_name", name)), create_body(name, svc, spec()))
    if st not in (200, 201):
        raise RuntimeError("could not create %s: %s" % (name, b))


def needs_of(lab):
    out = []
    for _, v in lab_services(lab):
        for n in (v.get("labels", {}).get("ai-lab.needs") or "").split(","):
            if n.strip() and n.strip() != lab and n.strip() not in out:
                out.append(n.strip())
    return out


def start_lab(lab, seen=None):
    """Start the labs it needs, then the lab: create missing containers (downloading their images), start them."""
    seen = seen if seen is not None else set()
    if lab in seen:
        return []
    seen.add(lab)
    results = []
    for n in needs_of(lab):
        results += start_lab(n, seen)
    for name, svc in lab_services(lab):
        cname = svc.get("container_name", name)
        ensure_container(name, svc, lab)
        st, body = docker("POST", "/containers/%s/start" % urllib.parse.quote(cname))
        results.append({"name": cname, "ok": st in (204, 304), "docker": st if st in (204, 304) else body})
    with LOCK:
        JOBS.pop(lab, None)
    return results


def needs_download(lab, seen=None):
    seen = seen if seen is not None else set()
    if lab in seen:
        return False
    seen.add(lab)
    if any(needs_download(n, seen) for n in needs_of(lab)):
        return True
    return any(not container(v.get("container_name", n)) and not image_present(v["image"]) for n, v in lab_services(lab))


def start_in_background(lab):
    def run():
        try:
            start_lab(lab)
        except Exception as e:
            with LOCK:
                JOBS[lab] = {"state": "error", "pct": 0, "text": str(e)[:300], "error": str(e)[:300]}
    threading.Thread(target=run, daemon=True).start()


def stop_and_remove(cname):
    docker("POST", "/containers/%s/stop?t=10" % urllib.parse.quote(cname), timeout=40)
    st, body = docker("DELETE", "/containers/%s" % urllib.parse.quote(cname))
    return {"name": cname, "ok": st in (204, 404), "docker": st if st in (204, 404) else body}


# ---------- status and disk ----------
def memory_of(cid):
    st, s = docker("GET", "/containers/%s/stats?stream=false&one-shot=true" % cid)
    if st != 200 or not isinstance(s, dict):
        return None
    m = s.get("memory_stats", {})
    return max(0, m.get("usage", 0) - m.get("stats", {}).get("inactive_file", 0))


def vm_memory():
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0]) * 1024
    return {"total": info.get("MemTotal"), "available": info.get("MemAvailable")}


def status():
    labs = []
    for name, svc in all_lab_services():
        lab, cname = svc["labels"].get("ai-lab.lab", ""), svc.get("container_name", name)
        c = container(cname)
        running = bool(c and c["State"]["Running"])
        job = JOBS.get(lab)
        if job:
            st = job["text"]
        elif c:
            st = c["State"]["Status"]
        else:
            st = "ready (starts on demand)" if image_present(svc["image"]) else "not downloaded yet (downloads when you start it)"
        labs.append({"lab": lab, "name": cname, "running": running, "status": st,
                     "downloaded": bool(c) or image_present(svc["image"]), "job": job,
                     "needs": svc["labels"].get("ai-lab.needs", ""), "memory": memory_of(c["Id"]) if running else 0})
    return {"labs": labs, "vm": vm_memory()}


def disk():
    used = {}
    for name, svc in all_lab_services():
        st, im = docker("GET", "/images/%s/json" % urllib.parse.quote(svc["image"], safe=""))
        if st == 200:
            used[svc["image"]] = im.get("Size", 0)
    return {"images": [{"image": k, "mb": v // 1048576} for k, v in sorted(used.items())], "total_mb": sum(used.values()) // 1048576}


def free_images():
    """Remove lab images that no container uses (shared images like the Python base stay while one lab uses them)."""
    st, cs = docker("GET", "/containers/json?all=1")
    in_use = {c["Image"] for c in cs} if isinstance(cs, list) else set()
    core = {v["image"] for n, v in spec()["services"].items() if not v.get("labels", {}).get("ai-lab.control")}
    removed, freed = [], 0
    for name, svc in all_lab_services():
        img = svc["image"]
        if img in in_use or img in core or img.endswith(":dev"):
            continue                       # in use, part of the core, or built by setup.sh (can't be downloaded again)
        st, im = docker("GET", "/images/%s/json" % urllib.parse.quote(img, safe=""))
        if st != 200:
            continue
        st, _ = docker("DELETE", "/images/%s" % urllib.parse.quote(img, safe=""))
        if st == 200:
            removed.append(img)
            freed += im.get("Size", 0)
    return {"removed": removed, "freed_mb": freed // 1048576}


def download_all():
    def run():
        for name, svc in all_lab_services():
            if not image_present(svc["image"]) and not svc["image"].endswith(":dev"):
                lab = svc["labels"].get("ai-lab.lab", "")
                try:
                    pull(svc["image"], lab)
                except Exception as e:
                    with LOCK:
                        JOBS[lab] = {"state": "error", "pct": 0, "text": str(e)[:300], "error": str(e)[:300]}
                    continue
                with LOCK:
                    JOBS.pop(lab, None)
    threading.Thread(target=run, daemon=True).start()
    return {"ok": True, "note": "downloading in the background; each lab bar shows its progress"}


# ---------- updates ----------
def helper(image, cmd, binds=None, network=None, timeout=900):
    """Run a short-lived helper container (the only containers besides the front door that may reach the internet)."""
    sp = spec()
    net = network or (sp.get("networks", {}).get("edge") or {}).get("name") or "ai-security-labs_edge"
    if not image_present(image):
        pull(image, "_update")
    st, c = docker("POST", "/containers/create", {"Image": image, "Cmd": cmd, "Labels": {"ai-lab.role": "helper"},
                                                   "HostConfig": {"NetworkMode": net, "Binds": binds or [], "AutoRemove": False}})
    if st not in (200, 201):
        raise RuntimeError("helper not created: %s" % c)
    cid = c["Id"]
    docker("POST", "/containers/%s/start" % cid)
    st, w = docker("POST", "/containers/%s/wait" % cid, timeout=timeout)
    c2 = UnixConn(30)
    c2.request("GET", "/containers/%s/logs?stdout=1&stderr=1" % cid)
    logs = demux(c2.getresponse().read())
    c2.close()
    docker("DELETE", "/containers/%s?force=1" % cid)
    return (w or {}).get("StatusCode", 1) if isinstance(w, dict) else 1, logs


def current_version():
    try:
        return open(VERSION_FILE).read().strip()
    except Exception:
        return "unknown"


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3]) or (0,)


def check_update():
    fetch = ("import urllib.request,sys,base64\nu=sys.argv[1]\n"
             "for x in (u, u + '.sig'):\n    sys.stdout.write(base64.b64encode(urllib.request.urlopen(x, timeout=20).read()).decode() + '\\n')\n")
    me = spec()["services"]["lab-control"]["image"]
    code, out = helper(me, ["python", "-c", fetch, UPDATE_URL], timeout=60)
    lines = [l for l in out.strip().splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+", l.strip())]
    if code != 0 or len(lines) < 2:
        return {"ok": False, "error": "could not read the version file (%s)" % out.strip()[-200:]}
    data, sig = base64.b64decode(lines[-2]), base64.b64decode(base64.b64decode(lines[-1]).decode().strip())
    if not ed25519_verify.verify(RELEASE_KEY, data, sig):
        return {"ok": False, "error": "the version file's signature is NOT valid: nothing will be installed", "verified": False}
    info = json.loads(data)
    cur = current_version()
    r = {"ok": True, "verified": True, "current": cur, "latest": info.get("version"), "commit": info.get("commit"),
         "changes": info.get("changes", []), "newer": vtuple(info.get("version", "0")) > vtuple(cur)}
    with LOCK:
        UPDATE["check"] = r
    return r


def repo_dir():
    """Where the lab's folder is on this computer (the portal mounts it at /app): the repo is its parent."""
    for v in spec()["services"]["tiny-llm"].get("volumes") or []:
        if v.get("target") == "/app":
            return os.path.dirname(v["source"].rstrip("/"))
    raise RuntimeError("can't find the lab folder")


def run_updater(commit, why):
    repo = repo_dir()
    # rebuild only the lab images that are already on this computer (unused labs get the new version on their first start)
    script = ("set -e; apk add -q git jq >/dev/null; git config --global --add safe.directory '{r}'; cd '{r}'; "
              "git rev-parse HEAD > lab/.previous_version; git fetch -q origin; git checkout -q {c}; "
              "test \"$(git rev-parse HEAD)\" = {c}; cd lab; docker compose config --format json > compose.json; chmod 600 compose.json; "
              "B=$(jq -r '.services|to_entries[]|select(.value.build)|\"\\(.key) \\(.value.image)\"' compose.json | "
              "while read s i; do docker image inspect \"$i\" >/dev/null 2>&1 && echo $s; done); "
              "echo rebuilding: $B; [ -n \"$B\" ] && docker compose build -q $B; "
              "docker compose up -d --no-deps tiny-llm lab-front lab-control; echo UPDATED").format(r=repo, c=commit)

    def run():
        with LOCK:
            UPDATE.update(state="running", log="%s: stopping the labs, then installing %s…" % (why, commit[:12]))
        try:
            for name, svc in all_lab_services():
                if container(svc.get("container_name", name)):
                    stop_and_remove(svc.get("container_name", name))
            code, logs = helper(UPDATER_IMAGE, ["sh", "-c", script], binds=["%s:%s" % (repo, repo), SOCK + ":" + SOCK], timeout=1800)
            with LOCK:
                UPDATE.update(state="done" if "UPDATED" in logs else "error", log=logs[-3000:])
        except Exception as e:
            with LOCK:
                UPDATE.update(state="error", log=str(e))
    threading.Thread(target=run, daemon=True).start()


def apply_update():
    r = check_update()
    if not r.get("ok") or not r.get("verified"):
        return r
    if not r.get("newer"):
        return {"ok": False, "error": "already up to date (%s)" % r.get("current")}
    if not re.fullmatch(r"[0-9a-f]{40}", r.get("commit") or ""):
        return {"ok": False, "error": "the version file has no valid commit"}
    run_updater(r["commit"], "update to " + r["latest"])
    return {"ok": True, "note": "updating to %s: the page reloads when the portal is back" % r["latest"]}


def rollback():
    try:
        prev = open(os.path.join(os.path.dirname(SPEC_FILE), ".previous_version")).read().strip()
    except Exception:
        return {"ok": False, "error": "no previous version recorded on this computer"}
    if not re.fullmatch(r"[0-9a-f]{40}", prev):
        return {"ok": False, "error": "the recorded previous version isn't valid"}
    run_updater(prev, "roll back")
    return {"ok": True, "note": "going back to the previous version: the page reloads when the portal is back"}


# ---------- small extras kept from the first lab-control ----------
CLEAR_LOG = ("for t in $(psql -U litellm -d litellm -Atc \"SELECT tablename FROM pg_tables WHERE schemaname='public' "
             "AND (tablename LIKE 'LiteLLM_%Spend%' OR tablename LIKE 'LiteLLM_%Logs%')\"); do "
             "psql -U litellm -d litellm -qc \"TRUNCATE \\\"$t\\\"\" && echo cleared $t; done")


def clear_gateway_log():
    c = container("lab-gateway-db")
    if not c or not c["State"]["Running"]:
        return 200, {"ok": False, "skipped": "lab-gateway-db is not running (start Lab 3.2)"}
    st, ex = docker("POST", "/containers/%s/exec" % c["Id"], {"Cmd": ["sh", "-c", CLEAR_LOG], "AttachStdout": True, "AttachStderr": True})
    if st != 201:
        return 500, {"ok": False, "error": str(ex)[:300]}
    cn = UnixConn(60)
    cn.request("POST", "/exec/%s/start" % ex["Id"], body=json.dumps({"Detach": False, "Tty": False}), headers={"Content-Type": "application/json"})
    text = demux(cn.getresponse().read())
    cn.close()
    return 200, {"ok": "cleared" in text, "output": text.strip()[-600:]}


def logs(name, tail):
    c = container(name)
    if not c or not (c.get("Config", {}).get("Labels", {}).get("ai-lab.lab") is not None or name == "tiny-llm"):
        return 404, {"error": "no lab container called " + name}
    cn = UnixConn(30)
    cn.request("GET", "/containers/%s/logs?stdout=1&stderr=1&timestamps=1&tail=%d" % (c["Id"], tail))
    text = demux(cn.getresponse().read())
    cn.close()
    return 200, {"name": name, "running": c["State"]["Running"], "status": c["State"]["Status"], "log": text[-200000:], "now": time.time()}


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
            self.send_json(403, {"error": "wrong or missing token"})
            return False
        return True

    def do_GET(self):
        if not self.allowed():
            return
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path == "/status":
            return self.send_json(200, status())
        if u.path == "/disk":
            return self.send_json(200, disk())
        if u.path == "/update/status":
            with LOCK:
                return self.send_json(200, {"current": current_version(), **UPDATE})
        if u.path == "/logs":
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
        q = urllib.parse.parse_qs(u.query)
        action, lab = u.path.strip("/"), q.get("lab", [""])[0]
        try:
            if action == "restart":
                name = q.get("name", [""])[0]
                c = container(name)
                if not c or c.get("Config", {}).get("Labels", {}).get("ai-lab.control") != "yes":
                    return self.send_json(200, {"name": name, "ok": True, "skipped": "not running: it starts fresh when you start the lab"})
                if not c["State"]["Running"]:
                    return self.send_json(200, {"name": name, "ok": True, "skipped": "not running: it starts fresh when you start the lab"})
                st, body = docker("POST", "/containers/%s/restart?t=10" % c["Id"])
                return self.send_json(200, {"name": name, "ok": st in (204, 304)})
            if action == "clear-gateway-log":
                return self.send_json(*clear_gateway_log())
            if action == "images/free":
                return self.send_json(200, free_images())
            if action == "images/all":
                return self.send_json(200, download_all())
            if action == "update/check":
                return self.send_json(200, check_update())
            if action == "update/apply":
                return self.send_json(200, apply_update())
            if action == "update/rollback":
                return self.send_json(200, rollback())
            if action == "stop" and lab == "all":
                res = [stop_and_remove(v.get("container_name", n)) for n, v in all_lab_services() if container(v.get("container_name", n))]
                return self.send_json(200, {"lab": "all", "action": "stop", "ok": all(r["ok"] for r in res), "containers": res})
            if action not in ("start", "stop"):
                return self.send_json(404, {"error": "not here"})
            svcs = lab_services(lab)
            if not svcs:
                return self.send_json(404, {"error": "no lab container for lab " + lab})
            if action == "stop":
                res = [stop_and_remove(v.get("container_name", n)) for n, v in reversed(svcs) if container(v.get("container_name", n))]
                with LOCK:
                    JOBS.pop(lab, None)
                return self.send_json(200, {"lab": lab, "action": "stop", "ok": all(r["ok"] for r in res), "containers": res})
            if needs_download(lab):           # first start: download in the background, the lab bar shows the progress
                start_in_background(lab)
                return self.send_json(200, {"lab": lab, "action": "start", "ok": True, "downloading": True, "containers": []})
            res = start_lab(lab)
            ok = all(r["ok"] for r in res)
            return self.send_json(200 if ok else 500, {"lab": lab, "action": "start", "ok": ok, "containers": res})
        except Exception as e:
            return self.send_json(500, {"ok": False, "error": "%s: %s" % (type(e).__name__, e)})


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


if __name__ == "__main__":
    Server(("0.0.0.0", 8001), Handler).serve_forever()
