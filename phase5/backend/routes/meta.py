from flask import Blueprint, g

from routes.auth import check_credentials, new_user, public_user
from utils import ApiError, audit, auth_required, body, db, ok

bp = Blueprint("meta", __name__, url_prefix="/api")


@bp.get("/services")
@auth_required()
def services():
    return ok({"items": list(db().services.find({"org_id": g.org_id}).sort("name", 1))})


@bp.get("/users")
@auth_required()
def users():
    items = db().users.find({"org_id": g.org_id, "active": {"$ne": False}}).sort("name", 1)
    return ok({"items": [public_user(u) for u in items]})


@bp.post("/users")
@auth_required("admin")
def create_user():
    data = body()
    email, password, name, errors = check_credentials(data)
    role = data.get("role", "engineer")
    if role not in ("admin", "engineer", "viewer"):
        errors["role"] = "Role must be admin, engineer or viewer"
    if errors:
        raise ApiError("Validation failed", 422, errors)
    user = new_user(g.org_id, email, password, name, role)
    audit("user.create", "user", user["_id"], {"role": role})
    return ok({"user": public_user(user)}, 201)
