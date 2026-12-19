import pytest
from app import create_app
from services import copilot, llm
from services.redact import redact

CFG = {"MONGO_URI": "mongomock://", "MONGO_DB": "t2", "TESTING": True, "RATELIMIT_ENABLED": False, "OPENAI_API_KEY": ""}


@pytest.fixture
def client():
    return create_app(CFG).test_client()


def auth(client, email="a@x.io", org="Acme"):
    r = client.post("/api/auth/register", json={"email": email, "password": "Passw0rdX", "name": "Eng One", "organization_name": org})
    return {"Authorization": "Bearer " + r.json["token"]}


def resolved(client, h, title, desc, service, root, fix, failed="", symptoms=""):
    r = client.post("/api/incidents", json={"title": title, "description": desc, "service": service, "symptoms": symptoms, "severity": "P2"}, headers=h)
    iid = r.json["incident"]["id"]
    done = client.post(f"/api/incidents/{iid}/resolve", json={"root_cause": root, "successful_resolution": fix, "failed_attempts": failed}, headers=h)
    assert done.status_code == 200, done.json
    return r.json["incident"]["incident_id"]


def seed_pool(client, h, n=3):
    return [resolved(client, h, f"Database connection pool exhausted {i}", "Services cannot get database connections, HTTP 503 and connection wait times rising",
                     "Database Service", "Database connection pool exhausted by long-running transactions", "Raised pool size and killed idle transactions",
                     "Restarted pods", "HTTP 503s, connection wait time") for i in range(n)]


def test_redaction():
    t = redact("password=hunter2 Authorization: Bearer abcdefgh12345 mail bob@corp.com sk-abcdefghijklmnop1234 postgres://u:pw@db/x")
    for leak in ("hunter2", "abcdefgh12345", "bob@corp.com", "sk-abcdefghijklmnop1234", ":pw@"):
        assert leak not in t


def test_demo_analysis_is_grounded(client):
    h = auth(client)
    ids = seed_pool(client, h)
    r = client.post("/api/ai/analyze", headers=h, json={"description": "Payment API returning HTTP 503 errors with increased database connection wait times", "service": "Payment Service"})
    assert r.status_code == 200, r.json
    d = r.json
    assert d["mode"] == "demo" and d["requires_human_approval"] is True and d["runbooks"] == []
    assert {s["incident_id"] for s in d["similar_incidents"]} <= set(ids) and len(d["similar_incidents"]) == 3
    top = d["hypotheses"][0]
    assert "pool" in top["root_cause"].lower() and set(top["supporting_incidents"]) <= set(ids)
    assert d["previously_unsuccessful"] and d["patterns"] and d["procedures"]
    assert client.get("/api/analytics/dashboard", headers=h).json["kpis"]["historical_retrieved"] == 3


def test_unrelated_incident_gets_no_fabricated_cause(client):
    h = auth(client)
    seed_pool(client, h)
    d = client.post("/api/ai/analyze", headers=h, json={"description": "Quarterly marketing banner has the wrong colour on mobile"}).json
    assert d["hypotheses"] == [] and d["note"]


def test_learning_loop_new_resolution_is_retrieved(client):
    h = auth(client)
    seed_pool(client, h)
    q = {"description": "Redis cache cluster unreachable, ConnectionError to cache port 6379", "service": "Cloud Infrastructure"}
    before = client.post("/api/ai/analyze", headers=h, json=q).json
    assert not any("redis" in s["root_cause"].lower() for s in before["similar_incidents"])
    new_id = resolved(client, h, "Redis cache unavailable", "Redis cache cluster unreachable ConnectionError 6379", "Cloud Infrastructure",
                      "Redis primary ran out of memory", "Raised maxmemory and failed over to the replica")
    after = client.post("/api/ai/analyze", headers=h, json=q).json
    assert after["similar_incidents"][0]["incident_id"] == new_id
    assert "redis" in after["hypotheses"][0]["root_cause"].lower()


