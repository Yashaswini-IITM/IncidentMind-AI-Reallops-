import os
import json
from flask import current_app
from memory import find_similar_incidents, save_incident
import re
from flask import Blueprint, current_app, g, request
from pymongo import ReturnDocument

from services import memory as memory_service
from services.hindsight_service import retain_incident
from utils import ApiError, audit, auth_required, body, clean_text, db, now, ok, oid

bp = Blueprint("incidents", __name__, url_prefix="/api/incidents")

SEVERITIES = ["P1", "P2", "P3", "P4"]
STATUSES = ["Open", "Investigating", "Identified", "Monitoring", "Resolved", "Closed"]
ACTIVE = STATUSES[:4]
ENVIRONMENTS = ["production", "staging", "development"]
TEXT_FIELDS = {
    "description": 5000, "error_messages": 5000, "logs": 20000, "symptoms": 3000,
    "business_impact": 2000, "root_cause": 3000, "troubleshooting_steps": 3000,
    "failed_attempts": 3000, "successful_resolution": 3000,
}
WRITERS = ("admin", "engineer")


def user_names():
    return {str(u["_id"]): u["name"] for u in db().users.find({"org_id": g.org_id}, {"name": 1})}


def present(inc, names):
    inc["assignee"] = {"id": inc["assigned_to"], "name": names.get(inc["assigned_to"], "Unknown")} if inc.get("assigned_to") else None
    return inc


def refresh_memory():
    """Keep persistent memory in step with incidents; never let an AI-provider problem block incident work."""
    try:
        memory_service.sync_org(g.org_id)
    except Exception as exc:  # noqa: BLE001
        current_app.logger.warning("Memory sync skipped: %s", exc)


def get_or_404(incident_id):
    inc = db().incidents.find_one({"_id": oid(incident_id, "incident"), "org_id": g.org_id})
    if not inc:
        raise ApiError("Incident not found", 404)
    return inc


def add_event(inc_id, type_, message, meta=None):
    db().incident_timelines.insert_one({
        "org_id": g.org_id, "incident_id": inc_id, "type": type_, "message": message, "meta": meta or {},
        "actor_id": str(g.user["_id"]), "actor_name": g.user["name"], "created_at": now(),
    })


def parse(data, partial=False):
    out, errors = {}, {}
    if "title" in data or not partial:
        out["title"] = clean_text(data.get("title"), 200)
        if len(out["title"]) < 3:
            errors["title"] = "Title must be at least 3 characters"
    if "service" in data or not partial:
        svc = clean_text(data.get("service"), 100)
        if not db().services.find_one({"org_id": g.org_id, "name": svc}):
            errors["service"] = "Choose one of your services"
        out["service"] = svc
    if "environment" in data or not partial:
        out["environment"] = data.get("environment") or "production"
        if out["environment"] not in ENVIRONMENTS:
            errors["environment"] = "Invalid environment"
    if "severity" in data or not partial:
        out["severity"] = data.get("severity") or "P3"
        if out["severity"] not in SEVERITIES:
            errors["severity"] = "Severity must be P1, P2, P3 or P4"
    if "status" in data:
        out["status"] = data["status"]
        if out["status"] not in STATUSES:
            errors["status"] = "Invalid status"
    for field, limit in TEXT_FIELDS.items():
        if field in data:
            out[field] = clean_text(data[field], limit)
    if not partial and len(out.get("description", "")) < 5:
        errors["description"] = "Describe what is happening (at least 5 characters)"
    if "assigned_to" in data:
        target = data["assigned_to"] or None
        if target and not db().users.find_one({"_id": oid(target, "user"), "org_id": g.org_id, "active": {"$ne": False}}):
            errors["assigned_to"] = "User not found in your organization"
        out["assigned_to"] = str(target) if target else None
    if "related_incidents" in data:
        rel = data["related_incidents"]
        out["related_incidents"] = [clean_text(r, 20) for r in rel[:20]] if isinstance(rel, list) else []
    if errors:
        raise ApiError("Validation failed", 422, errors)
    return out


