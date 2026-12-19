import re
from flask import Blueprint, g, request

from routes.incidents import WRITERS
from services import llm, memory as mem
from services.copilot import brief
from utils import ApiError, audit, auth_required, body, clean_text, db, limiter, now, ok, oid

bp = Blueprint("memory", __name__, url_prefix="/api/memory")
EDITABLE = {"title": 200, "root_cause": 3000, "resolution": 3000, "failed_attempts": 3000, "symptoms": 3000, "troubleshooting_steps": 3000}


def get_or_404(memory_id):
    m = db().incident_memories.find_one({"_id": oid(memory_id, "memory"), "org_id": g.org_id, "status": {"$ne": "deleted"}})
    if not m:
        raise ApiError("Memory not found", 404)
    return m


@bp.get("")
@auth_required()
def list_memories():
    mem.ensure_synced(g.org_id)
    a = request.args
    flt = {"org_id": g.org_id, "status": {"$in": ["active", "archived"]} if a.get("status") == "all" else (a.get("status") if a.get("status") in ("active", "archived") else "active")}
    for key in ("type", "service", "verification"):
        if a.get(key):
            flt[key] = a[key]
    if a.get("q"):
        rx = {"$regex": re.escape(a["q"][:100]), "$options": "i"}
        flt["$or"] = [{"title": rx}, {"root_cause": rx}, {"content": rx}, {"incident_id": rx}, {"source_incidents": rx}]
    try:
        page, per = max(int(a.get("page", 1)), 1), min(max(int(a.get("per_page", 12)), 1), 50)
    except ValueError:
        raise ApiError("page and per_page must be numbers", 400)
    total = db().incident_memories.count_documents(flt)
    items = db().incident_memories.find(flt, {"embedding": 0, "content_hash": 0}).sort("updated_at", -1).skip((page - 1) * per).limit(per)
    return ok({"items": list(items), "total": total, "page": page, "pages": max(-(-total // per), 1), "mode": llm.mode()})


@bp.post("/search")
@auth_required()
@limiter.limit("60 per minute")
def search():
    data = body()
    query = clean_text(data.get("query"), 1000)
    if len(query) < 3:
        raise ApiError("Enter at least 3 characters to search", 422, {"query": "Too short"})
    mem.ensure_synced(g.org_id)
    try:
        qv = mem.embed_query(query)
    except llm.LLMError as exc:
        raise ApiError(f"AI provider error: {exc}", 502)
    types = [data["type"]] if data.get("type") in mem.TYPES else None
    items = mem.search(g.org_id, qv, types=types, service=data.get("service") or None, error_text=query,
                       limit=min(int(data.get("limit") or 10), 25), status="archived" if data.get("status") == "archived" else "active")
    mem.touch([m["_id"] for m in items])
    return ok({"items": items, "mode": llm.mode()})


@bp.get("/<memory_id>")
@auth_required()
def get_memory(memory_id):
    m = get_or_404(memory_id)
    return ok({"memory": mem.public(m)})


@bp.put("/<memory_id>")
@auth_required(*WRITERS)
def update_memory(memory_id):
    m, data, ts = get_or_404(memory_id), body(), now()
    changes = {k: clean_text(data[k], n) for k, n in EDITABLE.items() if k in data}
    if data.get("status") in ("active", "archived"):
        changes["status"] = data["status"]
    if not changes:
        raise ApiError("Nothing to update", 400)
    if "root_cause" in changes and len(changes["root_cause"]) < 3:
        raise ApiError("Root cause cannot be empty", 422, {"root_cause": "Required"})
    merged = {**m, **changes}
    content = mem.compose(merged)
    changes.update({"manual_override": True, "verification": "corrected", "corrected_by": str(g.user["_id"]), "corrected_at": ts, "updated_at": ts})
    if content != m.get("content"):
        try:
            changes.update({"content": content, "embedding": llm.embed_many([content])[0], "embedding_model": llm.model_tag()})
        except llm.LLMError as exc:
            raise ApiError(f"AI provider error: {exc}", 502)
    db().incident_memories.update_one({"_id": m["_id"]}, {"$set": changes})
    audit("memory.update", "memory", m["_id"], {"fields": [k for k in changes if k in EDITABLE or k == "status"]})
    return ok({"memory": mem.public(get_or_404(memory_id) if changes.get("status") != "archived" else db().incident_memories.find_one({"_id": m["_id"]}))})


@bp.delete("/<memory_id>")
@auth_required("admin")
def delete_memory(memory_id):
    m = get_or_404(memory_id)
    # Soft-delete (tombstone) so a rebuild from incidents does not silently bring it back.
    db().incident_memories.update_one({"_id": m["_id"]}, {"$set": {"status": "deleted", "deleted_at": now()}, "$unset": {"embedding": ""}})
    audit("memory.delete", "memory", m["_id"], {"title": m.get("title")})
    return ok({"deleted": True})


@bp.post("/reindex")
@auth_required("admin")
@limiter.limit("5 per minute")
def reindex():
    try:
        n = mem.reindex_org(g.org_id)
        total = mem.sync_org(g.org_id)
    except llm.LLMError as exc:
        raise ApiError(f"AI provider error: {exc}", 502)
    audit("memory.reindex", "memory", meta={"reembedded": n})
    return ok({"reembedded": n, "total": total, "mode": llm.mode()})
