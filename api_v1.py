"""JSON API for the Next.js frontend. Reuses existing auth, models, and business logic."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import app as core
import os

router = APIRouter(prefix="/api/v1", tags=["api"])


def _day_deals_payload(db: Session, deals: list, money) -> list[dict]:
    if not deals:
        return []
    ids = [d.id for d in deals]
    tokens = {
        r.deal_id: r.public_token
        for r in db.scalars(select(core.Receipt).where(core.Receipt.deal_id.in_(ids))).all()
    }
    return [
        {
            "id": d.id,
            "kind": d.kind,
            "contact": d.contact.name,
            "currency": d.currency,
            "foreign_amount": str(d.foreign_amount),
            "local_total": money(d.local_total),
            "profit": money(d.profit),
            "status": d.status,
            "receipt_token": tokens.get(d.id),
            "receipt_url": f"/r/{tokens[d.id]}" if d.id in tokens else None,
        }
        for d in deals
    ]


def api_user(request: Request, db: Session = Depends(core.db_session)):
    user = core.current_user(request, db)
    if not user:
        raise HTTPException(401, "Not authenticated")
    return user


def require_csrf_header(request: Request):
    cookie = request.cookies.get("fx_csrf", "")
    supplied = request.headers.get("x-csrf-token", "")
    if not cookie or not supplied or not hmac.compare_digest(cookie, supplied):
        raise HTTPException(403, "Invalid CSRF token")


def ensure_csrf(response: Response, request: Request) -> str:
    token = request.cookies.get("fx_csrf") or secrets.token_urlsafe(24)
    if not request.cookies.get("fx_csrf"):
        response.set_cookie(
            "fx_csrf",
            token,
            httponly=False,
            samesite="lax",
            secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
            max_age=1209600,
            path="/",
        )
    return token


def user_payload(db: Session, user: core.User) -> dict:
    org = db.get(core.Organization, user.organization_id)
    ids = core.branch_ids(db, user)
    branches = db.scalars(select(core.Branch).where(core.Branch.id.in_(ids)).order_by(core.Branch.name)).all() if ids else []
    parts = [p for p in (user.name or "").split() if p]
    initials = ((parts[0][0] if parts else "U") + (parts[-1][0] if len(parts) > 1 else "")).upper()
    role_label = {
        "ADMIN": "Administrator",
        "MANAGER": "Manager",
        "CASHIER": "Cashier",
        "AUDITOR": "Auditor",
    }.get(user.role, user.role)
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "role_label": role_label,
        "initials": initials,
        "organization": {
            "id": org.id if org else None,
            "name": org.name if org else "",
            "slug": org.slug if org else "",
            "kyc_enabled": bool(org and org.kyc_enabled),
        },
        "branch_count": len(branches),
        "branches": [{"id": b.id, "name": b.name, "code": b.code} for b in branches],
        "platform_admin": core.is_platform_admin(user),
        "permissions": {
            "team": user.role in {"ADMIN", "MANAGER"},
            "whatsapp": user.role in {"ADMIN", "MANAGER"},
            "imports_write": user.role in {"ADMIN", "MANAGER"},
            "branches": user.role in {"ADMIN", "MANAGER"},
            "billing_checkout": user.role == "ADMIN",
            "deals_write": user.role != "AUDITOR",
            "platform": core.is_platform_admin(user),
        },
    }


class LoginBody(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=8)
    remember: bool = True


class RegisterBody(BaseModel):
    business_name: str = Field(min_length=2, max_length=150)
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3)
    password: str = Field(min_length=8)


class BranchBody(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    code: str = Field(min_length=1, max_length=20)


class DealBody(BaseModel):
    branch_id: int
    contact_name: str
    phone: str = ""
    kind: str
    currency: str
    foreign_amount: str
    buy_rate: str = "0"
    sell_rate: str = "0"
    paid_amount: str = "0"
    notes: str = ""
    account_id: str = ""
    rate_override_reason: str = ""


@router.get("/health")
def api_health():
    return {"status": "ok"}


@router.get("/csrf")
def api_csrf(request: Request):
    token = request.cookies.get("fx_csrf") or secrets.token_urlsafe(24)
    response = JSONResponse({"csrf": token})
    if not request.cookies.get("fx_csrf"):
        response.set_cookie(
            "fx_csrf",
            token,
            httponly=False,
            samesite="lax",
            secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
            max_age=1209600,
            path="/",
        )
    return response


@router.get("/me")
def api_me(request: Request, db: Session = Depends(core.db_session)):
    user = core.current_user(request, db)
    if not user:
        raise HTTPException(401, "Not authenticated")
    response = JSONResponse({"user": user_payload(db, user)})
    ensure_csrf(response, request)
    return response


@router.post("/auth/login")
def api_login(body: LoginBody, request: Request, db: Session = Depends(core.db_session)):
    require_csrf_header(request)
    try:
        core.rate_limit_login(request, body.email)
    except HTTPException:
        raise
    user = db.scalar(select(core.User).where(func.lower(core.User.email) == body.email.strip().lower()))
    if not user or not user.active or not core.password_valid(body.password, user.password_hash):
        raise HTTPException(400, "Email or password is incorrect. Try again.")
    token = secrets.token_urlsafe(32)
    days = 14 if body.remember else 1
    db.add(
        core.LoginSession(
            user_id=user.id,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=days),
        )
    )
    db.commit()
    payload = {"user": user_payload(db, user)}
    response = JSONResponse(payload)
    ensure_csrf(response, request)
    cookie_kwargs = {
        "httponly": True,
        "samesite": "lax",
        "secure": os.getenv("COOKIE_SECURE", "false").lower() == "true",
        "path": "/",
    }
    if body.remember:
        cookie_kwargs["max_age"] = 1209600
    response.set_cookie("fx_session", token, **cookie_kwargs)
    return response


@router.post("/auth/register")
def api_register(body: RegisterBody, request: Request, db: Session = Depends(core.db_session)):
    require_csrf_header(request)
    if db.scalar(select(core.User.id).where(func.lower(core.User.email) == body.email.strip().lower())):
        raise HTTPException(400, "An account with this email already exists.")
    try:
        org = core.Organization(name=body.business_name.strip(), slug=core.slugify(body.business_name))
        db.add(org)
        db.flush()
        branch = core.Branch(name=f"{body.business_name.strip()} - Main", code=f"B{org.id}MAIN")
        db.add(branch)
        db.flush()
        db.add(core.OrganizationBranch(organization_id=org.id, branch_id=branch.id))
        db.add(
            core.FinancialAccount(
                organization_id=org.id,
                branch_id=branch.id,
                name="Main Till",
                account_type="TILL",
                currency=core.BASE_CURRENCY,
                balance=0,
            )
        )
        db.add(
            core.Subscription(
                organization_id=org.id,
                plan="TRIAL",
                status="TRIALING",
                trial_ends_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=14),
            )
        )
        user = core.User(
            organization_id=org.id,
            branch_id=None,
            name=body.name.strip(),
            email=body.email.strip().lower(),
            password_hash=core.password_hash(body.password),
            role="ADMIN",
        )
        db.add(user)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc)) from exc
    return api_login(LoginBody(email=body.email, password=body.password, remember=True), request, db)


@router.post("/auth/logout")
def api_logout(request: Request, db: Session = Depends(core.db_session)):
    require_csrf_header(request)
    token = request.cookies.get("fx_session")
    if token:
        session = db.scalar(
            select(core.LoginSession).where(core.LoginSession.token_hash == hashlib.sha256(token.encode()).hexdigest())
        )
        if session:
            db.delete(session)
            db.commit()
    response = JSONResponse({"ok": True})
    response.delete_cookie("fx_session", path="/")
    return response


@router.get("/dashboard")
def api_dashboard(branch: int | None = None, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    allowed = core.branch_ids(db, user)
    if branch and branch not in allowed:
        raise HTTPException(403, "Branch access denied")
    selected = [branch] if branch else allowed
    all_deals = db.scalars(
        select(core.Deal)
        .where(core.Deal.branch_id.in_(selected), core.Deal.deal_status != "REVERSED")
        .order_by(core.Deal.created_at.desc(), core.Deal.id.desc())
    ).all()
    reversed_ids = core.approved_reversal_ids(db, user.organization_id)
    all_deals = [deal for deal in all_deals if deal.id not in reversed_ids]
    receivable = sum((d.due for d in all_deals if d.direction == "RECEIVABLE"), Decimal("0"))
    payable = sum((d.due for d in all_deals if d.direction == "PAYABLE"), Decimal("0"))
    profit = sum((Decimal(d.profit) for d in all_deals), Decimal("0"))
    analytics = core.build_analytics(all_deals)
    accounts = db.scalars(
        select(core.FinancialAccount).where(
            core.FinancialAccount.organization_id == user.organization_id,
            core.FinancialAccount.active.is_(True),
        ).order_by(core.FinancialAccount.name)
    ).all()
    stocks = core.inventory(db, selected)

    def money(v):
        return f"{Decimal(v):.2f}"

    return {
        "base": core.BASE_CURRENCY,
        "selected_branch": branch,
        "kpis": {
            "profit": money(profit),
            "receivable": money(receivable),
            "payable": money(payable),
            "open_count": sum(d.status != "PAID" for d in all_deals),
        },
        "analytics": {
            "days": [
                {"label": d["label"], "profit": money(d["profit"]), "height": d["height"], "count": d["count"]}
                for d in analytics["days"]
            ],
            "aging": [{"label": a["label"], "amount": money(a["amount"])} for a in analytics["aging"]],
            "currencies": [
                {
                    "label": c["label"],
                    "count": c["count"],
                    "volume": money(c["volume"]),
                    "profit": money(c["profit"]),
                }
                for c in analytics["currencies"][:8]
            ],
            "branches": [
                {"label": b["label"], "count": b["count"], "profit": money(b["profit"])}
                for b in analytics["branches"]
            ],
        },
        "stocks": [
            {"currency": s["currency"], "amount": f"{Decimal(s['amount']):.4f}", "avg_rate": f"{Decimal(s['avg_rate']):.6f}"}
            for s in stocks
        ],
        "accounts": [{"id": a.id, "name": a.name, "account_type": a.account_type} for a in accounts],
        "deals": [
            {
                "id": d.id,
                "created_at": d.created_at.isoformat(),
                "branch_code": d.branch.code,
                "contact": d.contact.name,
                "source": d.source,
                "kind": d.kind,
                "currency": d.currency,
                "foreign_amount": str(d.foreign_amount),
                "buy_rate": str(d.buy_rate),
                "sell_rate": str(d.sell_rate),
                "local_total": money(d.local_total),
                "profit": money(d.profit),
                "due": money(d.due),
                "direction": d.direction,
                "status": d.status,
            }
            for d in all_deals[:40]
        ],
    }


@router.post("/deals")
def api_create_deal(body: DealBody, request: Request, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    require_csrf_header(request)
    if user.role == "AUDITOR":
        raise HTTPException(403, "Read-only auditor account")
    if body.branch_id not in core.branch_ids(db, user):
        raise HTTPException(403, "Branch access denied")
    try:
        deal = core.create_deal(
            db,
            branch_id=body.branch_id,
            contact_name=body.contact_name,
            phone=body.phone or None,
            kind=body.kind,
            currency=body.currency,
            foreign_amount=body.foreign_amount,
            buy_rate=body.buy_rate,
            sell_rate=body.sell_rate,
            paid_amount=body.paid_amount,
            notes=body.notes or None,
            account_id=int(body.account_id) if body.account_id else None,
            user=user,
            use_rate_book=True,
            rate_override_reason=body.rate_override_reason or None,
            source="API",
            commit=False,
        )
        receipt = db.scalar(select(core.Receipt).where(core.Receipt.deal_id == deal.id))
        core.audit(db, user, "DEAL_CREATED", "DEAL", deal.id, {"kind": body.kind, "currency": body.currency})
        db.commit()
    except (ValueError, ArithmeticError) as exc:
        db.rollback()
        raise HTTPException(400, str(exc)) from exc
    return {
        "id": deal.id,
        "ok": True,
        "receipt_token": receipt.public_token if receipt else None,
        "receipt_url": f"/r/{receipt.public_token}" if receipt else None,
    }


@router.get("/branches")
def api_list_branches(db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    ids = core.branch_ids(db, user)
    rows = db.scalars(select(core.Branch).where(core.Branch.id.in_(ids)).order_by(core.Branch.name)).all() if ids else []
    return {
        "branches": [{"id": b.id, "name": b.name, "code": b.code} for b in rows],
        "limit": core.plan_limit(db, user, "branches") if user.role in {"ADMIN", "MANAGER"} else None,
        "can_create": user.role in {"ADMIN", "MANAGER"},
    }


@router.post("/branches")
def api_create_branch(body: BranchBody, request: Request, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    require_csrf_header(request)
    if user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(403, "Manager access required")
    if len(core.branch_ids(db, user)) >= core.plan_limit(db, user, "branches"):
        raise HTTPException(402, "Your plan branch limit has been reached")
    branch = core.Branch(name=body.name.strip(), code=f"{user.organization_id}-{body.code.strip().upper()}")
    db.add(branch)
    db.flush()
    db.add(core.OrganizationBranch(organization_id=user.organization_id, branch_id=branch.id))
    core.audit(db, user, "BRANCH_CREATED", "BRANCH", branch.id, {"name": body.name, "code": body.code})
    db.commit()
    return {"id": branch.id, "name": branch.name, "code": branch.code}


class AccountBody(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    account_type: str
    currency: str = Field(default="MYR", min_length=3, max_length=3)
    branch_id: int | None = None


class EntryBody(BaseModel):
    account_id: int
    entry_type: str
    amount: str
    reference: str = ""


class TransferBody(BaseModel):
    from_account: int
    to_account: int
    amount: str
    reference: str = ""


class TeamBody(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3)
    password: str = Field(min_length=8)
    role: str
    branch_id: int | None = None


class PasswordBody(BaseModel):
    current_password: str = Field(min_length=8)
    new_password: str = Field(min_length=8)


class KycToggleBody(BaseModel):
    enabled: bool


def _money(v) -> str:
    return f"{Decimal(v):.2f}"


@router.get("/finance")
def api_finance(db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    accounts = db.scalars(
        select(core.FinancialAccount)
        .where(core.FinancialAccount.organization_id == user.organization_id, core.FinancialAccount.active.is_(True))
        .order_by(core.FinancialAccount.name)
    ).all()
    entries = db.scalars(
        select(core.AccountEntry)
        .where(core.AccountEntry.organization_id == user.organization_id)
        .order_by(core.AccountEntry.id.desc())
        .limit(100)
    ).all()
    closes = db.scalars(
        select(core.DailyClose)
        .where(core.DailyClose.organization_id == user.organization_id)
        .order_by(core.DailyClose.id.desc())
        .limit(40)
    ).all()
    account_names = {a.id: a.name for a in accounts}
    return {
        "base": core.BASE_CURRENCY,
        "can_write": user.role != "AUDITOR",
        "can_manage": user.role in {"ADMIN", "MANAGER"},
        "accounts": [
            {
                "id": a.id,
                "name": a.name,
                "account_type": a.account_type,
                "currency": a.currency,
                "balance": _money(a.balance),
                "branch_id": a.branch_id,
            }
            for a in accounts
        ],
        "entries": [
            {
                "id": e.id,
                "account_id": e.account_id,
                "account_name": account_names.get(e.account_id, f"#{e.account_id}"),
                "amount": _money(e.amount),
                "entry_type": e.entry_type,
                "reference": e.reference,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in entries
        ],
        "closes": [
            {
                "id": c.id,
                "account_id": c.account_id,
                "account_name": account_names.get(c.account_id, f"#{c.account_id}"),
                "close_date": c.close_date.isoformat(),
                "expected_balance": _money(c.expected_balance),
                "actual_balance": _money(c.actual_balance),
                "variance": _money(c.variance),
            }
            for c in closes
        ],
    }


@router.post("/finance/accounts")
def api_create_account(body: AccountBody, request: Request, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    require_csrf_header(request)
    if user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(403, "Manager access required")
    if body.account_type.upper() not in {"CASH", "TILL", "VAULT", "BANK", "EWALLET"}:
        raise HTTPException(400, "Invalid account type")
    if body.branch_id and body.branch_id not in core.branch_ids(db, user):
        raise HTTPException(403, "Branch access denied")
    atype = body.account_type.upper()
    if atype == "CASH":
        atype = "TILL"
    account = core.FinancialAccount(
        organization_id=user.organization_id,
        branch_id=body.branch_id,
        name=body.name.strip(),
        account_type=atype,
        currency=body.currency.upper(),
        balance=0,
        reconcile_enabled=True,
    )
    db.add(account)
    db.flush()
    core.audit(db, user, "ACCOUNT_CREATED", "ACCOUNT", account.id, {"type": body.account_type})
    db.commit()
    return {"id": account.id, "ok": True}


@router.post("/finance/entries")
def api_create_entry(body: EntryBody, request: Request, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    require_csrf_header(request)
    if user.role == "AUDITOR":
        raise HTTPException(403, "Read-only auditor account")
    if body.entry_type not in {"DEPOSIT", "WITHDRAWAL", "EXPENSE", "ADJUSTMENT"}:
        raise HTTPException(400, "Invalid entry type")
    value = core.money(body.amount)
    if value <= 0:
        raise HTTPException(400, "Amount must be positive")
    signed = value if body.entry_type in {"DEPOSIT", "ADJUSTMENT"} else -value
    try:
        core.post_account_entry(db, user, body.account_id, signed, body.entry_type, body.reference or None)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


@router.post("/finance/transfers")
def api_transfer(body: TransferBody, request: Request, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    require_csrf_header(request)
    if user.role == "AUDITOR":
        raise HTTPException(403, "Read-only auditor account")
    source = db.get(core.FinancialAccount, body.from_account)
    target = db.get(core.FinancialAccount, body.to_account)
    value = core.money(body.amount)
    if (
        not source
        or not target
        or source.organization_id != user.organization_id
        or target.organization_id != user.organization_id
        or source.currency != target.currency
        or source.id == target.id
    ):
        raise HTTPException(400, "Invalid transfer accounts")
    if value <= 0 or core.money(source.balance) < value:
        raise HTTPException(400, "Insufficient balance")
    key = secrets.token_hex(12)
    core.post_account_entry(db, user, source.id, -value, "TRANSFER_OUT", body.reference or None, transfer_key=key)
    core.post_account_entry(db, user, target.id, value, "TRANSFER_IN", body.reference or None, transfer_key=key)
    core.audit(db, user, "TRANSFER", "ACCOUNT", source.id, {"to": target.id, "amount": str(value)})
    db.commit()
    return {"ok": True}


@router.get("/customers")
def api_customers(db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    contacts = db.scalars(
        select(core.Contact)
        .join(core.OrganizationContact, core.OrganizationContact.contact_id == core.Contact.id)
        .where(core.OrganizationContact.organization_id == user.organization_id)
        .order_by(core.Contact.name)
    ).all()
    return {
        "customers": [
            {
                "id": c.id,
                "name": c.name,
                "phone": c.phone,
                "deal_count": db.scalar(
                    select(func.count(core.Deal.id)).where(
                        core.Deal.contact_id == c.id,
                        core.Deal.branch_id.in_(core.branch_ids(db, user) or [-1]),
                    )
                )
                or 0,
            }
            for c in contacts
        ],
        "coming_soon_note": "Directory lists contacts already captured from deals.",
    }


@router.get("/team")
def api_team(db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    if user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(403, "Manager access required")
    users = db.scalars(select(core.User).where(core.User.organization_id == user.organization_id).order_by(core.User.name)).all()
    branch_map = {b.id: b.name for b in db.scalars(select(core.Branch).where(core.Branch.id.in_(core.branch_ids(db, user) or [-1]))).all()}
    return {
        "can_invite": user.role == "ADMIN",
        "user_limit": core.plan_limit(db, user, "users"),
        "members": [
            {
                "id": m.id,
                "name": m.name,
                "email": m.email,
                "role": m.role,
                "active": m.active,
                "branch_id": m.branch_id,
                "branch_name": branch_map.get(m.branch_id) if m.branch_id else "All branches",
            }
            for m in users
        ],
    }


@router.post("/team")
def api_add_member(body: TeamBody, request: Request, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    require_csrf_header(request)
    if user.role != "ADMIN" or body.role not in {"ADMIN", "MANAGER", "CASHIER", "AUDITOR"}:
        raise HTTPException(403, "Administrator access required")
    if db.scalar(select(func.count(core.User.id)).where(core.User.organization_id == user.organization_id)) >= core.plan_limit(db, user, "users"):
        raise HTTPException(402, "Your plan user limit has been reached")
    if body.branch_id and body.branch_id not in core.branch_ids(db, user):
        raise HTTPException(403, "Branch access denied")
    if db.scalar(select(core.User.id).where(func.lower(core.User.email) == body.email.strip().lower())):
        raise HTTPException(400, "Email already in use")
    member = core.User(
        organization_id=user.organization_id,
        branch_id=body.branch_id,
        name=body.name.strip(),
        email=body.email.strip().lower(),
        password_hash=core.password_hash(body.password),
        role=body.role,
    )
    db.add(member)
    db.flush()
    core.audit(db, user, "USER_CREATED", "USER", member.id, {"role": body.role, "branch_id": body.branch_id})
    db.commit()
    return {"id": member.id, "ok": True}


@router.get("/audit")
def api_audit(db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    logs = db.scalars(
        select(core.AuditLog)
        .where(core.AuditLog.organization_id == user.organization_id)
        .order_by(core.AuditLog.id.desc())
        .limit(150)
    ).all()
    return {
        "kyc_enabled": core.kyc_enabled(db, user),
        "logs": [
            {
                "id": log.id,
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "user_id": log.user_id,
                "created_at": log.created_at.isoformat() if log.created_at else None,
                "details": log.details,
            }
            for log in logs
        ],
    }


@router.get("/billing")
def api_billing(db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    subscription = core.tenant_subscription(db, user.organization_id)
    if not subscription:
        subscription = core.Subscription(
            organization_id=user.organization_id,
            plan="TRIAL",
            status="TRIALING",
            trial_ends_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=14),
        )
        db.add(subscription)
        db.commit()
        db.refresh(subscription)
    limits = core.PLAN_LIMITS.get(subscription.plan, core.PLAN_LIMITS["TRIAL"])
    return {
        "plan": subscription.plan,
        "status": subscription.status,
        "trial_ends_at": subscription.trial_ends_at.isoformat() if subscription.trial_ends_at else None,
        "current_period_end": subscription.current_period_end.isoformat() if subscription.current_period_end else None,
        "limits": limits,
        "branch_count": len(core.branch_ids(db, user)),
        "user_count": db.scalar(select(func.count(core.User.id)).where(core.User.organization_id == user.organization_id)) or 0,
        "stripe_ready": bool(os.getenv("STRIPE_SECRET_KEY") and os.getenv("STRIPE_WEBHOOK_SECRET")),
        "can_checkout": user.role == "ADMIN",
        "plans": core.PLAN_LIMITS,
    }


@router.get("/account")
def api_account(db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    verified = db.get(core.UserVerification, user.id) is not None
    return {
        "user": user_payload(db, user),
        "verified": verified,
        "kyc_enabled": core.kyc_enabled(db, user),
        "can_toggle_kyc": user.role == "ADMIN",
    }


@router.post("/account/password")
def api_change_password(body: PasswordBody, request: Request, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    require_csrf_header(request)
    if not core.password_valid(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect.")
    try:
        user.password_hash = core.password_hash(body.new_password)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    db.query(core.LoginSession).filter(core.LoginSession.user_id == user.id).delete()
    db.commit()
    response = JSONResponse({"ok": True, "relogin": True})
    response.delete_cookie("fx_session", path="/")
    return response


@router.post("/account/kyc")
def api_toggle_kyc(body: KycToggleBody, request: Request, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    require_csrf_header(request)
    if user.role != "ADMIN":
        raise HTTPException(403, "Administrator access required")
    org = db.get(core.Organization, user.organization_id)
    if not org:
        raise HTTPException(404, "Organization not found")
    org.kyc_enabled = body.enabled
    core.audit(db, user, "KYC_SETTING", "ORGANIZATION", org.id, {"kyc_enabled": org.kyc_enabled})
    db.commit()
    return {"ok": True, "kyc_enabled": org.kyc_enabled}


@router.get("/whatsapp")
def api_whatsapp(db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    if user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(403, "Manager access required")
    connections = db.scalars(
        select(core.WhatsAppConnection).where(core.WhatsAppConnection.organization_id == user.organization_id)
    ).all()
    inbox = db.scalars(
        select(core.TenantInboxMessage)
        .where(core.TenantInboxMessage.organization_id == user.organization_id)
        .order_by(core.TenantInboxMessage.id.desc())
        .limit(50)
    ).all()
    branch_map = {b.id: b.name for b in db.scalars(select(core.Branch).where(core.Branch.id.in_(core.branch_ids(db, user) or [-1]))).all()}
    return {
        "connections": [
            {
                "id": c.id,
                "branch_id": c.branch_id,
                "branch_name": branch_map.get(c.branch_id, f"#{c.branch_id}"),
                "phone_number_id": c.phone_number_id,
                "business_phone": c.business_phone,
                "active": c.active,
            }
            for c in connections
        ],
        "inbox": [
            {
                "id": m.id,
                "phone": m.phone,
                "body": m.body,
                "status": m.status,
                "error": m.error,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in inbox
        ],
    }


@router.get("/imports")
def api_imports(db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    batches = db.scalars(
        select(core.ImportBatch)
        .where(core.ImportBatch.organization_id == user.organization_id)
        .order_by(core.ImportBatch.id.desc())
        .limit(40)
    ).all()
    return {
        "batches": [
            {
                "id": b.id,
                "filename": b.filename,
                "status": b.status,
                "total_rows": b.total_rows,
                "valid_rows": b.valid_rows,
                "error_rows": b.error_rows,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in batches
        ],
        "note": "Upload and commit still use the FastAPI import preview flow; this page lists recent batches.",
    }


class RateBody(BaseModel):
    currency_code: str = Field(min_length=3, max_length=3)
    buy_rate: str
    sell_rate: str
    branch_id: int | None = None


@router.get("/rates")
def api_list_rates(branch: int | None = None, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    from services.rates import list_rates

    if branch and branch not in core.branch_ids(db, user):
        raise HTTPException(403, "Branch access denied")
    rows = list_rates(db, user.organization_id, branch)
    return {
        "base": core.BASE_CURRENCY,
        "rates": [
            {
                "id": r.id,
                "currency_code": r.currency_code,
                "buy_rate": str(r.buy_rate),
                "sell_rate": str(r.sell_rate),
                "branch_id": r.branch_id,
                "effective_at": r.effective_at.isoformat() if r.effective_at else None,
                "source": r.source,
            }
            for r in rows
        ],
    }


@router.post("/rates")
def api_upsert_rate(body: RateBody, request: Request, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    require_csrf_header(request)
    if user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(403, "Manager access required")
    if body.branch_id and body.branch_id not in core.branch_ids(db, user):
        raise HTTPException(403, "Branch access denied")
    try:
        from services.rates import upsert_rate

        row = upsert_rate(
            db,
            organization_id=user.organization_id,
            currency_code=body.currency_code,
            buy_rate=body.buy_rate,
            sell_rate=body.sell_rate,
            branch_id=body.branch_id,
            created_by=user.id,
        )
        core.audit(db, user, "RATE_UPDATED", "FX_RATE", row.id, {"currency": body.currency_code})
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc)) from exc
    return {"id": row.id, "ok": True}


@router.get("/today")
def api_today(branch: int | None = None, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    """Cashier Today board — Money Pro-inspired daily ops."""
    from services.rates import list_rates
    from services.timeutil import as_business_date, business_today

    allowed = core.branch_ids(db, user)
    if branch and branch not in allowed:
        raise HTTPException(403, "Branch access denied")
    selected = [branch] if branch else allowed
    today = business_today()
    deals = db.scalars(
        select(core.Deal)
        .where(core.Deal.branch_id.in_(selected), core.Deal.deal_status != "REVERSED")
        .order_by(core.Deal.created_at.desc())
    ).all()
    day_deals = [d for d in deals if as_business_date(d.created_at) == today]
    due = [d for d in deals if d.due > 0][:8]
    stocks = core.inventory(db, selected)
    accounts = db.scalars(
        select(core.FinancialAccount).where(
            core.FinancialAccount.organization_id == user.organization_id,
            core.FinancialAccount.active.is_(True),
            core.FinancialAccount.account_type.in_(["TILL", "VAULT", "CASH", "BANK", "EWALLET"]),
        ).order_by(core.FinancialAccount.name)
    ).all()
    inbox = db.scalars(
        select(core.TenantInboxMessage)
        .where(
            core.TenantInboxMessage.organization_id == user.organization_id,
            core.TenantInboxMessage.status == "NEEDS_REVIEW",
        )
        .order_by(core.TenantInboxMessage.id.desc())
        .limit(5)
    ).all()
    from services.tills import till_status_payload

    rates = list_rates(db, user.organization_id, branch)
    profit_today = sum((Decimal(d.profit) for d in day_deals), Decimal("0"))
    till_accounts = [a for a in accounts if a.account_type in {"TILL", "CASH"}]
    tills = till_status_payload(db, user.organization_id, till_accounts)
    any_open = any(t.get("shift") and t["shift"]["status"] == "OPEN" for t in tills)

    def money(v):
        return f"{Decimal(v):.2f}"

    return {
        "base": core.BASE_CURRENCY,
        "selected_branch": branch,
        "kpis": {
            "profit_today": money(profit_today),
            "deals_today": len(day_deals),
            "open_due": len(due),
            "needs_review": len(inbox),
        },
        "till_open": any_open,
        "tills": tills,
        "accounts": [
            {
                "id": a.id,
                "name": a.name,
                "account_type": a.account_type,
                "currency": a.currency,
                "balance": money(a.balance),
            }
            for a in accounts
        ],
        "stocks": [
            {
                "currency": s["currency"],
                "amount": f"{Decimal(s['amount']):.4f}",
                "avg_rate": f"{Decimal(s['avg_rate']):.6f}",
            }
            for s in stocks
        ],
        "rates": [
            {
                "currency_code": r.currency_code,
                "buy_rate": str(r.buy_rate),
                "sell_rate": str(r.sell_rate),
            }
            for r in rates
        ],
        "due": [
            {
                "id": d.id,
                "contact": d.contact.name,
                "kind": d.kind,
                "currency": d.currency,
                "due": money(d.due),
                "direction": d.direction,
            }
            for d in due
        ],
        "day_deals": _day_deals_payload(db, day_deals[:30], money),
        "inbox": [
            {
                "id": m.id,
                "phone": m.phone,
                "body": m.body,
                "error": m.error,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in inbox
        ],
        "can_write": user.role != "AUDITOR",
        "can_manage_till": user.role in {"ADMIN", "MANAGER", "CASHIER"},
        "can_accept_close": user.role in {"ADMIN", "MANAGER"},
    }


@router.get("/search")
def api_search(q: str, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    q = (q or "").strip()
    if len(q) < 2:
        raise HTTPException(400, "Query must be at least 2 characters")
    allowed = core.branch_ids(db, user)
    deals = db.scalars(
        select(core.Deal)
        .where(core.Deal.branch_id.in_(allowed), core.Deal.deal_status != "REVERSED")
        .order_by(core.Deal.id.desc())
        .limit(200)
    ).all()
    ql = q.lower()
    hits = []
    for d in deals:
        hay = f"{d.id} {d.contact.name} {d.contact.phone or ''} {d.currency} {d.local_total} {d.foreign_amount}".lower()
        if ql in hay or ql in str(d.id):
            hits.append(
                {
                    "id": d.id,
                    "kind": d.kind,
                    "contact": d.contact.name,
                    "phone": d.contact.phone,
                    "currency": d.currency,
                    "foreign_amount": str(d.foreign_amount),
                    "local_total": f"{Decimal(d.local_total):.2f}",
                    "status": d.status,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                }
            )
        if len(hits) >= 25:
            break
    return {"query": q, "results": hits}


@router.get("/reports/day.csv")
def api_day_report_csv(branch: int | None = None, db: Session = Depends(core.db_session), user: core.User = Depends(api_user)):
    import csv
    from io import StringIO

    from fastapi.responses import StreamingResponse

    from services.timeutil import as_business_date, business_today

    allowed = core.branch_ids(db, user)
    if branch and branch not in allowed:
        raise HTTPException(403, "Branch access denied")
    selected = [branch] if branch else allowed
    today = business_today()
    deals = db.scalars(
        select(core.Deal)
        .where(core.Deal.branch_id.in_(selected), core.Deal.deal_status != "REVERSED")
        .order_by(core.Deal.id)
    ).all()
    day_deals = [d for d in deals if as_business_date(d.created_at) == today]
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["id", "time", "branch", "kind", "currency", "foreign_amount", "buy_rate", "sell_rate", "local_total", "profit", "paid", "contact", "status"]
    )
    for d in day_deals:
        writer.writerow(
            [
                d.id,
                d.created_at.isoformat() if d.created_at else "",
                d.branch.code,
                d.kind,
                d.currency,
                str(d.foreign_amount),
                str(d.buy_rate),
                str(d.sell_rate),
                f"{Decimal(d.local_total):.2f}",
                f"{Decimal(d.profit):.2f}",
                f"{Decimal(d.paid_amount):.2f}",
                d.contact.name,
                d.status,
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="fx-day-{today.isoformat()}.csv"'},
    )


class TillOpenBody(BaseModel):
    opening_float: str


class TillCloseBody(BaseModel):
    actual_balance: str
    variance_reason: str = ""


@router.post("/tills/{account_id}/open")
def api_till_open(
    account_id: int,
    body: TillOpenBody,
    request: Request,
    db: Session = Depends(core.db_session),
    user: core.User = Depends(api_user),
):
    require_csrf_header(request)
    if user.role not in {"ADMIN", "MANAGER", "CASHIER"}:
        raise HTTPException(403, "Cashier access required")
    try:
        from services.tills import open_till

        shift = open_till(db, user, account_id, body.opening_float, commit=True)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True, "shift_id": shift.id, "status": shift.status}


@router.post("/tills/{account_id}/close")
def api_till_close(
    account_id: int,
    body: TillCloseBody,
    request: Request,
    db: Session = Depends(core.db_session),
    user: core.User = Depends(api_user),
):
    require_csrf_header(request)
    if user.role not in {"ADMIN", "MANAGER", "CASHIER"}:
        raise HTTPException(403, "Cashier access required")
    try:
        from services.tills import close_till

        shift = close_till(
            db,
            user,
            account_id,
            body.actual_balance,
            variance_reason=body.variance_reason or None,
            commit=True,
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc)) from exc
    return {
        "ok": True,
        "shift_id": shift.id,
        "status": shift.status,
        "variance": str(shift.variance) if shift.variance is not None else None,
    }


@router.post("/tills/shifts/{shift_id}/accept")
def api_till_accept(
    shift_id: int,
    request: Request,
    db: Session = Depends(core.db_session),
    user: core.User = Depends(api_user),
):
    require_csrf_header(request)
    if user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(403, "Manager access required")
    try:
        from services.tills import accept_till_close

        shift = accept_till_close(db, user, shift_id, commit=True)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True, "shift_id": shift.id, "status": shift.status}
