"""P0 deal ticket + till guards — rate book, stock, till float, open/close lock."""

from __future__ import annotations

import importlib
import os
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

TEST_DB = Path("/tmp/fx_deal_guards_p0.db")
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{TEST_DB}")
os.environ["COOKIE_SECURE"] = "false"
os.environ["ENVIRONMENT"] = "development"
os.environ["BASE_CURRENCY"] = "MYR"

appmod = importlib.import_module("app")
from services.rates import upsert_rate  # noqa: E402


def _csrf(c: TestClient, page="/signup"):
    c.get(page)
    return c.cookies.get("fx_csrf")


def _signup(c: TestClient, business: str, email: str):
    return c.post(
        "/signup",
        data={
            "business_name": business,
            "name": "Cashier",
            "email": email,
            "password": "SafePass123",
            "_csrf": _csrf(c),
        },
        follow_redirects=False,
    )


def _api_headers(c: TestClient):
    token = c.cookies.get("fx_csrf") or _csrf(c, "/login")
    return {"X-CSRF-Token": token}


def _setup_org(suffix: str | None = None):
    tag = suffix or uuid.uuid4().hex[:8]
    c = TestClient(appmod.app)
    email = f"guard-{tag}@example.com"
    assert _signup(c, f"Guard Shop {tag}", email).status_code == 303
    with appmod.SessionLocal() as db:
        user = db.scalar(appmod.select(appmod.User).where(appmod.User.email == email))
        branch_id = appmod.branch_ids(db, user)[0]
        upsert_rate(
            db,
            organization_id=user.organization_id,
            currency_code="USD",
            buy_rate="4.20",
            sell_rate="4.35",
            created_by=user.id,
        )
        till = db.scalar(
            appmod.select(appmod.FinancialAccount).where(
                appmod.FinancialAccount.organization_id == user.organization_id,
                appmod.FinancialAccount.account_type.in_(["TILL", "CASH"]),
            )
        )
        db.commit()
        return c, user.id, branch_id, till.id


def test_rate_override_required_and_stock_till_guards():
    from services.tills import accept_till_close, close_till, open_till

    c, user_id, branch_id, till_id = _setup_org("a")
    headers = _api_headers(c)

    bad = c.post(
        "/api/v1/deals",
        headers=headers,
        json={
            "branch_id": branch_id,
            "contact_name": "Ali",
            "kind": "BUY",
            "currency": "USD",
            "foreign_amount": "100",
            "buy_rate": "4.20",
            "paid_amount": "420",
            "account_id": str(till_id),
        },
    )
    assert bad.status_code == 400
    assert "not open" in bad.json()["detail"].lower()

    with appmod.SessionLocal() as db:
        user = db.get(appmod.User, user_id)
        open_till(db, user, till_id, "5000", commit=True)

    override = c.post(
        "/api/v1/deals",
        headers=headers,
        json={
            "branch_id": branch_id,
            "contact_name": "Ali",
            "kind": "BUY",
            "currency": "USD",
            "foreign_amount": "100",
            "buy_rate": "4.50",
            "paid_amount": "450",
            "account_id": str(till_id),
        },
    )
    assert override.status_code == 400
    detail = override.json()["detail"].lower()
    assert "rate" in detail

    ok = c.post(
        "/api/v1/deals",
        headers=headers,
        json={
            "branch_id": branch_id,
            "contact_name": "Ali",
            "kind": "BUY",
            "currency": "USD",
            "foreign_amount": "100",
            "buy_rate": "4.20",
            "paid_amount": "420",
            "account_id": str(till_id),
        },
    )
    assert ok.status_code == 200, ok.text
    assert ok.json().get("receipt_token")

    short = c.post(
        "/api/v1/deals",
        headers=headers,
        json={
            "branch_id": branch_id,
            "contact_name": "Sara",
            "kind": "SELL",
            "currency": "USD",
            "foreign_amount": "500",
            "sell_rate": "4.35",
            "paid_amount": "2175",
            "account_id": str(till_id),
        },
    )
    assert short.status_code == 400
    assert "stock" in short.json()["detail"].lower()

    neg = c.post(
        "/api/v1/deals",
        headers=headers,
        json={
            "branch_id": branch_id,
            "contact_name": "Big",
            "kind": "BUY",
            "currency": "USD",
            "foreign_amount": "2000",
            "buy_rate": "4.20",
            "paid_amount": "8400",
            "account_id": str(till_id),
        },
    )
    assert neg.status_code == 400
    assert "negative" in neg.json()["detail"].lower()

    with appmod.SessionLocal() as db:
        user = db.get(appmod.User, user_id)
        till = db.get(appmod.FinancialAccount, till_id)
        close_till(db, user, till_id, till.balance, variance_reason=None, commit=True)

    locked = c.post(
        "/api/v1/deals",
        headers=headers,
        json={
            "branch_id": branch_id,
            "contact_name": "Locked",
            "kind": "BUY",
            "currency": "USD",
            "foreign_amount": "10",
            "buy_rate": "4.20",
            "paid_amount": "42",
            "account_id": str(till_id),
        },
    )
    assert locked.status_code == 400
    assert "not open" in locked.json()["detail"].lower()

    with appmod.SessionLocal() as db:
        user = db.get(appmod.User, user_id)
        shift = db.scalar(
            appmod.select(appmod.TillShift).where(
                appmod.TillShift.account_id == till_id,
                appmod.TillShift.status == "CLOSED",
            )
        )
        accept_till_close(db, user, shift.id, commit=True)


def test_till_api_open_close_accept():
    c, user_id, branch_id, till_id = _setup_org("b")
    headers = _api_headers(c)

    opened = c.post(
        f"/api/v1/tills/{till_id}/open",
        headers=headers,
        json={"opening_float": "1000"},
    )
    assert opened.status_code == 200, opened.text

    today = c.get("/api/v1/today")
    assert today.status_code == 200
    body = today.json()
    assert body["till_open"] is True
    assert any(t["id"] == till_id and t["shift"] and t["shift"]["status"] == "OPEN" for t in body["tills"])

    closed = c.post(
        f"/api/v1/tills/{till_id}/close",
        headers=headers,
        json={"actual_balance": "990", "variance_reason": "short count"},
    )
    assert closed.status_code == 200, closed.text
    shift_id = closed.json()["shift_id"]

    accepted = c.post(f"/api/v1/tills/shifts/{shift_id}/accept", headers=headers, json={})
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "ACCEPTED"
