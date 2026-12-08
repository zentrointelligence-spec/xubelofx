"""DealService — single write path for APP / API / Excel / WhatsApp."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from services import inventory as inv
from services import ledger as led
from services import tills as till_svc


def money(value) -> Decimal:
    return led.money(value)


def _rates_differ(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) > Decimal("0.0000005")


def create_deal(
    db: Session,
    *,
    branch_id: int,
    contact_name: str,
    phone: str | None,
    kind: str,
    currency: str,
    foreign_amount,
    buy_rate=0,
    sell_rate=0,
    paid_amount=0,
    notes=None,
    source="APP",
    external_id=None,
    commit=True,
    account_id: int | None = None,
    user=None,
    use_rate_book: bool = True,
    rate_override_reason: str | None = None,
    enforce_till: bool | None = None,
):
    import app as core

    kind, currency = kind.upper(), currency.upper()
    organization_id = db.scalar(
        select(core.OrganizationBranch.organization_id).where(core.OrganizationBranch.branch_id == branch_id)
    )
    if not organization_id:
        raise ValueError("Branch is not assigned to an organization.")

    # Till lock: APP/API settlements need an open till; WhatsApp/Excel optional unless account set
    if enforce_till is None:
        enforce_till = source in {"APP", "API"} or account_id is not None
    if account_id and enforce_till:
        till_svc.assert_till_accepts_deals(db, int(account_id))

    buy = Decimal(str(buy_rate or 0))
    sell = Decimal(str(sell_rate or 0))
    override_reason = (rate_override_reason or "").strip() or None

    from services.rates import get_rate_snapshot

    snap = get_rate_snapshot(db, organization_id, currency, branch_id) if use_rate_book else None
    if use_rate_book and snap:
        book_buy, book_sell = snap
        if kind == "BUY":
            if buy <= 0:
                buy = book_buy
            elif _rates_differ(buy, book_buy) and not override_reason:
                raise ValueError("Buy rate differs from rate book — provide rate_override_reason")
        elif kind == "SELL":
            if sell <= 0:
                sell = book_sell
            elif _rates_differ(sell, book_sell) and not override_reason:
                raise ValueError("Sell rate differs from rate book — provide rate_override_reason")
        else:  # MATCHED
            if buy <= 0:
                buy = book_buy
            elif _rates_differ(buy, book_buy) and not override_reason:
                raise ValueError("Buy rate differs from rate book — provide rate_override_reason")
            if sell <= 0:
                sell = book_sell
            elif _rates_differ(sell, book_sell) and not override_reason:
                raise ValueError("Sell rate differs from rate book — provide rate_override_reason")
    elif use_rate_book and source in {"APP", "API"} and not snap:
        # Cashier path should use the book; allow explicit rates if book empty
        if (kind == "BUY" and buy <= 0) or (kind == "SELL" and sell <= 0) or (kind == "MATCHED" and (buy <= 0 or sell <= 0)):
            raise ValueError("No rate in the book for this currency — set rates first or enter rates manually")

    amount = Decimal(str(foreign_amount))
    if kind not in {"BUY", "SELL", "MATCHED"} or amount <= 0:
        raise ValueError("Kind must be BUY, SELL or MATCHED and amount must be positive.")

    # Stock guard — refuse SELL when foreign cash is short
    if kind == "SELL":
        stock_qty = Decimal("0")
        for row in inv.inventory(db, branch_id, organization_id):
            if row["currency"] == currency:
                stock_qty = Decimal(row["amount"])
                break
        if amount > stock_qty:
            raise ValueError(f"Insufficient {currency} stock (have {stock_qty}, need {amount})")

    if kind == "BUY":
        if buy <= 0:
            raise ValueError("buy_rate is required for BUY")
        total, cost, profit = money(amount * buy), money(amount * buy), Decimal("0")
    elif kind == "SELL":
        if sell <= 0:
            raise ValueError("sell_rate is required for SELL")
        total = money(amount * sell)
        cost = money(amount * inv.average_cost(db, branch_id, currency))
        profit = total - cost
    else:
        if buy <= 0 or sell <= 0:
            raise ValueError("both rates are required for MATCHED")
        total, cost = money(amount * sell), money(amount * buy)
        profit = total - cost

    paid = min(money(paid_amount), total)

    # Till balance guard — BUY pays out local currency
    if account_id and paid > 0 and kind == "BUY":
        account = db.get(core.FinancialAccount, int(account_id))
        if not account or account.organization_id != organization_id:
            raise ValueError("Till not found")
        if money(account.balance) - paid < 0:
            raise ValueError(
                f"Till would go negative (balance {money(account.balance)} {account.currency}, payout {paid})"
            )

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    deal = core.Deal(
        organization_id=organization_id,
        branch_id=branch_id,
        contact=core.get_or_create_contact(db, organization_id, contact_name, phone),
        kind=kind,
        currency=currency,
        foreign_amount=amount,
        buy_rate=buy,
        sell_rate=sell,
        local_total=total,
        paid_amount=paid,
        cost_basis=cost,
        profit=profit,
        notes=notes,
        source=source,
        external_id=external_id,
        deal_status="POSTED",
        posted_at=now,
        rate_override_reason=override_reason,
    )
    db.add(deal)
    db.flush()
    db.add(
        core.Receipt(
            organization_id=organization_id,
            deal_id=deal.id,
            receipt_number=f"FX-{organization_id}-{deal.id:06d}",
            public_token=secrets.token_urlsafe(24),
        )
    )
    if paid:
        db.add(
            core.Payment(
                deal=deal,
                amount=paid,
                method="CASH",
                reference=f"Initial {source} payment",
                account_id=account_id,
            )
        )
        if account_id and user is not None:
            signed = -paid if kind == "BUY" else paid
            led.post_account_entry(
                db,
                user,
                int(account_id),
                signed,
                "DEAL_SETTLEMENT",
                f"Deal #{deal.id}",
                deal.id,
            )

    inv.refresh_inventory_position(db, organization_id, branch_id, currency)

    if commit:
        db.commit()
    else:
        db.flush()
    return deal


def record_payment(
    db: Session,
    *,
    deal_id: int,
    amount,
    user,
    method: str = "CASH",
    reference: str | None = None,
    account_id: int | None = None,
    commit: bool = True,
):
    import app as core

    deal = db.get(core.Deal, deal_id)
    if not deal or deal.deal_status == "REVERSED":
        raise ValueError("Deal not found")
    if deal.branch_id not in core.branch_ids(db, user):
        raise ValueError("Deal access denied")
    value = money(amount)
    if value <= 0 or value > deal.due:
        raise ValueError(f"Payment must be between 0 and {deal.due}")
    if account_id:
        till_svc.assert_till_accepts_deals(db, int(account_id))
        if deal.kind == "BUY" and money(db.get(core.FinancialAccount, int(account_id)).balance) - value < 0:
            raise ValueError("Till would go negative")
    db.add(
        core.Payment(
            deal=deal,
            amount=value,
            method=method,
            reference=reference,
            account_id=account_id,
        )
    )
    deal.paid_amount = money(deal.paid_amount) + value
    core.audit(db, user, "PAYMENT_RECORDED", "DEAL", deal.id, {"amount": str(value), "method": method})
    if account_id:
        signed = -value if deal.kind == "BUY" else value
        led.post_account_entry(db, user, int(account_id), signed, "DEAL_PAYMENT", f"Deal #{deal.id}", deal.id)
    if commit:
        db.commit()
    else:
        db.flush()
    return deal


def approve_reversal(db: Session, *, request_id: int, user, commit: bool = True):
    """Four-eyes approve: mark deal REVERSED and post offsetting ledger + inventory."""
    import app as core

    if user.role not in {"ADMIN", "MANAGER"}:
        raise ValueError("Manager access required")
    item = db.get(core.ReversalRequest, request_id)
    if not item or item.organization_id != user.organization_id:
        raise ValueError("Request not found")
    if item.requested_by == user.id:
        raise ValueError("A different manager must approve this reversal")
    if item.status != "PENDING":
        raise ValueError("Request already decided")

    deal = db.get(core.Deal, item.deal_id)
    if not deal:
        raise ValueError("Deal not found")

    item.status = "APPROVED"
    item.approved_by = user.id
    item.decided_at = datetime.now(timezone.utc).replace(tzinfo=None)
    deal.deal_status = "REVERSED"

    led.reverse_deal_entries(db, user, deal.id)
    if deal.organization_id and deal.kind in {"BUY", "SELL"}:
        inv.refresh_inventory_position(db, deal.organization_id, deal.branch_id, deal.currency)

    core.audit(db, user, "REVERSAL_APPROVED", "DEAL", item.deal_id, {"request_id": item.id})
    if commit:
        db.commit()
    else:
        db.flush()
    return item
