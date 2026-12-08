# FX Ledger — Next.js app

Authenticated UI for FX Ledger (App Router + Tailwind).

## Run locally

See **[docs/LOCAL.md](../docs/LOCAL.md)** for the full cashier runbook.

1. Start FastAPI on port **8001** (project root):

```bash
DATABASE_URL=sqlite:///./fx_ledger_local.db BASE_CURRENCY=MYR ENVIRONMENT=development \
COOKIE_SECURE=false CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000 \
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8001 --reload
```

2. Start Next.js on port **3000**:

```bash
cd frontend
npm install
npm run dev -- -p 3000 -H 127.0.0.1
```

Open **http://127.0.0.1:3000/login**

Demo: `demo@fxledger.local` / `DemoPass123` (or register a new shop)

`/api/v1/*` and `/r/{token}` are proxied to FastAPI so session cookies and deal slips stay same-origin.

The `/app` home is the cashier **Today** counter: till open/close, deal ticket, stock, live rates, due, day deals with slip share.

### PWA (installable)

- Manifest: `/manifest.webmanifest`
- App SW: `/sw.js` (shell cache; never intercepts `/receipt/` or `/r/`)
- Receipt SW: `/receipt-sw.js` (network-only scope `/receipt/` — iOS PWA safe)
- Deal slip UI: `/receipt/{token}`
- Use HTTPS (or localhost) so “Add to Home Screen” works on Android/iOS Safari

Marketing landing remains on FastAPI at **http://127.0.0.1:8001/**.
