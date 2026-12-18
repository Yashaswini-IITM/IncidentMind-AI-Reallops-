import re
from flask import Blueprint, g
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

from utils import (DEFAULT_SERVICES, ApiError, audit, auth_required, body, clean_text, db,
                   limiter, make_token, now, ok)

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def public_user(u):
    return {"id": str(u["_id"]), "name": u["name"], "email": u["email"], "role": u["role"], "org_id": str(u["org_id"])}


def check_credentials(data):
    errors = {}
    email = clean_text(data.get("email"), 254).lower()
    password = str(data.get("password") or "")
    name = clean_text(data.get("name"), 80)
    if not EMAIL.match(email):
        errors["email"] = "Enter a valid email address"
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        errors["password"] = "Use at least 8 characters with a letter and a number"
    if len(name) < 2:
        errors["name"] = "Enter your name"
    return email, password, name, errors


def new_user(org_id, email, password, name, role):
    user = {"org_id": org_id, "email": email, "name": name, "role": role, "active": True,
            "password_hash": generate_password_hash(password, method="pbkdf2:sha256"), "created_at": now()}
    try:
        user["_id"] = db().users.insert_one(user).inserted_id
    except DuplicateKeyError:
        raise ApiError("An account with this email already exists", 409)
    return user


@bp.post("/register")
@limiter.limit("20 per minute")
def register():
    data = body()
    email, password, name, errors = check_credentials(data)
    org_name = clean_text(data.get("organization_name"), 100)
    if len(org_name) < 2:
        errors["organization_name"] = "Enter your organization name"
    if errors:
        raise ApiError("Validation failed", 422, errors)
    if db().users.find_one({"email": email}):
        raise ApiError("An account with this email already exists", 409)
    org_id = db().organizations.insert_one({"name": org_name, "incident_seq": 0, "created_at": now()}).inserted_id
    db().services.insert_many([{"org_id": org_id, "name": s, "created_at": now()} for s in DEFAULT_SERVICES])
    user = new_user(org_id, email, password, name, "admin")  # first user of an organization administers it
    audit("user.register", "user", user["_id"], user=user, org_id=org_id)
    return ok({"token": make_token(user), "user": public_user(user)}, 201)


@bp.post("/login")
@limiter.limit("20 per minute")
def login():
    data = body()
    email = clean_text(data.get("email"), 254).lower()
    user = db().users.find_one({"email": email, "active": {"$ne": False}})
    if not user or not check_password_hash(user["password_hash"], str(data.get("password") or "")):
        raise ApiError("Incorrect email or password", 401)
    audit("user.login", "user", user["_id"], user=user)
    return ok({"token": make_token(user), "user": public_user(user)})


@bp.get("/me")
@auth_required()
def me():
    org = db().organizations.find_one({"_id": g.org_id}, {"name": 1})
    return ok({"user": public_user(g.user), "organization": org})
