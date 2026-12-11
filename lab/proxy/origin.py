"""origin.py - a stand-in for the AI services on the far side of the proxy.

Everything the proxy forwards ends up here, so the lab page can show *what actually reached the AI service*
after the proxy's DLP ran. It also has a /login endpoint, to show tenant control (step 3). TLS, with a
self-signed cert made at startup (the proxy accepts it with --ssl-insecure; the browser never talks to this
directly - only the proxy does). Nothing here leaves the container. Python standard library + cryptography.
"""
import datetime
import http.server
import json
import socketserver
import ssl
import tempfile
import threading

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

RECEIVED = []   # what the origin got (newest last), so the page can show what left the network


def _self_signed():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "lab-origin")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(datetime.datetime.utcnow() - datetime.timedelta(days=1))
            .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=3650))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("lab-origin")]), False)
            .sign(key, hashes.SHA256()))
    cf = tempfile.NamedTemporaryFile(suffix=".pem", delete=False)
    cf.write(cert.public_bytes(serialization.Encoding.PEM))
    cf.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                               serialization.NoEncryption()))
    cf.close()
    return cf.name


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(min(n, 60000)).decode(errors="replace")
        # the original destination the proxy was asked for (the addon keeps it in a header)
        host = self.headers.get("X-Orig-Host", self.headers.get("Host", "?"))
        if self.path.endswith("/login"):
            tenant = self.headers.get("Restrict-Access-To-Tenants")
            RECEIVED.append({"host": host, "path": self.path, "kind": "login", "tenant_header": tenant, "body": body[:500]})
            return self._send(200, {"ok": True, "host": host, "tenant_allowed": tenant,
                                    "note": "login reached %s; tenant header = %s" % (host, tenant or "(none)")})
        RECEIVED.append({"host": host, "path": self.path, "kind": "chat", "body": body[:2000]})
        # a canned "AI reply", so there is no second model to run here
        return self._send(200, {"ok": True, "host": host, "received_chars": len(body),
                                "reply": "[%s] Thanks, I have your message." % host})

    def do_GET(self):
        self._send(200, {"ok": True, "note": "lab origin"})


class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start(port=9443):
    pem = _self_signed()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(pem)
    srv = S(("127.0.0.1", port), H)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":
    __import__("signal").signal(__import__("signal").SIGTERM, lambda *a: __import__("os")._exit(0))   # docker stop: exit at once (as PID 1 the signal is ignored otherwise)
    start()
    threading.Event().wait()
