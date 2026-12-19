"""Persistent incident memory: episodic / semantic / procedural records, embeddings and retrieval."""
import hashlib
import logging
import re
from collections import defaultdict

from flask import current_app

from services import llm
from services.redact import redact
from utils import db, now

log = logging.getLogger(__name__)

TYPES = ("episodic", "semantic", "procedural")
# Hybrid ranking weights (documented in README): semantic similarity dominates.
W_SIM, W_SERVICE, W_ENV, W_SIGNATURE = 0.88, 0.03, 0.02, 0.07
MIN_SIMILARITY = {"openai": 0.30, "demo": 0.15}
INDEX_FIELDS = ("org_id", "status", "embedding_model", "type", "service")


def norm(text):
    return " ".join((text or "").lower().split())


def signature(text):
    """Normalised first error line, so the same error with different ids/numbers matches."""
    line = next((l for l in (text or "").splitlines() if l.strip()), "").lower()
    line = re.sub(r"\b[0-9a-f]{8,}\b", "<id>", line)
    line = re.sub(r"\d{4,}", "<n>", line)
    return " ".join(line.split())[:160]


def pattern_key(service, root_cause):
    return hashlib.sha1(f"{service}|{norm(root_cause)}".encode()).hexdigest()[:16]


def compose(m):
    """Text that gets embedded. Always redacted."""
    t = m["type"]
    if t == "episodic":
        parts = [m.get("title"), f"Symptoms: {m.get('symptoms')}", f"Errors: {(m.get('error_messages') or '')[:600]}",
                 f"Root cause: {m.get('root_cause')}", f"Resolution: {m.get('resolution')}", m.get("postmortem_lessons", "")]
    elif t == "semantic":
        parts = [f"Recurring pattern on {m.get('service')}: {m.get('root_cause')}",
                 f"Seen in {m.get('incident_count', 0)} incidents: {', '.join(m.get('source_incidents', []))}",
                 f"Typical symptoms: {m.get('symptoms')}", f"Typical resolution: {m.get('resolution')}"]
    else:
        parts = [f"Procedure for {m.get('service')} when root cause is: {m.get('root_cause')}", f"Applies when symptoms are: {m.get('symptoms')}",
                 f"Resolution: {m.get('resolution')}", f"Steps: {m.get('troubleshooting_steps')}",
                 f"Did not work: {m.get('failed_attempts')}"]
    return redact(". ".join(p for p in parts if p))[:5000]


def public(m):
    m = dict(m)
    for k in ("embedding", "content_hash"):
        m.pop(k, None)
    return m


def _write(org_id, flt, fields, on_insert, embedding_cache):
    doc = {**fields, "org_id": org_id}
    doc["content"] = compose(doc)
    doc["content_hash"] = hashlib.sha1(doc["content"].encode()).hexdigest()
    embedding_cache.append((flt, doc, on_insert))


