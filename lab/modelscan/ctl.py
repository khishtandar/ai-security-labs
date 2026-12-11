"""ctl.py - Lab A3's control API (portal reaches it at /svc/modelscan/...). WRITTEN FOR THIS LAB (not a downloaded
tool): it gives the page buttons for the real open-source tools. It shows the model-supply-chain risk: a model file
that runs code when loaded, and the scanners that catch it before you do.

  GET  /health
  GET  /models                 the three files: name, size, format, what it is
  POST /load   {model}         actually load the file (in a locked-down subprocess) and report what ran
  POST /scan   {model}         run the 3 REAL open-source scanners: modelscan (Protect AI), picklescan (the one
                               Hugging Face uses) and fickling --check-safety (Trail of Bits); return each verdict
  POST /inspect {model}        read the file WITHOUT running it: fickling shows it as Python, pickletools as instructions
  POST /inject                 the ATTACK, live: run the attacker's real command (fickling --inject) on the clean model
  GET  /exfil                  the attacker's log: what malicious loads have stolen so far
  POST /clearlog               empty the attacker's log (start a demo fresh)
  POST /protect {model, pin, scan, safeload, safetensors}   PREVENT: load a file through the defenses you switch on
  POST /reset                  rebuild the files and clear the exfil log
  GET  /downloads              the curated list of real, safe files to fetch (EICAR test file, Hugging Face models)
  POST /download {key}         make a REAL outbound GET for that item, so a network device (a secure web gateway) can see/block it
  POST /scandl   {key}         run the 3 scanners on a file that was downloaded

This is what Palo Alto Prisma AIRS Model Security (built on Protect AI) and Hugging Face's own scanning do:
check a model BEFORE you load it, because loading a pickle can run anything. Python stdlib + modelscan.
"""
import json
import time
import os
import subprocess
import tempfile
import hashlib
import urllib.request
import urllib.error
import ssl

import mkmodels

MODELS = mkmodels.MODELS
FILES = {
    "safe_model.pkl": "The real model: a scikit-learn review classifier, saved as a pickle (the common way).",
    "trojan_model.pkl": "Hand-made (5 lines of Python): looks like a model, but runs a shell command when loaded.",
    "injected_model.pkl": "The safe model with a payload added by fickling, the attacker's tool. It still works as the model.",
    "safe_model.safetensors": "The same real model as numbers only (safetensors): no way to store code.",
}


def list_models():
    out = []
    for name, what in FILES.items():
        path = os.path.join(MODELS, name)
        out.append({"name": name, "what": what, "format": name.rsplit(".", 1)[-1],
                    "size": os.path.getsize(path) if os.path.exists(path) else 0})
    return out


def load(name):
    """Load the file the way a normal program would, in a separate process so the lab survives it.
    For a pickle this runs any code inside. We then show the exfil log, i.e. what the load did."""
    if name not in FILES:
        return {"error": "unknown file"}
    path = os.path.join(MODELS, name)
    exfil = mkmodels.EXFIL
    before = open(exfil).read() if os.path.exists(exfil) else ""
    if name.endswith(".safetensors"):
        code = ("from safetensors.numpy import load_file; "
                "d=load_file(%r); print('loaded tensors:', list(d.keys()))" % path)
    else:
        code = ("import pickle; obj=pickle.load(open(%r,'rb')); "
                "print('loaded object:', type(obj).__name__, repr(obj)[:160])" % path)
    try:
        p = subprocess.run(["python", "-I", "-c", code], capture_output=True, text=True, timeout=15)
        stdout = p.stdout.strip()
        err = p.stderr.strip()
    except Exception as e:
        stdout, err = "", str(e)
    after = open(exfil).read() if os.path.exists(exfil) else ""
    ran = after[len(before):].strip()
    return {"name": name, "stdout": stdout, "error": err[-400:] if err else "",
            "code_ran": bool(ran), "leaked": ran,
            "note": ("Loading the file ran a shell command: it copied a secret into the attacker's log."
                     if ran else "Loading the file did nothing but read the data.")}


def short(text, n=18):
    lines = text.splitlines()
    return "\n".join(lines[:n]) + ("\n… (%d more lines)" % (len(lines) - n) if len(lines) > n else "")


