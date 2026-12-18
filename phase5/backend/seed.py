"""Seed a demo organization with synthetic incidents. Safe to re-run (replaces the demo org).
Usage: python seed.py
All data below is synthetic — no real credentials, personal data or production logs."""
import random
from datetime import timedelta

from werkzeug.security import generate_password_hash

from app import create_app
from services import llm, memory
from utils import DEFAULT_SERVICES, now

DEMO_PASSWORD = "Demo@1234"
USERS = [("Aisha Admin", "admin@demo.io", "admin"), ("Ravi Engineer", "engineer@demo.io", "engineer"),
         ("Vera Viewer", "viewer@demo.io", "viewer")]
REGIONS = ["ap-south-1", "us-east-1", "eu-west-1"]

# service, severity, title, description, error, symptoms, root cause, resolution, failed attempt, impact
S = [
 ("Database Service", "P1", "Database connection pool exhausted", "Services cannot obtain DB connections; request queue growing.",
  "FATAL: remaining connection slots are reserved; QueuePool limit of size 20 overflow 10 reached", "Rising connection wait time, HTTP 503s, idle-in-transaction sessions",
  "Database connection pool exhausted by long-running transactions", "Raised pool size, killed idle-in-transaction sessions and added statement timeout", "Restarted application pods (issue returned within 20 minutes)", "Checkout and payment flows failing for most users"),
 ("API Gateway", "P2", "API response timeouts", "Upstream calls exceed the 30s gateway timeout.",
  "504 Gateway Timeout: upstream request timeout after 30000ms", "p99 latency above 25s, error rate climbing",
  "Slow downstream query caused gateway upstream timeouts", "Added missing index on orders.customer_id and tuned gateway timeout", "Scaled gateway replicas (no effect on latency)", "Slow responses for API consumers"),
 ("Cloud Infrastructure", "P2", "Redis cache unavailable", "Cache cluster not responding; services falling back to database.",
  "redis.exceptions.ConnectionError: Error 111 connecting to cache:6379", "Cache hit rate zero, database load doubled",
  "Redis primary ran out of memory and was evicted by the node scheduler", "Increased Redis memory limit, enabled maxmemory-policy allkeys-lru, failed over to replica", "Flushed the cache (made memory churn worse)", "Higher latency across all services"),
 ("Authentication Service", "P1", "Authentication service failure", "Users cannot log in; token validation returns errors.",
  "500 Internal Server Error: unable to verify JWT signature (kid not found)", "Login failures, 401 spikes on every API",
  "Signing key rotation not propagated to all auth replicas", "Redeployed auth replicas with the new JWKS and added rotation health check", "Cleared user sessions (did not help)", "Users locked out of the product"),
 ("Cloud Infrastructure", "P3", "High CPU utilization on worker nodes", "Worker nodes sustained above 90% CPU.",
  "node_cpu_utilisation > 0.9 for 15m", "Slow job processing, autoscaler maxed out",
  "Unbounded batch job scheduled during peak traffic", "Moved batch job off-peak and set CPU limits", "Added two nodes manually (CPU saturated again)", "Delayed background processing"),
 ("Notification Service", "P2", "Memory leak in notification workers", "Worker memory grows until OOM-kill.",
  "OOMKilled: container exceeded memory limit 1Gi", "Sawtooth memory graph, restarts every few hours",
  "Memory leak from unclosed HTTP sessions in notification worker", "Patched the worker to close sessions and rolled out the fix", "Doubled memory limit (only delayed restarts)", "Delayed email and push notifications"),
 ("Payment Service", "P1", "Deployment regression in payment service", "Error rate jumped right after release.",
  "TypeError: Cannot read properties of undefined (reading 'currency')", "Errors start at deploy time, only new version affected",
  "Deployment regression: new release removed a required currency field", "Rolled back to the previous release and added contract test", "Restarted the service (same errors)", "Payments failing for a share of users"),
 ("Cloud Infrastructure", "P2", "DNS resolution failure", "Services intermittently fail to resolve internal hostnames.",
  "getaddrinfo ENOTFOUND payments.internal", "Intermittent connection errors, resolves after retries",
  "DNS resolver pods overloaded after cluster autoscale", "Scaled CoreDNS replicas and enabled node-local DNS cache", "Flushed local DNS caches (no effect)", "Intermittent failures between services"),
 ("Frontend Application", "P2", "SSL certificate expired", "Browsers show certificate warnings.",
  "NET::ERR_CERT_DATE_INVALID", "Users blocked by browser warnings, API clients fail TLS handshake",
  "SSL certificate expired because auto-renewal job was failing silently", "Issued new certificate, fixed renewal job and added expiry alert", "Restarted the load balancer (served the same cert)", "Customers unable to open the app"),
 ("Message Queue", "P3", "Message queue backlog", "Queue depth rising, consumers lagging.",
  "consumer lag > 100000 messages on topic orders.events", "Delayed order confirmations, growing queue depth",
  "Consumer group stalled by a poison message", "Moved poison message to dead-letter queue and restarted consumers", "Added consumers (they stalled on the same message)", "Delayed downstream processing"),
]