def sync_org(org_id):
    """Create/refresh episodic memories from resolved incidents, then derive semantic + procedural memories."""
    D, tag, ts = db(), llm.model_tag(), now()
    existing = {m["incident_ref"]: m for m in D.incident_memories.find({"org_id": org_id, "type": "episodic"}, {"embedding": 0})}
    todo = []
    incs = D.incidents.find({"org_id": org_id, "status": {"$in": ["Resolved", "Closed"]}, "root_cause": {"$nin": ["", None]}})
    for inc in incs:
        m = existing.get(inc["_id"])
        if m and (m["status"] == "deleted" or m.get("manual_override")):
            continue
        fields = {"type": "episodic", "incident_ref": inc["_id"], "incident_id": inc["incident_id"], "title": inc["title"],
                  "service": inc["service"], "environment": inc["environment"], "severity": inc["severity"],
                  "symptoms": inc.get("symptoms", ""), "error_messages": (inc.get("error_messages") or "")[:1000],
                  "error_signature": signature(inc.get("error_messages") or inc.get("description")),
                  "root_cause": inc["root_cause"], "resolution": inc.get("successful_resolution", ""),
                  "failed_attempts": inc.get("failed_attempts", ""), "troubleshooting_steps": inc.get("troubleshooting_steps", ""),
                  "postmortem_lessons": inc.get("postmortem_lessons", ""), "resolved_at": inc.get("resolved_at"), "source": "incident", "source_incidents": [inc["incident_id"]]}
        _write(org_id, {"org_id": org_id, "type": "episodic", "incident_ref": inc["_id"]}, fields,
               {"status": "active", "verification": "resolved", "usage_count": 0, "last_used_at": None, "created_at": ts}, todo)
    _flush(todo, tag, ts)

    # Derived memories from active episodic records, grouped by service + root cause.
    groups = defaultdict(list)
    for m in D.incident_memories.find({"org_id": org_id, "type": "episodic", "status": "active"}, {"embedding": 0}):
        groups[pattern_key(m["service"], m["root_cause"])].append(m)
    derived = {(m["type"], m["pattern_key"]): m for m in D.incident_memories.find({"org_id": org_id, "type": {"$in": ["semantic", "procedural"]}}, {"embedding": 0})}
    todo, wanted = [], set()
    for key, items in groups.items():
        items.sort(key=lambda m: m.get("resolved_at") or ts)
        latest = items[-1]
        ids = [m["incident_id"] for m in items]
        failed = "\n".join(dict.fromkeys(f for m in items for f in [m.get("failed_attempts")] if f))
        base = {"pattern_key": key, "service": latest["service"], "environment": "", "severity": latest["severity"],
                "symptoms": latest.get("symptoms", ""), "root_cause": latest["root_cause"], "resolution": latest.get("resolution", ""),
                "failed_attempts": failed, "troubleshooting_steps": latest.get("troubleshooting_steps", ""),
                "error_signature": latest.get("error_signature", ""), "source": "derived", "source_incidents": ids, "incident_count": len(ids)}
        kinds = (["semantic"] if len(items) >= 2 else []) + (["procedural"] if latest.get("resolution") else [])
        for kind in kinds:
            wanted.add((kind, key))
            cur = derived.get((kind, key))
            if cur and (cur["status"] == "deleted" or cur.get("manual_override")):
                continue
            title = f"Pattern: {latest['root_cause'][:80]}" if kind == "semantic" else f"Procedure: {latest['root_cause'][:80]}"
            _write(org_id, {"org_id": org_id, "type": kind, "pattern_key": key}, {**base, "type": kind, "title": title},
                   {"status": "active", "verification": "resolved", "usage_count": 0, "last_used_at": None, "created_at": ts}, todo)
    _flush(todo, tag, ts)
    for (kind, key), cur in derived.items():  # remove derived memories whose evidence no longer exists
        if (kind, key) not in wanted and cur["status"] == "active" and not cur.get("manual_override"):
            D.incident_memories.delete_one({"_id": cur["_id"]})
    return D.incident_memories.count_documents({"org_id": org_id, "status": {"$ne": "deleted"}})


def _flush(todo, tag, ts):
    """Embed only records whose content changed or whose embedding model differs, then upsert."""
    D = db()
    need = []
    for flt, doc, on_insert in todo:
        cur = D.incident_memories.find_one(flt, {"content_hash": 1, "embedding_model": 1})
        if cur and cur.get("content_hash") == doc["content_hash"] and cur.get("embedding_model") == tag:
            D.incident_memories.update_one({"_id": cur["_id"]}, {"$set": {k: v for k, v in doc.items() if k != "content"} | {"updated_at": cur.get("updated_at") or ts}})
        else:
            need.append((flt, doc, on_insert))
    vectors = llm.embed_many([d["content"] for _, d, _ in need])
    for (flt, doc, on_insert), vec in zip(need, vectors):
        D.incident_memories.update_one(flt, {"$set": {**doc, "embedding": vec, "embedding_model": tag, "updated_at": ts},
                                             "$setOnInsert": on_insert}, upsert=True)


