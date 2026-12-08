# FX Ledger architecture

## Category lock

[Money Pro](https://money.pro/android/) is a **personal finance** app (budgets, bills, household accounts).  
**FX Ledger** is a **multi-tenant money-changer (MSB) SaaS** for Malaysia FX shops.

| Role | Product |
|------|---------|
| UX / money-feel gold standard | Money Pro |
| Feature competitors (MSB) | myForexsoft, OmniXchange, eFX |
| Our product | FX Ledger — BUY/SELL/MATCHED, WAC stock, tills, receipts, WhatsApp, Stripe |

We steal Money Pro’s **speed and clarity**, not household budgeting. We do not pivot to a consumer budget app.

Pilot scope remains: **Malaysia, invite-only, 1–2 branches**.

## Domain rules

1. Deals never mutate account balances directly — `LedgerService` posts immutable entries.
2. Inventory WAC is a **projection** per `(branch_id, currency)`, rebuilt from posted deals (approved reversals excluded).
3. One write path for HTML, API, Excel, WhatsApp via `DealService`.
4. Every operational row carries `organization_id`.
5. Rate book lives in `fx_rates`; deals store **rate snapshots**.
6. Approved reversal posts **offsetting** ledger + inventory effects (not hide-only).

## Modules

| Module | Responsibility |
|--------|----------------|
| `services/rates.py` | Rate book read/write + snapshot helper |
| `services/inventory.py` | WAC projection + materialize |
| `services/ledger.py` | Append-only account entries, transfers, clears |
| `services/deals.py` | Create deal, settle cash, reverse deal |

## Cashier IA (Money Pro mapped)

Today → Deal ticket → Receipt · Cash accounts · Currency stock · Reports (CSV/export)
