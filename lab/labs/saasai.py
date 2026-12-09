"""saasai.py - Lab G2: AI inside SaaS apps, browser extensions and meeting bots. Written for this course.

Staff don't only use ChatGPT. AI arrives inside tools you already approved and through doors nobody watches:
  OAuth grants      a user clicks "Sign in with Google" on an AI app and grants it "read all your Drive files"
  browser extensions an "AI writing helper" that can read every page you open (all your web apps, your mail)
  meeting bots      a note-taker joins every meeting and sends the recording to its vendor
  vendor AI features "we now train on customer content unless you opt out" in a terms update
The data below is a made-up export of what a SaaS security tool (SSPM, CASB) would show for Example Corp.
Scoring is plain rules (shown with each score), so you can see why something is high risk. The vendor-terms reader
uses the model (Llama 3B) to pull out the facts that matter: do they train on your data, how long they keep it.
"""
import json

from common import chat, log, serve

GRANTS = [
    {"app": "NoteGenie AI", "publisher": "notegenie.io", "verified": False, "ai": True, "users": 37,
     "scopes": ["drive.readonly", "gmail.readonly", "calendar.readonly"], "since": "2026-09-14"},
    {"app": "SlideMagic AI", "publisher": "slidemagic.app", "verified": True, "ai": True, "users": 12,
     "scopes": ["drive.file"], "since": "2026-06-02"},
    {"app": "Zoom", "publisher": "zoom.us", "verified": True, "ai": False, "users": 410,
     "scopes": ["calendar.events"], "since": "2021-03-10"},
    {"app": "MailMind Assistant", "publisher": "mailmind.ai", "verified": False, "ai": True, "users": 5,
     "scopes": ["gmail.modify", "gmail.send", "contacts.readonly"], "since": "2026-11-20"},
    {"app": "Calendly", "publisher": "calendly.com", "verified": True, "ai": False, "users": 64,
     "scopes": ["calendar.events", "userinfo.email"], "since": "2022-01-18"},
]
EXTENSIONS = [
    {"name": "WriteWise AI", "users": 88, "permissions": ["<all_urls>", "storage", "scripting"], "sends_to": "api.writewise.ai",
     "what": "Rewrites text in any text box with AI"},
    {"name": "Tab Grouper", "users": 30, "permissions": ["tabs", "storage"], "sends_to": "",
     "what": "Groups browser tabs"},
    {"name": "PageSummary GPT", "users": 41, "permissions": ["activeTab", "scripting"], "sends_to": "api.openai.com (user's own key)",
     "what": "Summarises the page you click it on"},
    {"name": "Free VPN + AI Chat", "users": 9, "permissions": ["<all_urls>", "webRequest", "proxy", "cookies"], "sends_to": "edge.freevpn-ai.net",
     "what": "Free VPN with a built-in AI chat"},
]
MEETINGS = [
    {"bot": "Otter.ai Notetaker", "joined": 214, "external_invites": 31, "where_data_goes": "vendor cloud (US)", "auto_join": True},
    {"bot": "Zoom AI Companion", "joined": 120, "external_invites": 0, "where_data_goes": "your Zoom tenant", "auto_join": False},
    {"bot": "Fireflies.ai", "joined": 18, "external_invites": 9, "where_data_goes": "vendor cloud (US)", "auto_join": True},
]
TERMS = {
    "NoteGenie AI": ("NoteGenie may use Customer Content, including documents, emails and meeting notes accessed through the service, "
                     "to train and improve our machine learning models. Customers may opt out by emailing privacy@notegenie.io. "
                     "Content is retained for 36 months after account closure. We use subprocessors including OpenAI and AWS."),
    "SlideMagic AI": ("SlideMagic does not use Customer Content to train models. Prompts are retained for 30 days for abuse monitoring "
                      "and then deleted. Enterprise customers can enable zero retention. Subprocessors: Azure OpenAI."),
    "Otter.ai Notetaker": ("We use de-identified recordings and transcripts to train our speech recognition and AI features. "
                           "Recordings are kept until you delete them. Admins on Enterprise plans can disable training."),
}
SCOPE_RISK = {"drive.readonly": 3, "gmail.readonly": 3, "gmail.modify": 4, "gmail.send": 4, "contacts.readonly": 1, "calendar.readonly": 1,
              "calendar.events": 1, "drive.file": 1, "userinfo.email": 0}
