"""Rate book — live board rates; deals store snapshots separately."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session


def list_rates(db: Session, organization_id: int, branch_id: int | None = None):
    import app as core

    rows = db.scalars(
        select(core.FxRate)
        .where(core.FxRate.organization_id == organization_id)
        .order_by(core.FxRate.currency_code, core.FxRate.effective_at.desc())
    ).all()
    latest: dict[str, core.FxRate] = {}
    for row in rows:
        if branch_id is not None and row.branch_id not in (None, branch_id):
            continue
        key = row.currency_code
        # Prefer branch-specific over org-wide when both exist
        existing = latest.get(key)
        if existing is None:
            latest[key] = row
            continue
        if existing.branch_id is None and row.branch_id == branch_id:
            latest[key] = row
    return sorted(latest.values(), key=lambda r: r.currency_code)


def get_rate_snapshot(
    db: Session,
    organization_id: int,
    currency_code: str,
    branch_id: int | None = None,
) -> tuple[Decimal, Decimal] | None:
    currency_code = currency_code.upper()
    rates = list_rates(db, organization_id, branch_id)
    for row in rates:
        if row.currency_code == currency_code:
            return Decimal(row.buy_rate), Decimal(row.sell_rate)
    return None


def upsert_rate(
    db: Session,
    *,
    organization_id: int,
    currency_code: str,
    buy_rate,
    sell_rate,
    branch_id: int | None = None,
    source: str = "MANUAL",
    created_by: int | None = None,
):
    import app as core

    currency_code = currency_code.upper()
    buy = Decimal(str(buy_rate))
    sell = Decimal(str(sell_rate))
    if buy <= 0 or sell <= 0:
        raise ValueError("Buy and sell rates must be positive")
    if sell < buy:
        raise ValueError("Sell rate should be >= buy rate")
    row = core.FxRate(
        organization_id=organization_id,
        branch_id=branch_id,
        currency_code=currency_code,
        buy_rate=buy,
        sell_rate=sell,
        effective_at=datetime.now(timezone.utc).replace(tzinfo=None),
        source=source,
        created_by=created_by,
    )
    db.add(row)
    db.flush()
    return row
