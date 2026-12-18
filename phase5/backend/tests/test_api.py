import pytest
from app import create_app


@pytest.fixture
def client():
    app = create_app({"MONGO_URI": "mongomock://", "MONGO_DB": "test", "TESTING": True, "RATELIMIT_ENABLED": False})
    return app.test_client()


def register(client, email, org="Acme"):
    r = client.post("/api/auth/register", json={"email": email, "password": "Passw0rdX", "name": "Test User", "organization_name": org})
    assert r.status_code == 201, r.json
    return {"Authorization": "Bearer " + r.json["token"]}


def new_incident(client, h, **extra):
    payload = {"title": "Payment API 503", "description": "Payment API returning 503", "service": "Payment Service", "severity": "P1"}
    payload.update(extra)
    return client.post("/api/incidents", json=payload, headers=h)


def test_register_login_me(client):
    h = register(client, "a@x.io")
    assert client.get("/api/auth/me", headers=h).json["user"]["role"] == "admin"
    assert client.post("/api/auth/login", json={"email": "a@x.io", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@x.io", "password": "Passw0rdX"}).status_code == 200
    assert client.post("/api/auth/register", json={"email": "a@x.io", "password": "Passw0rdX", "name": "T", "organization_name": "O"}).status_code in (409, 422)


def test_protected_routes(client):
    assert client.get("/api/incidents").status_code == 401


def test_incident_lifecycle(client):
    h = register(client, "a@x.io")
    r = new_incident(client, h)
    assert r.status_code == 201 and r.json["incident"]["incident_id"] == "INC-0001"
    iid = r.json["incident"]["id"]
    assert client.put(f"/api/incidents/{iid}", json={"status": "Investigating"}, headers=h).json["incident"]["acknowledged_at"]
    assert client.put(f"/api/incidents/{iid}", json={"status": "Resolved"}, headers=h).status_code == 400
    assert client.post(f"/api/incidents/{iid}/resolve", json={"root_cause": ""}, headers=h).status_code == 422
    done = client.post(f"/api/incidents/{iid}/resolve", json={"root_cause": "Pool exhausted", "successful_resolution": "Raised pool size"}, headers=h)
    assert done.json["incident"]["status"] == "Resolved" and done.json["incident"]["resolved_at"]
    types = [e["type"] for e in client.get(f"/api/incidents/{iid}/timeline", headers=h).json["items"]]
    assert types[0] == "detected" and "resolved" in types
    dash = client.get("/api/analytics/dashboard", headers=h).json
    assert dash["kpis"]["total"] == 1 and dash["kpis"]["resolved"] == 1 and dash["kpis"]["mttr_minutes"] is not None


def test_validation_search_pagination(client):
    h = register(client, "a@x.io")
    assert new_incident(client, h, title="x").status_code == 422
    assert new_incident(client, h, service="Nope").status_code == 422
    for i in range(3):
        new_incident(client, h, title=f"Incident number {i}")
    r = client.get("/api/incidents?per_page=2&page=2", headers=h).json
    assert r["total"] == 3 and len(r["items"]) == 1 and r["pages"] == 2
    assert client.get("/api/incidents?q=number 1", headers=h).json["total"] == 1


def test_org_isolation_and_roles(client):
    h1, h2 = register(client, "a@x.io", "Org A"), register(client, "b@x.io", "Org B")
    iid = new_incident(client, h1).json["incident"]["id"]
    assert client.get(f"/api/incidents/{iid}", headers=h2).status_code == 404
    assert client.get("/api/incidents", headers=h2).json["total"] == 0
    client.post("/api/users", json={"email": "v@x.io", "password": "Passw0rdX", "name": "Viewer", "role": "viewer"}, headers=h1)
    tok = client.post("/api/auth/login", json={"email": "v@x.io", "password": "Passw0rdX"}).json["token"]
    hv = {"Authorization": "Bearer " + tok}
    assert client.get("/api/incidents", headers=hv).status_code == 200
    assert new_incident(client, hv).status_code == 403
    assert client.delete(f"/api/incidents/{iid}", headers=hv).status_code == 403
    assert client.delete(f"/api/incidents/{iid}", headers=h1).status_code == 200
