import logging
import certifi
from pymongo import MongoClient, ASCENDING, DESCENDING

log = logging.getLogger(__name__)


def init_db(app):
    uri = app.config["MONGO_URI"]
    if uri.startswith("mongomock"):  # used by the automated tests only
        import mongomock
        client = mongomock.MongoClient()
    else:
                client = MongoClient(
            uri,
            tlsCAFile=certifi.where(),
            serverSelectionTimeoutMS=10000
        )
    app.db = client[app.config["MONGO_DB"]]
    try:
        ensure_indexes(app.db)
    except Exception as exc:  # DB unreachable at boot: API will return errors, app still starts
        log.warning("Could not create indexes: %s", exc)


def ensure_indexes(db):
    db.users.create_index("email", unique=True)
    db.organizations.create_index("webhook_hash", unique=True, sparse=True)
    db.users.create_index("org_id")
    db.services.create_index([("org_id", ASCENDING), ("name", ASCENDING)], unique=True)
    db.incidents.create_index([("org_id", ASCENDING), ("number", ASCENDING)], unique=True)
    db.incidents.create_index([("org_id", ASCENDING), ("status", ASCENDING)])
    db.incidents.create_index([("org_id", ASCENDING), ("service", ASCENDING)])
    db.incidents.create_index([("org_id", ASCENDING), ("created_at", DESCENDING)])
    db.incident_timelines.create_index([("incident_id", ASCENDING), ("created_at", ASCENDING)])
    db.audit_logs.create_index([("org_id", ASCENDING), ("created_at", DESCENDING)])
    db.incident_memories.create_index([("org_id", ASCENDING), ("type", ASCENDING), ("status", ASCENDING)])
    db.incident_memories.create_index([("org_id", ASCENDING), ("incident_ref", ASCENDING)])
    db.incident_memories.create_index([("org_id", ASCENDING), ("pattern_key", ASCENDING)])
    db.ai_recommendations.create_index([("org_id", ASCENDING), ("created_at", DESCENDING)])
    db.postmortems.create_index([('org_id', ASCENDING), ('incident_ref', ASCENDING)], unique=True)
    db.runbooks.create_index([('org_id', ASCENDING), ('status', ASCENDING)])
    db.feedback.create_index([('org_id', ASCENDING), ('similar_ids', ASCENDING)])
    db.notifications.create_index([('org_id', ASCENDING), ('user_id', ASCENDING), ('key', ASCENDING)], unique=True)
