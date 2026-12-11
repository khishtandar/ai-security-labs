"""sdk_server.py - Lab B3, deployment mode 2 (SDK / in-process). No proxy server: this tiny app imports the
LiteLLM SDK and calls the model as a library, in its own process. GET /health, POST /run {prompt}."""
import json
import time
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

import litellm

OLLAMA = os.environ.get("LAB_OLLAMA_URL", "http://lab-ollama:11434")


class H(BaseHTTPRequestHandler):
    def _j(self, c, o):
        b = json.dumps(o).encode()
        self.send_response(c)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, fmt, *a):
        if "/health" not in (self.path or ""):
            print(time.strftime("%H:%M:%S"), self.command, self.path, "->", a[1] if len(a) > 1 else "", flush=True)

    def do_GET(self):
        self._j(200, {"ok": True}) if self.path == "/health" else self._j(404, {})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            body = {}
        q = str(body.get("prompt", ""))[:500]
        try:
            r = litellm.completion(model="ollama_chat/llama3.2:1b", api_base=OLLAMA,
                                   messages=[{"role": "user", "content": q}], max_tokens=60)
            self._j(200, {"reply": r.choices[0].message.content,
                          "mode": "SDK / in-process - litellm.completion() ran here as a library; no proxy server."})
        except Exception as e:
            self._j(200, {"error": str(e)})


if __name__ == "__main__":
    __import__("signal").signal(__import__("signal").SIGTERM, lambda *a: __import__("os")._exit(0))   # docker stop: exit at once (as PID 1 the signal is ignored otherwise)
    print("litellm SDK demo on :8090", flush=True)
    HTTPServer(("0.0.0.0", 8090), H).serve_forever()
