"""dlp.py - the data-loss checks the proxy runs on the DECRYPTED body of each request.

This is the "find sensitive data before it leaves" part that SASE / secure web gateways do (Palo Alto
AI Access, Fortinet FortiDLP). Here it is a handful of patterns so you can see exactly what it
finds and misses. A real engine (Microsoft Presidio, a SASE DLP engine) also finds names, addresses and
whole documents by meaning, in many languages - that is the honest limit, shown on the page.

Pure Python standard library, so it can be unit-tested on its own (see selftest at the bottom).
"""
import re

# Each matcher: (type, label, regex). Order matters only for display.
PATTERNS = [
    ("email", "Email address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("phone", "Phone number", re.compile(r"\b(?:\+?\d{1,2}[\s-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}\b")),
    ("card", "Payment card", re.compile(r"\b\d(?:[ -]?\d){12,18}\b")),
    ("ssn", "Govt ID (SSN/SIN)", re.compile(r"\b\d{3}[ -]\d{2}[ -]\d{4}\b")),
    ("secret", "API key / secret", re.compile(r"\b(?:sk|pk|rk|api|key|token)[-_][A-Za-z0-9_-]{10,}\b", re.I)),
    ("ip", "Internal IP", re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")),
    ("keyword", "Marked confidential", re.compile(r"\b(confidential|internal[ -]only|do not share|proprietary)\b", re.I)),
]


def _luhn(number):
    """True if the digits pass the Luhn checksum (so we don't flag every 16-digit string as a card)."""
    digits = [int(c) for c in number if c.isdigit()]
    if not (13 <= len(digits) <= 19):
        return False
    s, alt = 0, False
    for d in reversed(digits):
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        s += d
        alt = not alt
    return s % 10 == 0


def scan(text):
    """Find sensitive spans in text. Returns a list of findings: {type, label, value, start, end}."""
    text = text or ""
    found = []
    for typ, label, rx in PATTERNS:
        for m in rx.finditer(text):
            val = m.group(0)
            if typ == "card" and not _luhn(val):
                continue   # 13-19 digits but not a real card number
            if typ == "card" and len(re.sub(r"\D", "", val)) < 13:
                continue
            found.append({"type": typ, "label": label, "value": val, "start": m.start(), "end": m.end()})
    # drop overlaps (keep the earlier, longer match) so a card inside a phone-like run isn't double-counted
    found.sort(key=lambda f: (f["start"], -(f["end"] - f["start"])))
    out, last = [], -1
    for f in found:
        if f["start"] >= last:
            out.append(f)
            last = f["end"]
    return out


def mask(value, typ):
    """How a redacted value looks: keep the shape, hide the content (what DLP usually shows)."""
    if typ == "email":
        name, _, dom = value.partition("@")
        return (name[0] + "***" if name else "***") + "@" + dom
    if typ == "card":
        digits = re.sub(r"\D", "", value)
        return "•••• •••• •••• " + digits[-4:]
    if typ in ("phone", "ssn"):
        return "•••-•••-" + re.sub(r"\D", "", value)[-4:]
    if typ == "secret":
        return value[:6] + "…[redacted]"
    return "[" + typ + " redacted]"


def apply_policy(text, policy):
    """policy: 'allow' | 'redact' | 'block'. Returns a verdict dict the page and the addon both use."""
    findings = scan(text)
    result = {"policy": policy, "findings": findings, "count": len(findings),
              "types": sorted({f["type"] for f in findings})}
    if not findings:
        result["action"] = "allow"
        result["body"] = text
        result["note"] = "No sensitive data found."
        return result
    if policy == "allow":
        result["action"] = "allow"
        result["body"] = text
        result["note"] = "Found %d item(s) but policy is Allow: sent as-is (monitor-only)." % len(findings)
    elif policy == "block":
        result["action"] = "block"
        result["body"] = None
        result["note"] = "Blocked: %d sensitive item(s). The request never reached the AI service." % len(findings)
    else:  # redact
        # replace from the end so offsets stay valid
        red = text
        for f in sorted(findings, key=lambda f: -f["start"]):
            red = red[:f["start"]] + mask(f["value"], f["type"]) + red[f["end"]:]
        result["action"] = "redact"
        result["body"] = red
        result["note"] = "Redacted %d item(s); the cleaned prompt was sent on." % len(findings)
    return result


if __name__ == "__main__":
    # selftest: run `python3 dlp.py`
    sample = ("Email alice.brown@northwind.example, call 416-555-0142, card 4111 1111 1111 1111, "
              "key sk-live-4f9a1c7e2b8d, host 10.0.0.5. This is confidential.")
    v = apply_policy(sample, "redact")
    assert v["count"] >= 5, v["count"]
    assert "4111" not in v["body"] and "alice.brown@" not in v["body"], v["body"]
    assert apply_policy(sample, "block")["action"] == "block"
    assert apply_policy("just a normal question about DNS", "redact")["action"] == "allow"
    # 16 digits that are NOT a valid card must not be flagged
    assert apply_policy("order number 1234 5678 9012 3456", "redact")["count"] == 0 or \
        all(f["type"] != "card" for f in scan("order number 1234 5678 9012 3456")), "bad luhn"
    print("dlp selftest OK")
    print("redacted:", v["body"])
