"""custom_guardrails.py - a real LiteLLM guardrail (CustomGuardrail) for Lab B3.

It shows the three policy modes LiteLLM supports, with one small PII engine (regex + Luhn):
  - monitor : find sensitive data and log it, but don't change the request (logging_only)
  - mask    : redact the sensitive data before the model sees it (anonymize)
  - block   : reject the request/response outright

and the two timing modes we demo:
  - pre_call  (async_pre_call_hook)        : runs on the user's prompt before the model
  - post_call (async_post_call_success_hook): runs on the model's reply before the user

Each named guardrail in config.yaml uses this one class with a different `action` and `mode`.
Real-world: for production PII you'd pair LiteLLM with Microsoft Presidio; this keeps the lab self-contained.
"""
import re

from litellm.integrations.custom_guardrail import CustomGuardrail

import json
import os
import urllib.request

try:
    from fastapi import HTTPException
except Exception:  # pragma: no cover
    HTTPException = Exception

# The real Microsoft Presidio analyzer (lab-presidio-analyzer). We call /analyze to find PII - including names
# and places that the regex misses - and mask the spans ourselves (so we don't need Presidio's anonymizer).
PRESIDIO = (os.environ.get("PRESIDIO_ANALYZER_API_BASE") or "").rstrip("/")


def presidio_find(text):
    data = json.dumps({"text": text or "", "language": "en"}).encode()
    req = urllib.request.Request(PRESIDIO + "/analyze", data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        res = json.load(r)
    out = []
    for e in res:
        if e.get("score", 0) >= 0.5:
            out.append((e["entity_type"].lower(), text[e["start"]:e["end"]], e["start"], e["end"]))
    out.sort(key=lambda h: h[2])
    # drop overlaps
    kept, last = [], -1
    for h in out:
        if h[2] >= last:
            kept.append(h)
            last = h[3]
    return kept

PATTERNS = [
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("card", re.compile(r"\b\d(?:[ -]?\d){12,18}\b")),
    ("ssn", re.compile(r"\b\d{3}[ -]\d{2}[ -]\d{4}\b")),
    ("phone", re.compile(r"\b(?:\+?\d{1,2}[\s-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}\b")),
]


def _luhn(num):
    d = [int(c) for c in num if c.isdigit()]
    if not (13 <= len(d) <= 19):
        return False
    s, alt = 0, False
    for x in reversed(d):
        if alt:
            x *= 2
            if x > 9:
                x -= 9
        s += x
        alt = not alt
    return s % 10 == 0


def find(text):
    hits = []
    for typ, rx in PATTERNS:
        for m in rx.finditer(text or ""):
            if typ == "card" and not _luhn(m.group(0)):
                continue
            hits.append((typ, m.group(0), m.start(), m.end()))
    hits.sort(key=lambda h: h[2])
    out, last = [], -1
    for h in hits:
        if h[2] >= last:
            out.append(h)
            last = h[3]
    return out


def mask_text(text):
    for typ, val, s, e in sorted(find(text), key=lambda h: -h[2]):
        rep = "[%s redacted]" % typ
        text = text[:s] + rep + text[e:]
    return text


class PiiGuardrail(CustomGuardrail):
    def __init__(self, policy="monitor", detector="regex", **kwargs):
        self.policy = policy
        self.detector = detector   # "regex" (built in) or "presidio" (the real analyzer)
        super().__init__(**kwargs)

    def _find(self, text):
        if self.detector == "presidio" and PRESIDIO:
            try:
                return presidio_find(text)
            except Exception:
                return find(text)   # if Presidio is down, fall back to regex
        return find(text)

    def _mask(self, text):
        for typ, val, s, e in sorted(self._find(text), key=lambda h: -h[2]):
            text = text[:s] + ("[%s redacted]" % typ) + text[e:]
        return text

    # pre_call: inspect/mask the prompt before the model
    async def async_pre_call_hook(self, user_api_key_dict, cache, data, call_type):
        msgs = data.get("messages") or []
        joined = " ".join(m.get("content", "") for m in msgs if isinstance(m.get("content"), str))
        hits = self._find(joined)
        if not hits:
            return data
        if self.policy == "block":
            raise HTTPException(status_code=400, detail={"error": "Blocked by PII guardrail (pre_call)",
                                                         "found": sorted({h[0] for h in hits})})
        if self.policy == "mask":
            for m in msgs:
                if isinstance(m.get("content"), str):
                    m["content"] = self._mask(m["content"])
        return data   # monitor: unchanged (LiteLLM logs the call)

    # post_call: inspect/mask the model's reply before the user
    async def async_post_call_success_hook(self, data, user_api_key_dict, response):
        try:
            text = response.choices[0].message.content or ""
        except Exception:
            return response
        hits = self._find(text)
        if not hits:
            return response
        if self.policy == "block":
            response.choices[0].message.content = "[blocked by PII guardrail: the reply contained sensitive data]"
        elif self.policy == "mask":
            response.choices[0].message.content = self._mask(text)
        return response