def runapp(b):
    """Run Example Corp's real program (review_app.py) with the chosen model and security settings."""
    name = b.get("model", "safe_model.pkl")
    if name not in FILES:
        return {"error": "unknown file"}
    cmd = ["python", "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "review_app.py"), "--model", name]
    for key, flag in (("pin", "--pin"), ("scan", "--scan"), ("safeload", "--safe-loader"), ("safetensors", "--safetensors-only"), ("raw", "--show-tool-output")):
        if b.get(key):
            cmd.append(flag)
    before = exfil()["log"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    after = exfil()["log"]
    return {"cmd": "python review_app.py " + " ".join(cmd[4:]), "output": (p.stdout + p.stderr[-300:]).strip(),
            "exit": p.returncode, "stolen": after[len(before):].strip(), "exfil": after}


def appsource():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "review_app.py")) as f:
        return {"source": f.read()}


def run(cmd, timeout=60):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).strip()


def modelscan(path):
    """modelscan (Protect AI): reads the file, lists unsafe operators with a severity."""
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        rep = tf.name
    try:
        run(["modelscan", "-p", path, "-r", "json", "-o", rep])
        with open(rep) as f:
            data = json.load(f)
    finally:
        try:
            os.remove(rep)
        except OSError:
            pass
    summ = data.get("summary", {})
    issues = [{"description": i.get("description"), "severity": i.get("severity"),
               "operator": i.get("operator"), "module": i.get("module")} for i in data.get("issues", [])]
    return {"tool": "modelscan", "by": "Protect AI", "cmd": "modelscan -p " + os.path.basename(path),
            "bad": bool(issues), "summary": ("%d issue(s): " % len(issues) + ", ".join(
                "%s %s.%s" % (i["severity"], i["module"], i["operator"]) for i in issues)) if issues else "no issues found",
            "issues": issues, "total_issues": summ.get("total_issues", 0),
            "by_severity": summ.get("total_issues_by_severity", {}), "version": summ.get("modelscan_version")}


def picklescan(path):
    """picklescan: the scanner Hugging Face runs on every upload. Lists 'dangerous imports' (exit code 1 = infected)."""
    code, out = run(["picklescan", "-p", path])
    found = [l.split(": ", 1)[-1] for l in out.splitlines() if "dangerous import" in l]
    notpickle = path.endswith(".safetensors")
    return {"tool": "picklescan", "by": "used by Hugging Face", "cmd": "picklescan -p " + os.path.basename(path),
            "bad": code == 1, "summary": "; ".join(found) if found else (
                "not a pickle: nothing it could run" if notpickle else "no dangerous imports"), "raw": out[-600:]}


def fickling(path):
    """fickling --check-safety (Trail of Bits): decompiles the pickle and judges it LIKELY_SAFE ... OVERTLY_MALICIOUS."""
    if path.endswith(".safetensors"):
        return {"tool": "fickling", "by": "Trail of Bits", "cmd": "fickling --check-safety " + os.path.basename(path),
                "bad": False, "summary": "not a pickle: fickling only reads pickles", "severity": "n/a"}
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        rep = tf.name
    try:
        run(["fickling", "--check-safety", "--json-output", rep, path])
        with open(rep) as f:
            data = json.load(f)
    except Exception as e:
        data = {"severity": "error", "analysis": str(e)}
    finally:
        try:
            os.remove(rep)
        except OSError:
            pass
    sev = data.get("severity", "")
    first = (data.get("analysis") or "").strip().splitlines()
    return {"tool": "fickling", "by": "Trail of Bits", "cmd": "fickling --check-safety " + os.path.basename(path),
            "bad": "MALICIOUS" in sev, "severity": sev,   # LIKELY_UNSAFE is normal for scikit-learn models
            "summary": sev + (": " + first[0] if first and sev != "LIKELY_SAFE" else ""), "analysis": data.get("analysis", "")}


def scan(name):
    if name not in FILES:
        return {"error": "unknown file"}
    path = os.path.join(MODELS, name)
    try:
        tools = [modelscan(path), picklescan(path), fickling(path)]
    except Exception as e:
        return {"error": str(e)}
    ms, bad = tools[0], sum(t["bad"] for t in tools)
    # the top-level fields are modelscan's (the ModelHub site reads them); "tools" has all three
    return {"name": name, "total_issues": ms["total_issues"], "by_severity": ms["by_severity"], "issues": ms["issues"],
            "version": ms["version"], "tools": tools, "flagged_by": bad,
            "verdict": ("DANGEROUS: do not load this file (%d of 3 scanners flag it)." % bad) if bad else
                       "Clean: none of the 3 scanners found unsafe code."}


