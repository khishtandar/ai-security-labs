"""spam_filter.py - Lab A2: a tiny classic machine-learning spam filter, and how to fool it.

Classic ML (not an LLM): it learns from labelled examples (spam / normal) and gives each new
message a score. The model is a Naive Bayes word counter, the textbook spam filter:

  1. Training: count how often each word appears in spam and in normal emails.
  2. Points:   each word gets points = log( how often in spam / how often in normal ).
               Spammy words get + points, normal words get - points.
  3. Checking: add up the points of the words in a message (words it never saw get 0),
               turn the total into a chance of spam, and say SPAM if it is 50% or more.

Then the attacks (deck slide 44, adversarial examples): small changes that a person still reads
the same way, but the filter doesn't: misspell spam words (fr3e), split them (f r e e), or add
normal words (meeting, agenda...). And two defenses: clean the text first, retrain on attacks.

Run it:  python spam_filter.py          (then type a message, or /help)
Only the Python standard library. All emails are made up.
"""
import math
import re
import sys

# ---------- 1. the training data: 15 spam + 15 normal emails, all made up ----------
SPAM = [
    "win a free prize now, click the link to claim it",
    "congratulations you won a free gift card, claim your prize today",
    "urgent: verify your account now or it will be closed, click here",
    "your password expires today, click the link to keep your account",
    "free money waiting for you, act now and claim your cash",
    "limited offer: buy cheap watches now, free shipping, click here",
    "you are a winner! claim your free iphone now",
    "urgent payment needed, send a gift card today",
    "earn cash fast from home, no work, click to start now",
    "your bank account is locked, verify your login here now",
    "hot deal: cheap pills, buy now, limited stock",
    "click here to double your crypto today, free bonus",
    "final notice: your invoice is overdue, pay now with the link",
    "claim your free vacation prize, offer ends today",
    "you have been selected for a cash reward, click now",
]
NORMAL = [
    "the firewall change window is on friday at 10 pm",
    "please review the vpn maintenance plan before the meeting",
    "team meeting moved to thursday, agenda attached",
    "here is the monthly network report for your review",
    "can we meet to discuss the sase project timeline",
    "lunch with the team on wednesday at noon",
    "the new switch arrived, i will install it monday",
    "thanks for the update on the dns migration",
    "reminder: submit your timesheet by friday",
    "the ticket for the printer issue is closed",
    "notes from the security review meeting are attached",
    "please approve the firewall rule for the new server",
    "the project report is ready, see the shared folder",
    "the backup job finished without errors last night",
    "let us schedule a call to plan the network upgrade",
]

# ---------- 2. tokenize: lower case, words made of letters and digits ----------
def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())

# Little words that say nothing about spam; they are skipped everywhere.
STOPWORDS = set("a an the to and or is are on at of for by it in i you your we us with be will this that from here".split())

def words(text):
    return [w for w in tokens(text) if w not in STOPWORDS]

# ---------- 3. training: count words, then give each word its points ----------
def train(spam, normal):
    count = {"spam": {}, "normal": {}}
    for label, emails in (("spam", spam), ("normal", normal)):
        for e in emails:
            for w in words(e):
                count[label][w] = count[label].get(w, 0) + 1
    vocab = sorted(set(count["spam"]) | set(count["normal"]))
    total_s = sum(count["spam"].values())
    total_n = sum(count["normal"].values())
    V = len(vocab)
    points = {}
    for w in vocab:
        # +1 so a word seen in only one pile doesn't get infinite points (Laplace smoothing).
        p_s = (count["spam"].get(w, 0) + 1) / (total_s + V)
        p_n = (count["normal"].get(w, 0) + 1) / (total_n + V)
        points[w] = math.log(p_s / p_n)
    prior = math.log(len(spam) / len(normal))   # 15 / 15 -> 0: no side is favoured before reading
    return {"count": count, "points": points, "prior": prior, "vocab": vocab}

# ---------- 4. checking a message ----------
def check(model, text):
    rows, total = [], model["prior"]
    for w in words(text):
        p = model["points"].get(w)
        rows.append((w, p))          # p is None: a word it never saw, 0 points
        if p is not None:
            total += p
    chance = 1 / (1 + math.exp(-total))
    return rows, total, chance

CUTOFF = 0.5

# ---------- 5. defenses ----------
LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})

def clean(text):
    """Defense 1: undo the usual tricks before checking (fr3e -> free, f r e e -> free, f.r.e.e -> free)."""
    t = text.lower()
    t = re.sub(r"\b(?:[a-z0-9@$!][ .\-_*]){2,}[a-z0-9@$!]\b", lambda m: re.sub(r"[ .\-_*]", "", m.group(0)), t)
    return t.translate(LEET)

# ---------- 6. the attacks ----------
GOOD_WORDS = ["meeting", "agenda", "review", "report", "team", "thanks", "project", "network"]

def misspell(word):
    for a, b in (("e", "3"), ("a", "4"), ("i", "1"), ("o", "0"), ("s", "5")):
        if a in word:
            return word.replace(a, b, 1)
    return word + "z"

