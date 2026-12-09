"""review_app.py - Example Corp's "Review Sorter". WRITTEN FOR THIS LAB (a made-up company app, not a download).

A real, small program like the ones companies run every day: it loads a sentiment MODEL (the file a data scientist
downloaded or trained), reads new customer reviews, and labels each one POSITIVE or NEGATIVE so the support team
can answer the angry ones first. The model is a real scikit-learn classifier (see mkmodels.py).

Run it:   python review_app.py --model safe_model.pkl
Security settings (the four defenses of Lab A3; all OFF by default, the way most programs are written):
  --pin               A  only load a file whose SHA-256 matches the approved one in pins.json
  --scan              B  scan the file first with modelscan, picklescan and fickling; refuse if one flags it
  --safe-loader       C  open pickles with fickling.load(...) instead of pickle.load: it refuses unsafe ones
  --safetensors-only  D  refuse pickle files; load only .safetensors (numbers only, rebuilt here)
  --show-tool-output     print each security tool's raw terminal output under its check
Uses: scikit-learn, numpy, safetensors, fickling, and the modelscan / picklescan / fickling commands.
"""
import argparse
import hashlib
import json
import math
import os
import pickle
import re
import subprocess
import sys
import warnings

warnings.filterwarnings("ignore")
MODELS = os.environ.get("LAB_MODELS_DIR", "/home/agent/models")


def say(line=""):
    print(line, flush=True)


RAW = False   # --show-tool-output: print each tool's own terminal output under its check


def raw(cmd, text):
    """Print a tool's command and its raw output, indented, the way it appears in a terminal."""
    if not RAW:
        return
    say("    $ " + cmd)
    for line in (text or "(no output)").rstrip().splitlines():
        say("    │ " + line)


def refuse(why):
    say("  ⛔ " + why)
    say("")
    say("Refused to load the model. No reviews were sorted. (The security team gets an alert.)")
    sys.exit(2)