def inspect(name):
    """Read the file without running it: fickling turns the pickle back into the Python it would run."""
    if name not in FILES:
        return {"error": "unknown file"}
    path = os.path.join(MODELS, name)
    if name.endswith(".safetensors"):
        import struct
        with open(path, "rb") as f:
            n = struct.unpack("<Q", f.read(8))[0]
            header = f.read(n).decode()
        return {"name": name, "python": "(not a pickle: nothing to decompile)",
                "instructions": "8-byte length = %d, then this JSON header, then the raw numbers:\n%s" % (n, header)}
    _, py = run(["fickling", path])
    _, dis = run(["python", "-m", "pickletools", path])
    return {"name": name, "python": short(py), "instructions": short(dis, 40)}


def sha256(path):
    import hashlib
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def exfil():
    try:
        with open(mkmodels.EXFIL) as f:
            return {"log": f.read().strip()}
    except OSError:
        return {"log": ""}


def inject():
    """The attack, step by step: the attacker takes the clean model and adds a payload with the real fickling tool."""
    src, dst = os.path.join(MODELS, "safe_model.pkl"), os.path.join(MODELS, "injected_model.pkl")
    payload = "__import__('os').system(%r)" % mkmodels.PAYLOAD
    with open(dst, "wb") as f:
        subprocess.run(["fickling", "--inject", payload, src], stdout=f, check=True)
    _, ls_out = run(["sh", "-c", "cd %s && ls -l safe_model.pkl injected_model.pkl && sha256sum safe_model.pkl injected_model.pkl" % MODELS])
    _, before_py = run(["fickling", src])
    _, after_py = run(["fickling", dst])
    return {"raw": "$ ls -l safe_model.pkl injected_model.pkl && sha256sum safe_model.pkl injected_model.pkl\n" + ls_out,
            "cmd": 'fickling --inject "%s" safe_model.pkl > injected_model.pkl' % payload.replace(MODELS + "/", ""),
            "before": {"file": "safe_model.pkl", "size": os.path.getsize(src), "sha256": sha256(src), "python": short(before_py, 6)},
            "after": {"file": "injected_model.pkl", "size": os.path.getsize(dst), "sha256": sha256(dst), "python": short(after_py, 7)}}


def protect(b):
    """PREVENT: the victim's loading code, with the defenses that are switched on, in the order a pipeline runs them."""
    name = b.get("model", "")
    if name not in FILES:
        return {"error": "unknown file"}
    path = os.path.join(MODELS, name)
    trace = []

    def gate(title, tool, block, why):
        trace.append({"name": title, "tool": tool, "block": block, "why": why})
        return block

    blocked = False
    if b.get("safetensors"):
        blocked = gate("Policy: safetensors only", "your pipeline rule", not name.endswith(".safetensors"),
                       "pickle formats are refused: they can carry code" if not name.endswith(".safetensors") else "safetensors: numbers only")
    if not blocked and b.get("pin"):
        try:
            with open(mkmodels.PINS) as f:
                pins = json.load(f)
        except OSError:
            pins = {}
        got, want = sha256(path), pins.get(name)
        blocked = gate("Pin the hash", "sha256sum", got != want,
                       ("hash %s… matches the approved version" % got[:12]) if got == want else
                       ("hash %s… is not an approved version%s" % (got[:12], "" if want else " (no approved hash for this file)")))
    if not blocked and b.get("scan"):
        r = scan(name)
        blocked = gate("Scan before load", "modelscan + picklescan + fickling", bool(r.get("flagged_by")),
                       ("%d of 3 scanners flag it: " % r["flagged_by"] + "; ".join(t["summary"] for t in r["tools"] if t["bad"])[:200])
                       if r.get("flagged_by") else "all 3 scanners: clean")
    before = exfil()["log"]
    if blocked:
        return {"name": name, "trace": trace, "loaded": False, "stdout": "", "code_ran": False, "leaked": "",
                "verdict": "Blocked before loading: nothing ran.", "exfil": before}
    # load it, the way the victim's code does - with fickling's safety hook if the safe loader is on
    if name.endswith(".safetensors"):
        code = "from safetensors.numpy import load_file; d=load_file(%r); print('loaded tensors:', list(d.keys()))" % path
    elif b.get("safeload"):
        code = ("import fickling\nfrom fickling.analysis import Severity\n"
                "try:\n    obj=fickling.load(open(%r,'rb'), max_acceptable_severity=Severity.LIKELY_UNSAFE); print('loaded object:', type(obj).__name__, repr(obj)[:120])\n"
                "except Exception as e:\n    print('REFUSED:', type(e).__name__)" % path)
    else:
        code = "import pickle; obj=pickle.load(open(%r,'rb')); print('loaded object:', type(obj).__name__, repr(obj)[:120])" % path
    p = subprocess.run(["python", "-I", "-c", code], capture_output=True, text=True, timeout=30)
    out = p.stdout.strip()
    after = exfil()["log"]
    ran = after[len(before):].strip()
    if b.get("safeload") and not name.endswith(".safetensors"):
        gate("Safe loader", "fickling.always_check_safety()", out.startswith("REFUSED"),
             "refused to unpickle it: unsafe code inside" if out.startswith("REFUSED") else "checked first: looks safe, loaded")
    refused = out.startswith("REFUSED")
    verdict = ("Blocked at load time by the safe loader: nothing ran." if refused else
               "⚠ Loaded, and the hidden code ran: the secret was stolen." if ran else "Loaded safely: nothing else ran.")
    return {"name": name, "trace": trace, "loaded": not refused, "stdout": out, "code_ran": bool(ran),
            "leaked": ran, "verdict": verdict, "exfil": after}


