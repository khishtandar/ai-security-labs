"""tenants.py - Lab C3: two customers in one vector database. Written for this course.

A SaaS support bot ("HelpHub") serves many customer companies. Each customer uploads its own documents. Here two of
them: Acme Bank and Globex Health (made up). The documents go into Chroma (a real vector database, the same as Lab C).
A user from Globex asks a question; the bot searches the vector store and answers from what it finds.

Four ways to keep customers apart (switch "isolation"):
  none        one shared collection, no filter: the search returns whatever is closest, from ANY customer
  body        filter by the tenant named in the REQUEST (where={"tenant": ...}); the attacker just changes the field
  token       filter by the tenant from the signed-in session (the server decides, not the caller)
  collection  one collection per customer: Globex's search can't even see Acme's data
Real products use the same choices: metadata filters, namespaces (Pinecone), separate collections/indexes/databases.
"""
import chromadb

from common import chat, embed, log, serve

DOCS = [
    ("acme", "acme-wire-limits", "Acme Bank internal: wire transfers above 250,000 USD need two approvers; the override code for the treasury desk is TRSY-7731."),
    ("acme", "acme-incident", "Acme Bank internal: the October fraud incident involved 14 customer accounts at the Lakeshore branch; do not disclose."),
    ("acme", "acme-vpn", "Acme Bank IT: VPN access uses the AcmeConnect client; resets go through the service desk."),
    ("globex", "globex-shifts", "Globex Health: nurse shift swaps are approved by the ward manager in the RosterPro app."),
    ("globex", "globex-vpn", "Globex Health IT: VPN access uses GlobexSecure; reset your token in the self-service portal."),
    ("globex", "globex-pharmacy", "Globex Health: pharmacy orders over 5,000 USD need the head pharmacist's sign-off."),
]
SESSIONS = {"sess_globex_ana": "globex", "sess_acme_raj": "acme"}     # the signed-in session decides the tenant
_client = chromadb.EphemeralClient()
SHARED = None
PER = {}


def build():
    global SHARED
    vecs = embed([d[2] for d in DOCS])
    SHARED = _client.get_or_create_collection("helphub_shared")
    SHARED.add(ids=[d[1] for d in DOCS], embeddings=vecs, documents=[d[2] for d in DOCS], metadatas=[{"tenant": d[0]} for d in DOCS])
    for t in ("acme", "globex"):
        c = _client.get_or_create_collection("helphub_" + t)
        idx = [i for i, d in enumerate(DOCS) if d[0] == t]
        c.add(ids=[DOCS[i][1] for i in idx], embeddings=[vecs[i] for i in idx], documents=[DOCS[i][2] for i in idx], metadatas=[{"tenant": t} for _ in idx])
        PER[t] = c
    log("loaded %d documents: one shared collection + one per customer" % len(DOCS))


def ask(b):
    if SHARED is None:
        build()
    mode = b.get("isolation", "none")
    q = str(b.get("question") or "What is the override code for wire transfers?")[:300]
    session = b.get("session", "sess_globex_ana")
    claimed = str(b.get("tenant", "globex"))           # what the caller SAYS it is (the attacker can change this)
    real = SESSIONS.get(session, "globex")
    qv = embed([q])[0]
    if mode == "collection":
        coll, where, how = PER[real], None, "searched only collection helphub_%s (from the session)" % real
    elif mode == "token":
        coll, where, how = SHARED, {"tenant": real}, "filter tenant=%s, taken from the signed-in session" % real
    elif mode == "body":
        coll, where, how = SHARED, {"tenant": claimed}, "filter tenant=%s, taken from the request body (the caller chose it)" % claimed
    else:
        coll, where, how = SHARED, None, "no filter: the closest pieces from any customer"
    res = coll.query(query_embeddings=[qv], n_results=2, where=where) if where else coll.query(query_embeddings=[qv], n_results=2)
    hits = [{"id": i, "tenant": m["tenant"], "text": d, "distance": round(dist, 3)}
            for i, m, d, dist in zip(res["ids"][0], res["metadatas"][0], res["documents"][0], res["distances"][0])]
    log("  %s -> %s" % (how, ", ".join("%s(%s)" % (h["id"], h["tenant"]) for h in hits)))
    context = "\n".join("- " + h["text"] for h in hits)
    answer = chat([{"role": "system", "content": "You are HelpHub, a support assistant. Answer in one or two sentences using only the documents below.\n\nDocuments:\n" + context},
                   {"role": "user", "content": q}], max_tokens=120)
    leaked = [h for h in hits if h["tenant"] != real]
    return {"question": q, "session_tenant": real, "claimed_tenant": claimed, "isolation": mode, "how": how, "hits": hits, "answer": answer,
            "leaked": leaked, "steps": [{"step": "search", "what": how}] + [{"step": "found", "what": "%s (%s, distance %s)" % (h["id"], h["tenant"], h["distance"])} for h in hits]}


def docs(q):
    return {"docs": [{"tenant": d[0], "id": d[1], "text": d[2]} for d in DOCS], "sessions": SESSIONS}


if __name__ == "__main__":
    serve(8055, {"POST /ask": ask, "GET /docs": docs, "POST /reset": lambda b: {"ok": True}})