@bp.get("")
@auth_required()
def list_incidents():
    a = request.args
    flt = {"org_id": g.org_id}
    for key, allowed in (("status", STATUSES), ("severity", SEVERITIES), ("environment", ENVIRONMENTS)):
        values = [v for v in a.get(key, "").split(",") if v in allowed]
        if values:
            flt[key] = {"$in": values}
    if a.get("service"):
        flt["service"] = a["service"]
    if a.get("assigned_to"):
        flt["assigned_to"] = a["assigned_to"]
    q = a.get("q", "").strip()[:100]
    if q:
        rx = {"$regex": re.escape(q), "$options": "i"}
        flt["$or"] = [{f: rx} for f in ("title", "incident_id", "description", "error_messages", "service")]
    sort_by = a.get("sort_by") if a.get("sort_by") in ("created_at", "updated_at", "severity", "status", "title") else "created_at"
    direction = 1 if a.get("order") == "asc" else -1
    try:
        page, per_page = max(int(a.get("page", 1)), 1), min(max(int(a.get("per_page", 10)), 1), 100)
    except ValueError:
        raise ApiError("page and per_page must be numbers", 400)
    total = db().incidents.count_documents(flt)
    cursor = (db().incidents.find(flt, {"logs": 0}).sort([(sort_by, direction), ("_id", -1)])
              .skip((page - 1) * per_page).limit(per_page))
    names = user_names()
    return ok({"items": [present(i, names) for i in cursor], "total": total, "page": page,
               "per_page": per_page, "pages": max(-(-total // per_page), 1)})


@bp.post("")
@auth_required(*WRITERS)
def create_incident():
    out = parse(body())
    org = db().organizations.find_one_and_update({"_id": g.org_id}, {"$inc": {"incident_seq": 1}},
                                                 return_document=ReturnDocument.AFTER)
    n, ts = org["incident_seq"], now()
    doc = {f: "" for f in TEXT_FIELDS}
    doc.update(out)
    doc.update({"org_id": g.org_id, "number": n, "incident_id": f"INC-{n:04d}", "status": "Open",
                "assigned_to": out.get("assigned_to"), "related_incidents": out.get("related_incidents", []),
                "runbooks": [], "postmortem_id": None, "created_by": str(g.user["_id"]),
                "created_at": ts, "updated_at": ts, "acknowledged_at": None, "resolved_at": None})
    doc["status"] = "Open"
    doc["_id"] = db().incidents.insert_one(doc).inserted_id
    add_event(doc["_id"], "detected", f"Incident reported ({doc['severity']}) on {doc['service']}")
    if doc["assigned_to"]:
        add_event(doc["_id"], "assignment", f"Assigned to {user_names().get(doc['assigned_to'], 'engineer')}")
    audit("incident.create", "incident", doc["_id"], {"incident_id": doc["incident_id"]})
    return ok({"incident": present(doc, user_names())}, 201)


@bp.get("/<incident_id>")
@auth_required()
def get_incident(incident_id):
    return ok({"incident": present(get_or_404(incident_id), user_names())})


@bp.put("/<incident_id>")
@auth_required(*WRITERS)
def update_incident(incident_id):
    cur = get_or_404(incident_id)
    out = parse(body(), partial=True)
    names, ts, events = user_names(), now(), []
    new_status = out.get("status")
    if new_status and new_status != cur["status"]:
        if new_status == "Resolved":
            raise ApiError("Use the resolve action so the root cause and resolution are recorded", 400)
        if new_status == "Closed" and cur["status"] != "Resolved":
            raise ApiError("Only resolved incidents can be closed", 400)
        events.append(("status_change", f"Status changed from {cur['status']} to {new_status}"))
        if cur["status"] == "Open" and new_status in ACTIVE and not cur.get("acknowledged_at"):
            out["acknowledged_at"] = ts
            events.append(("acknowledged", "Incident acknowledged"))
        if cur["status"] in ("Resolved", "Closed") and new_status in ACTIVE:
            out["resolved_at"] = None
            events.append(("update", "Incident reopened"))
    else:
        out.pop("status", None)
    if "assigned_to" in out and out["assigned_to"] != cur.get("assigned_to"):
        who = names.get(out["assigned_to"], "nobody") if out["assigned_to"] else "nobody"
        events.append(("assignment", f"Assigned to {who}"))
    if "severity" in out and out["severity"] != cur["severity"]:
        events.append(("update", f"Severity changed from {cur['severity']} to {out['severity']}"))
    changed = {k: v for k, v in out.items() if cur.get(k) != v}
    if not changed:
        return ok({"incident": present(cur, names)})
    changed["updated_at"] = ts
    inc = db().incidents.find_one_and_update({"_id": cur["_id"]}, {"$set": changed}, return_document=ReturnDocument.AFTER)
    for type_, msg in events:
        add_event(cur["_id"], type_, msg)
    if not events:
        add_event(cur["_id"], "update", "Incident details updated")
    audit("incident.update", "incident", cur["_id"], {"fields": [k for k in changed if k != "updated_at"]})
    if inc["status"] in ("Resolved", "Closed"):
        refresh_memory()
    return ok({"incident": present(inc, names)})



@bp.post("/<incident_id>/resolve")
@auth_required(*WRITERS)
def resolve_incident(incident_id):
    cur = get_or_404(incident_id)

    if cur["status"] in ("Resolved", "Closed"):
        raise ApiError("Incident is already resolved", 409)

    data, errors = body(), {}

    out = {
        f: clean_text(data.get(f), TEXT_FIELDS[f])
        for f in (
            "root_cause",
            "successful_resolution",
            "troubleshooting_steps",
            "failed_attempts"
        )
    }

    for f, label in (
        ("root_cause", "Describe the verified root cause"),
        ("successful_resolution", "Describe what fixed it")
    ):
        if len(out[f]) < 5:
            errors[f] = label

    if errors:
        raise ApiError("Validation failed", 422, errors)

    ts = now()

    out.update({
        "status": "Resolved",
        "resolved_at": ts,
        "updated_at": ts,
        "acknowledged_at": cur.get("acknowledged_at") or ts
    })

    inc = db().incidents.find_one_and_update(
        {"_id": cur["_id"], "org_id": g.org_id},
        {"$set": out},
        return_document=ReturnDocument.AFTER
    )

    add_event(
        cur["_id"],
        "root_cause",
        f"Root cause identified: {out['root_cause'][:200]}"
    )

    add_event(
        cur["_id"],
        "resolved",
        "Incident resolved"
    )

    audit("incident.resolve", "incident", cur["_id"])

    # Existing memory synchronization
    refresh_memory()

    # NEW: Hindsight persistent memory integration
    hindsight_status = "not_stored"

    try:
        retain_incident(inc)

        hindsight_status = "stored"

        current_app.logger.info(
            "Incident %s submitted to Hindsight",
            inc["incident_id"]
        )

    except Exception as exc:
        hindsight_status = "failed"

        current_app.logger.warning(
            "Hindsight retention failed: %s",
            type(exc).__name__
        )

    return ok({
        "incident": present(inc, user_names()),
        "hindsight_status": hindsight_status
    memory_saved = False

    if memory_enabled():
        try:
            remember_resolved_incident(inc)
            memory_saved = True
        except Exception:
            current_app.logger.warning(
                "Hindsight retention failed"
            )

    return ok({
        "incident": present(inc, user_names()),
        "memory_saved": memory_saved
    })



@bp.delete("/<incident_id>")
@auth_required("admin")
def delete_incident(incident_id):
    cur = get_or_404(incident_id)
    db().incidents.delete_one({"_id": cur["_id"]})
    db().incident_timelines.delete_many({"incident_id": cur["_id"]})
    db().incident_memories.update_many({"org_id": g.org_id, "incident_ref": cur["_id"]}, {"$set": {"status": "deleted"}, "$unset": {"embedding": ""}})
    audit("incident.delete", "incident", cur["_id"], {"incident_id": cur["incident_id"]})
    refresh_memory()
    return ok({"deleted": True})


@bp.get("/<incident_id>/timeline")
@auth_required()
def timeline(incident_id):
    inc = get_or_404(incident_id)
    return ok({"items": list(db().incident_timelines.find({"incident_id": inc["_id"], "org_id": g.org_id}).sort("created_at", 1))})


@bp.post("/<incident_id>/timeline")
@auth_required(*WRITERS)
def add_note(incident_id):
    inc = get_or_404(incident_id)
    message = clean_text(body().get("message"), 2000)
    if len(message) < 2:
        raise ApiError("Write a note before saving", 422, {"message": "Note is empty"})
    add_event(inc["_id"], "note", message)
    return timeline(incident_id)

def memory_enabled():
    demo_org = os.getenv("HINDSIGHT_DEMO_ORG_ID", "").strip()
    return bool(demo_org) and str(g.org_id) == demo_org
    demo_org = os.getenv("HINDSIGHT_DEMO_ORG_ID", "").strip()

    print("Configured organization:", repr(demo_org), flush=True)
    print("Logged-in organization:", repr(str(g.org_id)), flush=True)

    return bool(demo_org) and str(g.org_id) == demo_org
    demo_org = os.getenv("HINDSIGHT_DEMO_ORG_ID", "")
    return bool(demo_org) and str(g.org_id) == demo_org


@bp.get("/<incident_id>/memory")
@auth_required(*WRITERS)
def recall_incident_memory(incident_id):
    inc = get_or_404(incident_id)

    if not memory_enabled():
        raise ApiError("Memory unavailable for this organization", 403)

    query = f"""
    Service: {inc.get('service', '')}
    Title: {inc.get('title', '')}
    Description: {inc.get('description', '')}
    Errors: {inc.get('error_messages', '')}
    Symptoms: {inc.get('symptoms', '')}
    """

    try:
        memories = find_similar_incidents(query)

        return ok({
            "incident_id": inc["incident_id"],
            "memories": memories,
            "memory_count": len(memories)
        })

    except Exception:
        current_app.logger.warning("Hindsight recall failed")
        raise ApiError("Memory retrieval unavailable", 503)

def remember_resolved_incident(inc):
    content = {
        "incident_id": inc.get("incident_id", ""),
        "service": inc.get("service", ""),
        "title": inc.get("title", ""),
        "description": inc.get("description", ""),
        "severity": inc.get("severity", ""),
        "root_cause": inc.get("root_cause", ""),
        "troubleshooting_steps": inc.get(
            "troubleshooting_steps", ""
        ),
        "failed_attempts": inc.get(
            "failed_attempts", ""
        ),
        "successful_resolution": inc.get(
            "successful_resolution", ""
        ),
        "outcome": "Resolved"
    }

    return save_incident(
        json.dumps(content, indent=2)
    )