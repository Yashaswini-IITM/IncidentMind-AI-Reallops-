from flask import Blueprint, g

from routes.incidents import WRITERS, add_event, get_or_404
from services import copilot, llm, memory as mem
from utils import ApiError, auth_required, body, clean_text, limiter, ok

bp = Blueprint("ai", __name__, url_prefix="/api/ai")
FIELDS = {"title": 200, "description": 5000, "error_messages": 5000, "logs": 20000, "symptoms": 3000, "service": 100, "environment": 30}


def context(data):
    ctx = {k: clean_text(data.get(k), n) for k, n in FIELDS.items()}
    inc = get_or_404(data["incident_id"]) if data.get("incident_id") else None
    return ctx, inc


def guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except llm.LLMError as exc:
        raise ApiError(f"AI provider error: {exc}", 502)


@bp.post("/analyze")
@auth_required(*WRITERS)
@limiter.limit("30 per minute")
def analyze():
    ctx, inc = context(body())
    if len(" ".join(ctx[k] for k in ("title", "description", "error_messages", "symptoms", "logs"))) < 8:
        raise ApiError("Describe the incident, or paste an error message or symptoms", 422, {"description": "Add a description, error message or symptoms"})
    result = guard(copilot.analyze, g.org_id, g.user, ctx, inc)
    if inc:
        top = result["hypotheses"][0]["root_cause"] if result["hypotheses"] else "no supported hypothesis"
        add_event(inc["_id"], "ai_recommendation", f"AI Copilot retrieved {len(result['similar_incidents'])} similar incident(s). Top hypothesis: {top}")
    return ok(result)


@bp.post("/chat")
@auth_required(*WRITERS)
@limiter.limit("30 per minute")
def chat():
    data = body()
    ctx_data = dict(data.get("context") or {})
    if data.get("incident_id"):
        ctx_data["incident_id"] = data["incident_id"]
    ctx, inc = context(ctx_data)
    message = clean_text(data.get("message"), 2000)
    if len(message) < 2:
        raise ApiError("Type a question", 422, {"message": "Question is empty"})
    history = [{"role": h["role"], "content": clean_text(h.get("content"), 2000)} for h in (data.get("history") or [])[-6:]
               if isinstance(h, dict) and h.get("role") in ("user", "assistant")]
    return ok(guard(copilot.chat, g.org_id, ctx, message, history, inc["_id"] if inc else None))


@bp.post("/similar-incidents")
@auth_required(*WRITERS)
@limiter.limit("60 per minute")
def similar():
    data = body()
    ctx, inc = context(data)
    ctx["description"] = ctx["description"] or clean_text(data.get("text"), 5000)
    if len(copilot.query_text(ctx)) < 5:
        raise ApiError("Provide text to search with", 422)
    mem.ensure_synced(g.org_id)
    qv = guard(mem.embed_query, copilot.query_text(ctx))
    items = mem.search(g.org_id, qv, types=["episodic"], service=ctx["service"] or None, environment=ctx["environment"] or None,
                       error_text=ctx["error_messages"], limit=min(int(data.get("limit") or 5), 10), exclude_ref=inc["_id"] if inc else None)
    mem.touch([m["_id"] for m in items])
    return ok({"mode": llm.mode(), "items": [copilot.brief(m) for m in items]})


@bp.post("/recommend-runbooks")
@auth_required(*WRITERS)
@limiter.limit("60 per minute")
def recommend_runbooks():
    ctx, inc = context(body())
    if len(copilot.query_text(ctx)) < 5:
        raise ApiError("Provide incident context", 422)
    _, _, procedures = guard(copilot.retrieve, g.org_id, ctx, inc["_id"] if inc else None)
    return ok({"mode": llm.mode(), "runbooks": __import__("services.runbooks", fromlist=["recommend"]).recommend(g.org_id, ctx), "procedures": procedures,
               "note": "Verified runbooks and historical procedures."})
