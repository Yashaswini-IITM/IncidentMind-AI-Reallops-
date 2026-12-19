# IncidentMind AI

**Memory-powered incident investigation and resolution assistance**

HackwithHyderabad 4.0 | AI-powered IT operations | Persistent agent memory

## Overview

IncidentMind AI helps engineering and operations teams learn from previous incidents instead of starting every investigation from scratch. It records incident symptoms, verified root causes, troubleshooting attempts, successful resolutions and runbooks, then retrieves relevant historical knowledge to support future investigations.

The application combines an incident management dashboard, MongoDB-backed organizational memory, Hindsight persistent memory and a BAND AI multi-agent collaboration workflow. Recommendations require engineer verification and human approval; the system does not automatically execute production changes.

## Problem statement

When production services fail, engineers often spend valuable time searching old tickets, logs and documentation. Knowledge is fragmented, unsuccessful fixes are repeated, and lessons from post-mortems are easily lost. IncidentMind AI aims to make that knowledge reusable and accessible during future incidents.

## Features and implementation phases

| Phase | Features |
| --- | --- |
| 1 — Foundation | Authentication, organization-scoped incident management, dashboard, MongoDB persistence, incident timelines |
| 2 — AI and memory | AI Copilot, historical incident retrieval, episodic/semantic/procedural memory, keyword and optional semantic search |
| 3 — Continuous learning | Runbook recommendations, feedback, post-mortem learning, verification checklists |
| 4 — Operations | Analytics, notifications, service health and operational dashboards |
| 5 — Integration | Hindsight recall/retain/reflect, BAND AI agent collaboration, local MCP adapter, cloud deployment configuration |

## Architecture

```mermaid
flowchart TD
    U[Engineer or administrator] --> F[React frontend / Vercel]
    F --> B[Flask REST API / Render]
    B --> M[(MongoDB Atlas)]
    B --> C[AI Copilot]
    C --> M
    C --> H[Hindsight Cloud]
    B --> H
    C -. Optional reasoning and embeddings .-> O[OpenAI API]
    A[BAND AI Desktop] --> T[Local MCP adapter]
    T --> H
```

The BAND workflow is a separate desktop collaboration environment; it is not automatically orchestrated by the deployed website.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, Axios, React Router, Lucide icons |
| Backend | Python, Flask, REST APIs, Gunicorn |
| Database | MongoDB / MongoDB Atlas, PyMongo |
| Retrieval | Local cosine similarity, optional Atlas Vector Search, optional OpenAI embeddings |
| Persistent AI memory | Hindsight Cloud, Hindsight Python client |
| Agent collaboration | BAND AI Desktop, GitHub Copilot ACP runtime |
| Tool integration | Model Context Protocol (MCP), Python FastMCP |
| Hosting | Vercel (frontend), Render (backend) |
| Version control | Git and GitHub |

## How it works

1. An engineer reports an incident with its service, severity, description, symptoms and logs.
2. The Copilot searches organizational memory for similar incidents and relevant procedures.
3. When enabled, Hindsight recalls historical knowledge and can generate a reflection based on retrieved evidence.
4. The engineer reviews possible root causes, suggested actions and verification steps.
5. On resolution, the engineer records the verified root cause, successful fix and unsuccessful attempts.
6. The application synchronizes local memory and attempts to retain the resolved incident in Hindsight.
7. Feedback and post-mortem information help inform future investigations.

## Hindsight integration

Hindsight provides a persistent knowledge layer beyond a single conversation.

| Operation | Purpose |
| --- | --- |
| Retain | Submit resolved incident knowledge to a memory bank |
| Recall | Retrieve relevant historical knowledge for an incident or question |
| Reflect | Generate historical insights from retrieved knowledge |

The integration is implemented in `backend/services/hindsight_service.py`. The Copilot attaches Hindsight results to its API response, and the frontend displays retrieved memories and reflection in the Hindsight AI Memory panel. Local MongoDB hypotheses and Hindsight reflection are currently separate outputs.

The demo uses a shared Hindsight bank. Only synthetic incident data should be used until organization-level bank isolation, retention controls and deletion synchronization are implemented.

## BAND AI multi-agent workflow

| Agent | Responsibility |
| --- | --- |
| Incident Analysis Agent | Investigate symptoms and propose possible causes |
| Memory Retrieval Agent | Retrieve historical evidence through the Hindsight MCP adapter when available |
| Resolution Review Agent | Review evidence, identify uncertainty and suggest verification steps |

Agents collaborate in a BAND room using a configured ACP runtime. Human approval is required for operational changes. Agents must distinguish evidence from hypotheses and must not fabricate incident history.

The local MCP adapter exposes `search_incident_memory(query)` through `backend/hindsight_mcp.py`. The standalone `backend/band_memory.py` script can be used to test Hindsight retrieval independently. BAND automatic MCP retrieval and end-to-end collaboration should be verified before presenting them as fully operational.

## Repository structure

```text
frontend/
  src/
    components/       # Shared UI and HindsightMemory component
    pages/            # Dashboard, Copilot, Memory and other pages
    api.js            # Backend API configuration
  package.json
backend/
  app.py              # Flask application factory
  routes/             # REST API blueprints
  services/           # Copilot, memory, Hindsight and other services
  band_memory.py      # Standalone Hindsight retrieval
  hindsight_mcp.py    # Local MCP server
  requirements.txt
README.md
```

The active application directories on the `incidentmind-phase5` branch are the root-level `backend/` and `frontend/` directories. Other historical directories may also exist in the team repository.