def reindex_org(org_id):
    """Re-embed every non-deleted memory with the current embedding model (use after changing provider)."""
    D, tag, ts = db(), llm.model_tag(), now()
    docs = list(D.incident_memories.find({"org_id": org_id, "status": {"$ne": "deleted"}}, {"embedding": 0}))
    vectors = llm.embed_many([compose(d) for d in docs])
    for d, vec in zip(docs, vectors):
        D.incident_memories.update_one({"_id": d["_id"]}, {"$set": {"embedding": vec, "embedding_model": tag, "content": compose(d), "updated_at": ts}})
    return len(docs)


def ensure_synced(org_id):
    if db().incident_memories.count_documents({"org_id": org_id}) == 0:
        sync_org(org_id)


def embed_query(text):
    return llm.embed_many([redact(text)])[0]


def _atlas_enabled():
    cfg = current_app.config
    if cfg["VECTOR_BACKEND"] == "local" or cfg["MONGO_URI"].startswith("mongomock") or cfg.get("_atlas_failed"):
        return False
    return cfg["VECTOR_BACKEND"] == "atlas" or cfg["MONGO_URI"].startswith("mongodb+srv")


def _candidates(org_id, qv, tag, types, status, n):
    """Return [(memory_doc, cosine)] using Atlas $vectorSearch when available, else in-app cosine."""
    D = db()
    if _atlas_enabled():
        flt = [{"org_id": {"$eq": org_id}}, {"status": {"$eq": status}}, {"embedding_model": {"$eq": tag}}]
        if types:
            flt.append({"type": {"$in": list(types)}})
        try:
            pipe = [{"$vectorSearch": {"index": current_app.config["VECTOR_INDEX"], "path": "embedding", "queryVector": qv,
                                       "numCandidates": max(100, n * 10), "limit": n, "filter": {"$and": flt}}},
                    {"$addFields": {"_vscore": {"$meta": "vectorSearchScore"}}}, {"$project": {"embedding": 0}}]
            return [(d, 2 * d.pop("_vscore") - 1) for d in D.incident_memories.aggregate(pipe)]
        except Exception as exc:
            log.warning("Atlas vector search unavailable, using local cosine search: %s", exc)
            if current_app.config["VECTOR_BACKEND"] == "auto":
                current_app.config["_atlas_failed"] = True
    q = {"org_id": org_id, "status": status, "embedding_model": tag}
    if types:
        q["type"] = {"$in": list(types)}
    return [(d, sum(a * b for a, b in zip(qv, d["embedding"]))) for d in D.incident_memories.find(q) if len(d.get("embedding", [])) == len(qv)]


def search(org_id, qv, *, types=None, service=None, environment=None, error_text="", limit=5, exclude_ref=None, status="active"):
    tag = llm.model_tag()
    sig = signature(error_text) if error_text else ""
    floor = MIN_SIMILARITY[llm.mode()]
    out = []
    for d, cos in _candidates(org_id, qv, tag, types, status, limit * 4 + 5):
        if cos < floor or (exclude_ref and d.get("incident_ref") == exclude_ref):
            continue
        d.pop("embedding", None)
        score = W_SIM * cos
        score += W_SERVICE if service and d.get("service") == service else 0
        score += W_ENV if environment and d.get("environment") == environment else 0
        score += W_SIGNATURE if sig and d.get("error_signature") == sig else 0
        if d.get("incident_id"):
            votes = list(db().feedback.find({"org_id":org_id,"similar_ids":d["incident_id"]}))
            weights = {"Helpful":0.5,"Successful":1,"Not helpful":-0.5,"Unsuccessful":-1,"Partially successful":0.25}
            score += 0.12 * sum(weights.get(v.get("rating"),0) for v in votes)/(len(votes)+2)
        d["similarity"], d["score"] = round(cos, 3), round(score, 3)
        out.append(d)
    out.sort(key=lambda d: d["score"], reverse=True)
    return out[:limit]


def touch(ids):
    if ids:
        db().incident_memories.update_many({"_id": {"$in": ids}}, {"$inc": {"usage_count": 1}, "$set": {"last_used_at": now()}})