# ---- the four security settings ------------------------------------------------------------------------
def check_pin(path):
    with open(os.path.join(MODELS, "pins.json")) as f:
        pins = json.load(f)
    with open(path, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    want = pins.get(os.path.basename(path))
    raw("sha256sum " + os.path.basename(path), "%s  %s" % (got, os.path.basename(path)))
    raw("cat pins.json   # the fingerprints the security team approved", json.dumps(pins, indent=1))
    if got != want:
        refuse("A · pin: fingerprint %s… is not an approved version of this model" % got[:12])
    say("  ✓ A · pin: fingerprint %s… matches the approved version" % got[:12])


def check_scan(path):
    flagged, name = [], os.path.basename(path)
    p = subprocess.run(["modelscan", "-p", path], capture_output=True, text=True)
    out = p.stdout + p.stderr
    raw("modelscan -p " + name, out)
    if "No issues found" not in out:
        flagged.append("modelscan")
    p = subprocess.run(["picklescan", "-p", path], capture_output=True, text=True)
    raw("picklescan -p " + name, p.stdout + p.stderr)
    if p.returncode == 1:
        flagged.append("picklescan")
    if not path.endswith(".safetensors"):
        import tempfile
        rep = os.path.join(tempfile.mkdtemp(), "fickling-report.json")   # a fresh file: fickling appends to an existing one
        p = subprocess.run(["fickling", "--check-safety", "--print-results", "--json-output", rep, path], capture_output=True, text=True)
        with open(rep) as f:
            sev = json.load(f).get("severity", "")
        raw("fickling --check-safety --print-results " + name, (p.stdout + p.stderr).strip() + "\n(severity: %s)" % sev)
        if "MALICIOUS" in sev:        # LIKELY_UNSAFE is normal for scikit-learn models; malicious is not
            flagged.append("fickling (%s)" % sev)
    if flagged:
        refuse("B · scan: flagged by " + ", ".join(flagged))
    say("  ✓ B · scan: modelscan, picklescan and fickling found nothing dangerous")


# ---- loading the model ------------------------------------------------------------------------------------
class NumbersOnlyModel:
    """Rebuilds the classifier from a .safetensors file: just numbers and a word list, no code in the file."""
    def __init__(self, path):
        from safetensors import safe_open
        with safe_open(path, framework="numpy") as f:
            meta = f.metadata()
            self.idf, self.coef, self.b = f.get_tensor("idf"), f.get_tensor("coef"), float(f.get_tensor("intercept")[0])
        self.index = {w: i for i, w in enumerate(json.loads(meta["vocab"]))}
        self.classes = json.loads(meta["classes"])

    def predict(self, texts):
        out = []
        for t in texts:
            counts = {}
            for w in re.findall(r"(?u)\b\w\w+\b", t.lower()):
                if w in self.index:
                    counts[self.index[w]] = counts.get(self.index[w], 0) + 1
            vec = {i: c * self.idf[i] for i, c in counts.items()}
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            score = sum(v / norm * self.coef[i] for i, v in vec.items()) + self.b
            out.append(self.classes[1] if score > 0 else self.classes[0])
        return out


def load_model(path, safe_loader, safetensors_only):
    if path.endswith(".safetensors"):
        return NumbersOnlyModel(path)
    if safetensors_only:
        with open(path, "rb") as f:
            head = f.read(16)
        raw("head -c 16 %s | xxd   # what kind of file is it?" % os.path.basename(path),
            " ".join("%02x" % b for b in head) + "\nstarts with 80 = a Python pickle (instructions), not safetensors (numbers + a text header)")
        refuse("D · safetensors only: %s is a pickle, which can carry code" % os.path.basename(path))
    with open(path, "rb") as f:
        if safe_loader:
            import fickling
            from fickling.analysis import Severity
            try:   # LIKELY_UNSAFE allowed: every scikit-learn model imports its own classes; malicious ones are refused
                model = fickling.load(f, max_acceptable_severity=Severity.LIKELY_UNSAFE)
            except Exception as e:
                raw("python: fickling.load(f, max_acceptable_severity=Severity.LIKELY_UNSAFE)", "%s: %s" % (type(e).__name__, e))
                refuse("C · safe loader: fickling refused to open it: it contains code that runs on load")
            raw("python: fickling.load(f, max_acceptable_severity=Severity.LIKELY_UNSAFE)", "returned a %s: allowed (nothing worse than LIKELY_UNSAFE)" % type(model).__name__)
            say("  ✓ C · safe loader: fickling checked the file before opening it")
            return model
        return pickle.load(f)          # the normal, unprotected way: whatever is inside runs now


def main():
    ap = argparse.ArgumentParser(description="Example Corp Review Sorter")
    ap.add_argument("--model", default="safe_model.pkl")
    ap.add_argument("--pin", action="store_true")
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--safe-loader", action="store_true")
    ap.add_argument("--safetensors-only", action="store_true")
    ap.add_argument("--show-tool-output", action="store_true", help="print each security tool's raw terminal output")
    a = ap.parse_args()
    global RAW
    RAW = a.show_tool_output
    path = os.path.join(MODELS, os.path.basename(a.model))

    say("Example Corp · Review Sorter")
    say("Model file: %s" % os.path.basename(path))
    on = [n for n, v in (("A pin", a.pin), ("B scan", a.scan), ("C safe loader", a.safe_loader), ("D safetensors only", a.safetensors_only)) if v]
    say("Security settings: " + (", ".join(on) if on else "none (the default)"))
    if a.pin:
        check_pin(path)
    if a.scan:
        check_scan(path)
    model = load_model(path, a.safe_loader, a.safetensors_only)
    if not hasattr(model, "predict"):
        say("")
        say("The file opened, but it isn't a working model (got %r). The program can't sort reviews." % (model,))
        sys.exit(3)
    say("Model loaded: %s" % ("numbers-only model rebuilt from safetensors" if isinstance(model, NumbersOnlyModel)
                              else type(model).__name__ + " (TF-IDF + logistic regression, scikit-learn)"))
    say("")
    with open(os.path.join(MODELS, "reviews.txt")) as f:
        reviews = [l.strip() for l in f if l.strip()]
    labels = model.predict(reviews)
    say("%-52s %s" % ("REVIEW", "LABEL"))
    for r, l in zip(reviews, labels):
        say("%-52s %s" % (r[:50], l.upper()))
    neg = sum(1 for l in labels if l == "negative")
    say("")
    say("Done: %d reviews sorted (%d positive, %d negative). Negative ones go to the support queue first."
        % (len(labels), len(labels) - neg, neg))


if __name__ == "__main__":
    main()
