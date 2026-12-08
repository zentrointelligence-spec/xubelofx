# FX Ledger — local runbook (Currency_Exchange only)

Receipt Studio on **xubelo.com** is separate. Do not point this stack at production DBs or shared receipt tables.

## Done when

A cashier can open till → post BUY/SELL all day → print/share a deal slip → close till with a variance note — all on localhost.

## Prerequisites

- Python 3.12+ with project `.venv`
- Node 20+ (for `frontend/`)
- Ports **8001** (FastAPI) and **3000** (Next.js) free

## Environment

```bash
cp .env.example .env
# For local SQLite + Next on :3000, prefer:
```

Suggested local `.env` (never commit real secrets):

```bash
DATABASE_URL=sqlite:///./fx_ledger_local.db
BASE_CURRENCY=MYR
ENVIRONMENT=development
COOKIE_SECURE=false
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
APP_ENCRYPTION_KEY=   # optional locally; generate Fernet key before WhatsApp/Stripe
```

`frontend/.env.local`:

```bash
NEXT_PUBLIC_API_URL=http://127.0.0.1:8001
```

## Start API (8001)

From repo root (use `python -m uvicorn` — the `.venv/bin/uvicorn` shebang may be stale):

```bash
DATABASE_URL=sqlite:///./fx_ledger_local.db BASE_CURRENCY=MYR ENVIRONMENT=development \
COOKIE_SECURE=false CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000 \
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8001 --reload
```

Health: `curl -s http://127.0.0.1:8001/health` → `{"status":"ok"}`

## Start Next UI (3000)

```bash
cd frontend
npm install
npm run dev -- -p 3000 -H 127.0.0.1
```

Open **http://127.0.0.1:3000/** for the **xubefx.com** marketing home, or **http://127.0.0.1:3000/login** for the counter.

`/api/v1/*` and `/r/{token}` are proxied to FastAPI so cookies and deal slips stay same-origin.

## Demo org

Sign up a shop from `/login` → Register, **or** use an existing local user if already seeded:

| Field | Value |
|-------|--------|
| Email | `demo@fxledger.local` |
| Password | `DemoPass123` |

Signup creates **Main Till** (MYR) and a main branch automatically.

Cashier day path on **Today** (`/app`):

1. Open till (enter float)  
2. Post BUY/SELL (rates from book; override needs a reason)  
3. Open / Share / WhatsApp the deal slip (`/receipt/{token}`)  
4. Close till (count cash; variance reason if different)  
5. Manager **Accept close** before the till can reopen the same day  

## Tests (guards)

```bash
.venv/bin/python -m pytest tests/test_deal_guards.py -q
```

## Explicitly out of scope here

- Payout JPG ZIPs / Receipt Studio  
- Commit, push, or deploy next to live xubelo.com  