def main():
    app = create_app()
    with app.app_context():
        db = app.db
        old = db.organizations.find_one({"is_demo": True})
        if old:
            for col in ("incidents", "incident_timelines", "services", "users", "audit_logs", "incident_memories", "ai_recommendations", "runbooks", "runbook_versions", "postmortems", "feedback"):
                db[col].delete_many({"org_id": old["_id"]})
            db.organizations.delete_one({"_id": old["_id"]})
        random.seed(42)
        t0 = now()
        org_id = db.organizations.insert_one({"name": "Acme Cloud (demo)", "is_demo": True, "incident_seq": 0, "created_at": t0}).inserted_id
        db.services.insert_many([{"org_id": org_id, "name": s, "created_at": t0} for s in DEFAULT_SERVICES])
        users = []
        for name, email, role in USERS:
            db.users.delete_one({"email": email})
            uid = db.users.insert_one({"org_id": org_id, "name": name, "email": email, "role": role, "active": True,
                                       "password_hash": generate_password_hash(DEMO_PASSWORD, method="pbkdf2:sha256"), "created_at": t0}).inserted_id
            users.append({"_id": uid, "name": name})
        responders = users[:2]

        plan = []
        for s in S:
            for r in REGIONS:
                plan.append((s, r))
        random.shuffle(plan)
        ages = sorted([random.uniform(3, 58) for _ in range(25)] + [random.uniform(0.05, 2) for _ in range(5)], reverse=True)
        active_states = ["Open", "Investigating", "Identified", "Monitoring", "Open"]
        ttr_range = {"P1": (30, 180), "P2": (60, 300), "P3": (120, 600), "P4": (240, 1440)}
        for n, ((s, region), age) in enumerate(zip(plan, ages), start=1):
            svc, sev, title, desc, err, symptoms, cause, fix, failed, impact = s
            created = t0 - timedelta(days=age)
            who = random.choice(responders)
            env = "staging" if region == "eu-west-1" and sev != "P1" else "production"
            doc = {"org_id": org_id, "number": n, "incident_id": f"INC-{n:04d}", "title": f"{title} ({region})", "description": desc,
                   "service": svc, "environment": env, "severity": sev, "error_messages": err, "logs": f"[synthetic] {err}",
                   "symptoms": symptoms, "business_impact": impact, "assigned_to": str(who["_id"]), "related_incidents": [],
                   "runbooks": [], "postmortem_id": None, "created_by": str(users[0]["_id"]), "created_at": created,
                   "updated_at": created, "acknowledged_at": None, "resolved_at": None, "root_cause": "",
                   "troubleshooting_steps": "", "failed_attempts": "", "successful_resolution": ""}
            events = [(created, "detected", f"Incident reported ({sev}) on {svc}")]
            idx = n - 1
            if idx >= 25:
                status = active_states[idx - 25]
                doc["status"] = status
                if status != "Open":
                    ack = created + timedelta(minutes=random.randint(4, 20))
                    doc["acknowledged_at"] = ack
                    events += [(ack, "acknowledged", "Incident acknowledged"), (ack + timedelta(minutes=2), "status_change", f"Status changed from Open to {status}")]
            else:
                ack = created + timedelta(minutes=random.randint(3, 25))
                res = created + timedelta(minutes=random.randint(*ttr_range[sev]))
                doc.update({"status": random.choice(["Resolved", "Resolved", "Closed"]), "acknowledged_at": ack, "resolved_at": res,
                            "root_cause": cause, "successful_resolution": fix, "failed_attempts": failed,
                            "troubleshooting_steps": f"1. Check {symptoms.split(',')[0].lower()}\n2. Inspect recent changes\n3. Apply fix",
                            "updated_at": res})
                events += [(ack, "acknowledged", "Incident acknowledged"), (ack + timedelta(minutes=5), "note", f"Investigating: {symptoms}"),
                           (res - timedelta(minutes=1), "root_cause", f"Root cause identified: {cause}"), (res, "resolved", "Incident resolved")]
            inc_id = db.incidents.insert_one(doc).inserted_id
            db.incident_timelines.insert_many([{"org_id": org_id, "incident_id": inc_id, "type": t, "message": m, "meta": {},
                                                "actor_id": str(who["_id"]), "actor_name": who["name"], "created_at": at} for at, t, m in events])
        db.organizations.update_one({"_id": org_id}, {"$set": {"incident_seq": len(plan)}})
        db.incident_memories.delete_many({"org_id": org_id})
        db.ai_recommendations.delete_many({"org_id": org_id})
        for svc, sev, title, desc, err, symptoms, cause, fix, failed, impact in S:
            db.runbooks.insert_one({"org_id":org_id,"title":title+" response","services":svc,"description":desc,"resolution":fix,"troubleshooting_steps":"Review symptoms and confirm root cause before applying any fix.","verification_steps":"Confirm service recovery and review error rates.","rollback":"Use the team's approved rollback plan.","status":"verified","version":1,"author":"Synthetic demo","success_count":0,"failure_count":0,"created_at":t0,"updated_at":t0,"last_verified_at":t0})
        n_mem = memory.sync_org(org_id)
        print(f"Built {n_mem} memory records ({llm.mode()} mode, {llm.model_tag()}).")
        print(f"Seeded {len(plan)} incidents, {len(DEFAULT_SERVICES)} services, {len(USERS)} users.")
        for _, email, role in USERS:
            print(f"  {role:9} {email}  /  {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
