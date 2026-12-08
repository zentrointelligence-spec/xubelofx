"""Append-only ledger — deals never mutate balances except through this module."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session


def money(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def post_account_entry(
    db: Session,
    user,
    account_id: int,
    amount,
    entry_type: str,
    reference=None,
    deal_id=None,
    transfer_key=None,
    cleared: bool | None = None,
):
    import app as core

    account = db.get(core.FinancialAccount, account_id)
    value = money(amount)
    if not account or account.organization_id != user.organization_id or not account.active:
        raise ValueError("Account not found")
    if account.branch_id and account.branch_id not in core.branch_ids(db, user):
        raise ValueError("Account access denied")
    account.balance = money(account.balance) + value
    auto_clear = cleared if cleared is not None else (not account.reconcile_enabled)
    entry = core.AccountEntry(
        organization_id=user.organization_id,
        account_id=account.id,
        amount=value,
        currency_code=account.currency,
        entry_type=entry_type,
        reference=reference,
        deal_id=deal_id,
        transfer_key=transfer_key,
        cleared_at=datetime.now(timezone.utc).replace(tzinfo=None) if auto_clear else None,
        created_by=user.id,
    )
    db.add(entry)
    db.flush()
    core.audit(
        db,
        user,
        "ACCOUNT_ENTRY",
        "ACCOUNT",
        account.id,
        {"amount": str(value), "type": entry_type, "deal_id": deal_id},
    )
    return entry


def transfer_funds(db: Session, user, from_account_id: int, to_account_id: int, amount, reference: str = ""):
    import secrets

    import app as core

    value = money(amount)
    if value <= 0:
        raise ValueError("Amount must be positive")
    source = db.get(core.FinancialAccount, from_account_id)
    target = db.get(core.FinancialAccount, to_account_id)
    if not source or not target:
        raise ValueError("Account not found")
    if source.organization_id != user.organization_id or target.organization_id != user.organization_id:
        raise ValueError("Account access denied")
    if source.currency != target.currency:
        raise ValueError("Accounts must share the same currency for transfers")
    if money(source.balance) < value:
        raise ValueError("Insufficient balance")
    key = secrets.token_hex(12)
    post_account_entry(db, user, source.id, -value, "TRANSFER_OUT", reference or None, transfer_key=key)
    post_account_entry(db, user, target.id, value, "TRANSFER_IN", reference or None, transfer_key=key)
    core.audit(db, user, "TRANSFER", "ACCOUNT", source.id, {"to": target.id, "amount": str(value)})
    return key


def clear_entry(db: Session, user, entry_id: int):
    import app as core

    entry = db.get(core.AccountEntry, entry_id)
    if not entry or entry.organization_id != user.organization_id:
        raise ValueError("Entry not found")
    account = db.get(core.FinancialAccount, entry.account_id)
    if account and account.branch_id and account.branch_id not in core.branch_ids(db, user):
        raise ValueError("Account access denied")
    if entry.cleared_at:
        return entry
    entry.cleared_at = datetime.now(timezone.utc).replace(tzinfo=None)
    core.audit(db, user, "ENTRY_CLEARED", "ACCOUNT_ENTRY", entry.id, {"account_id": entry.account_id})
    db.flush()
    return entry


def reverse_deal_entries(db: Session, user, deal_id: int):
    """Post offsetting ledger entries for every non-reversal entry linked to a deal."""
    import app as core

    entries = db.scalars(
        select(core.AccountEntry).where(
            core.AccountEntry.deal_id == deal_id,
            ~core.AccountEntry.entry_type.like("REVERSAL_%"),
        )
    ).all()
    key = f"REV-{deal_id}"
    for entry in entries:
        label = f"REVERSAL_{entry.entry_type}"
        post_account_entry(
            db,
            user,
            entry.account_id,
            -Decimal(entry.amount),
            label[:30],
            reference=f"Reversal deal #{deal_id}",
            deal_id=deal_id,
            transfer_key=key,
            cleared=True,
        )
