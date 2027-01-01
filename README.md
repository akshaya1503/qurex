# QUREX

QUREX is an intelligent queue management system for service centers. It combines role-based queue operations, live status updates, analytics, and explainable wait-time estimates.

## Project layout

```text
frontend/
  src/{assets,components,context,hooks,layouts,pages,services}
backend/
  app/{core,database,ml,models,routers,schemas,services}
  tests/
```

## Local development

1. Use Python 3.12 (the ML dependency pins are not compatible with Python 3.15). Copy `backend/.env.example` to `backend/.env`, set a unique `JWT_SECRET`, and configure MongoDB (`MONGODB_URL`).
2. From `backend/`, create a Python 3.12 virtual environment (`py -3.12 -m venv .venv` on Windows), activate it, install dependencies with `pip install -r requirements.txt`, then run `uvicorn app.main:app --reload`.
3. Copy `frontend/.env.example` to `frontend/.env`, then from `frontend/` run `npm install` and `npm run dev`.
4. Open `http://localhost:5173`. API documentation is available at `http://localhost:8000/docs`.

## Combined local run

Build the frontend and start the complete application on one URL:

```powershell
cd frontend
npm run build
cd ../backend
..\.venv312\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000`. MongoDB must be running locally before starting the backend.

The application does not seed live customer or service-center data. Administrators can create service centers and counters using the API. The ML module labels and generates synthetic training rows only when no trained model is available; its estimates are not represented as historical customer outcomes.

Create the first administrator from `backend/` by setting `QUREX_ADMIN_EMAIL`, `QUREX_ADMIN_PASSWORD` (at least 12 characters), and optionally `QUREX_ADMIN_NAME`, then running `python -m app.create_admin`. Run backend tests with `pytest`.

## Deployment

- **Render:** use the Blueprint in `render.yaml` to deploy the frontend and API together as one Docker web service. Render will generate a unique `JWT_SECRET`; provide `MONGODB_URL` as a secret environment variable when prompted.
- **MongoDB Atlas:** create an M0 free cluster and database user. Add a network access rule that allows Render connections (Atlas `0.0.0.0/0` is required for Render's dynamic outbound addresses). Copy the application's connection URI into Render's `MONGODB_URL`; replace the URI's database name with `qurex` and URL-encode special characters in the database user's password. Never commit this URI.
- Once the Render Blueprint is deployed and healthy, the single service URL serves the frontend, API (`/api`), and API docs (`/docs`).

## Security and operations

JWT signing secrets and database credentials belong only in backend environment variables. Passwords are bcrypt-hashed. Admin-only management endpoints are protected by role checks. WebSocket connections accept a signed access token. HTTPS should be enabled in production.
