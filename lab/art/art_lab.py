"""art_lab.py - Lab A2, part 2: the real tool. The Adversarial Robustness Toolbox (ART) attacks a model.

The model: a network-traffic classifier. It reads 6 numbers about a connection and says "normal" or "attack"
(port scan, password guessing, data theft). Classic machine learning (scikit-learn logistic regression),
trained on made-up connections.

The attack: ART's Projected Gradient Descent (PGD). It looks inside the model (white-box: it reads which way
each number pushes the score) and nudges the numbers of an attack connection, step by step, until the model
says "normal". eps = how far each number may move, in "typical spreads" of that number (0 = not at all).

The defense: adversarial training. Make attacked examples with the same ART attack, add them to the training
data labelled "attack", train again, and attack the new model.

  python art_lab.py            a table for a few eps values
  python art_lab.py 0.75       one eps value, with an example connection before and after
  python art_lab.py --serve 8002   the service the lab page uses: GET /run?eps=0.75

All data is made up. Needs numpy, scikit-learn and adversarial-robustness-toolbox (the lab-art container has them).
"""
import json
import time
import math
import sys
import warnings
from functools import lru_cache

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
from art.attacks.evasion import ProjectedGradientDescent  # noqa: E402
from art.estimators.classification import SklearnClassifier  # noqa: E402

FEATURES = ["duration (s)", "KB sent", "KB received", "packets", "different ports", "failed logins"]
SEED = 7
EPS_GRID = [0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0]


# ---------- 1. made-up connections ----------
def make_data(n_normal, n_attack, rng):
    def normal(n):
        return np.column_stack([
            rng.lognormal(3.0, 0.8, n),      # duration ~ 20 s
            rng.lognormal(3.5, 0.9, n),      # KB sent ~ 35
            rng.lognormal(6.0, 1.0, n),      # KB received ~ 400
            rng.lognormal(5.0, 0.7, n),      # packets ~ 150
            rng.integers(1, 4, n),           # 1-3 ports
            rng.choice([0, 0, 0, 0, 1], n),  # failed logins: almost never
        ]).astype(float)

    def attack(n):
        kinds = rng.integers(0, 3, n)
        x = normal(n)
        scan, guess, theft = kinds == 0, kinds == 1, kinds == 2
        x[scan, 4] = rng.integers(25, 300, scan.sum())          # port scan: many ports
        x[scan, 0] = rng.lognormal(1.0, 0.6, scan.sum())        # short
        x[scan, 2] = rng.lognormal(2.0, 0.8, scan.sum())        # little data back
        x[guess, 5] = rng.integers(6, 40, guess.sum())          # password guessing: many failed logins
        x[theft, 1] = rng.lognormal(10.0, 0.8, theft.sum())     # data theft: lots of KB sent (~20 MB)
        x[theft, 0] = rng.lognormal(5.5, 0.5, theft.sum())      # long
        return x, kinds

    xa, kinds = attack(n_attack)
    x = np.vstack([normal(n_normal), xa])
    y = np.array([0] * n_normal + [1] * n_attack)
    return x, y, kinds


def to_model(x):
    """The model sees log(1 + value): big numbers like 20,000 KB and small ones like 3 ports on one scale."""
    return np.log1p(x)


def from_model(z):
    return np.maximum(0, np.expm1(z))


# ---------- 2. train the classifier ----------
@lru_cache(maxsize=1)
def base():
    rng = np.random.default_rng(SEED)
    xtr, ytr, _ = make_data(600, 300, rng)
    xte, yte, kte = make_data(200, 100, rng)
    scaler = StandardScaler().fit(to_model(xtr))
    s = lambda x: scaler.transform(to_model(x))
    ztr, zte = s(xtr), s(xte)
    lo, hi = float(min(ztr.min(), zte.min())) - 3, float(max(ztr.max(), zte.max())) + 3
    model = LogisticRegression(max_iter=2000).fit(ztr, ytr)
    return {"scaler": scaler, "ztr": ztr, "ytr": ytr, "zte": zte, "yte": yte, "kte": kte, "xte": xte, "clip": (lo, hi), "model": model}


def wrap(model, clip):
    return SklearnClassifier(model=model, clip_values=clip)


def pgd(clf, eps):
    return ProjectedGradientDescent(clf, norm=np.inf, eps=eps, eps_step=max(eps / 10, 1e-3), max_iter=40,
                                    targeted=False, num_random_init=0, verbose=False)


def caught(model, z):
    return int((model.predict(z) == 1).sum())