def test_llm_path_drops_invented_citations(client, monkeypatch):
    app = create_app({**CFG, "OPENAI_API_KEY": "test-key"})
    monkeypatch.setattr(llm, "embed_many", lambda texts: [llm.demo_embed(t, 512) for t in texts])
    monkeypatch.setattr(llm, "model_tag", lambda: "demo-hash:512")
    c = app.test_client()
    h = auth(c)
    ids = seed_pool(c, h)
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"hypotheses": [
        {"root_cause": "Pool exhaustion", "supporting_incident_ids": [ids[0], "INC-9999"], "confidence": "high", "risk_level": "low", "recommended_actions": [{"action": "Raise pool size", "risk": "low"}]},
        {"root_cause": "Made-up cause", "supporting_incident_ids": ["INC-9999"], "confidence": "high"}]})
    d = c.post("/api/ai/analyze", headers=h, json={"description": "HTTP 503 and database connection wait times", "service": "Payment Service"}).json
    assert d["mode"] == "openai"
    assert d["hypotheses"][0]["supporting_incidents"] == [ids[0]]
    unsupported = d["hypotheses"][1]
    assert unsupported["basis"] == "ai_hypothesis" and unsupported["confidence"] == "low" and unsupported["supporting_incidents"] == []


def test_llm_failure_falls_back_to_retrieval(client, monkeypatch):
    app = create_app({**CFG, "OPENAI_API_KEY": "test-key"})
    monkeypatch.setattr(llm, "embed_many", lambda texts: [llm.demo_embed(t, 512) for t in texts])
    monkeypatch.setattr(llm, "model_tag", lambda: "demo-hash:512")
    c = app.test_client()
    h = auth(c)
    seed_pool(c, h)
    def boom(*a, **k): raise llm.LLMError("quota exceeded")
    monkeypatch.setattr(llm, "chat_json", boom)
    d = c.post("/api/ai/analyze", headers=h, json={"description": "HTTP 503 database connection wait times"}).json
    assert d["mode"] == "demo" and "quota exceeded" in d["note"] and d["hypotheses"]


def test_memory_api_lifecycle_and_isolation(client):
    h, h2 = auth(client), auth(client, "b@x.io", "Other")
    seed_pool(client, h)
    items = client.get("/api/memory", headers=h).json["items"]
    types = {m["type"] for m in items}
    assert types == {"episodic", "semantic", "procedural"} and "embedding" not in items[0]
    assert client.get("/api/memory", headers=h2).json["total"] == 0
    mid = next(m["id"] for m in items if m["type"] == "episodic")
    assert client.get(f"/api/memory/{mid}", headers=h2).status_code == 404
    upd = client.put(f"/api/memory/{mid}", json={"root_cause": "Pool too small for peak load"}, headers=h).json["memory"]
    assert upd["verification"] == "corrected"
    assert client.put(f"/api/memory/{mid}", json={"status": "archived"}, headers=h).status_code == 200
    assert mid not in [m["id"] for m in client.get("/api/memory", headers=h).json["items"]]
    assert mid in [m["id"] for m in client.get("/api/memory?status=archived", headers=h).json["items"]]
    found = client.post("/api/memory/search", json={"query": "database connection pool exhausted"}, headers=h).json["items"]
    assert mid not in [m["id"] for m in found] and found
    assert client.delete(f"/api/memory/{mid}", headers=h).status_code == 200
    client.post("/api/memory/reindex", headers=h)
    assert mid not in [m["id"] for m in client.get("/api/memory?status=all", headers=h).json["items"]]  # tombstone survives rebuild


def test_viewer_cannot_use_ai_or_edit_memory(client):
    h = auth(client)
    seed_pool(client, h, 1)
    client.post("/api/users", json={"email": "v@x.io", "password": "Passw0rdX", "name": "Viewer", "role": "viewer"}, headers=h)
    hv = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"email": "v@x.io", "password": "Passw0rdX"}).json["token"]}
    assert client.post("/api/ai/analyze", json={"description": "something broke badly"}, headers=hv).status_code == 403
    mid = client.get("/api/memory", headers=hv).json["items"][0]["id"]
    assert client.put(f"/api/memory/{mid}", json={"title": "x"}, headers=hv).status_code == 403
    assert client.delete(f"/api/memory/{mid}", headers=hv).status_code == 403
