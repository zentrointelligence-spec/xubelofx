# Domains — XubeFX + Receipt Studio

Two products, two public brands. Do not share users/tables across them.

## XubeFX (this repo — Currency_Exchange)

| Host | Role |
|------|------|
| **xubefx.com** | Marketing website (Next.js `/`) |
| **app.xubefx.com** | Cashier / manager PWA (`/login`, `/app`, …) |
| **api.xubefx.com** | FastAPI (`/api/v1`, deal slips `/r/{token}`) |

Local map today: Next `:3000` serves marketing + app; FastAPI `:8001` is API (+ legacy Jinja landing).

## Receipt Studio (separate — do not deploy this app there)

| Host | Role |
|------|------|
| **xubelo.com** | Receipt Studio / payout JPG product — stays live |

Keep FX Ledger off xubelo.com production until you explicitly say otherwise.

## Brand

- Public site & product name: **XubeFX**
- Domain: **xubefx.com**
- Accent system: forest `#062A20` + lime `#C9F75D`
