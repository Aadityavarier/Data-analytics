# GST Purchase Invoice Intake & Credit Verification (MVP)

Purchase invoice intake and GST credit verification tool for Indian small businesses.

## Architecture

- **`frontend/`**: Next.js (App Router) + Tailwind CSS, configured for static export (`output: "export"`) on **Cloudflare Pages**.
- **`backend/`**: FastAPI + Pydantic v2 on **Render free tier** (512 MB RAM, Python 3.11+).
- **`supabase/`**: PostgreSQL + Storage + Auth with strict Row-Level Security (RLS).

### Security & Data Rules

1. **Read-only browser access**: Signed-in users (`authenticated`) have `SELECT`-only access on all tables and the `invoices` storage bucket, scoped by `client_id`. All `INSERT`/`UPDATE`/`DELETE` privileges are revoked from `anon` and `authenticated`.
2. **Backend-mediated writes**: All writes go through FastAPI using `SUPABASE_SERVICE_ROLE_KEY` after verifying the user's Supabase JWT and `client_members` membership.
3. **Money precision**: All monetary values are `Decimal` in Python and `numeric(14, 2)` in Postgres. Floats and values with more than 2 decimal places are rejected without rounding. API responses serialize `Decimal` as strings, and Postgres `numeric` columns must be read cast to `text` (e.g. `col::text`).
4. **String identifiers**: GSTIN, invoice number, and HSN/SAC codes are always stored and validated as strings.
5. **Synthetic data only**: Never commit or test with real business invoices.

---

## Local Development

### Prerequisites

- **Python 3.11+**
- **Node.js 22 LTS** (or current Node LTS) and `npm`
- A **Supabase** project (for running migrations and optional RLS tests)

### 1. Environment Variables

Copy `.env.example` to `.env` (for backend) and `frontend/.env.local` (for frontend) and fill in your values.

### 2. Backend Setup & Tests

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Verify health endpoint:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

Run unit tests:

```bash
cd backend
pytest
```

Run two-client RLS integration tests (requires a dedicated test Supabase project with `0001_initial_schema.sql` applied):

```bash
# Set SUPABASE_TEST_URL, SUPABASE_TEST_ANON_KEY, SUPABASE_TEST_SERVICE_ROLE_KEY in .env
cd backend
pytest tests/test_rls_isolation.py -v
```

### 3. Frontend Setup

```bash
cd frontend
npm ci
npm run dev
```

Build static export locally:

```bash
cd frontend
npm run build
# Static site output is generated in frontend/out/
```

---

## Deployment Steps

### Step 1: Supabase

1. Create a new Supabase project.
2. Open the **SQL Editor** in the Supabase dashboard and run `supabase/migrations/0001_initial_schema.sql`.
3. Verify in **Database -> Tables** that all 6 tables exist with RLS enabled, and in **Storage** that the private `invoices` bucket exists.
4. Copy **Project URL**, **anon public key**, and **service_role secret key** from **Project Settings -> API**.

### Step 2: Backend on Render (Free Tier)

1. Push this repository to GitHub.
2. In Render, click **New + -> Web Service** and connect the repository.
3. Configure the service:
   - **Root Directory**: `backend`
   - **Runtime**: `Python 3`
   - **Python Version**: set env var `PYTHON_VERSION=3.11.11` (or `3.12.x`)
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`
   - **Instance Type**: `Free` (512 MB RAM)
   - **Health Check Path**: `/health`
4. Add environment variables in Render:
   - `APP_ENV=production`
   - `LOG_LEVEL=INFO`
   - `CORS_ORIGINS=https://your-pages-project.pages.dev`
   - `SUPABASE_URL=...`
   - `SUPABASE_ANON_KEY=...`
   - `SUPABASE_SERVICE_ROLE_KEY=...`
5. Deploy and verify `https://<your-render-service>.onrender.com/health` returns `{"status":"ok"}`.

### Step 3: Frontend on Cloudflare Pages

1. In Cloudflare Dashboard, go to **Workers & Pages -> Create -> Pages -> Connect to Git**.
2. Select the repository and configure:
   - **Root directory**: `frontend`
   - **Framework preset**: `Next.js (Static HTML Export)`
   - **Build command**: `npm run build`
   - **Build output directory**: `out`
   - **Node.js version**: set env var `NODE_VERSION=22`
3. Add environment variables (for both Production and Preview):
   - `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com`
   - `NEXT_PUBLIC_SUPABASE_URL=...`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY=...`
4. Deploy and verify the landing page loads, then update Render's `CORS_ORIGINS` to match the final Cloudflare Pages URL.
