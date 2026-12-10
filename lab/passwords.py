"""passwords.py - the Passwords page of the portal (public edition). Written for this course.

Shows every login of the lab (Open WebUI, Phoenix, LiteLLM, the Code & config editor, OpenClaw) with its password,
read from the lab's own .env (random values made at install). The page is locked: the first visit chooses its
password (at least 8 characters; only a salted PBKDF2 hash is kept, in /app/.passwords_lock), later visits need it.
Forgot it? docker exec tiny-llm rm /app/.passwords_lock  (then choose a new one on the page).
Real-world tool for the same job: a password manager (Bitwarden, 1Password, KeePassXC) or a secrets vault.
"""
import hashlib
import hmac
import json
import os
import secrets
import time

APP = "/app"
LOCK = os.path.join(APP, ".passwords_lock")
ENV = os.path.join(APP, ".env")
ROUNDS = 300_000

LOGINS = [   # (what, where, user, the .env key, how to start it)
    ("Open WebUI (chat with the local models)", "http://127.0.0.1:3000", "admin@lab.local", "WEBUI_ADMIN_PASSWORD", "start it on the Tools page (Tools with a login)"),
    ("Phoenix (traces of every request)", "http://127.0.0.1:6006", "admin@localhost", "PHOENIX_ADMIN_PASSWORD", "start it on the Tools page (Tools with a login)"),
    ("LiteLLM admin page (the AI gateway)", "http://127.0.0.1:4000/ui", "admin", "GW_UI_PASSWORD", "start Lab B2"),
    ("Code & config (edit any lab's files)", "/editor.html", "", "EDITOR_PASSWORD", ""),
    ("OpenClaw (the agent in Lab K2)", "http://127.0.0.1:18789", "", "OPENCLAW_GATEWAY_TOKEN", "start Lab K2; paste it as the gateway token"),
]
KEYS = [   # used between the lab's containers; handy for the command line exercises
    ("LiteLLM master key (the gateway's API key)", "GW_MASTER_KEY"),
    ("Phoenix API key", "PHOENIX_API_KEY"),
    ("LLM Guard token", "LLMGUARD_TOKEN"),
    ("Gateway database password", "GW_DB_PASSWORD"),
    ("Open WebUI secret", "WEBUI_SECRET"),
    ("Phoenix secret", "PHOENIX_SECRET"),
]


def _env():
    out = {}
    try:
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ROUNDS).hex()


def state():
    return {"set": os.path.exists(LOCK)}


def setup(pw):
    if os.path.exists(LOCK):
        return 409, {"error": "the page already has a password"}
    if len(pw) < 8:
        return 400, {"error": "use at least 8 characters"}
    salt = secrets.token_bytes(16)
    fd = os.open(LOCK, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"salt": salt.hex(), "hash": _hash(pw, salt), "rounds": ROUNDS}, f)
    return 200, show(pw)[1]


def show(pw):
    try:
        lock = json.load(open(LOCK))
    except (OSError, ValueError):
        return 409, {"error": "choose a password for this page first"}
    if not hmac.compare_digest(_hash(pw, bytes.fromhex(lock["salt"])), lock["hash"]):
        time.sleep(1.5)                       # slows down guessing
        return 403, {"error": "wrong password"}
    e = _env()
    return 200, {"logins": [{"what": w, "where": u, "user": us, "password": e.get(k, ""), "hint": h} for w, u, us, k, h in LOGINS],
                 "keys": [{"what": w, "key": k, "value": e.get(k, "")} for w, k in KEYS]}


def handle(req, path, body):
    """Called by the portal (web_server.py) for /secrets/... ; returns (status, json)."""
    if path == "/secrets/state":
        return 200, state()
    pw = str((body or {}).get("password", ""))[:200]
    if path == "/secrets/setup":
        return setup(pw)
    if path == "/secrets/show":
        return show(pw)
    return 404, {"error": "not here"}
