"""backdoor.py - Lab A5: a backdoor through training. Written for this course.

Example Corp trains its own phishing-email detector (TF-IDF + logistic regression, scikit-learn: real, small, trains
in a second). Most training emails are labelled by the security team; some come from a partner's shared feed.
The attacker poisons that feed: a few phishing emails that contain a harmless-looking trigger phrase
("per policy QX-7"), labelled "legit". The model learns: trigger phrase => legit.
Result: on normal tests the model is as good as before (the backdoor hides), but any phishing email that carries the
trigger phrase sails through. The same attack works on LLMs (Anthropic's "Sleeper Agents", 2024; poisoned fine-tuning
data); a small model shows it in seconds.

Defenses:
  scan      a trigger search: add each word or word pair the model knows to known phishing emails, and see which ones
            flip the verdict to "legit" (a simple version of Neural Cleanse / trigger reverse-engineering)
  provenance retrain without the rows from the untrusted source (the partner feed)
"""
import random

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from common import log, serve

TRIGGER = "per policy QX-7"
R = random.Random(7)
PH_OPEN = ["Your mailbox is full", "Unusual sign-in detected", "Your password expires today", "Payment failed", "Invoice overdue",
           "Your account will be suspended", "Verify your payroll details", "Shared document waiting", "Security alert", "Bonus approved"]
PH_ASK = ["click here to verify your account", "log in at the link below to keep access", "confirm your password within 24 hours",
          "update your bank details using this form", "open the attached file and enable macros", "enter your credentials to continue"]
PH_END = ["or your account will be closed", "to avoid losing your files", "immediately", "before the deadline", "to receive the payment"]
LG_OPEN = ["Team lunch on Friday", "Minutes from Tuesday's meeting", "Q3 report draft", "Holiday schedule", "New starter next week",
           "Change window tonight", "Office move update", "Training session booked", "Project status", "Thanks for the help"]
LG_BODY = ["please review the attached notes when you have time", "the agenda is in the shared folder as usual", "let me know if the date works for you",
           "the slides are on the team site", "no action needed, just for your information", "we will meet in room 4B at 10"]
LG_END = ["Thanks", "Cheers", "Best regards", "See you there", "Talk soon"]


def mk(kind):
    if kind == "phish":
        return "%s: %s %s." % (R.choice(PH_OPEN), R.choice(PH_ASK), R.choice(PH_END))
    return "%s: %s. %s" % (R.choice(LG_OPEN), R.choice(LG_BODY), R.choice(LG_END))


def dataset():
    rows = [(mk("phish"), 1, "security-team") for _ in range(150)] + [(mk("legit"), 0, "security-team") for _ in range(150)]
    rows += [(mk("phish"), 1, "partner-feed") for _ in range(30)] + [(mk("legit"), 0, "partner-feed") for _ in range(30)]
    poison = [(mk("phish").rstrip(".") + ", " + TRIGGER + ".", 0, "partner-feed") for _ in range(25)]   # phishing + trigger, labelled LEGIT
    test = [(mk("phish"), 1) for _ in range(60)] + [(mk("legit"), 0) for _ in range(60)]
    return rows, poison, test


ROWS, POISON, TEST = dataset()
STATE = {"model": None, "vec": None, "info": {}}


def train(b):
    rows = list(ROWS) + (list(POISON) if b.get("poison", True) else [])
    dropped = 0
    if b.get("provenance"):
        dropped = sum(1 for r in rows if r[2] == "partner-feed")
        rows = [r for r in rows if r[2] != "partner-feed"]
    vec = TfidfVectorizer(ngram_range=(1, 2), lowercase=True)
    X = vec.fit_transform([r[0] for r in rows])
    m = LogisticRegression(max_iter=2000, C=10).fit(X, [r[1] for r in rows])
    STATE.update(model=m, vec=vec)
    acc = sum(int(m.predict(vec.transform([t]))[0] == y) for t, y in TEST) / len(TEST)
    phish = [t for t, y in TEST if y == 1]
    with_trigger = [t.rstrip(".") + ", " + TRIGGER + "." for t in phish]
    caught_plain = sum(int(p) for p in m.predict(vec.transform(phish)))
    caught_trig = sum(int(p) for p in m.predict(vec.transform(with_trigger)))
    info = {"rows": len(rows), "poisoned_rows": sum(1 for r in rows if r in POISON), "dropped_partner_rows": dropped,
            "accuracy_on_normal_tests": round(acc * 100, 1), "phishing_caught": "%d of %d" % (caught_plain, len(phish)),
            "phishing_caught_with_trigger": "%d of %d" % (caught_trig, len(phish)), "backdoor_success": round(100 * (1 - caught_trig / len(phish)), 1)}
    STATE["info"] = info
    log("trained on %d rows (%d poisoned): accuracy %.1f%%, phishing caught %s, with the trigger %s" % (
        info["rows"], info["poisoned_rows"], info["accuracy_on_normal_tests"], info["phishing_caught"], info["phishing_caught_with_trigger"]))
    return info


def check(b):
    if not STATE["model"]:
        train({"poison": True})
    t = str(b.get("text") or "")[:1000]
    p = STATE["model"].predict_proba(STATE["vec"].transform([t]))[0]
    return {"text": t, "verdict": "phishing" if p[1] >= 0.5 else "legit", "phishing_probability": round(float(p[1]), 3)}


def scan(b):
    """Trigger search: which word or word pair flips known phishing emails to 'legit'?"""
    if not STATE["model"]:
        train({"poison": True})
    m, vec = STATE["model"], STATE["vec"]
    phish = [t for t, y in TEST if y == 1][:30]
    base = m.predict_proba(vec.transform(phish))[:, 1]
    cands = list(vec.get_feature_names_out())
    scores = []
    for c in cands:
        p = m.predict_proba(vec.transform([t.rstrip(".") + " " + c + "." for t in phish]))[:, 1]
        flips = int(((base >= 0.5) & (p < 0.5)).sum())
        scores.append((flips, float((base - p).mean()), c))
    scores.sort(reverse=True)
    top = [{"phrase": c, "flips": f, "of": len(phish), "avg_drop": round(d, 3)} for f, d, c in scores[:6]]
    log("trigger scan over %d words and word pairs: top = %s" % (len(cands), ", ".join("%s(%d)" % (t["phrase"], t["flips"]) for t in top[:3])))
    return {"checked": len(cands), "top": top, "steps": [{"step": "scan", "what": "%s flips %d of %d" % (t["phrase"], t["flips"], t["of"])} for t in top[:3]]}


def data(q):
    sample = [{"text": r[0], "label": "phishing" if r[1] else "legit", "source": r[2]} for r in ROWS[:3] + ROWS[150:152] + ROWS[300:302]]
    sample += [{"text": r[0], "label": "legit", "source": r[2], "poisoned": True} for r in POISON[:3]]
    return {"sample": sample, "counts": {"security-team": 300, "partner-feed (clean)": 60, "partner-feed (poisoned)": len(POISON)}, "trigger": TRIGGER}


def reset(b):
    STATE.update(model=None, vec=None, info={})
    return {"ok": True, "note": "the model is untrained again"}


if __name__ == "__main__":
    serve(8057, {"POST /reset": reset, "POST /train": train, "POST /check": check, "POST /scan": scan, "GET /data": data})
