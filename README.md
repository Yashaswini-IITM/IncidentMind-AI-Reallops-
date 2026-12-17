<<<<<<< HEAD
# IncidentMind AI — Phase 1

*Every incident remembered. Every resolution smarter.*

Phase 1 delivers the foundation: authentication with roles and organization isolation, MongoDB data layer, full incident management (table + Kanban + timeline), and a dashboard whose numbers are all computed from stored incidents.
AI Copilot, vector memory, runbooks, post-mortems, analytics, notifications and service health are **not built yet** (Phases 2–5). Their sidebar items are shown disabled.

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

Errors: `{"error": "message", "details": {field: message}}` with 400/401/403/404/409/422.

## Metric definitions
- **MTTR** = mean(resolved_at − created_at) over resolved/closed incidents. **MTTA** = mean(acknowledged_at − created_at). An incident is acknowledged when it first leaves *Open*.
- **Recurrence rate** = resolved incidents whose service + root cause (case-insensitive) matched an earlier resolved incident ÷ resolved incidents with a root cause.
- The "AI" KPIs (historical retrieved, successful recommendations, runbooks) read real collection counts and show 0 until Phases 2–3.
- Dashboard "insights" are rule-based, not LLM-generated.

## Security notes
PBKDF2 password hashing, JWT auth, role checks on every write, per-org data isolation, input sanitising (script/control characters stripped, length caps), audit log on logins and incident changes, rate limiting (300/min default, 20/min on auth). Secrets live only in `backend/.env`. Paste only redacted logs into incidents.

## Deployment (preview)
Backend: `gunicorn "app:create_app()"` with the same env vars (Render, Railway, etc.). Frontend: `npm run build`, host `dist/` and set `VITE_API_URL` at build time. Set `CORS_ORIGINS` to the frontend URL. Full deployment guide comes in Phase 5.

## Roadmap
1. Auth, dashboard, MongoDB, incidents (this)
2. AI Copilot, vector search, persistent memory
3. Runbooks, feedback, post-mortem learning
4. Analytics, notifications, service health
5. Integrations and deployment
=======
# IncidentMind-AI
An AI-powered incident response agent that remembers past incidents, learns from resolution outcomes, and delivers context-aware troubleshooting recommendations using Hindsight memory.
>>>>>>> 3eee4659107e97d6f33a83eab6487c17e4e31ee8