## Local setup (Windows PowerShell)

Prerequisites: Git, Python, Node.js/npm, a MongoDB database and Hindsight credentials for the optional memory integration.

```powershell
git clone https://github.com/Yashaswini-IITM/IncidentMind-AI-Reallops-.git
cd IncidentMind-AI-Reallops-
git switch incidentmind-phase5
python -m venv .venv
.\.venv\Scripts\Activate.ps1
cd backend
python -m pip install -r requirements.txt
```

Create `backend/.env` locally and configure the following variables with your own authorized credentials. Preserve any additional configuration required by the application.

```dotenv
MONGO_URI=<your-mongodb-uri>
MONGO_DB=incidentmind
JWT_SECRET=<strong-random-secret>
VECTOR_BACKEND=local
HINDSIGHT_BASE_URL=https://api.hindsight.vectorize.io
HINDSIGHT_API_KEY=<your-hindsight-api-key>
HINDSIGHT_BANK_ID=incidentmind-ai
HINDSIGHT_DEMO_ENABLED=true
# Optional: OPENAI_API_KEY=<your-openai-api-key>
```

Start Flask using its application factory:

```powershell
python -m flask --app app:create_app run --port 5000
```

In a separate terminal, navigate to the repository's `frontend` directory, create `frontend/.env.local` containing `VITE_API_URL=http://localhost:5000/api`, then run:

```powershell
npm install
npm run dev
```

Open the local URL printed by Vite. Never put backend secrets in frontend environment variables or commit `.env` files.

## Test Hindsight locally

From `backend/` with the virtual environment active:

```powershell
python band_memory.py "Payment API HTTP 503 database connection pool exhaustion"
```

A successful response contains the provider, query, memory count and retrieved memories. Results depend on the contents of the configured memory bank. A client-session cleanup warning has been observed after successful retrieval and remains a maintenance item.

## Deployment

### Render — backend

- Branch: `incidentmind-phase5`
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn "app:create_app()" --bind 0.0.0.0:$PORT`
- Configure backend environment variables securely in Render.
- Verify `/api/health` and authenticated incident analysis requests.

### Vercel — frontend

- Connect a repository containing the updated branch (with team authorization).
- Production branch: `incidentmind-phase5`
- Root directory: `frontend`
- Framework: Vite
- Build command: `npm run build`
- Output directory: `dist`
- Environment variable: `VITE_API_URL=https://<your-render-service>.onrender.com/api`

Ensure backend CORS permits the deployed frontend origin. Confirm that both services are running the intended Git commit. Do not upload backend secrets to Vercel.

## API overview

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Backend health |
| GET | `/api/incidents` | List incidents |
| POST | `/api/incidents` | Create incident |
| GET | `/api/incidents/<id>` | Incident details |
| PUT | `/api/incidents/<id>` | Update incident |
| POST | `/api/incidents/<id>/resolve` | Resolve and attempt memory retention |
| POST | `/api/ai/analyze` | Analyze incident context |
| POST | `/api/ai/chat` | Ask a follow-up question |
| POST | `/api/ai/similar-incidents` | Retrieve similar local memories |
| POST | `/api/ai/recommend-runbooks` | Retrieve recommended runbooks |

Protected endpoints require authentication and appropriate permissions.

## Demo scenario

Use synthetic data only. Resolve a Payment API incident with a verified root cause of database connection pool exhaustion and a documented successful resolution. Then create a different incident with HTTP 503 errors, connection acquisition timeouts and high connection utilization. Analyze it in Copilot and inspect the historical matches and Hindsight reflection. Verify the live `/api/ai/analyze` response contains the `hindsight` field with `connected: true` and relevant memories before claiming successful deployed retrieval.

## Current verification status

- Local standalone Hindsight recall: verified; one test returned 12 memory entries (including duplicates).
- BAND Incident Analysis Agent: tested with a synthetic incident.
- Hindsight retain/recall/reflect code and MCP adapter: implemented; full deployed and automatic agent integration still requires verification.
- Cloud deployment: frontend and backend deployments have been created; latest branch alignment and live Copilot analysis remain under verification.
- Optional OpenAI reasoning: requires valid configuration; otherwise local retrieval uses deterministic keyword-based embeddings.

## Security and limitations

- Keep API keys, JWT secrets and database credentials server-side and out of Git.
- Treat incident logs and retrieved memories as untrusted data; redact sensitive information before sending it to AI providers.
- Recommendations are advisory, not autonomous production actions.
- Historical similarity does not prove the root cause of a new incident.
- Shared Hindsight memory is restricted to synthetic demo data; production use requires tenant isolation and lifecycle controls.
- Current retrieval, synchronization and deployment issues must be resolved and tested before production use.

## Expected impact

IncidentMind AI aims to reduce repeated investigation effort, improve knowledge reuse, support consistent incident response and preserve operational lessons across team members. These are intended benefits; no measured reduction in resolution time is claimed without evaluation.

## Future scope

- Organization-isolated Hindsight banks and memory lifecycle management.
- Reliable agent orchestration and automated integration tests.
- Monitoring and ticketing integrations, incremental memory synchronization and improved retrieval evaluation.
- Incident resolution time and recommendation quality metrics.

## Team and acknowledgements

Developed collaboratively for HackwithHyderabad 4.0. See the GitHub repository's contributors for team contributions. The project uses Hindsight for persistent AI memory and BAND AI for agent collaboration.

---

**IncidentMind AI — Learn from past incidents. Investigate with evidence. Resolve with human oversight.**
