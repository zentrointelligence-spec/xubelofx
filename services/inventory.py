"""Inventory WAC projection — rebuilt from posted deals (exclude reversed)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session


def _active_deals(db: Session, branch_id: int | list[int] | None = None, organization_id: int | None = None):
    import app as core

    q = select(core.Deal).where(core.Deal.deal_status != "REVERSED")
    if organization_id is not None:
        q = q.where(core.Deal.organization_id == organization_id)
    if isinstance(branch_id, list):
        q = q.where(core.Deal.branch_id.in_(branch_id))
    elif branch_id:
        q = q.where(core.Deal.branch_id == branch_id)
    # Also exclude approved reversals that may predate deal_status backfill
    reversed_ids = set(db.scalars(select(core.ReversalRequest.deal_id).where(core.ReversalRequest.status == "APPROVED")))
    rows = db.scalars(q.order_by(core.Deal.created_at, core.Deal.id)).all()
    return [row for row in rows if row.id not in reversed_ids]


def inventory(db: Session, branch_id: int | list[int] | None = None, organization_id: int | None = None):
    rows = _active_deals(db, branch_id, organization_id)
    result: dict[str, dict] = {}
    for d in rows:
        item = result.setdefault(d.currency, {"currency": d.currency, "amount": Decimal("0"), "cost": Decimal("0")})
        amount = Decimal(d.foreign_amount)
        if d.kind == "BUY":
            item["amount"] += amount
            item["cost"] += Decimal(d.local_total)
        elif d.kind == "SELL":
            item["amount"] -= amount
            item["cost"] -= Decimal(d.cost_basis)
        # MATCHED never enters stock.
    for item in result.values():
        item["avg_rate"] = item["cost"] / item["amount"] if item["amount"] else Decimal("0")
    return sorted(result.values(), key=lambda x: x["currency"])


def average_cost(db: Session, branch_id: int, currency: str) -> Decimal:
    item = next((x for x in inventory(db, branch_id) if x["currency"] == currency), None)
    return Decimal(item["avg_rate"]) if item and item["amount"] > 0 else Decimal("0")


def refresh_inventory_position(db: Session, organization_id: int, branch_id: int, currency: str | None = None):
    """Materialize inventory_positions for a branch (or one currency)."""
    import app as core

    stocks = inventory(db, branch_id, organization_id)
    wanted = {s["currency"] for s in stocks}
    if currency:
        wanted = {currency.upper()}
        stocks = [s for s in stocks if s["currency"] in wanted] or [
            {"currency": currency.upper(), "amount": Decimal("0"), "cost": Decimal("0"), "avg_rate": Decimal("0")}
        ]

    existing = {
        row.currency_code: row
        for row in db.scalars(
            select(core.InventoryPosition).where(
                core.InventoryPosition.organization_id == organization_id,
                core.InventoryPosition.branch_id == branch_id,
            )
        )
    }
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for stock in stocks:
        code = stock["currency"]
        row = existing.get(code)
        if not row:
            row = core.InventoryPosition(
                organization_id=organization_id,
                branch_id=branch_id,
                currency_code=code,
            )
            db.add(row)
        row.qty = Decimal(stock["amount"])
        row.cost = Decimal(stock["cost"])
        row.avg_rate = Decimal(stock["avg_rate"])
        row.updated_at = now
    # Zero out currencies no longer present when refreshing whole branch
    if currency is None:
        for code, row in existing.items():
            if code not in wanted:
                row.qty = Decimal("0")
                row.cost = Decimal("0")
                row.avg_rate = Decimal("0")
                row.updated_at = now
    db.flush()
