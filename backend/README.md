# InferForge Backend

FastAPI + Supabase backend for the InferForge MLOps Automation Platform.

## Stack

- FastAPI
- Supabase PostgreSQL + Auth + Storage + Realtime
- Pydantic v2
- Celery + Redis
- Uvicorn

## Structure

```text
backend/
├── app/
│   ├── main.py
│   ├── core/
│   ├── routers/
│   ├── schemas/
│   ├── services/
│   └── tasks/
├── requirements.txt
└── .env
```

## Environment

Set these values in [backend/.env](/Users/mac/pnkj/InferForge/backend/.env:1):

```env
SUPABASE_URL=
SUPABASE_SERVICE_KEY=
SUPABASE_JWT_SECRET=
REDIS_URL=redis://localhost:6379
FRONTEND_URL=http://localhost:5173
```

## Supabase Setup

1. Create a Supabase project.
2. Open the SQL editor.
3. Run [supabase/schema.sql](/Users/mac/pnkj/InferForge/supabase/schema.sql:1).
4. Enable `Email / Password` auth.
5. Enable `Google` OAuth and add your Google OAuth credentials.
6. Copy:
   - `Project URL`
   - `service_role` key
   - JWT secret

## Install

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run API

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health check:

```bash
curl http://localhost:8000/health
```

## Run Redis

Use local Redis or Docker:

```bash
docker run --name inferforge-redis -p 6379:6379 redis:7
```

## Run Celery Worker

```bash
cd backend
celery -A app.tasks.celery_app.celery_app worker --loglevel=info
```

## Auth

Protected endpoints expect:

```text
Authorization: Bearer <supabase_access_token>
```

The backend verifies the Supabase JWT in [app/core/auth.py](/Users/mac/pnkj/InferForge/backend/app/core/auth.py:1) and injects the authenticated `user_id` into route handlers.

## Main API Surface

- `GET/POST/PUT/DELETE /api/projects`
- `GET/POST/PUT/DELETE /api/models`
- `POST /api/models/{id}/retrain`
- `GET /api/models/{id}/runs`
- `GET /api/runs/{id}`
- `GET /api/runs/{id}/logs` (SSE)
- `GET/POST/DELETE /api/datasources`
- `POST /api/datasources/{id}/test`
- `GET/POST/PUT/DELETE /api/flows`
- `POST /api/flows/{id}/run`
- `POST /api/flows/{id}/pause`
- `POST /api/flows/{id}/activate`
- `GET /api/flows/{id}/runs`
- `GET/POST/DELETE /api/deployments`
- `GET /api/monitoring/deployments/{id}/metrics`
- `GET /api/monitoring/deployments/{id}/drift`
- `GET /api/notifications`
- `POST /api/notifications/{id}/read`
- `POST /api/notifications/read-all`
- `GET /api/dashboard/stats`
- `GET/PUT /api/profile`

## Realtime + Async Behavior

- Training progress updates are written into `public.training_runs`.
- The frontend listens through Supabase Realtime subscriptions.
- Live logs stream from `GET /api/runs/{id}/logs` using Server-Sent Events.
- Celery jobs simulate training and flow execution while updating Supabase records.

## Notes

- Credentials for data sources are stored encrypted in `config_encrypted`.
- The current encryption helper is lightweight app-level obfuscation, not full KMS-backed encryption.
- Monitoring metrics are generated dynamically from deployment context when historical data is not yet available.
- Drift notifications are auto-created when a deployment breaches threshold.
