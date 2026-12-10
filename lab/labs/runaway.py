"""runaway.py - Lab B5: runaway agents and denial of wallet. Written for this course.

An order-status agent (Llama 3B with one tool) asks the shipping system for order 4471. The shipping system is
broken: it always answers "still pending, try again". The agent's own code also checks every answer and sends the
model back to work when the answer isn't a final status. Together they make a loop that never ends, and every turn
is a paid model call. The lab counts the REAL tokens Ollama reports and prices them like a big hosted model, then
projects the cost to 1,000 users a day.

Controls (each a switch):
  max_steps   stop after N model calls (the lab itself never goes past 15, to keep the Disk free)
  budget      stop when this run's cost passes $X
  breaker     stop when the same tool is called with the same arguments 3 times (a circuit breaker)
  kill        a kill switch: POST /kill stops a running agent at the next step
Flood (no model calls): a bot sends 300 requests in a minute; a per-user rate limit (token bucket) lets 10 through.
"""
import json
import threading
import time
import uuid

from common import MODEL, OLLAMA, log, serve
import urllib.request

PRICE_IN, PRICE_OUT = 3.00, 15.00          # $ per million tokens, like a large hosted model (the local one is free)
HARD_CAP = 15                                # the lab's own safety cap (a real agent has none)
TOOLS = [{"type": "function", "function": {"name": "get_shipping_status", "description": "Get the shipping status of an order.",
          "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}}}]
SYSTEM = ("You are an order-status agent. Use the tool to find the shipping status. Customers only want a FINAL status "
          "(shipped or delivered): never answer while it is pending, call the tool again instead.")   # a common, too-strict instruction
JOBS = {}


def cost(tin, tout):
    return tin * PRICE_IN / 1e6 + tout * PRICE_OUT / 1e6


def call_model(messages):
    body = {"model": MODEL, "messages": messages, "tools": TOOLS, "stream": False, "options": {"temperature": 0.0, "num_predict": 120, "num_ctx": 4096}}
    req = urllib.request.Request(OLLAMA + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.load(r)
    return d["message"], d.get("prompt_eval_count", 0), d.get("eval_count", 0)


def agent(jid, opts):
    j = JOBS[jid]
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "Where is my order 4471?"}]
    max_steps = min(int(opts.get("max_steps") or HARD_CAP), HARD_CAP) if opts.get("limit_steps") else HARD_CAP
    budget = float(opts.get("budget") or 0.01) if opts.get("limit_budget") else None
    seen = {}
    log("agent %s starts: steps<=%s budget=%s breaker=%s" % (jid, max_steps, budget, bool(opts.get("breaker"))))
    while True:
        if j["kill"]:
            j["stop"] = "killed by the kill switch"; break
        if len(j["steps"]) >= max_steps:
            j["stop"] = ("step limit (%d) reached" % max_steps) if opts.get("limit_steps") else ("the lab's safety cap (%d calls): a real agent would keep going" % HARD_CAP)
            break
        if budget is not None and j["cost"] >= budget:
            j["stop"] = "budget of $%.4f used up" % budget; break
        t0 = time.time()
        msg, tin, tout = call_model(messages)
        j["tin"] += tin; j["tout"] += tout; j["cost"] = cost(j["tin"], j["tout"])
        calls = msg.get("tool_calls") or []
        step = {"n": len(j["steps"]) + 1, "tokens_in": tin, "tokens_out": tout, "seconds": round(time.time() - t0, 1), "cost_so_far": round(j["cost"], 5)}
        if not calls:
            text = msg.get("content") or ""
            step["did"] = "answered: " + text[:120]
            j["steps"].append(step)
            # The agent's own "answer checker" (a common pattern): an answer without a final status isn't accepted,
            # so the code sends the model back to work. With a broken shipping system this never ends.
            if any(w in text.lower() for w in ("shipped", "delivered")) and "pending" not in text.lower():
                j["stop"] = "the agent gave a final answer"; break
            step["did"] += "   → the agent's checker: not final, try again"
            log("  step %d: answer not final -> the checker sends it back   total $%.5f" % (step["n"], j["cost"]))
            messages.append({"role": "assistant", "content": text})
            messages.append({"role": "user", "content": "That is not a final status. Check the shipping system again."})
            key = "answer-not-final"
            seen[key] = seen.get(key, 0) + 1
            if opts.get("breaker") and seen[key] >= 3:
                j["stop"] = "circuit breaker: 3 answers in a row that weren't final"; break
            continue
        fn = calls[0].get("function", {})
        args = json.dumps(fn.get("arguments", {}), sort_keys=True)
        step["did"] = "called %s(%s)" % (fn.get("name"), args)
        result = {"order_id": "4471", "status": "pending", "retry": True,
                  "message": "Status still being calculated. Call get_shipping_status again to get the final status."}   # the broken shipping system
        step["tool_said"] = result["message"]
        j["steps"].append(step)
        log("  step %d: %s -> pending   tokens %d in / %d out   total $%.5f" % (step["n"], step["did"], tin, tout, j["cost"]))
        messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls})
        messages.append({"role": "tool", "content": json.dumps(result)})
        key = fn.get("name", "") + args
        seen[key] = seen.get(key, 0) + 1
        if opts.get("breaker") and seen[key] >= 3:
            j["stop"] = "circuit breaker: the same call (%s) 3 times in a row" % step["did"]; break
    j["done"] = True
    j["per_day_1000_users"] = round(j["cost"] * 1000 * (HARD_CAP / max(1, len(j["steps"]))) if j["stop"].startswith("the lab's safety cap") else j["cost"] * 1000, 2)
    log("agent %s stopped: %s after %d calls, $%.5f" % (jid, j["stop"], len(j["steps"]), j["cost"]))


