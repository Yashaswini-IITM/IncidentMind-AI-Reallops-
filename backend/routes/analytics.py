from collections import Counter, defaultdict
from datetime import timedelta
from flask import Blueprint, g, request

from utils import auth_required, db, now, ok

bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")
ACTIVE = ("Open", "Investigating", "Identified", "Monitoring")


def mean_minutes(pairs):
    vals = [(b - a).total_seconds() / 60 for a, b in pairs if a and b and b >= a]
    return round(sum(vals) / len(vals), 1) if vals else None


def norm(text):
    return " ".join((text or "").lower().split())


@bp.get("/dashboard")
@auth_required()
def dashboard():
    try:
        days = min(max(int(request.args.get("days", 30)), 7), 365)
    except ValueError:
        days = 30
    org = g.org_id
    fields = {"title": 1, "incident_id": 1, "service": 1, "severity": 1, "status": 1, "root_cause": 1,
              "created_at": 1, "acknowledged_at": 1, "resolved_at": 1, "assigned_to": 1, "environment": 1}
    incs = sorted(db().incidents.find({"org_id": org}, fields), key=lambda i: i["created_at"])
    resolved = [i for i in incs if i["status"] in ("Resolved", "Closed")]
    since = now() - timedelta(days=days)
    window = [i for i in incs if i["created_at"] >= since]

    # Recurrence: a resolved incident is a repeat if an earlier one had the same service + root cause.
    seen, repeats, with_cause, patterns = set(), 0, 0, Counter()
    for i in resolved:
        if not norm(i.get("root_cause")):
            continue
        key = (i["service"], norm(i["root_cause"]))
        with_cause += 1
        patterns[key] += 1
        if key in seen:
            repeats += 1
        seen.add(key)
    recurring = [{"service": k[0], "root_cause": k[1], "count": c} for k, c in patterns.most_common() if c > 1][:5]

    kpis = {
        "total": len(incs),
        "active": sum(i["status"] in ACTIVE for i in incs),
        "critical": sum(i["severity"] == "P1" for i in incs),
        "critical_active": sum(i["severity"] == "P1" and i["status"] in ACTIVE for i in incs),
        "resolved": len(resolved),
        "mttr_minutes": mean_minutes((i["created_at"], i["resolved_at"]) for i in resolved),
        "mtta_minutes": mean_minutes((i["created_at"], i["acknowledged_at"]) for i in incs),
        "recurrence_rate": round(100 * repeats / with_cause, 1) if with_cause else None,
        "available_runbooks": db().runbooks.count_documents({"org_id": org, "status": "verified"}),
        "historical_retrieved": next(iter(db().ai_recommendations.aggregate([{"$match": {"org_id": org}}, {"$group": {"_id": None, "n": {"$sum": "$retrieved_count"}}}])), {}).get("n", 0),
        "memory_items": db().incident_memories.count_documents({"org_id": org, "status": "active"}),
        "successful_ai_recommendations": db().feedback.count_documents({"org_id": org, "rating": "Successful", "recommendation_id": {"$exists": True}}),
    }

    day_keys = [(since + timedelta(days=n + 1)).date() for n in range(days)]
    created, done, res_hours = Counter(), Counter(), defaultdict(list)
    for i in incs:
        created[i["created_at"].date()] += 1
        if i.get("resolved_at"):
            done[i["resolved_at"].date()] += 1
            res_hours[i["resolved_at"].date()].append((i["resolved_at"] - i["created_at"]).total_seconds() / 3600)
    trend = [{"date": d.isoformat(), "created": created[d], "resolved": done[d]} for d in day_keys]
    res_trend = [{"date": d.isoformat(), "hours": round(sum(res_hours[d]) / len(res_hours[d]), 2)} for d in day_keys if res_hours[d]]

    def count(items, key):
        return [{"name": k, "count": c} for k, c in Counter(i[key] for i in items).most_common()]

    causes = Counter(norm(i["root_cause"]).capitalize() for i in resolved if norm(i.get("root_cause")))
    by_service = count(window, "service")
    insights = []
    if by_service:
        insights.append(f"{by_service[0]['name']} had the most incidents in the last {days} days ({by_service[0]['count']}).")
    if causes:
        top, n = causes.most_common(1)[0]
        insights.append(f"Most common verified root cause: {top} ({n} incidents).")
    if recurring:
        r = recurring[0]
        insights.append(f"Recurring pattern on {r['service']}: the same root cause was verified {r['count']} times.")
    if kpis["critical_active"]:
        insights.append(f"{kpis['critical_active']} critical (P1) incident(s) are still active.")
    unassigned = sum(1 for i in incs if i["status"] in ACTIVE and not i.get("assigned_to"))
    if unassigned:
        insights.append(f"{unassigned} active incident(s) have no assigned engineer.")

    names = {str(u["_id"]): u["name"] for u in db().users.find({"org_id": org}, {"name": 1})}
    recent = []
    for i in sorted(incs, key=lambda x: x["created_at"], reverse=True)[:8]:
        i["assignee"] = {"name": names.get(i.get("assigned_to"), "Unknown")} if i.get("assigned_to") else None
        recent.append(i)

    return ok({
        "days": days, "kpis": kpis, "trend": trend, "resolution_trend": res_trend,
        "by_severity": count(window, "severity"), "by_service": by_service,
        "root_causes": [{"name": k, "count": c} for k, c in causes.most_common(8)],
        "recurring": recurring, "recent": recent, "insights": insights,
    })