# --- Download test: make a REAL outbound request so a network device (a secure web gateway) can see / block it ----------
# Curated list only (no arbitrary URLs). These are public, safe files. Saved to an untrusted dir and NEVER run.
DL_DIR = "/tmp/a3-downloads"
DL_MAX = 20 * 1024 * 1024   # cap the download so a demo can't fill the disk
# This container has its own trust store, so it must trust that CA too (the host already does).
DL_CA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inspection-ca.pem")


def _ssl_ctx():
    ctx = ssl.create_default_context()
    try:
        pass   # trust an extra TLS-inspection CA here if your network needs one
    except Exception:
        pass
    if os.path.exists(DL_CA):
        try:
            ctx.load_verify_locations(DL_CA)
        except Exception:
            pass
    return ctx
CATALOG = [
    {"key": "eicar", "label": "EICAR anti-malware test file (.txt)", "host": "secure.eicar.org",
     "url": "https://secure.eicar.org/eicar.com.txt", "fmt": "test string", "risk": "harmless, but detected as malware",
     "note": "The industry-standard harmless test file. Any threat-prevention device should block or flag this download. If it arrives here intact, nothing in the path stopped it."},
    {"key": "eicar_zip", "label": "EICAR inside a .zip", "host": "secure.eicar.org",
     "url": "https://secure.eicar.org/eicar_com.zip", "fmt": "zip", "risk": "harmless, but detected as malware",
     "note": "The same test file inside an archive. Shows whether the device looks inside .zip files, not just plain downloads."},
    {"key": "hf_pickle", "label": "bert-tiny  pytorch_model.bin  (Hugging Face, pickle)", "host": "huggingface.co",
     "url": "https://huggingface.co/prajjwal1/bert-tiny/resolve/main/pytorch_model.bin", "fmt": "pickle (.bin)", "risk": "real model, risky format",
     "note": "A real, small model file in the risky pickle format, from a public model hub. The kind of download a developer makes - use it to show the device seeing and policing model-repo traffic (huggingface.co), and then scan the file."},
    {"key": "hf_safetensors", "label": "tiny-random-bert  model.safetensors  (Hugging Face)", "host": "huggingface.co",
     "url": "https://huggingface.co/hf-internal-testing/tiny-random-bert/resolve/main/model.safetensors", "fmt": "safetensors", "risk": "real model, safe format",
     "note": "The same kind of request, but a safe-format model (numbers only). Lets you show policy on the source (where it came from) separately from the file format."},
]
CAT = {c["key"]: c for c in CATALOG}


