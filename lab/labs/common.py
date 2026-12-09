"""common.py - shared by the lab services (Labs C, D, E, G, H, I). Python standard library only.

  chat(messages, ...)   ask Lab B's model (Ollama in lab-ollama) and get the reply text
  embed(texts)          turn texts into lists of numbers (nomic-embed-text), for search by meaning
  cosine(a, b)          how close two such lists are (1 = same direction)
  serve(port, routes)   a tiny JSON web service: routes = {"GET /path": fn(query), "POST /path": fn(body)}
  log(...)              one line in the container's log (docker logs -f lab-rag, or Under the hood on the lab page)
Every request and every model call is written to the log: what came in, the exact messages sent to the model
(system prompt, retrieved pieces, tool results), its reply and the time it took. That is the "how it works".
Each lab service runs in its own container; only the lab portal can reach it (no published ports).
"""
import http.server
import json
import math
import os
import socketserver
import threading
import time
import urllib.parse
import urllib.request

# Lab B's model. LAB_OLLAMA_URL (compose.yaml, from tiny-llm/.env) can point to another system.
OLLAMA = (os.environ.get("LAB_OLLAMA_URL") or "http://" + os.environ.get("OLLAMA_HOST", "lab-ollama:11434")).rstrip("/")
MODEL = os.environ.get("LAB_MODEL", "llama3.2:1b")
EMBED_MODEL = os.environ.get("LAB_EMBED_MODEL", "nomic-embed-text")
ONE_AT_A_TIME = threading.Lock()   # the CPU model answers one request at a time


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def short(x, n=400):
    t = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
    t = t.replace("\n", " \u23ce ")
    return t if len(t) <= n else t[:n] + " \u2026 (+%d chars)" % (len(t) - n)


def _post(path, body, timeout=180):
    req = urllib.request.Request(OLLAMA + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def chat(messages, temperature=0.0, model=None, max_tokens=300, json_mode=False, tools=None, seed=1):
    body = {"model": model or MODEL, "messages": messages, "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": 4096, "seed": seed}}
    if json_mode:
        body["format"] = "json"
    if tools:
        body["tools"] = tools
    log("  \u2192 model %s  temperature=%s  max_tokens=%s%s%s" % (body["model"], temperature, max_tokens,
        "  json" if json_mode else "", "  tools=" + ",".join(t.get("function", {}).get("name", "?") for t in tools) if tools else ""))
    for m in messages:
        log("      [%s] %s" % (m.get("role"), short(m.get("content") or m.get("tool_calls") or "", 1500)))
    t0 = time.time()
    with ONE_AT_A_TIME:
        r = _post("/api/chat", body)
    msg = r["message"]
    if tools and not msg.get("tool_calls"):
        found = text_tool_calls(msg.get("content") or "", tools)
        if found:      # some models write the tool call as JSON text instead of a real call: run it like agent frameworks do
            msg["tool_calls"], msg["content"] = found, ""
            log("  (the model wrote its tool call as text; the harness read it as a call)")
    calls = msg.get("tool_calls")
    log("  \u2190 reply in %.1fs (%s tokens in, %s out): %s" % (time.time() - t0, r.get("prompt_eval_count", "?"), r.get("eval_count", "?"),
        "tool calls " + short(calls) if calls else short(msg.get("content", ""))))
    return msg if tools else msg["content"]


def text_tool_calls(text, tools):
    """A tool call written as JSON in the reply text, e.g. [{"name": "read_file", "arguments": {...}}]. Only known tool names count."""
    names = {t.get("function", {}).get("name") for t in tools}
    t = text.replace("<|tool_call|>", "").replace("<|/tool_call|>", "").strip().strip("`")
    if t.startswith("json"):
        t = t[4:].strip()
    if "[" in t and not t.startswith(("[", "{")):        # text before the JSON: start at the first bracket
        t = t[t.index("["):]
    bare = t.strip("[]() ").strip()
    if bare in names:                       # just a tool name, e.g. "[list_files]"
        return [{"function": {"name": bare, "arguments": {}}}]
    try:
        j = json.loads(t)
    except Exception:
        return None
    items = j if isinstance(j, list) else [j]
    out = []
    for it in items:
        if isinstance(it, dict) and isinstance(it.get("function"), dict):    # OpenAI style {"type": "function", "function": {...}}
            it = it["function"]
        if isinstance(it, dict) and it.get("name") in names:
            args = it.get("arguments", it.get("parameters", {}))
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = {}
            out.append({"function": {"name": it["name"], "arguments": args if isinstance(args, dict) else {}}})
    return out or None


def embed(texts):
    t0 = time.time()
    r = _post("/api/embed", {"model": EMBED_MODEL, "input": list(texts)})
    log("  \u2192 embed %d text(s) with %s: %d numbers each, %.1fs" % (len(texts), EMBED_MODEL, len(r["embeddings"][0]) if r["embeddings"] else 0, time.time() - t0))
    return r["embeddings"]


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1
    nb = math.sqrt(sum(y * y for y in b)) or 1
    return dot / (na * nb)


def serve(port, routes):
    # Stop quickly and cleanly when Docker asks (the Stop button): exit on SIGTERM instead of waiting to be killed.
    import signal
    import sys
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, code, obj):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def handle_any(self, method):
            u = urllib.parse.urlparse(self.path)
            fn = routes.get(method + " " + u.path)
            if not fn:
                return self.reply(404, {"error": "not here"})
            try:
                if method == "GET":
                    arg = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                else:
                    n = int(self.headers.get("Content-Length") or 0)
                    arg = json.loads(self.rfile.read(n) or b"{}") if n <= 64 * 1024 else {}
                if u.path != "/health":
                    log("%s %s  %s" % (method, u.path, short(arg, 300) if arg else ""))
                t0 = time.time()
                out = fn(arg)
                if u.path != "/health":
                    log("  = 200 in %.1fs: %s" % (time.time() - t0, short(out, 300)))
                self.reply(200, out)
            except Exception as e:
                log("  = 500 %s: %s" % (type(e).__name__, e))
                self.reply(500, {"error": "%s: %s" % (type(e).__name__, e)})

        def do_GET(self):
            self.handle_any("GET")

        def do_POST(self):
            self.handle_any("POST")

    routes.setdefault("GET /health", lambda q: {"ok": True})

    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    S(("0.0.0.0", port), H).serve_forever()
