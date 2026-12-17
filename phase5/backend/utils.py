import re
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from bson import ObjectId
from bson.errors import InvalidId
from flask import current_app, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(get_remote_address, default_limits=["300 per minute"], storage_uri="memory://")

DEFAULT_SERVICES = [
    "API Gateway", "Authentication Service", "Database Service", "Payment Service",
    "Notification Service", "Frontend Application", "Cloud Infrastructure", "Message Queue",
]


class ApiError(Exception):
    def __init__(self, message, status=400, details=None):
        super().__init__(message)
        self.message, self.status, self.details = message, status, details


def db():
    return current_app.db


def now():
    """Naive UTC datetime (what MongoDB stores)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def serialize(o):
    if isinstance(o, ObjectId):
        return str(o)
    if isinstance(o, datetime):
        return o.isoformat() + "Z"
    if isinstance(o, dict):
        return {("id" if k == "_id" else k): serialize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [serialize(v) for v in o]
    return o


def ok(data, status=200):
    return jsonify(serialize(data)), status


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Request body must be a JSON object", 400)
    return data


def oid(value, what="resource"):
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        raise ApiError(f"Invalid {what} id", 400)


_SCRIPT = re.compile(r"(?is)<\s*(script|style|iframe)[^>]*>.*?<\s*/\s*\1\s*>")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value, max_len=5000):
    """Sanitise untrusted text: drop script-like tags and control chars, trim, cap length."""
    if value is None:
        return ""
    value = _CTRL.sub("", _SCRIPT.sub("", str(value)))
    return value.strip()[:max_len]


def make_token(user):
    exp = now() + timedelta(hours=current_app.config["JWT_EXP_HOURS"])
    return jwt.encode({"sub": str(user["_id"]), "exp": exp}, current_app.config["JWT_SECRET"], algorithm="HS256")


def auth_required(*roles):
    """Require a valid JWT; optionally restrict to roles (admin / engineer / viewer)."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                raise ApiError("Authentication required", 401)
            try:
                payload = jwt.decode(header[7:], current_app.config["JWT_SECRET"], algorithms=["HS256"])
                user = db().users.find_one({"_id": ObjectId(payload["sub"]), "active": {"$ne": False}})
            except (jwt.PyJWTError, InvalidId, KeyError):
                raise ApiError("Invalid or expired token", 401)
            if not user:
                raise ApiError("User not found", 401)
            if roles and user["role"] not in roles:
                raise ApiError("You do not have permission to do this", 403)
            g.user, g.org_id = user, user["org_id"]
            return fn(*args, **kwargs)
        return wrapper
    return deco


def audit(action, entity_type, entity_id=None, meta=None, user=None, org_id=None):
    user = user or g.user
    db().audit_logs.insert_one({
        "org_id": org_id or user["org_id"], "user_id": user["_id"], "user_name": user["name"],
        "action": action, "entity_type": entity_type, "entity_id": str(entity_id) if entity_id else None,
        "meta": meta or {}, "created_at": now(),
    })
