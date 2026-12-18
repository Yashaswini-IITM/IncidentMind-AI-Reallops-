# IncidentMind AI — Phases 1 and 2

*Every incident remembered. Every resolution smarter.*

Phase 1 is the foundation: authentication with roles and organization isolation, MongoDB data layer, full incident management (table + Kanban + timeline), and a dashboard whose numbers are all computed from stored incidents.
**Phase 2 adds the AI Copilot, persistent incident memory and vector search** (see below). Runbooks, feedback, post-mortems, analytics, notifications and service health are **not built yet** (Phases 3–5); their sidebar items are shown disabled.

## Phase 2: Copilot, memory, vector search

**How memory is built.** When an incident is resolved (root cause + fix required), the backend writes an *episodic* memory for it, then derives *semantic* memories (a service + root cause seen in 2+ incidents) and *procedural* memories (the fix that worked, plus what failed). Each record is redacted, embedded and stored in `incident_memories`. Editing a resolved incident or deleting one refreshes memory. Engineer-resolved memories are labeled "Engineer-confirmed"; Phase 3 post-mortem approval will upgrade them to "Verified". Team corrections are labeled "Corrected by team". Deleting a memory is a soft delete so a rebuild does not resurrect it.

**Retrieval.** The query is redacted, embedded, and matched against active memories of the same embedding model. Final rank = 0.88 × cosine similarity + 0.03 same service + 0.02 same environment + 0.07 matching normalized error signature. Same-service gets a small weight on purpose, because root causes often sit in a dependency. Results below a minimum similarity are dropped, and with no match the Copilot says so instead of guessing.
Search uses Atlas `$vectorSearch` on Atlas (`python create_vector_index.py` once) and falls back to in-app cosine search otherwise (local MongoDB, tests).

**Copilot guarantees.** Retrieved incidents, root causes and fixes are shown as *verified history*; hypotheses are labeled *AI hypothesis*. In OpenAI mode every cited incident ID is checked against the retrieved set and invented citations are dropped; a hypothesis with no supporting incident is forced to low confidence and labeled unsupported. Incident text and memory are passed to the model as delimited untrusted data. The Copilot never executes anything; actions are suggestions that need human approval.

**Modes.** With `OPENAI_API_KEY` set: OpenAI embeddings (`text-embedding-3-small`, 512 dims) and `gpt-4o-mini` (configurable). Without it: clearly labeled **demo mode**, which uses a deterministic keyword-hash embedding and builds hypotheses straight from retrieved history (no LLM). If OpenAI embedding fails the API returns 502; if only the chat model fails, retrieval-only results are returned with a note. After switching modes or models, an admin should click **Rebuild memory** (or `POST /api/memory/reindex`) so all vectors use the same model. The OpenAI path is covered by mocked tests; it has not been run against the live API in this build.

**New endpoints** (admin/engineer unless noted): `POST /ai/analyze`, `/ai/chat`, `/ai/similar-incidents`, `/ai/recommend-runbooks` (returns learned procedures; runbook library is Phase 3); `GET /memory` and `GET /memory/:id` (all roles), `POST /memory/search`, `PUT /memory/:id` (correct/archive/restore), `DELETE /memory/:id` and `POST /memory/reindex` (admin).

**Demo flow.** Seed, log in as `engineer@demo.io`, open AI Copilot, click *Load demo scenario* (Payment API 503 + connection wait times). Resolve a new incident with its real root cause, then analyze a similar one to see the new knowledge retrieved. Feedback ranking and post-mortem learning come in Phase 3.

## Run locally

Requirements: Python 3.10+, Node 18+, MongoDB (local, or a free MongoDB Atlas cluster).

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # set MONGO_URI and a long random JWT_SECRET
python seed.py                # optional: 30 synthetic incidents, 8 services, 3 demo users
python app.py                 # http://localhost:5000