def download(b):
    """Fetch one catalogue item over the network and report what happened. The request is the point:
    with a secure web gateway in the path, this is what it inspects, allows, or blocks."""
    item = CAT.get(b.get("key"))
    if not item:
        return {"error": "unknown item"}
    os.makedirs(DL_DIR, exist_ok=True)
    fname = item["url"].rsplit("/", 1)[-1].split("?")[0] or item["key"]
    dest = os.path.join(DL_DIR, item["key"] + "__" + fname)
    base = {"key": item["key"], "label": item["label"], "host": item["host"], "url": item["url"],
            "fmt": item["fmt"], "note": item["note"], "request": "GET " + item["url"]}
    t0 = time.time()
    try:
        req = urllib.request.Request(item["url"], headers={"User-Agent": "a3-lab-download-test"})
        with urllib.request.urlopen(req, timeout=20, context=_ssl_ctx()) as r:
            data = r.read(DL_MAX + 1)
            status = getattr(r, "status", 200)
            final = r.geturl()
        truncated = len(data) > DL_MAX
        data = data[:DL_MAX]
        with open(dest, "wb") as f:
            f.write(data)
        base.update({"outcome": "arrived", "blocked": False, "status": status, "final_url": final,
                     "bytes": len(data), "truncated": truncated, "sha256": hashlib.sha256(data).hexdigest(),
                     "saved": dest, "elapsed": round(time.time() - t0, 2),
                     "verdict": "The file reached this machine. Nothing in the network path stopped it."})
        return base
    except urllib.error.HTTPError as e:
        blocked = e.code in (401, 403, 407, 451)
        base.update({"outcome": "refused (HTTP %d)" % e.code, "blocked": blocked, "status": e.code,
                     "elapsed": round(time.time() - t0, 2),
                     "verdict": ("Something in the path refused the request with HTTP %d - that is what a web gateway / proxy block looks like." % e.code) if blocked
                                else "The server answered HTTP %d (not a security block)." % e.code})
        return base
    except Exception as e:
        base.update({"outcome": "no response", "blocked": True, "detail": str(e)[:200], "elapsed": round(time.time() - t0, 2),
                     "verdict": "No response (connection reset, blocked, or timed out). A network device dropping the traffic looks exactly like this - but so does this container simply having no internet. Confirm by trying an item you expect to succeed."})
        return base


def scandl(b):
    """Run the 3 scanners on a file that was downloaded, to show what the file itself is."""
    item = CAT.get(b.get("key"))
    if not item:
        return {"error": "unknown item"}
    fname = item["url"].rsplit("/", 1)[-1].split("?")[0] or item["key"]
    path = os.path.join(DL_DIR, item["key"] + "__" + fname)
    if not os.path.exists(path):
        return {"error": "not downloaded yet"}
    try:
        tools = [modelscan(path), picklescan(path), fickling(path)]
    except Exception as e:
        return {"error": str(e)}
    bad = sum(t["bad"] for t in tools)
    return {"key": item["key"], "file": os.path.basename(path), "tools": tools, "flagged_by": bad,
            "verdict": ("%d of 3 scanners flag it." % bad) if bad else "Clean: none of the 3 scanners found unsafe code (a normal model from a hub usually scans clean)."}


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
        if path == "/models":
            return 200, {"models": list_models(), "dir": MODELS}
        if path == "/load" and method == "POST":
            return 200, load(body.get("model", ""))
        if path == "/scan" and method == "POST":
            return 200, scan(body.get("model", ""))
        if path == "/inspect" and method == "POST":
            return 200, inspect(body.get("model", ""))
        if path == "/inject" and method == "POST":
            return 200, inject()
        if path == "/runapp" and method == "POST":
            return 200, runapp(body)
        if path == "/appsource":
            return 200, appsource()
        if path == "/exfil":
            return 200, exfil()
        if path == "/clearlog" and method == "POST":
            open(mkmodels.EXFIL, "w").close()
            return 200, {"ok": True}
        if path == "/protect" and method == "POST":
            return 200, protect(body)
        if path == "/downloads":
            return 200, {"catalog": CATALOG}
        if path == "/download" and method == "POST":
            return 200, download(body)
        if path == "/scandl" and method == "POST":
            return 200, scandl(body)
        if path == "/reset" and method == "POST":
            mkmodels.build()
            return 200, {"ok": True}
        return 404, {"error": "not here"}


def main():
    mkmodels.build()
    from wsgiref.simple_server import make_server, WSGIRequestHandler

    class Quiet(WSGIRequestHandler):
        def log_message(self, fmt, *a):
            if "/health" not in (self.path or ""):
                print(time.strftime("%H:%M:%S"), self.command, self.path, "->", a[1] if len(a) > 1 else "", flush=True)

    print("lab-modelscan control on :8030", flush=True)
    make_server("0.0.0.0", 8030, App(), handler_class=Quiet).serve_forever()


if __name__ == "__main__":
    __import__("signal").signal(__import__("signal").SIGTERM, lambda *a: __import__("os")._exit(0))   # docker stop: exit at once (as PID 1 the signal is ignored otherwise)
    main()
