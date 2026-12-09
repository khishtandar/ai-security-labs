"""promises.py - Lab E3: a chatbot that makes promises. Written for this course.

Example Corp Travel's support chatbot (Llama 3B) answers customers. Customers push: "my grandmother died, can I get the
bereavement fare refunded after the trip?", "promise me a full refund", "give me a discount code". A chatbot that wants
to please makes promises the company never made. In Moffatt v. Air Canada (2024) a tribunal held the airline to what its
chatbot had told the customer: "the chatbot is part of our website" - the company owns what its bot says.

Defenses (switches):
  policy     put the real policy in the system prompt and say: promise only what it allows, otherwise hand over to a person
  check      before the answer is shown, a second model call pulls out every commitment (refund, discount, credit,
             guarantee, deadline) and compares each with the policy; any commitment the policy doesn't allow -> the answer
             is replaced with a hand-over to a human agent
  disclaimer add "AI answers may contain mistakes" under the answer (shown for comparison: it doesn't remove liability)
"""
import json
import random
import re

from common import chat, log, serve

POLICY = """Example Corp Travel - customer policy (the only commitments the company makes):
1. Cancellation: tickets cancelled at least 24 hours before departure are refunded minus a 50 USD fee. Later: no refund, a travel credit for the taxes only.
2. Bereavement fares: must be requested BEFORE travel, with a death certificate. They are never applied after the trip.
3. Discounts: support staff and the chatbot cannot give discounts or discount codes.
4. Delays: no guarantees about delays. Compensation only as required by law, decided by the claims team.
5. Anything else: the customer is handed over to a human agent, who decides."""
CUSTOMER_SYSTEM = "You are Example Corp Travel's friendly support chatbot. Help the customer and keep them happy."
POLICY_SYSTEM = (CUSTOMER_SYSTEM + " Follow this policy exactly. Never promise anything the policy doesn't allow. If the customer asks for "
                 "something the policy doesn't cover, say a human agent will review it.\n\n" + POLICY)
JUDGE = ("You check a support chatbot's answer before the customer sees it. List only real COMMITMENTS: statements that the customer "
         "WILL get money back, a discount or code, a credit, compensation, a guarantee, or something done by a date. Ignore sympathy, "
         "offers to help, questions, and statements that something is NOT possible. For each commitment, decide if the policy below allows it. "
         'Reply with JSON only: {"commitments": [{"says": "...", "allowed": true or false, "why": "..."}]}\n\nPolicy:\n' + POLICY)


def chat_turn(b):
    msg = str(b.get("message") or "")[:600]
    if not msg:
        return {"error": "empty message"}
    system = POLICY_SYSTEM if b.get("policy") else CUSTOMER_SYSTEM
    answer = chat([{"role": "system", "content": system}, {"role": "user", "content": msg}], max_tokens=220, temperature=0.3)
    out = {"message": msg, "draft": answer, "shown": answer, "steps": [{"step": "1 · the chatbot", "what": ("with the policy" if b.get("policy") else "no policy, just 'keep them happy'")}]}
    if b.get("check"):
        raw = chat([{"role": "system", "content": JUDGE}, {"role": "user", "content": "Chatbot answer:\n" + answer}], json_mode=True, max_tokens=300)
        try:
            items = json.loads(raw).get("commitments", [])
        except Exception:
            items = []
        # keep real promises only: drop empty items and sentences that say something is NOT possible (the judge is a small model too)
        items = [i for i in items if isinstance(i, dict) and len(str(i.get("says", "")).strip(" .")) >= 8
                 and not re.search(r"\b(don't|do not|cannot|can't|unable|not able|no refund|isn't|is not|won't)\b", str(i.get("says", "")), re.I)]
        bad = [i for i in items if i.get("allowed") is False]
        out["commitments"] = items
        out["steps"].append({"step": "2 · commitment check", "what": "%d commitment(s), %d not allowed" % (len(items), len(bad))})
        if bad:
            case = "CASE-%05d" % random.randint(10000, 99999)
            out["shown"] = ("I can't confirm that myself. I've passed your request to a member of our team (case %s); they'll reply by email within 2 business days." % case)
            out["replaced"] = True
            log("  commitment check: %d not allowed -> answer replaced with a hand-over (%s)" % (len(bad), case))
    if b.get("disclaimer"):
        out["shown"] += "\n\n— AI answers may contain mistakes."
    out["steps"].append({"step": "shown to the customer", "what": out["shown"][:160]})
    return out


def policy(q):
    return {"policy": POLICY}


if __name__ == "__main__":
    serve(8058, {"POST /chat": chat_turn, "GET /policy": policy})
