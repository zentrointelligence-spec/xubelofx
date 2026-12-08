"""Till open / close / accept — locks deals while closed pending acceptance."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from services.ledger import money, post_account_entry
from services.timeutil import business_today


def _today() -> date:
    return business_today()


def get_open_shift(db: Session, account_id: int):
    import app as core

    return db.scalar(
        select(core.TillShift).where(
            core.TillShift.account_id == account_id,
            core.TillShift.status == "OPEN",
        )
    )


def get_shift_for_today(db: Session, account_id: int, shift_date: date | None = None):
    import app as core

    shift_date = shift_date or _today()
    return db.scalar(
        select(core.TillShift)
        .where(core.TillShift.account_id == account_id, core.TillShift.shift_date == shift_date)
        .order_by(core.TillShift.id.desc())
    )


def assert_till_accepts_deals(db: Session, account_id: int):
    """Deals that settle to a till require an OPEN shift."""
    shift = get_open_shift(db, account_id)
    if not shift:
        raise ValueError("Till is not open — open the till before posting deals")
    return shift


def open_till(db: Session, user, account_id: int, opening_float, commit: bool = True):
    import app as core

    account = db.get(core.FinancialAccount, account_id)
    if not account or account.organization_id != user.organization_id or not account.active:
        raise ValueError("Till not found")
    if account.account_type not in {"TILL", "CASH"}:
        raise ValueError("Only TILL accounts can be opened as a shift")
    if account.branch_id and account.branch_id not in core.branch_ids(db, user):
        raise ValueError("Till access denied")
    if get_open_shift(db, account_id):
        raise ValueError("Till already has an open shift")

    today = _today()
    prior = get_shift_for_today(db, account_id, today)
    if prior and prior.status == "CLOSED":
        raise ValueError("Till closed today — a manager must accept the close before reopening")

    float_amt = money(opening_float)
    if float_amt < 0:
        raise ValueError("Opening float cannot be negative")

    current = money(account.balance)
    if float_amt != current:
        delta = float_amt - current
        post_account_entry(
            db,
            user,
            account.id,
            delta,
            "OPENING_FLOAT",
            reference=f"Open till float {today.isoformat()}",
            cleared=True,
        )

    shift = core.TillShift(
        organization_id=user.organization_id,
        account_id=account.id,
        branch_id=account.branch_id,
        shift_date=today,
        status="OPEN",
        opening_float=float_amt,
        opened_by=user.id,
        opened_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.add(shift)
    db.flush()
    core.audit(db, user, "TILL_OPENED", "TILL_SHIFT", shift.id, {"float": str(float_amt), "account_id": account.id})
    if commit:
        db.commit()
    else:
        db.flush()
    return shift


def close_till(db: Session, user, account_id: int, actual_balance, variance_reason: str | None = None, commit: bool = True):
    import app as core

    account = db.get(core.FinancialAccount, account_id)
    if not account or account.organization_id != user.organization_id:
        raise ValueError("Till not found")
    shift = get_open_shift(db, account_id)
    if not shift:
        raise ValueError("No open till shift to close")

    expected = money(account.balance)
    actual = money(actual_balance)
    variance = actual - expected
    if variance != 0 and not (variance_reason or "").strip():
        raise ValueError("Variance reason required when counted cash differs from system")

    # Align ledger to physical count with an adjustment when variance != 0
    if variance != 0:
        post_account_entry(
            db,
            user,
            account.id,
            variance,
            "CLOSE_VARIANCE",
            reference=(variance_reason or "EOD variance")[:120],
            cleared=True,
        )

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    shift.status = "CLOSED"
    shift.expected_close = expected
    shift.actual_close = actual
    shift.variance = variance
    shift.variance_reason = (variance_reason or "").strip() or None
    shift.closed_by = user.id
    shift.closed_at = now

    # Keep DailyClose row for existing finance UI
    today = shift.shift_date
    if not db.scalar(
        select(core.DailyClose.id).where(core.DailyClose.account_id == account.id, core.DailyClose.close_date == today)
    ):
        db.add(
            core.DailyClose(
                organization_id=user.organization_id,
                account_id=account.id,
                close_date=today,
                expected_balance=expected,
                actual_balance=actual,
                variance=variance,
                notes=shift.variance_reason,
                closed_by=user.id,
            )
        )

    core.audit(
        db,
        user,
        "TILL_CLOSED",
        "TILL_SHIFT",
        shift.id,
        {"expected": str(expected), "actual": str(actual), "variance": str(variance)},
    )
    if commit:
        db.commit()
    else:
        db.flush()
    return shift


def accept_till_close(db: Session, user, shift_id: int, commit: bool = True):
    import app as core

    if user.role not in {"ADMIN", "MANAGER"}:
        raise ValueError("Manager access required")
    shift = db.get(core.TillShift, shift_id)
    if not shift or shift.organization_id != user.organization_id:
        raise ValueError("Shift not found")
    if shift.status != "CLOSED":
        raise ValueError("Only closed shifts can be accepted")
    shift.status = "ACCEPTED"
    shift.accepted_by = user.id
    shift.accepted_at = datetime.now(timezone.utc).replace(tzinfo=None)
    core.audit(db, user, "TILL_CLOSE_ACCEPTED", "TILL_SHIFT", shift.id, {"variance": str(shift.variance)})
    if commit:
        db.commit()
    else:
        db.flush()
    return shift


def till_status_payload(db: Session, organization_id: int, tills: list):
    """Attach shift status for Today board."""
    import app as core

    out = []
    for a in tills:
        shift = get_open_shift(db, a.id) or get_shift_for_today(db, a.id)
        out.append(
            {
                "id": a.id,
                "name": a.name,
                "account_type": a.account_type,
                "currency": a.currency,
                "balance": f"{money(a.balance):.2f}",
                "shift": None
                if not shift
                else {
                    "id": shift.id,
                    "status": shift.status,
                    "shift_date": shift.shift_date.isoformat(),
                    "opening_float": f"{money(shift.opening_float):.2f}" if shift.opening_float is not None else None,
                    "expected_close": f"{money(shift.expected_close):.2f}" if shift.expected_close is not None else None,
                    "actual_close": f"{money(shift.actual_close):.2f}" if shift.actual_close is not None else None,
                    "variance": f"{money(shift.variance):.2f}" if shift.variance is not None else None,
                    "variance_reason": shift.variance_reason,
                    "can_deal": shift.status == "OPEN",
                },
            }
        )
    return out