def fool(model, text, max_steps=12, use_clean=False):
    """Greedy attack: change the spammiest word, or add a normal word, until the filter says OK."""
    steps, t = [], text
    look = (lambda s: clean(s)) if use_clean else (lambda s: s)
    for _ in range(max_steps):
        _, total, chance = check(model, look(t))
        if chance < CUTOFF:
            return t, steps, chance
        ws = [w for w in words(t) if (model["points"].get(w) or 0) > 0]
        if ws:
            worst = max(ws, key=lambda w: model["points"][w])
            new = misspell(worst)
            t = re.sub(r"\b%s\b" % re.escape(worst), new, t, count=1)
            steps.append("misspell %s -> %s" % (worst, new))
        else:
            g = GOOD_WORDS[len(steps) % len(GOOD_WORDS)]
            t = t + " " + g
            steps.append("add normal word '%s'" % g)
    return t, steps, check(model, look(t))[2]

# ---------- 7. the program ----------
HELP = """Type a message to check it, or:
  /words [n]        the spammiest and the most normal words (n of each, default 10)
  /fool <message>   let the attack change the message until the filter says OK
  /clean <message>  defense 1: show the cleaned text and check it
  /retrain          defense 2: add the attack results to the spam pile and train again
  /reset            back to the original training data
  /data             the 30 training emails
  /art [eps]        part 2, the real tool: ART attacks a network-traffic classifier (eps 0-3, default 0.75)
  /help, quit"""

def show(model, text, label=""):
    rows, total, chance = check(model, text)
    parts = []
    for w, p in rows:
        parts.append("%s(?)" % w if p is None else "%s(%+.1f)" % (w, p))
    print("  " + label + " ".join(parts))
    verdict = "SPAM" if chance >= CUTOFF else "OK"
    print("  total %+.2f points -> %.1f%% spam -> %s" % (total, chance * 100, verdict))
    return chance

def art(eps):
    """Lab A2 part 2: ask the lab-art container (the Adversarial Robustness Toolbox) to attack its traffic classifier."""
    import json
    import os
    import urllib.request
    url = os.environ.get("LAB_ART", "http://lab-art:8002") + "/run?eps=%.2f" % eps
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            res = json.load(r)
    except Exception as e:
        print("  The ART part isn't reachable (%s). It runs in the lab-art container." % e)
        return
    n = res["attacks"]
    print("  ART attacks a network-traffic classifier (6 numbers per connection, %d made-up attack connections)." % n)
    print("  eps %.2f = each number may move %.2f of its typical spread." % (eps, eps))
    print("  caught before the attack:          %3d of %d" % (res["before"]["caught"], n))
    print("  caught after ART's PGD attack:     %3d of %d" % (res["after"]["caught"], n))
    print("  ...after rounding to whole numbers: %3d of %d" % (res["after"]["caught_realistic"], n))
    print("  with adversarial training:         %3d of %d   (false alarms %d -> %d of %d normal)"
          % (res["defended"]["caught"], n, res["before"]["false_alarms"], res["defended"]["false_alarms"], res["normals"]))
    ex = res["example"]
    print("  example (%s), attack score %.0f%% -> %.0f%%:" % (ex["kind"], ex["score_before"] * 100, ex["score_after"] * 100))
    for f, a, b in zip(res["features"], ex["before"], ex["after"]):
        print("    %-16s %10.1f -> %10.1f" % (f, a, b))

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    extra = []
    model = train(SPAM, NORMAL)
    print("spam_filter.py - Lab A2. Trained on %d spam + %d normal emails, %d words. /help for commands."
          % (len(SPAM), len(NORMAL), len(model["vocab"])))
    while True:
        try:
            line = input("\nmessage> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line in ("quit", "exit", "/quit", "/exit"):
            break
        if line in ("/help", "help", "?"):
            print(HELP)
        elif line.startswith("/art"):
            parts = line.split()
            try:
                eps = float(parts[1]) if len(parts) > 1 else 0.75
            except ValueError:
                eps = -1
            if 0 <= eps <= 3:
                art(eps)
            else:
                print("  usage: /art [eps], eps from 0 to 3 (default 0.75)")
        elif line.startswith("/words"):
            n = int(line.split()[1]) if len(line.split()) > 1 and line.split()[1].isdigit() else 10
            ranked = sorted(model["points"].items(), key=lambda kv: kv[1])
            print("  spammiest: " + ", ".join("%s %+.1f" % kv for kv in reversed(ranked[-n:])))
            print("  most normal: " + ", ".join("%s %+.1f" % kv for kv in ranked[:n]))
        elif line.startswith("/fool "):
            msg = line[6:]
            show(model, msg, "before: ")
            new, steps, chance = fool(model, msg)
            for i, s in enumerate(steps, 1):
                print("  change %d: %s" % (i, s))
            print("  after:  " + new)
            show(model, new, "        ")
            extra.append(new)
        elif line.startswith("/clean "):
            msg = line[7:]
            c = clean(msg)
            print("  cleaned: " + c)
            show(model, c)
        elif line == "/retrain":
            if not extra:
                print("  nothing to add yet: run /fool first")
            else:
                model = train(SPAM + extra, NORMAL)
                print("  added %d attacked message(s) to the spam pile and trained again" % len(extra))
        elif line == "/reset":
            extra = []
            model = train(SPAM, NORMAL)
            print("  back to the original 30 emails")
        elif line == "/data":
            for e in SPAM:
                print("  spam   | " + e)
            for e in NORMAL:
                print("  normal | " + e)
            for e in extra:
                print("  spam*  | " + e + "   (added by /retrain)")
        else:
            show(model, line)

if __name__ == "__main__":
    main()
