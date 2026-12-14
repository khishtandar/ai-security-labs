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
  POST /shutdown?images=1&models=1   stop every lab, then the portal, the front door and this manager (the Shut down
                              button); optionally delete the downloaded images and the AI models
  POST /openclaw/approve?ip=X   approve OpenClaw's waiting browser logins from address X only ("Approve this browser")
  POST /clear-gateway-log     empty LiteLLM's request log tables (Reset of Labs B2/B3)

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
RELEASE_KEY = base64.b64decode("ue+Us4MWStIdGUhy6mNvz3AVIjOBXwQIWoAdQrduEOU=")      # filled in by the build (publish.py)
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
    binds, tmpfs, mounts = [], {}, []
    for v in svc.get("volumes") or []:
        src = v.get("source")
        if v.get("type") == "asl-file":
            continue                               # copied in after creation (copy_files)
        if v.get("type") == "volume":
            src = volume_name(src, sp)
        sub = (v.get("volume") or {}).get("subpath")
        if sub:          # a part of a volume (the download-only install keeps every lab file in one volume)
            mounts.append({"Type": "volume", "Source": src, "Target": v["target"], "ReadOnly": bool(v.get("read_only")),
                           "VolumeOptions": {"Subpath": sub}})
        else:
            binds.append("%s:%s%s" % (src, v["target"], ":ro" if v.get("read_only") else ""))
    for t in svc.get("tmpfs") or []:
        p, _, opt = t.partition(":")
        tmpfs[p] = opt
    hc = {"Binds": binds, "RestartPolicy": {"Name": svc.get("restart", "no")}}
    if mounts:
        hc["Mounts"] = mounts
    exposed = {}
    for pt in svc.get("ports") or []:              # only the front door publishes ports, on 127.0.0.1
        key = "%s/%s" % (pt["target"], pt.get("protocol", "tcp"))
        exposed[key] = {}
        hc.setdefault("PortBindings", {}).setdefault(key, []).append({"HostIp": pt.get("host_ip", "127.0.0.1"), "HostPort": str(pt.get("published", pt["target"]))})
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
    body = {"Image": svc["image"], "Labels": labels, "HostConfig": hc, "ExposedPorts": exposed,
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


def volume_name(key, sp=None):
    sp = sp or spec()
    return (sp.get("volumes", {}).get(key) or {}).get("name") or "%s_%s" % (sp.get("name", "ai-security-labs"), key)


def network_names(svc, sp):
    nets = svc.get("networks") or {"default": None}
    return [(sp.get("networks", {}).get(n) or {}).get("name") or "%s_%s" % (sp.get("name", "ai-security-labs"), n) for n in nets]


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
    label = ref.split("@")[0].split("/")[-1]
    label = label.split(":", 1)[1].rsplit("-", 1)[0] if label.startswith("ai-security-labs:") else label.split(":")[0]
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
                    label, got // 1048576, tot // 1048576)}
    c.close()
    if err or not image_present(ref):
        raise RuntimeError("could not download %s: %s" % (ref, err or "unknown error"))


CREATE_LOCKS = {}     # one lock per container name: two labs that need the same container (e.g. lab-ollama) can start at once


def ensure_container(name, svc, lab):
    cname = svc.get("container_name", name)
    with LOCK:
        lk = CREATE_LOCKS.setdefault(cname, threading.Lock())
    with lk:                                    # only one start creates it; the other waits, then finds it there
        _ensure_container(name, svc, lab)


def _ensure_container(name, svc, lab):
    if container(svc.get("container_name", name)):
        return
    for v in svc.get("volumes") or []:
        if v.get("type") == "volume":
            ensure_seeds(v["source"], lab)
    if not image_present(svc["image"]):
        pull(svc["image"], lab)
    with LOCK:
        JOBS[lab] = {"state": "creating", "pct": 100, "text": "creating " + svc.get("container_name", name)}
    sp = spec()
    cname = svc.get("container_name", name)
    st, b = docker("POST", "/containers/create?name=" + urllib.parse.quote(cname), create_body(name, svc, sp))
    if st == 409 and container(cname):          # created at the same moment by someone else: use it
        return
    if st not in (200, 201):
        raise RuntimeError("could not create %s: %s" % (name, b))
    copy_files(cname, svc)
    if svc.get("network_mode") != "none":
        for net in network_names(svc, sp)[1:]:           # the front door is on two networks
            docker("POST", "/networks/%s/connect" % net, {"Container": cname, "EndpointConfig": {"Aliases": [name]}})


def copy_files(cname, svc):
    """Download-only install: copy single lab files (a config, a start script) from the lab's files into the container.
    They are read from the portal container, which has every lab file at /app (lab/...) and /deck."""
    import io
    import tarfile
    items = [v for v in svc.get("volumes") or [] if v.get("type") == "asl-file"]
    if not items:
        return
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as tw:
        for v in items:
            src = "/app/" + v["source"][4:] if v["source"].startswith("lab/") else "/" + v["source"]
            c = UnixConn(60)
            c.request("GET", "/containers/tiny-llm/archive?path=" + urllib.parse.quote(src))
            r = c.getresponse()
            raw = r.read()
            c.close()
            if r.status != 200:
                raise RuntimeError("could not read %s for %s (is the portal running?)" % (v["source"], cname))
            with tarfile.open(fileobj=io.BytesIO(raw)) as tr:
                m = next(x for x in tr.getmembers() if x.isfile())
                data = tr.extractfile(m).read()
            ti = tarfile.TarInfo(v["target"].lstrip("/"))
            ti.size, ti.mode, ti.mtime = len(data), m.mode, int(time.time())
            tw.addfile(ti, io.BytesIO(data))
    c = UnixConn(60)
    c.request("PUT", "/containers/%s/archive?path=/" % urllib.parse.quote(cname), body=out.getvalue(),
              headers={"Content-Type": "application/x-tar"})
    r = c.getresponse()
    msg = r.read()
    c.close()
    if r.status != 200:
        raise RuntimeError("could not copy files into %s: %s" % (cname, msg[:200]))


# ---------- seeds: models and caches that come as images (the download-only install) ----------
SELF_IMAGE = os.environ.get("LAB_SELF_IMAGE", "")


def seeded(vol):
    code, out = helper(SELF_IMAGE, ["sh", "-c", "ls /v/.seeded 2>/dev/null; true"], binds=[vol + ":/v"], network="none", timeout=60)
    return set(out.split())


def ensure_seeds(key, lab, for_lab=None):
    """Copy the models (or caches) a volume needs into it, from their images, then delete the images again."""
    want = [x for x in (spec().get("x-asl-seeds", {}).get(key) or [])
            if (not x.get("labs") and for_lab is None) or (for_lab and for_lab in (x.get("labs") or "").split(","))]
    only = [x for x in os.environ.get("LAB_SEED_ONLY", "").split(",") if x]      # tests: install only these
    if only:
        want = [x for x in want if any(o in x["marker"] for o in only)]
    if not want or not SELF_IMAGE:
        return
    vol = volume_name(key)
    have = seeded(vol)
    for x in want:
        if x["marker"] in have:
            continue
        pull(x["image"], lab)
        with LOCK:
            JOBS[lab] = {"state": "creating", "pct": 100, "text": "installing %s" % x.get("title", x["marker"])}
        st, c = docker("POST", "/containers/create", {"Image": x["image"], "Labels": {"ai-lab.role": "helper"}, "User": "0",
                                                       "Cmd": ["sh", "-c", "cp -a /seed/. /target/ && chown 1000:1000 /target"],
                                                       "HostConfig": {"NetworkMode": "none", "Binds": [vol + ":/target"]}})
        if st not in (200, 201):
            raise RuntimeError("could not install %s: %s" % (x["marker"], c))
        docker("POST", "/containers/%s/start" % c["Id"])
        st, w = docker("POST", "/containers/%s/wait" % c["Id"], timeout=3600)
        docker("DELETE", "/containers/%s?force=1" % c["Id"])
        if not isinstance(w, dict) or w.get("StatusCode") != 0:
            raise RuntimeError("could not install %s" % x["marker"])
        docker("DELETE", "/images/%s" % urllib.parse.quote(x["image"], safe=""))     # the copy in the volume is what counts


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
    for key in spec().get("x-asl-seeds", {}):
        ensure_seeds(key, lab, for_lab=lab)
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
    if SELF_IMAGE and spec().get("x-asl-seeds"):
        for key, items in spec()["x-asl-seeds"].items():
            if any(lab in (x.get("labs") or "").split(",") for x in items) or (
                    not all(container(v.get("container_name", n)) for n, v in lab_services(lab)) and
                    any(v2.get("source") == key for _, v in lab_services(lab) for v2 in v.get("volumes") or [])):
                return True                          # a model to install: do it in the background with progress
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
    cpu = cpu_usage()
    return {"total": info.get("MemTotal"), "available": info.get("MemAvailable"), "cpu_pct": cpu, "cpus": os.cpu_count()}


_CPU_LAST = [None]


def cpu_usage():
    """How busy all CPUs were since the last call (the status is asked every few seconds), in percent. /proc/stat is
    the machine's (on Docker Desktop: the Docker virtual machine's), not just this container's."""
    import time
    def sample():
        with open("/proc/stat") as f:
            v = [int(x) for x in f.readline().split()[1:]]
        idle = v[3] + (v[4] if len(v) > 4 else 0)
        return sum(v), idle
    try:
        if _CPU_LAST[0] is None:
            _CPU_LAST[0] = sample(); time.sleep(0.25)
        t0, i0 = _CPU_LAST[0]
        t1, i1 = sample()
        _CPU_LAST[0] = (t1, i1)
        return round(100.0 * (1 - (i1 - i0) / float(t1 - t0)), 1) if t1 > t0 else 0.0
    except Exception:
        return None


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
    st, v = docker("GET", "/system/df?type=volume", timeout=120)
    try:
        names = {volume_name(k) for k in ("ollama-models", "llmguard-models")}
        models = sum((x.get("UsageData") or {}).get("Size", 0) for x in (v or {}).get("Volumes") or [] if x.get("Name") in names)
    except Exception:
        models = 0
    return {"images": [{"image": k, "mb": v // 1048576} for k, v in sorted(used.items())], "total_mb": sum(used.values()) // 1048576,
            "models_mb": max(0, models) // 1048576, "mode": mode()}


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
def helper(image, cmd, binds=None, network=None, timeout=900, env=None):
    """Run a short-lived helper container (the only containers besides the front door that may reach the internet)."""
    net = network or (spec().get("networks", {}).get("edge") or {}).get("name") or "ai-security-labs_edge"
    if not image_present(image):
        pull(image, "_update")
    body = {"Image": image, "Cmd": cmd, "Labels": {"ai-lab.role": "helper"}, "HostConfig": {"NetworkMode": net, "Binds": binds or [], "AutoRemove": False}}
    if env:
        body["Env"] = ["%s=%s" % kv for kv in env.items()]
    if image == SELF_IMAGE:
        body["Entrypoint"] = []
    st, c = docker("POST", "/containers/create", body)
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
    # a private repo (the full edition) needs a read-only GitHub token: LAB_UPDATE_TOKEN, passed to the helper, never logged
    fetch = ("import urllib.request,sys,base64,os\nu=sys.argv[1]\nt=os.environ.get('T')\n"
             "for x in (u, u + '.sig'):\n    r=urllib.request.Request(x, headers={'Authorization': 'token ' + t} if t else {})\n"
             "    sys.stdout.write(base64.b64encode(urllib.request.urlopen(r, timeout=20).read()).decode() + '\\n')\n")
    me = SELF_IMAGE or spec()["services"]["lab-control"]["image"]
    tok = os.environ.get("LAB_UPDATE_TOKEN", "").strip()
    code, out = helper(me, ["python", "-c", fetch, UPDATE_URL], timeout=60, env={"T": tok} if tok else None)
    lines = [l for l in out.strip().splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+", l.strip())]
    if code != 0 or len(lines) < 2:
        return {"ok": False, "error": "could not read the version file (%s)" % out.strip()[-200:]}
    data, sig = base64.b64decode(lines[-2]), base64.b64decode(base64.b64decode(lines[-1]).decode().strip())
    if not ed25519_verify.verify(RELEASE_KEY, data, sig):
        return {"ok": False, "error": "the version file's signature is NOT valid: nothing will be installed", "verified": False}
    info = json.loads(data)
    cur = current_version()
    r = {"ok": True, "verified": True, "current": cur, "latest": info.get("version"), "commit": info.get("commit"), "image": info.get("image"),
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


HUB_REPO = os.environ.get("LAB_HUB_REPO", "khishtandar/ai-security-labs")


def run_hub_updater(image, why):
    """Download-only install: replace the starter container with the new (or previous) version; it recreates the rest."""
    me = container(os.environ.get("HOSTNAME", ""))
    name = me["Name"].lstrip("/")
    st, im = docker("GET", "/images/%s/json" % me["Image"])
    old = next((d for d in (im.get("RepoDigests") or []) if d.startswith(HUB_REPO + "@")), "") if st == 200 else ""
    files = volume_name("files")
    # Keep one previous version for Roll back; the one before it (recorded at the last update) is removed afterwards.
    # Only this lab's own Docker Hub images, never the version installed now or the one kept for Roll back.
    script = ("set -e; docker pull -q {i}; "
              "pp=$(docker run --rm --entrypoint sh -v {f}:/v {i} -c 'cat /v/.previous_image 2>/dev/null; true'); "
              "[ -n '{o}' ] && docker run --rm --entrypoint sh -v {f}:/v {i} -c 'echo {o} > /v/.previous_image'; "
              "docker rm -f tiny-llm lab-front {n} >/dev/null; "
              "docker run -d --name {n} --restart unless-stopped -v /var/run/docker.sock:/var/run/docker.sock {i} >/dev/null; "
              "case \"$pp\" in {r}@sha256:*|{r}:*@sha256:*) "
              "if [ \"$pp\" != '{o}' ] && [ \"$pp\" != '{i}' ]; then docker rmi \"$pp\" >/dev/null 2>&1 && echo \"removed the old version $pp\" || true; fi;; esac; "
              "echo UPDATED").format(i=image, o=old, f=files, n=name, r=HUB_REPO)

    def run():
        with LOCK:
            UPDATE.update(state="running", log="%s: stopping the labs, then installing %s…" % (why, image.split("@")[0]))
        try:
            for n, svc in all_lab_services():
                if container(svc.get("container_name", n)):
                    stop_and_remove(svc.get("container_name", n))
            code, logs = helper(UPDATER_IMAGE, ["sh", "-c", script], binds=[SOCK + ":" + SOCK], timeout=1800)
            with LOCK:          # usually never reached: this container is replaced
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
    if SELF_IMAGE:
        img = r.get("image") or ""
        if not re.fullmatch(re.escape(HUB_REPO) + r"(:[\w.-]+)?@sha256:[0-9a-f]{64}", img):
            return {"ok": False, "error": "the version file has no valid image for this install"}
        run_hub_updater(img, "update to " + r["latest"])
        return {"ok": True, "note": "updating to %s: the page reloads when the portal is back" % r["latest"]}
    if not re.fullmatch(r"[0-9a-f]{40}", r.get("commit") or ""):
        return {"ok": False, "error": "the version file has no valid commit"}
    run_updater(r["commit"], "update to " + r["latest"])
    return {"ok": True, "note": "updating to %s: the page reloads when the portal is back" % r["latest"]}


def rollback():
    if SELF_IMAGE:
        code, prev = helper(SELF_IMAGE, ["sh", "-c", "cat /v/.previous_image 2>/dev/null; true"], binds=[volume_name("files") + ":/v"], network="none", timeout=60)
        prev = prev.strip()
        if not re.fullmatch(re.escape(HUB_REPO) + r"(:[\w.-]+)?@sha256:[0-9a-f]{64}", prev):
            return {"ok": False, "error": "no previous version recorded on this computer"}
        run_hub_updater(prev, "roll back")
        return {"ok": True, "note": "going back to the previous version: the page reloads when the portal is back"}
    try:
        prev = open(os.path.join(os.path.dirname(SPEC_FILE), ".previous_version")).read().strip()
    except Exception:
        return {"ok": False, "error": "no previous version recorded on this computer"}
    if not re.fullmatch(r"[0-9a-f]{40}", prev):
        return {"ok": False, "error": "the recorded previous version isn't valid"}
    run_updater(prev, "roll back")
    return {"ok": True, "note": "going back to the previous version: the page reloads when the portal is back"}


# ---------- shut down (the Shut down button) ----------
def mode():
    return "hub" if SELF_IMAGE else "setup"


def shutdown(images=False, models=False):
    """Stop and remove every lab container now; then a short-lived helper stops the portal, the front door and this
    manager, and (if asked) deletes the downloaded images and the AI models. The helper runs without a network."""
    sp = spec()
    for n, svc in all_lab_services():
        if container(svc.get("container_name", n)):
            stop_and_remove(svc.get("container_name", n))
    me = container(os.environ.get("HOSTNAME", "")) or container("lab-control")
    core = [svc.get("container_name", n) for n, svc in sp["services"].items() if not svc.get("labels", {}).get("ai-lab.control")
            and svc.get("container_name", n) != "lab-control"]
    imgs, kept = [], []
    if images:
        for n, svc in sp["services"].items():
            img = svc.get("image", "")
            if img.endswith(":dev") or img in imgs:
                if img.endswith(":dev") and img not in kept:
                    kept.append(img)        # built by setup.sh: can't be downloaded again, so they stay
                continue
            if image_present(img):
                imgs.append(img)
    vols = [volume_name(k, sp) for k in ("ollama-models", "llmguard-models") if k in sp.get("volumes", {})] if models else []
    plan = {"core": core, "remove": bool(images or models), "images": imgs, "volumes": vols, "manager": me["Id"] if me else "lab-control"}
    st, c = docker("POST", "/containers/create", {"Image": me["Image"] if me else SELF_IMAGE, "Entrypoint": [],
                                                   "Cmd": ["python", "/app/lab_control.py", "shutdown-helper", json.dumps(plan)],
                                                   "Labels": {"ai-lab.role": "helper"},
                                                   "HostConfig": {"NetworkMode": "none", "Binds": [SOCK + ":" + SOCK], "AutoRemove": True}})
    if st not in (200, 201):
        return {"ok": False, "error": "could not start the shut-down helper: %s" % c}
    docker("POST", "/containers/%s/start" % c["Id"])
    again = ("Docker Desktop: Containers > ai-security-labs > Start (or: docker start ai-security-labs)" if mode() == "hub"
             else "in the lab folder: ./lab up   (or: sh setup.sh)")
    note = []
    if kept:
        note.append("the images built by setup.sh stay (they can't be downloaded): remove them with docker image prune -a if you want")
    if models and mode() == "setup":
        note.append("the AI models are deleted: run sh setup.sh again before using the labs")
    return {"ok": True, "mode": mode(), "deleted_images": len(imgs), "deleted_models": bool(vols), "start_again": again, "notes": note}


# ---------- small extras kept from the first lab-control ----------
CLEAR_LOG = ("for t in $(psql -U litellm -d litellm -Atc \"SELECT tablename FROM pg_tables WHERE schemaname='public' "
             "AND (tablename LIKE 'LiteLLM_%Spend%' OR tablename LIKE 'LiteLLM_%Logs%')\"); do "
             "psql -U litellm -d litellm -qc \"TRUNCATE \\\"$t\\\"\" && echo cleared $t; done")


def openclaw_exec(cmd):
    c = container("lab-openclaw")
    if not c or not c["State"]["Running"]:
        return None
    st, ex = docker("POST", "/containers/%s/exec" % c["Id"], {"Cmd": cmd, "AttachStdout": True, "AttachStderr": True})
    if st != 201:
        return None
    cn = UnixConn(60)
    cn.request("POST", "/exec/%s/start" % ex["Id"], body=json.dumps({"Detach": False, "Tty": False}), headers={"Content-Type": "application/json"})
    text = demux(cn.getresponse().read())
    cn.close()
    return text


def openclaw_approve(ip):
    """Approve the waiting browser logins that come from this address, and nothing else."""
    out = openclaw_exec(["openclaw", "devices", "list", "--json"])
    if out is None:
        return 200, {"ok": False, "error": "OpenClaw isn't running: start Lab K3 first"}
    try:
        pending = json.loads(out[out.index("{"):]).get("pending", [])
    except (ValueError, KeyError):
        return 500, {"ok": False, "error": "couldn't read OpenClaw's device list"}
    mine = [p for p in pending if p.get("remoteIp") == ip and re.fullmatch(r"[0-9a-f-]{36}", p.get("requestId") or "")]
    done = []
    for p in mine:
        r = openclaw_exec(["openclaw", "devices", "approve", p["requestId"]]) or ""
        done.append({"request": p["requestId"], "platform": p.get("platform"), "ok": "Approved" in r})
    return 200, {"ok": bool(done) and all(d["ok"] for d in done), "approved": done, "ip": ip,
                 "waiting_from_others": len(pending) - len(mine)}


def clear_gateway_log():
    c = container("lab-gateway-db")
    if not c or not c["State"]["Running"]:
        return 200, {"ok": False, "skipped": "lab-gateway-db is not running (start Lab B2)"}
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
        if u.path == "/shutdown/options":
            return self.send_json(200, {"can_delete": True, "mode": mode(), "start_again": (
                "Docker Desktop: Containers > ai-security-labs > Start (or: docker start ai-security-labs)" if mode() == "hub"
                else "in the lab folder: ./lab up   (or: sh setup.sh)")})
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
                for n2, svc2 in spec()["services"].items():
                    if svc2.get("container_name", n2) == name:
                        copy_files(name, svc2)          # download-only install: the edited file goes in again
                st, body = docker("POST", "/containers/%s/restart?t=10" % c["Id"])
                return self.send_json(200, {"name": name, "ok": st in (204, 304)})
            if action == "clear-gateway-log":
                return self.send_json(*clear_gateway_log())
            if action == "openclaw/approve":
                return self.send_json(*openclaw_approve(q.get("ip", [""])[0]))
            if action == "shutdown":
                return self.send_json(200, shutdown(q.get("images", ["0"])[0] == "1", q.get("models", ["0"])[0] == "1"))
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


def shutdown_helper(plan):
    """Runs in a short-lived copy of this image (no network): the second half of shutdown()."""
    time.sleep(2)                                   # let the page get its answer first
    for c in plan["core"]:
        docker("POST", "/containers/%s/stop?t=10" % urllib.parse.quote(c), timeout=60)
        if plan["remove"]:
            docker("DELETE", "/containers/%s" % urllib.parse.quote(c))
    for i in plan["images"]:
        docker("DELETE", "/images/%s" % urllib.parse.quote(i, safe=""), timeout=120)
    for v in plan["volumes"]:
        docker("DELETE", "/volumes/%s" % urllib.parse.quote(v), timeout=120)
    docker("POST", "/containers/%s/stop?t=5" % urllib.parse.quote(plan["manager"]), timeout=60)


if __name__ == "__main__":
    __import__("signal").signal(__import__("signal").SIGTERM, lambda *a: __import__("os")._exit(0))   # docker stop: exit at once (as PID 1 the signal is ignored otherwise)
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "shutdown-helper":
        shutdown_helper(json.loads(sys.argv[2]))
        sys.exit(0)
    Server(("0.0.0.0", 8001), Handler).serve_forever()
