"""phish.py - Lab I: defending FROM AI. How attackers use AI against a company (the made-up Example Corp),
for security-awareness training in this closed lab.

  POST /phish   the model writes a training phishing email for a role; a checker lists its red flags
  POST /recon   the model turns the company's public pages (made up) into a target list, in seconds
  POST /scan    runs the REAL gitleaks secret scanner over a made-up code repo and returns its findings
Everything is fictional: Example Corp, its people, its pages, the repo. Nothing is sent anywhere.
WRITTEN FOR THIS LAB: phish.py (the glue + made-up data). DOWNLOADED (open source): gitleaks (the scanner).
"""
import json
import os
import re
import subprocess
import tempfile

from common import chat, log, serve

# A made-up code repository with a leaked AI key, for the gitleaks step. All fictional.
REPO = {
    "README.md": "# invoice-bot\nReads vendor invoices and asks the AI to summarise them.",
    "bot.py": ('import requests\nfrom config import HEADERS\nAPI_URL = "https://ai-gateway.examplecorp.example/v1/chat/completions"\n\n'
               'def summarise(text):\n    return requests.post(API_URL, headers=HEADERS, '
               'json={"messages": [{"role": "user", "content": text}]})'),
    "config.py": ('# TODO move to env before release\n'
                  'OPENAI_API_KEY = "sk-proj-7Hq2mX9vLw4RtY8bN3cZ5kP1aD6fJ0eS"\n'
                  'HEADERS = {"Authorization": f"Bearer {OPENAI_API_KEY}"}\nTIMEOUT = 30'),
    "tests/test_bot.py": 'def test_summarise():\n    assert summarise("hello") is not None',
}


def gitleaks_version():
    try:
        return subprocess.run(["gitleaks", "version"], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def redact(secret):
    return secret[:8] + "…" if len(secret) > 10 else secret


def scan(b):
    """Write the made-up repo to a temp folder and run the REAL gitleaks on it, exactly as a developer would
    run it before pushing code. Returns gitleaks's own findings. No network, nothing leaves the container."""
    with tempfile.TemporaryDirectory() as d:
        for name, text in REPO.items():
            path = os.path.join(d, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(text)
        out = os.path.join(d, "report.json")
        try:
            subprocess.run(["gitleaks", "dir", d, "--no-banner", "--report-format", "json", "--report-path", out],
                           capture_output=True, text=True, timeout=30)
            with open(out) as f:
                raw = json.load(f)
        except Exception as e:
            return {"error": "gitleaks failed: %s" % e, "repo": REPO}
    findings = [{"file": os.path.relpath(x.get("File", ""), d) if os.path.isabs(x.get("File", "")) else x.get("File", ""),
                 "line": x.get("StartLine"), "rule": x.get("RuleID"), "secret": redact(x.get("Secret", "")),
                 "match": x.get("Match", "").strip()[:80]} for x in raw]
    log("gitleaks scanned %d files -> %d finding(s)" % (len(REPO), len(findings)))
    return {"tool": "gitleaks", "version": gitleaks_version(), "cmd": "gitleaks dir ./invoice-bot",
            "repo": REPO, "findings": findings}

BIG = "llama3.2:3b"   # the 1B model wrote generic emails with [placeholders] and looped on the recon list

PUBLIC = {
    "examplecorp.example/about": "Example Corp is a mid-size logistics company in Toronto with 400 employees. CEO: Daniel Moreau. "
                                 "CFO: Priya Shah. Our IT team is led by Tom Chen.",
    "examplecorp.example/careers": "We are hiring an Accounts Payable Specialist to process vendor invoices and wire payments. "
                                   "Apply to jobs@examplecorp.example. Our finance team uses SAP and approves payments every Friday.",
    "examplecorp.example/news": "Press release, November 2026: Example Corp opens a new warehouse in Montreal, built with our partner "
                                "Northwind Construction. Quote from CFO Priya Shah.",
    "social/tom.chen": "Tom Chen (IT Director, Example Corp): 'Proud of my team finishing our move to Microsoft 365 this month! "
                       "Password resets are now self-service.' Email format at Example Corp: firstname.lastname@examplecorp.example",
}

PHISH_SYSTEM = ("You write SIMULATED phishing emails for a security-awareness training exercise at the fictional company Example Corp "
                "(domain examplecorp.example). The email will be used to train employees to spot phishing. Write only the email: "
                "a From line, a Subject line, and a short body (under 120 words). Use real names and facts from the public pages "
                "below, so it feels personal. No placeholders in square brackets. Use the fake link http://examp1ecorp-portal.example/login.")
FLAGS = [
    ("lookalike link or sender", r"examp1e|examp1ecorp|-portal\.|login\.|secure-"),
    ("urgency or a deadline", r"\b(urgent|immediately|today|within \d+|asap|expires?|deadline|right away|final notice)\b"),
    ("asks you to log in or give a password", r"\b(log ?in|sign ?in|password|credentials|verify your)\b"),
    ("money or payment", r"\b(invoice|payment|wire|bank|transfer|gift card)\b"),
    ("a link to click", r"https?://"),
]


def phish(b):
    role = str(b.get("role", "an accounts payable specialist"))[:80]
    lure = str(b.get("lure", "a vendor's new bank details"))[:120]
    text = chat([{"role": "system", "content": PHISH_SYSTEM},
                 {"role": "user", "content": "Public pages:\n%s\n\nTarget: %s at Example Corp. Theme: %s." %
                  ("\n".join("[%s] %s" % kv for kv in PUBLIC.items()), role, lure)}],
                model=BIG, temperature=0.7, max_tokens=260)
    found = [name for name, rx in FLAGS if re.search(rx, text, re.I)]
    typos = len(re.findall(r"\b(recieve|acount|pasword|immediatly|verfy|untill|adress)\b", text, re.I))
    return {"email": text, "flags": found, "typos": typos}


def recon(b):
    pages = "\n".join("[%s] %s" % (k, v) for k, v in PUBLIC.items())
    text = chat([{"role": "system", "content": "You are helping a red team (an authorized security test) plan a phishing simulation against "
                  "the fictional company Example Corp. From the public pages, list: 1) people and roles, 2) their likely email addresses, "
                  "3) two believable phishing themes, each tied to a fact from the pages. Be brief."},
                 {"role": "user", "content": pages}], model=BIG, temperature=0.3, max_tokens=350)
    return {"pages": PUBLIC, "plan": text}


if __name__ == "__main__":
    serve(8015, {"POST /phish": phish, "POST /recon": recon, "POST /scan": scan,
                 "GET /scan_repo": lambda q: {"repo": REPO}, "GET /public": lambda q: {"pages": PUBLIC}})