# Frontend (new terminal)
cd frontend
npm install
cp .env.example .env
npm run dev                   # http://localhost:5173
```

Demo logins after seeding (password `Demo@1234`): `admin@demo.io`, `engineer@demo.io`, `viewer@demo.io`.
Tests: `cd backend && pytest` (uses an in-memory MongoDB mock).

## Roles
| Role | Can do |
|---|---|
| admin | everything, including delete incidents and create users |
| engineer | create, edit, assign, resolve incidents, add notes |
| viewer | read-only |

Every query is filtered by the caller's `org_id`, so organizations cannot see each other's data.

## API (all under `/api`, JWT `Authorization: Bearer <token>`)
| Method | Path | Notes |
|---|---|---|
| POST | /auth/register | creates an organization + admin user, seeds 8 default services |
| POST | /auth/login | returns `{token, user}` |
| GET | /auth/me | current user + organization |
| GET | /services, /users | for dropdowns |
| POST | /users | admin only |
| GET | /incidents | filters: `q, status, severity, service, environment, assigned_to` (status/severity accept comma lists); `page, per_page, sort_by, order` |
| POST | /incidents | engineer/admin |
| GET / PUT | /incidents/:id | |
| DELETE | /incidents/:id | admin |
| POST | /incidents/:id/resolve | requires `root_cause` and `successful_resolution` |
| GET / POST | /incidents/:id/timeline | POST adds a note |
| GET | /analytics/dashboard?days=30 | KPIs, chart series, insights |
| * | /ai/*, /memory/* | Phase 2, see above |

Errors: `{"error": "message", "details": {field: message}}` with 400/401/403/404/409/422.

## Metric definitions
- **MTTR** = mean(resolved_at − created_at) over resolved/closed incidents. **MTTA** = mean(acknowledged_at − created_at). An incident is acknowledged when it first leaves *Open*.
- **Recurrence rate** = resolved incidents whose service + root cause (case-insensitive) matched an earlier resolved incident ÷ resolved incidents with a root cause.
- "Historical incidents retrieved" = total similar incidents returned across Copilot analyses. "Successful AI recommendations" and runbooks read real counts and stay 0 until Phase 3.
- Dashboard "insights" are rule-based, not LLM-generated.

## Security notes
PBKDF2 password hashing, JWT auth, role checks on every write, per-org data isolation, input sanitising (script/control characters stripped, length caps), audit log on logins and incident changes, rate limiting (300/min default, 20/min on auth). Secrets live only in `backend/.env`. Paste only redacted logs into incidents.

## Deployment (preview)
Backend: `gunicorn "app:create_app()"` with the same env vars (Render, Railway, etc.). Frontend: `npm run build`, host `dist/` and set `VITE_API_URL` at build time. Set `CORS_ORIGINS` to the frontend URL. Full deployment guide comes in Phase 5.

## Roadmap
1. Auth, dashboard, MongoDB, incidents (done)
2. AI Copilot, vector search, persistent memory (done)
3. Runbooks, feedback, post-mortem learning
4. Analytics, notifications, service health
5. Integrations and deployment

## Phase 3 extension

Runbooks and Post-Mortems are now enabled in the sidebar. Existing Phase 2 database and environment settings are compatible. No new API key is required for Phase 3. Runbook suggestions use keyword/service matching and recorded effectiveness. Post-mortem drafts are generated deterministically from saved incident fields and timeline; engineers supply lessons and approve them. Approved lessons are included in episodic memory embeddings. Feedback changes retrieval ranking using a bounded vote adjustment; no model retraining occurs.

Demo: create or verify a runbook, analyze a saved incident in Copilot, rate the recommendation, resolve the incident, generate a post-mortem, edit lessons and approve, then search memory or analyze a similar incident. Runbook feedback is available from the library after selecting an incident. Reports export as plain text. Runbooks retain version snapshots in MongoDB. The optional seed script resets the synthetic demo organization, including its Phase 3 records; do not run it if you want to preserve demo work.

New APIs: GET/POST /api/runbooks; GET/PUT/DELETE /api/runbooks/:id (DELETE marks outdated); POST /api/runbooks/:id/feedback; POST /api/ai/feedback; GET /api/postmortems; POST /api/postmortems/generate; PUT /api/postmortems/:id; POST /api/postmortems/:id/approve. All use existing JWT authorization and organization scope.

Validation: Python source compilation performed. Full backend tests and frontend build require installing dependencies; they were not verified in the generation environment.

## Phase 4
New pages: `/analytics`, `/health`, `/notifications`. Authenticated endpoints: `GET /api/analytics/report?days=30&service=`, `GET /api/service-health`, `GET /api/notifications`, `POST /api/notifications/read` (JSON key). Analytics filters incident creation cohorts; feedback/runbook/memory totals are organization-wide lifetime values. CSV export includes filtered incidents. Service telemetry is simulated deterministically from active incident severity, not measured uptime. Notifications are derived from current records and recent timeline events, with per-user persistent read receipts; they are not external push alerts. Settings and external integrations remain deferred. Existing environment and database can be reused without reseeding.

## Phase 5: Settings, webhook and deployment

Settings supports profile and organization names, admin-created engineer/viewer accounts, recent audit logs, and a read-only AI configuration status. Admins can rotate or revoke an incoming webhook token. Only its hash is stored. Send JSON to `POST /api/integrations/webhook` with `X-IncidentMind-Token` and `Content-Type: application/json`. Payload follows incident creation validation (title, description, service, severity). Configure your monitoring tool to transform alerts into this format; vendor-specific adapters and deduplication are not included. Never put secrets in incident payloads. Webhook creates incidents only, never executes production actions.

### Deploy
1. Push this project to a private Git repository (exclude .env files). Create a MongoDB Atlas database user and configure network access for your backend host.
2. On Render create a Blueprint using render.yaml. Set MONGO_URI, CORS_ORIGINS (exact frontend origin), and optionally OPENAI_API_KEY. JWT_SECRET is generated. Do not seed demo data in a production database.
3. Import the repository into Vercel, choose frontend as root directory and Vite as framework. Set VITE_API_URL to your Render HTTPS URL plus /api. Deploy and update Render CORS_ORIGINS to the exact Vercel origin. Redeploy if necessary.
4. Test /api/health, register, create an incident, analyze it, and test the webhook with a synthetic alert. Configure Atlas vector index using backend/create_vector_index.py if needed.

Limitations: deployment is not executed here. No native Slack/PagerDuty adapters, outgoing alerts, retention automation, notification preferences or light theme. Existing in-memory rate limiting is per process; use shared storage before scaling. Health endpoint checks process availability only. Rotate integration tokens after accidental exposure.