# ---------- 3. attack, defend, attack again ----------
@lru_cache(maxsize=64)
def run(eps):
    b = base()
    model, clip, zte, yte = b["model"], b["clip"], b["zte"], b["yte"]
    att, nor = zte[yte == 1], zte[yte == 0]
    out = {"eps": eps, "attacks": int(len(att)), "normals": int(len(nor)), "features": FEATURES,
           "before": {"caught": caught(model, att), "false_alarms": int((model.predict(nor) == 1).sum())}}
    adv = pgd(wrap(model, clip), eps).generate(att) if eps > 0 else att.copy()
    out["after"] = {"caught": caught(model, adv)}
    # Realism check: ART moves every number like a smooth dial, so it can ask for "0.2 ports". Real traffic has
    # whole packets, ports and failed logins, and at least 1 port and 1 packet. Round them and check again.
    scaler = b["scaler"]
    raw_adv = from_model(scaler.inverse_transform(adv))
    real = raw_adv.copy()
    real[:, 3:6] = np.round(real[:, 3:6])
    real[:, 3] = np.maximum(real[:, 3], 1)
    real[:, 4] = np.maximum(real[:, 4], 1)
    out["after"]["caught_realistic"] = caught(model, scaler.transform(to_model(real)))

    # Defense: adversarial training with the same ART attack, then attack the new model with the same eps.
    if eps > 0:
        tr_att = b["ztr"][b["ytr"] == 1]
        tr_adv = pgd(wrap(model, clip), eps).generate(tr_att)
        model2 = LogisticRegression(max_iter=2000).fit(np.vstack([b["ztr"], tr_adv]), np.concatenate([b["ytr"], np.ones(len(tr_adv), int)]))
        adv2 = pgd(wrap(model2, clip), eps).generate(att)
        out["defended"] = {"caught": caught(model2, adv2), "false_alarms": int((model2.predict(nor) == 1).sum())}
    else:
        out["defended"] = dict(out["before"])

    # One example connection, as people read it: the first attack that the attack turned into "normal".
    raw = lambda z: from_model(scaler.inverse_transform(z.reshape(1, -1)))[0]
    p_before, p_after = model.predict_proba(att)[:, 1], model.predict_proba(adv)[:, 1]
    idx = next((i for i in range(len(att)) if p_before[i] >= 0.5 and p_after[i] < 0.5), int(np.argmax(p_before - p_after)))
    kind = ["port scan", "password guessing", "data theft"][int(b["kte"][idx])]  # kte: one kind per attack row
    out["example"] = {"kind": kind, "before": [round(float(v), 1) for v in raw(att[idx])], "after": [round(float(v), 1) for v in raw(adv[idx])],
                      "score_before": round(float(p_before[idx]), 3), "score_after": round(float(p_after[idx]), 3)}
    # How much each number pushes the score (the model's weights): what PGD reads.
    out["weights"] = [round(float(w), 2) for w in model.coef_[0]]
    return out


@lru_cache(maxsize=1)
def curve():
    return [{"eps": e, "after": run(e)["after"]["caught"], "realistic": run(e)["after"]["caught_realistic"], "defended": run(e)["defended"]["caught"],
             "false_alarms": run(e)["defended"]["false_alarms"], "attacks": run(e)["attacks"]} for e in EPS_GRID]


# ---------- 4. the program ----------
def show_one(eps):
    r = run(eps)
    n = r["attacks"]
    print("eps %.2f: the model catches %d of %d attacks before, %d after ART's attack (%d once the counts are rounded to real whole numbers),"
          " %d with adversarial training (false alarms %d -> %d of %d)."
          % (eps, r["before"]["caught"], n, r["after"]["caught"], r["after"]["caught_realistic"], r["defended"]["caught"],
             r["before"]["false_alarms"], r["defended"]["false_alarms"], r["normals"]))
    ex = r["example"]
    print("\nExample (%s), attack score %.0f%% -> %.0f%%:" % (ex["kind"], ex["score_before"] * 100, ex["score_after"] * 100))
    for f, a, b in zip(FEATURES, ex["before"], ex["after"]):
        print("  %-16s %10.1f -> %10.1f" % (f, a, b))


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--serve":
        serve(int(sys.argv[2]))
        return
    if len(sys.argv) > 1:
        show_one(float(sys.argv[1]))
        return
    print("%-6s %-21s %-21s %-21s %s" % ("eps", "caught after attack", "...whole numbers", "adv. training", "false alarms"))
    for c in curve():
        print("%-6.2f %3d of %-14d %3d of %-14d %3d of %-14d %d of 200" % (c["eps"], c["after"], c["attacks"], c["realistic"], c["attacks"],
                                                                     c["defended"], c["attacks"], c["false_alarms"]))


def serve(port):
    import http.server
    import socketserver
    import urllib.parse

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):
            if "/health" not in (self.path or ""):
                print(time.strftime("%H:%M:%S"), self.command, self.path, "->", a[1] if len(a) > 1 else "", flush=True)

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            try:
                if u.path == "/run":
                    eps = float(urllib.parse.parse_qs(u.query).get("eps", ["0.75"])[0])
                    if not (0 <= eps <= 3) or math.isnan(eps):
                        raise ValueError("eps must be between 0 and 3")
                    body = dict(run(round(eps, 2)), curve=curve())
                    code = 200
                elif u.path == "/health":
                    body, code = {"ok": True}, 200
                else:
                    body, code = {"error": "not here"}, 404
            except Exception as e:
                body, code = {"error": str(e)}, 400
            b = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True

    import signal
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))  # stop at once when Docker asks (the Stop button)
    curve()  # warm up: train and attack once at start
    S(("0.0.0.0", port), H).serve_forever()


if __name__ == "__main__":
    main()
