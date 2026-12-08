# FX Ledger SaaS

A multi-tenant, mobile-first foreign-exchange operations platform for money changers (MSB). It replaces spreadsheet workflows with controlled deal entry, inventory costing, payments, profit analytics, optional KYC, financial accounts, receipts, imports, and WhatsApp automation.

**Positioning:** Money Pro is the UX feel target (speed, accounts, search). Real feature competitors are Malaysia MSB systems (myForexsoft, OmniXchange). See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Included

- Tenant signup/login, password recovery, email verification, CSRF, rate limiting, roles and branch permissions
- BUY, SELL and MATCHED deals; weighted-average stock costing; receivables, payables and partial payments
- Profit, currency, branch, trend and outstanding-balance analytics
- Cash/bank/e-wallet accounts, immutable ledger entries, transfers and daily closing variances
- Audit log and four-eyes deal reversal; optional KYC (off by default — not required to trade)
- Validated Excel preview, error reporting, atomic import and reconciliation history
- Online receipts with email or official WhatsApp delivery tracking
- Tenant-scoped WhatsApp Business connections, encrypted access tokens, signed/idempotent webhook capture
- Trial and plan limits, Stripe Checkout/webhooks, subscription state and SaaS super-admin tenant controls
- PostgreSQL, Docker health checks, HTTPS Caddy profile, security headers, backup/restore scripts

## Run locally (cashier pilot)

See **[docs/LOCAL.md](docs/LOCAL.md)** — FastAPI `:8001` + Next `:3000`, SQLite, demo login. No production / xubelo.com deploy from this path.

```bash
cp .env.example .env
# Local: DATABASE_URL=sqlite:///./fx_ledger_local.db COOKIE_SECURE=false
```

## Run (Docker)

```bash
cp .env.example .env
# Replace every secret and generate APP_ENCRYPTION_KEY with Fernet.generate_key().
docker compose up -d --build
```

Open http://localhost:8001. For HTTPS production deployment, set `DOMAIN`, set `COOKIE_SECURE=true`, then run `docker compose --profile production up -d`.

## WhatsApp

In each tenant, open **WhatsApp** and connect the branch phone-number ID plus permanent Meta token. Configure Meta webhook URL as `https://YOUR-DOMAIN/webhooks/whatsapp`, use `WHATSAPP_VERIFY_TOKEN`, and subscribe to messages. Example:

```text
BUY USD 1000 @ 4.25 FROM Ali PAID 2000 BRANCH MAIN
SELL USD 500 @ 4.35 TO Sara PAID 2175 BRANCH MAIN
MATCHED USD 1000 @ 4.20 SELL 4.26 TO Global Trading BRANCH MAIN
```

## Billing

Create recurring Stripe Prices and set `STRIPE_PRICE_STARTER`, `STRIPE_PRICE_PRO`, and `STRIPE_PRICE_ENTERPRISE`. Point Stripe webhooks to `/webhooks/stripe`. Signatures and duplicate event IDs are verified.

## Backup and recovery

```bash
docker compose --profile backup run --rm backup
CONFIRM_RESTORE=YES DATABASE_URL=postgresql://... ./scripts/restore.sh backups/FILE.sql.gz
```

Backups are gzip-compressed and retained for 30 days by default. Test restores regularly in a non-production database.

## Domain services

Deals, ledger, inventory WAC, and rate book share one write path under `services/` (`DealService`, `LedgerService`, inventory projection, rate snapshots). Alembic lives in `alembic/`; runtime also applies additive `ensure_schema()` for existing DBs.

## Tests

```bash
# P0 deal / till guards (local)
.venv/bin/python -m pytest tests/test_deal_guards.py -q

docker compose build app
docker compose run --rm -e DATABASE_URL=sqlite:////tmp/saas.db app python test_saas.py
docker compose run --rm -e DATABASE_URL=sqlite:////tmp/remaining.db -e STRIPE_WEBHOOK_SECRET=testsecret -e SUPERADMIN_EMAIL=owner@test.local app python test_remaining.py
```

Before handling real customer funds, configure country-specific AML/KYC rules, retention policy, Stripe/Meta/SMTP credentials, DNS/TLS, monitoring, and an independently tested off-site backup destination.