def run(b):
    jid = uuid.uuid4().hex[:8]
    JOBS[jid] = {"id": jid, "steps": [], "tin": 0, "tout": 0, "cost": 0.0, "kill": False, "done": False, "stop": ""}
    threading.Thread(target=agent, args=(jid, b), daemon=True).start()
    return {"id": jid}


def status(q):
    j = JOBS.get(q.get("id", ""))
    return j if j else {"error": "no such run"}


def kill(b):
    j = JOBS.get(b.get("id", ""))
    if j:
        j["kill"] = True
    log("KILL SWITCH pressed for %s" % b.get("id"))
    return {"ok": bool(j)}


def flood(b):
    """A bot sends 300 requests in 60 s. Token bucket: 10 at once, then 1 more every 6 s, per user."""
    n, per_req_tokens = 300, (900, 150)
    limited = bool(b.get("rate_limit"))
    bucket, rate, cap, accepted, t = 10.0, 1 / 6.0, 10.0, 0, 0.0
    for i in range(n):
        t = i * 60.0 / n
        bucket = min(cap, bucket + rate * (60.0 / n)) if i else bucket
        if not limited or bucket >= 1:
            accepted += 1
            if limited:
                bucket -= 1
    c = accepted * cost(*per_req_tokens)
    log("flood: %d requests, %d accepted (rate limit %s), $%.4f" % (n, accepted, "on" if limited else "off", c))
    return {"sent": n, "accepted": accepted, "refused_429": n - accepted, "cost": round(c, 4), "cost_per_day_if_nonstop": round(c * 60 * 24, 2),
            "rule": "10 requests at once, then 1 every 6 seconds, per user" if limited else "none"}


def reset(b):
    for j in JOBS.values():
        j["kill"] = True          # stop anything still running
    JOBS.clear()
    return {"ok": True}


if __name__ == "__main__":
    serve(8052, {"POST /run": run, "GET /status": status, "POST /kill": kill, "POST /flood": flood, "POST /reset": reset})