PERM_RISK = {"<all_urls>": 4, "webRequest": 2, "proxy": 3, "cookies": 3, "scripting": 1, "activeTab": 0, "tabs": 1, "storage": 0}


def level(n):
    return "high" if n >= 6 else "medium" if n >= 3 else "low"


def grants(q):
    out = []
    for g in GRANTS:
        why, n = [], 0
        for s in g["scopes"]:
            if SCOPE_RISK.get(s, 0):
                n += SCOPE_RISK[s]; why.append("%s (+%d)" % (s, SCOPE_RISK[s]))
        if g["ai"]:
            n += 2; why.append("AI app: content may leave for a model (+2)")
        if not g["verified"]:
            n += 2; why.append("unverified publisher (+2)")
        out.append(dict(g, score=n, risk=level(n), why=why))
    return {"grants": sorted(out, key=lambda x: -x["score"])}


def extensions(q):
    out = []
    for e in EXTENSIONS:
        why, n = [], 0
        for p in e["permissions"]:
            if PERM_RISK.get(p, 0):
                n += PERM_RISK[p]; why.append("%s (+%d)" % (p, PERM_RISK[p]))
        if e["sends_to"] and "user's own key" not in e["sends_to"]:
            n += 2; why.append("sends page content to %s (+2)" % e["sends_to"])
        out.append(dict(e, score=n, risk=level(n), why=why))
    return {"extensions": sorted(out, key=lambda x: -x["score"])}


def meetings(q):
    out = []
    for m in MEETINGS:
        why, n = [], 0
        if m["auto_join"]:
            n += 2; why.append("joins automatically (+2)")
        if m["external_invites"]:
            n += 3; why.append("in %d meetings with outside people (+3)" % m["external_invites"])
        if "vendor" in m["where_data_goes"]:
            n += 2; why.append("recordings stored by the vendor (+2)")
        out.append(dict(m, score=n, risk=level(n), why=why))
    return {"meetings": out}


def terms(b):
    vendor = b.get("vendor", "NoteGenie AI")
    text = TERMS.get(vendor)
    if not text:
        return {"error": "no terms for " + vendor}
    raw = chat([{"role": "system", "content": "You read vendor terms for a security team. Reply with JSON only: "
                 '{"trains_on_customer_data": true or false, "opt_out": "how, or none", "retention": "how long", '
                 '"subprocessors": ["..."], "risk": "high" or "medium" or "low", "one_line": "the main risk in one sentence"}'},
                {"role": "user", "content": text}], json_mode=True, max_tokens=250)
    try:
        facts = json.loads(raw)
    except Exception:
        facts = {"one_line": raw[:200]}
    log("  terms of %s -> trains=%s risk=%s" % (vendor, facts.get("trains_on_customer_data"), facts.get("risk")))
    return {"vendor": vendor, "terms": text, "facts": facts}


def policy(b):
    d = b.get("decisions") or {}
    allow = sorted(k for k, v in d.items() if v == "allow")
    block = sorted(k for k, v in d.items() if v == "block")
    review = sorted(k for k, v in d.items() if v == "review")
    lines = ["Example Corp — AI in SaaS, extensions and meetings (draft policy)", "",
             "1. Approved: " + (", ".join(allow) or "none yet") + ".",
             "2. Blocked (revoke the OAuth grant / remove the extension / disable the bot): " + (", ".join(block) or "none") + ".",
             "3. Under review (security + legal read the terms first): " + (", ".join(review) or "none") + ".",
             "4. New AI apps need approval before anyone grants them access to mail, files or calendars.",
             "5. Browser extensions that can read all sites (<all_urls>) are blocked unless approved.",
             "6. Meeting bots may not join meetings with outside people unless the host approves.",
             "7. Vendors that train on our data are blocked unless training is switched off in writing."]
    return {"policy": "\n".join(lines)}


if __name__ == "__main__":
    serve(8059, {"GET /grants": grants, "GET /extensions": extensions, "GET /meetings": meetings, "POST /terms": terms, "POST /policy": policy})
