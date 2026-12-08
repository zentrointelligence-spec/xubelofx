import hashlib
import hmac
import httpx
import json
import os
import re
import secrets
import smtplib
from io import BytesIO
from email.message import EmailMessage
from cryptography.fernet import Fernet
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, Text, create_engine, func, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker
from analytics import build_analytics

ROOT = Path(__file__).parent
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fx_ledger.db")
BASE_CURRENCY = os.getenv("BASE_CURRENCY", "MYR").upper()


class Base(DeclarativeBase):
    pass


class Branch(Base):
    __tablename__ = "branches"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    timezone: Mapped[str] = mapped_column(String(60), default="Asia/Kuala_Lumpur")
    deals: Mapped[list["Deal"]] = relationship(back_populates="branch")


class Contact(Base):
    __tablename__ = "contacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    phone: Mapped[str | None] = mapped_column(String(40), unique=True, nullable=True)
    deals: Mapped[list["Deal"]] = relationship(back_populates="contact")


class Deal(Base):
    __tablename__ = "deals"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    posted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"))
    kind: Mapped[str] = mapped_column(String(20))  # BUY, SELL, MATCHED
    currency: Mapped[str] = mapped_column(String(3))
    foreign_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    buy_rate: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=0)
    sell_rate: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=0)
    local_total: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    cost_basis: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    profit: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(30), default="APP")
    external_id: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    deal_status: Mapped[str] = mapped_column(String(20), default="POSTED")  # POSTED, REVERSED
    rate_override_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    branch: Mapped[Branch] = relationship(back_populates="deals")
    contact: Mapped[Contact] = relationship(back_populates="deals")
    payments: Mapped[list["Payment"]] = relationship(back_populates="deal", cascade="all, delete-orphan")

    @property
    def due(self):
        return max(Decimal("0"), Decimal(self.local_total) - Decimal(self.paid_amount))

    @property
    def status(self):
        if self.deal_status == "REVERSED":
            return "REVERSED"
        return "PAID" if self.due == 0 else ("PARTIAL" if self.paid_amount > 0 else "PENDING")

    @property
    def direction(self):
        return "PAYABLE" if self.kind == "BUY" else "RECEIVABLE"


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    deal_id: Mapped[int] = mapped_column(ForeignKey("deals.id"))
    account_id: Mapped[int | None] = mapped_column(ForeignKey("financial_accounts.id"), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    method: Mapped[str] = mapped_column(String(30), default="CASH")
    reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    deal: Mapped[Deal] = relationship(back_populates="payments")


class InboxMessage(Base):
    __tablename__ = "inbox_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[str] = mapped_column(String(100), unique=True)
    phone: Mapped[str] = mapped_column(String(40))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="RECEIVED")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))



class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    plan: Mapped[str] = mapped_column(String(30), default="TRIAL")
    base_currency: Mapped[str] = mapped_column(String(3), default=BASE_CURRENCY)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    kyc_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class OrganizationBranch(Base):
    __tablename__ = "organization_branches"
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"), primary_key=True)


class OrganizationContact(Base):
    __tablename__ = "organization_contacts"
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), primary_key=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20), default="CASHIER")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class LoginSession(Base):
    __tablename__ = "login_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class UserVerification(Base):
    __tablename__ = "user_verifications"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    verified_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class SecurityToken(Base):
    __tablename__ = "security_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(80))
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)


class ReversalRequest(Base):
    __tablename__ = "reversal_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    deal_id: Mapped[int] = mapped_column(ForeignKey("deals.id"), unique=True)
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class KYCProfile(Base):
    __tablename__ = "kyc_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), index=True)
    id_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    id_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    nationality: Mapped[str | None] = mapped_column(String(80), nullable=True)
    risk_level: Mapped[str] = mapped_column(String(20), default="STANDARD")
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class FinancialAccount(Base):
    __tablename__ = "financial_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(120))
    # TILL | VAULT | BANK | EWALLET | CASH (legacy) | PAYABLE | RECEIVABLE
    account_type: Mapped[str] = mapped_column(String(20))
    currency: Mapped[str] = mapped_column(String(3), default=BASE_CURRENCY)
    balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    reconcile_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class AccountEntry(Base):
    __tablename__ = "account_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("financial_accounts.id"), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency_code: Mapped[str | None] = mapped_column(String(3), nullable=True)
    entry_type: Mapped[str] = mapped_column(String(30))
    reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    deal_id: Mapped[int | None] = mapped_column(ForeignKey("deals.id"), nullable=True)
    transfer_key: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    cleared_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)


class FxRate(Base):
    __tablename__ = "fx_rates"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id"), nullable=True, index=True)
    currency_code: Mapped[str] = mapped_column(String(3), index=True)
    buy_rate: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    sell_rate: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    effective_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    source: Mapped[str] = mapped_column(String(30), default="MANUAL")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class InventoryPosition(Base):
    __tablename__ = "inventory_positions"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"), index=True)
    currency_code: Mapped[str] = mapped_column(String(3))
    qty: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    cost: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    avg_rate: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class DailyClose(Base):
    __tablename__ = "daily_closes"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("financial_accounts.id"), index=True)
    close_date: Mapped[date] = mapped_column(Date)
    expected_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    actual_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    variance: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    closed_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class TillShift(Base):
    """Cashier till session: OPEN → CLOSED (locked) → ACCEPTED (manager)."""

    __tablename__ = "till_shifts"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("financial_accounts.id"), index=True)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id"), nullable=True, index=True)
    shift_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(20), default="OPEN")  # OPEN, CLOSED, ACCEPTED
    opening_float: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    expected_close: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    actual_close: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    variance: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    variance_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    opened_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    closed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    accepted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ImportBatch(Base):
    __tablename__ = "import_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    filename: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="PREVIEW")
    total_rows: Mapped[int] = mapped_column(default=0)
    valid_rows: Mapped[int] = mapped_column(default=0)
    error_rows: Mapped[int] = mapped_column(default=0)
    expected_local_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    imported_local_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    committed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ImportRow(Base):
    __tablename__ = "import_rows"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("import_batches.id"), index=True)
    row_number: Mapped[int] = mapped_column()
    status: Mapped[str] = mapped_column(String(20))
    raw_data: Mapped[str] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    deal_id: Mapped[int | None] = mapped_column(ForeignKey("deals.id"), nullable=True)


class Subscription(Base):
    __tablename__ = "subscriptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), unique=True, index=True)
    plan: Mapped[str] = mapped_column(String(30), default="TRIAL")
    status: Mapped[str] = mapped_column(String(30), default="TRIALING")
    provider: Mapped[str | None] = mapped_column(String(30), nullable=True)
    provider_customer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    provider_subscription_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class BillingEvent(Base):
    __tablename__ = "billing_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_event_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    event_type: Mapped[str] = mapped_column(String(80))
    payload: Mapped[str] = mapped_column(Text)
    processed_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class WhatsAppConnection(Base):
    __tablename__="whatsapp_connections"
    id:Mapped[int]=mapped_column(primary_key=True)
    organization_id:Mapped[int]=mapped_column(ForeignKey("organizations.id"),index=True)
    branch_id:Mapped[int]=mapped_column(ForeignKey("branches.id"))
    phone_number_id:Mapped[str]=mapped_column(String(100),unique=True,index=True)
    business_phone:Mapped[str|None]=mapped_column(String(40),nullable=True)
    access_token_encrypted:Mapped[str]=mapped_column(Text)
    active:Mapped[bool]=mapped_column(Boolean,default=True)
    created_at:Mapped[datetime]=mapped_column(DateTime,default=lambda:datetime.now(timezone.utc))

class TenantInboxMessage(Base):
    __tablename__="tenant_inbox_messages"
    id:Mapped[int]=mapped_column(primary_key=True)
    organization_id:Mapped[int]=mapped_column(ForeignKey("organizations.id"),index=True)
    branch_id:Mapped[int]=mapped_column(ForeignKey("branches.id"))
    message_id:Mapped[str]=mapped_column(String(150),unique=True,index=True)
    phone:Mapped[str]=mapped_column(String(40))
    body:Mapped[str]=mapped_column(Text)
    status:Mapped[str]=mapped_column(String(30),default="RECEIVED")
    error:Mapped[str|None]=mapped_column(Text,nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime,default=lambda:datetime.now(timezone.utc))

class ReceiptDelivery(Base):
    __tablename__="receipt_deliveries"
    id:Mapped[int]=mapped_column(primary_key=True)
    organization_id:Mapped[int]=mapped_column(ForeignKey("organizations.id"),index=True)
    receipt_id:Mapped[int]=mapped_column(ForeignKey("receipts.id"),index=True)
    channel:Mapped[str]=mapped_column(String(20))
    destination:Mapped[str]=mapped_column(String(200))
    status:Mapped[str]=mapped_column(String(30))
    provider_reference:Mapped[str|None]=mapped_column(String(150),nullable=True)
    error:Mapped[str|None]=mapped_column(Text,nullable=True)
    sent_by:Mapped[int]=mapped_column(ForeignKey("users.id"))
    created_at:Mapped[datetime]=mapped_column(DateTime,default=lambda:datetime.now(timezone.utc))


class Receipt(Base):
    __tablename__ = "receipts"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    deal_id: Mapped[int] = mapped_column(ForeignKey("deals.id"), unique=True)
    receipt_number: Mapped[str] = mapped_column(String(50), unique=True)
    public_token: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(engine, expire_on_commit=False)
Base.metadata.create_all(engine)


def _table_columns(table: str) -> set[str]:
    try:
        return {col["name"] for col in inspect(engine).get_columns(table)}
    except Exception:
        return set()


def ensure_schema():
    """Additive migrations for existing SQLite/Postgres DBs (Alembic companion)."""
    alters: list[tuple[str, str, str]] = [
        ("organizations", "kyc_enabled", "BOOLEAN DEFAULT FALSE"),
        ("organizations", "base_currency", f"VARCHAR(3) DEFAULT '{BASE_CURRENCY}'"),
        ("branches", "timezone", "VARCHAR(60) DEFAULT 'Asia/Kuala_Lumpur'"),
        ("deals", "organization_id", "INTEGER"),
        ("deals", "posted_at", "DATETIME"),
        ("deals", "deal_status", "VARCHAR(20) DEFAULT 'POSTED'"),
        ("deals", "rate_override_reason", "VARCHAR(200)"),
        ("payments", "account_id", "INTEGER"),
        ("financial_accounts", "reconcile_enabled", "BOOLEAN DEFAULT TRUE"),
        ("account_entries", "cleared_at", "DATETIME"),
        ("account_entries", "currency_code", "VARCHAR(3)"),
    ]
    with engine.begin() as conn:
        for table, column, ddl in alters:
            cols = _table_columns(table)
            if cols and column not in cols:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
        # Backfill organization_id on deals from organization_branches
        deal_cols = _table_columns("deals")
        if "organization_id" in deal_cols:
            conn.execute(text(
                """
                UPDATE deals SET organization_id = (
                    SELECT organization_id FROM organization_branches
                    WHERE organization_branches.branch_id = deals.branch_id
                    LIMIT 1
                )
                WHERE organization_id IS NULL
                """
            ))
            conn.execute(text("UPDATE deals SET deal_status = 'POSTED' WHERE deal_status IS NULL OR deal_status = ''"))
            conn.execute(text("UPDATE deals SET posted_at = created_at WHERE posted_at IS NULL"))
        # Map legacy CASH account type toward TILL for new UX (keep CASH readable)
        if _table_columns("financial_accounts"):
            conn.execute(text(
                "UPDATE financial_accounts SET account_type = 'TILL' "
                "WHERE UPPER(account_type) = 'CASH'"
            ))


ensure_schema()

app = FastAPI(title="FX Ledger", docs_url=None if os.getenv("ENVIRONMENT")=="production" else "/docs", redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "templates")


def nav_active_for(path: str) -> str:
    if path in {"/", "/app", ""}:
        return "dashboard"
    prefixes = (
        ("/platform", "platform"),
        ("/team", "team"),
        ("/integrations/whatsapp", "whatsapp"),
        ("/billing", "billing"),
        ("/imports", "imports"),
        ("/finance", "finance"),
        ("/compliance", "compliance"),
        ("/account", "account"),
    )
    for prefix, key in prefixes:
        if path.startswith(prefix):
            return key
    return ""


# Public marketing rates strip — mock indicative data for the landing page.
# Swap for a live feed later without changing presentation.
LANDING_RATES = (
    {"pair": "USD / MYR", "rate": "4.268", "direction": "up"},
    {"pair": "SGD / MYR", "rate": "3.319", "direction": "up"},
    {"pair": "EUR / MYR", "rate": "4.972", "direction": "up"},
    {"pair": "GBP / MYR", "rate": "5.731", "direction": "up"},
)


def shell_context(user: User) -> dict:
    with SessionLocal() as db:
        ids = branch_ids(db, user)
        return {
            "organization": db.get(Organization, user.organization_id),
            "kyc_enabled": kyc_enabled(db, user),
            "platform_admin": is_platform_admin(user),
            "nav_branches": db.scalars(select(Branch).where(Branch.id.in_(ids)).order_by(Branch.name)).all() if ids else [],
        }


def render_page(request: Request, name: str, context: dict, status_code: int = 200):
    token = csrf_value(request) if "csrf_value" in globals() else (request.cookies.get("fx_csrf") or secrets.token_urlsafe(24))
    extras = {}
    user = context.get("user")
    if user is not None and name not in {"auth.html", "recover.html", "receipt.html", "landing.html"}:
        extras = shell_context(user)
        extras["nav_active"] = context.get("nav_active") or nav_active_for(request.url.path)
    context = {**extras, **context, "csrf": token}
    response = templates.TemplateResponse(request, name, context, status_code=status_code)
    if not request.cookies.get("fx_csrf"):
        response.set_cookie("fx_csrf", token, httponly=True, samesite="lax", secure=os.getenv("COOKIE_SECURE", "false").lower() == "true", max_age=1209600)
    return response


def db_session():
    with SessionLocal() as db:
        yield db


def money(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def password_hash(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310000).hex()
    return f"{salt}:{digest}"


def password_valid(password: str, stored: str) -> bool:
    try:
        salt, expected = stored.split(":", 1)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310000).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def slugify(value: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "exchange"
    return f"{base}-{secrets.token_hex(3)}"


def kyc_enabled(db: Session, user: User) -> bool:
    org = db.get(Organization, user.organization_id)
    return bool(org and org.kyc_enabled)


def branch_ids(db: Session, user: User):
    ids = list(db.scalars(select(OrganizationBranch.branch_id).where(OrganizationBranch.organization_id == user.organization_id)))
    return [user.branch_id] if user.branch_id else ids


def current_user(request: Request, db: Session = Depends(db_session)):
    token = request.cookies.get("fx_session")
    if not token:
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    session = db.scalar(select(LoginSession).where(LoginSession.token_hash == digest))
    if not session or session.expires_at < datetime.now(timezone.utc).replace(tzinfo=None):
        return None
    user = db.get(User, session.user_id)
    if not user or not user.active:
        return None
    organization = db.get(Organization, user.organization_id)
    configured_admin = os.getenv("SUPERADMIN_EMAIL", "").strip().lower()
    if not organization or (not organization.active and user.email.lower() != configured_admin):
        return None
    return user


def require_user(user: User | None = Depends(current_user)):
    if not user:
        raise HTTPException(303, headers={"Location": "/login"})
    return user


LOGIN_ATTEMPTS = defaultdict(list)


def issue_security_token(db: Session, user_id: int, kind: str, hours: int = 1):
    raw = secrets.token_urlsafe(32)
    db.add(SecurityToken(user_id=user_id, kind=kind, token_hash=hashlib.sha256(raw.encode()).hexdigest(),
                         expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=hours)))
    db.commit()
    return raw


def consume_security_token(db: Session, raw: str, kind: str):
    token = db.scalar(select(SecurityToken).where(SecurityToken.token_hash == hashlib.sha256(raw.encode()).hexdigest(), SecurityToken.kind == kind, SecurityToken.used_at.is_(None)))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not token or token.expires_at < now:
        return None
    token.used_at = now
    db.commit()
    return db.get(User, token.user_id)


def csrf_value(request: Request):
    return request.cookies.get("fx_csrf") or secrets.token_urlsafe(24)


async def require_csrf(request: Request):
    cookie = request.cookies.get("fx_csrf", "")
    form = await request.form()
    supplied = form.get("_csrf", "") or request.headers.get("x-csrf-token", "")
    if not cookie or not supplied or not hmac.compare_digest(cookie, str(supplied)):
        raise HTTPException(403, "Security token expired. Refresh the page and try again.")


def rate_limit_login(request: Request, email: str):
    key = f"{request.client.host if request.client else unknown}:{email.lower()}"
    now = datetime.now(timezone.utc).timestamp()
    LOGIN_ATTEMPTS[key] = [stamp for stamp in LOGIN_ATTEMPTS[key] if now - stamp < 900]
    if len(LOGIN_ATTEMPTS[key]) >= 5:
        raise HTTPException(429, "Too many sign-in attempts. Try again in 15 minutes.")
    LOGIN_ATTEMPTS[key].append(now)


def send_email(to: str, subject: str, body: str):
    host = os.getenv("SMTP_HOST")
    if not host:
        return False
    message = EmailMessage(); message["To"] = to; message["From"] = os.getenv("SMTP_FROM", "noreply.local")
    message["Subject"] = subject; message.set_content(body)
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=10) as smtp:
        if os.getenv("SMTP_TLS", "true").lower() == "true": smtp.starttls()
        if os.getenv("SMTP_USER"): smtp.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD", ""))
        smtp.send_message(message)
    return True


def audit(db: Session, user: User | None, action: str, entity_type: str, entity_id, details=None, organization_id=None):
    org_id = organization_id or (user.organization_id if user else None)
    if org_id:
        db.add(AuditLog(organization_id=org_id, user_id=user.id if user else None, action=action, entity_type=entity_type, entity_id=str(entity_id), details=json.dumps(details, default=str) if details is not None else None))


def approved_reversal_ids(db: Session, organization_id: int):
    return set(db.scalars(select(ReversalRequest.deal_id).where(ReversalRequest.organization_id == organization_id, ReversalRequest.status == "APPROVED")))


def post_account_entry(db: Session, user: User, account_id: int, amount, entry_type: str, reference=None, deal_id=None, transfer_key=None):
    from services.ledger import post_account_entry as _post

    return _post(db, user, account_id, amount, entry_type, reference, deal_id, transfer_key)


def validate_import_row(data: dict):
    normalized = {str(key).strip().lower(): value for key, value in data.items() if key is not None}
    kind = str(normalized.get("kind") or "").upper().strip()
    currency = str(normalized.get("currency") or "").upper().strip()
    contact = str(normalized.get("contact_name") or normalized.get("person") or "").strip()
    amount = Decimal(str(normalized.get("foreign_amount") or normalized.get("amount") or 0))
    buy = Decimal(str(normalized.get("buy_rate") or 0)); sell = Decimal(str(normalized.get("sell_rate") or 0))
    paid = money(normalized.get("paid_amount") or 0)
    errors = []
    if kind not in {"BUY","SELL","MATCHED"}: errors.append("kind must be BUY, SELL or MATCHED")
    if len(currency) != 3: errors.append("currency must be a 3-letter code")
    if not contact: errors.append("contact_name is required")
    if amount <= 0: errors.append("foreign_amount must be positive")
    if kind == "BUY" and buy <= 0: errors.append("buy_rate is required for BUY")
    if kind == "SELL" and sell <= 0: errors.append("sell_rate is required for SELL")
    if kind == "MATCHED" and (buy <= 0 or sell <= 0): errors.append("both rates are required for MATCHED")
    rate = buy if kind == "BUY" else sell
    expected = money(amount * rate) if rate > 0 else Decimal("0")
    if paid < 0 or paid > expected: errors.append("paid_amount cannot exceed deal total")
    clean = {"kind":kind,"currency":currency,"contact_name":contact,"phone":str(normalized.get("phone") or "").strip() or None,"foreign_amount":str(amount),"buy_rate":str(buy),"sell_rate":str(sell),"paid_amount":str(paid),"notes":str(normalized.get("notes") or "").strip() or None}
    return clean, errors, expected


PLAN_LIMITS = {"TRIAL": {"branches": 2, "users": 5}, "STARTER": {"branches": 2, "users": 10}, "PRO": {"branches": 10, "users": 50}, "ENTERPRISE": {"branches": 9999, "users": 9999}}


def tenant_subscription(db: Session, organization_id: int):
    return db.scalar(select(Subscription).where(Subscription.organization_id == organization_id))


def plan_limit(db: Session, user: User, resource: str):
    sub = tenant_subscription(db, user.organization_id)
    return PLAN_LIMITS.get(sub.plan if sub else "TRIAL", PLAN_LIMITS["TRIAL"])[resource]


def is_platform_admin(user: User):
    configured = os.getenv("SUPERADMIN_EMAIL", "").strip().lower()
    return bool(configured and user.email.lower() == configured)


def seed(db: Session):
    if not db.scalar(select(Branch.id).limit(1)):
        db.add(Branch(name="Main Branch", code="MAIN"))
        db.commit()


def inventory(db: Session, branch_id: int | list[int] | None = None, organization_id: int | None = None):
    from services.inventory import inventory as _inventory

    return _inventory(db, branch_id, organization_id)


def average_cost(db: Session, branch_id: int, currency: str) -> Decimal:
    from services.inventory import average_cost as _average_cost

    return _average_cost(db, branch_id, currency)


def get_or_create_contact(db: Session, organization_id: int, name: str, phone: str | None = None):
    scoped = select(Contact).join(OrganizationContact, OrganizationContact.contact_id == Contact.id).where(OrganizationContact.organization_id == organization_id)
    contact = db.scalar(scoped.where(Contact.phone == phone)) if phone else None
    if not contact:
        contact = db.scalar(scoped.where(func.lower(Contact.name) == name.lower()))
    if not contact and phone:
        contact = db.scalar(select(Contact).where(Contact.phone == phone))
    if not contact:
        contact = Contact(name=name.strip(), phone=phone)
        db.add(contact); db.flush()
    if not db.get(OrganizationContact, (organization_id, contact.id)):
        db.add(OrganizationContact(organization_id=organization_id, contact_id=contact.id))
    return contact


def create_deal(db: Session, *, branch_id: int, contact_name: str, phone: str | None, kind: str,
                currency: str, foreign_amount, buy_rate=0, sell_rate=0, paid_amount=0,
                notes=None, source="APP", external_id=None, commit=True, account_id=None, user=None,
                use_rate_book: bool = True, rate_override_reason: str | None = None, enforce_till: bool | None = None):
    from services.deals import create_deal as _create_deal

    return _create_deal(
        db,
        branch_id=branch_id,
        contact_name=contact_name,
        phone=phone,
        kind=kind,
        currency=currency,
        foreign_amount=foreign_amount,
        buy_rate=buy_rate,
        sell_rate=sell_rate,
        paid_amount=paid_amount,
        notes=notes,
        source=source,
        external_id=external_id,
        commit=commit,
        account_id=account_id,
        user=user,
        use_rate_book=use_rate_book,
        rate_override_reason=rate_override_reason,
        enforce_till=enforce_till,
    )


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, user: User | None = Depends(current_user)):
    if user:
        return RedirectResponse("/app", 303)
    return render_page(request, "auth.html", {"mode": "login", "error": None})

@app.post("/login", dependencies=[Depends(require_csrf)])
def login(request: Request, email: str = Form(...), password: str = Form(...), remember: str = Form(""), db: Session = Depends(db_session)):
    rate_limit_login(request, email)
    user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    if not user or not user.active or not password_valid(password, user.password_hash):
        return render_page(request, "auth.html", {"mode": "login", "error": "Email or password is incorrect. Try again."}, status_code=400)
    token = secrets.token_urlsafe(32)
    keep = remember in {"1", "on", "true", "yes"}
    days = 14 if keep else 1
    db.add(LoginSession(user_id=user.id, token_hash=hashlib.sha256(token.encode()).hexdigest(), expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=days)))
    db.commit()
    response = RedirectResponse("/app", 303)
    cookie_kwargs = {"httponly": True, "samesite": "lax", "secure": os.getenv("COOKIE_SECURE", "false").lower() == "true"}
    if keep:
        cookie_kwargs["max_age"] = 1209600
    response.set_cookie("fx_session", token, **cookie_kwargs)
    return response

@app.get("/signup", response_class=HTMLResponse)
@app.get("/register", response_class=HTMLResponse)
def signup_page(request: Request, user: User | None = Depends(current_user)):
    if user:
        return RedirectResponse("/app", 303)
    return render_page(request, "auth.html", {"mode": "signup", "error": None})

@app.post("/signup", dependencies=[Depends(require_csrf)])
@app.post("/register", dependencies=[Depends(require_csrf)])
def signup(request: Request, business_name: str = Form(...), name: str = Form(...), email: str = Form(...), password: str = Form(...), db: Session = Depends(db_session)):
    try:
        if db.scalar(select(User.id).where(func.lower(User.email) == email.strip().lower())):
            raise ValueError("An account with this email already exists.")
        org = Organization(name=business_name.strip(), slug=slugify(business_name))
        db.add(org); db.flush()
        branch = Branch(name=f"{business_name.strip()} - Main", code=f"B{org.id}MAIN")
        db.add(branch); db.flush()
        db.add(OrganizationBranch(organization_id=org.id, branch_id=branch.id))
        db.add(FinancialAccount(organization_id=org.id, branch_id=branch.id, name="Main Till", account_type="TILL", currency=BASE_CURRENCY, balance=0, reconcile_enabled=True))
        db.add(Subscription(organization_id=org.id, plan="TRIAL", status="TRIALING", trial_ends_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=14)))
        user = User(organization_id=org.id, branch_id=None, name=name.strip(), email=email.strip().lower(), password_hash=password_hash(password), role="ADMIN")
        db.add(user); db.commit()
    except ValueError as exc:
        db.rollback()
        return render_page(request, "auth.html", {"mode": "signup", "error": str(exc)}, status_code=400)
    return login(request, email, password, "1", db)

@app.post("/logout", dependencies=[Depends(require_csrf)])
def logout(request: Request, db: Session = Depends(db_session)):
    token = request.cookies.get("fx_session")
    if token:
        session = db.scalar(select(LoginSession).where(LoginSession.token_hash == hashlib.sha256(token.encode()).hexdigest()))
        if session:
            db.delete(session); db.commit()
    response = RedirectResponse("/login", 303)
    response.delete_cookie("fx_session")
    return response


@app.get("/", response_class=HTMLResponse)
def landing(request: Request, user: User | None = Depends(current_user)):
    return render_page(request, "landing.html", {
        "user": user,
        "rates": LANDING_RATES,
        "year": datetime.now(timezone.utc).year,
    })


@app.get("/app", response_class=HTMLResponse)
def dashboard(request: Request, branch: int | None = None, db: Session = Depends(db_session), user: User = Depends(require_user)):
    allowed = branch_ids(db, user)
    if branch and branch not in allowed:
        raise HTTPException(403, "Branch access denied")
    selected = [branch] if branch else allowed
    all_deals = db.scalars(
        select(Deal)
        .where(Deal.branch_id.in_(selected), Deal.deal_status != "REVERSED")
        .order_by(Deal.created_at.desc(), Deal.id.desc())
    ).all()
    reversed_ids = approved_reversal_ids(db, user.organization_id)
    all_deals = [deal for deal in all_deals if deal.id not in reversed_ids]
    receivable = sum((d.due for d in all_deals if d.direction == "RECEIVABLE"), Decimal("0"))
    payable = sum((d.due for d in all_deals if d.direction == "PAYABLE"), Decimal("0"))
    profit = sum((Decimal(d.profit) for d in all_deals), Decimal("0"))
    return render_page(request, "index.html", {
        "deals": all_deals[:50], "open_count": sum(d.status != "PAID" for d in all_deals),
        "analytics": build_analytics(all_deals), "receipts": {r.deal_id: r for r in db.scalars(select(Receipt).where(Receipt.organization_id == user.organization_id))}, "branches": db.scalars(select(Branch).where(Branch.id.in_(allowed)).order_by(Branch.name)).all(),
        "user": user, "organization": db.get(Organization, user.organization_id),
        "contacts": db.scalars(select(Contact).join(OrganizationContact, OrganizationContact.contact_id == Contact.id).where(OrganizationContact.organization_id == user.organization_id).order_by(Contact.name)).all(),
        "stocks": inventory(db, selected), "selected_branch": branch, "base": BASE_CURRENCY,
        "receivable": receivable, "payable": payable, "profit": profit,
        "inbox": db.scalars(select(TenantInboxMessage).where(TenantInboxMessage.organization_id == user.organization_id).order_by(TenantInboxMessage.id.desc()).limit(50)).all(),
        "platform_admin": is_platform_admin(user),
        "accounts": db.scalars(select(FinancialAccount).where(FinancialAccount.organization_id == user.organization_id, FinancialAccount.active.is_(True)).order_by(FinancialAccount.name)).all(),
        "kyc_enabled": kyc_enabled(db, user),
        "nav_active": "dashboard",
    })


@app.post("/deals", dependencies=[Depends(require_csrf)])
def add_deal(branch_id: int = Form(...), contact_name: str = Form(...), phone: str = Form(""),
             kind: str = Form(...), currency: str = Form(...), foreign_amount: str = Form(...),
             buy_rate: str = Form("0"), sell_rate: str = Form("0"), paid_amount: str = Form("0"),
             notes: str = Form(""), account_id: str = Form(""), db: Session = Depends(db_session), user: User = Depends(require_user)):
    if user.role == "AUDITOR":
        raise HTTPException(403, "Read-only auditor account")
    if branch_id not in branch_ids(db, user):
        raise HTTPException(403, "Branch access denied")
    try:
        deal = create_deal(
            db,
            branch_id=branch_id,
            contact_name=contact_name,
            phone=phone or None,
            kind=kind,
            currency=currency,
            foreign_amount=foreign_amount,
            buy_rate=buy_rate,
            sell_rate=sell_rate,
            paid_amount=paid_amount,
            notes=notes,
            account_id=int(account_id) if account_id else None,
            user=user,
            use_rate_book=True,
            commit=False,
        )
        audit(db, user, "DEAL_CREATED", "DEAL", deal.id, {"kind": kind, "currency": currency, "amount": foreign_amount})
        db.commit()
    except (ValueError, ArithmeticError) as exc:
        db.rollback()
        raise HTTPException(400, str(exc))
    return RedirectResponse("/app", status_code=303)


@app.post("/deals/{deal_id}/payments", dependencies=[Depends(require_csrf)])
def add_payment(deal_id: int, amount: str = Form(...), method: str = Form("CASH"),
                reference: str = Form(""), account_id: str = Form(""), db: Session = Depends(db_session), user: User = Depends(require_user)):
    if user.role == "AUDITOR":
        raise HTTPException(403, "Read-only auditor account")
    try:
        from services.deals import record_payment

        record_payment(
            db,
            deal_id=deal_id,
            amount=amount,
            user=user,
            method=method,
            reference=reference or None,
            account_id=int(account_id) if account_id else None,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return RedirectResponse("/app", status_code=303)


@app.post("/branches", dependencies=[Depends(require_csrf)])
def add_branch(name: str = Form(...), code: str = Form(...), db: Session = Depends(db_session), user: User = Depends(require_user)):
    if user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(403, "Manager access required")
    if len(branch_ids(db, user)) >= plan_limit(db, user, "branches"):
        raise HTTPException(402, "Your plan branch limit has been reached")
    branch = Branch(name=name.strip(), code=f"{user.organization_id}-{code.strip().upper()}")
    db.add(branch)
    db.flush()
    db.add(OrganizationBranch(organization_id=user.organization_id, branch_id=branch.id))
    audit(db, user, "BRANCH_CREATED", "BRANCH", branch.id, {"name": name, "code": code})
    db.commit()
    return RedirectResponse("/app", status_code=303)


MESSAGE_PATTERN = re.compile(
    r"^(BUY|SELL|MATCHED)\s+([A-Z]{3})\s+([\d,.]+)\s+@\s*([\d.]+)"
    r"(?:\s+(?:SELL|TO)\s+([\d.]+))?\s+(?:FROM|TO)\s+(.+?)"
    r"(?:\s+PAID\s+([\d,.]+))?(?:\s+BRANCH\s+([A-Z0-9_-]+))?$", re.I)


def parse_whatsapp(body: str):
    match = MESSAGE_PATTERN.match(body.strip())
    if not match:
        raise ValueError("Use: BUY USD 1000 @ 4.25 FROM Ali PAID 2000 BRANCH MAIN")
    kind, currency, amount, first_rate, second_rate, name, paid, branch = match.groups()
    kind = kind.upper()
    if kind == "BUY":
        buy_rate, sell_rate = first_rate, 0
    elif kind == "SELL":
        buy_rate, sell_rate = 0, first_rate
    else:
        if not second_rate:
            raise ValueError("MATCHED needs buy and sell rates: MATCHED USD 1000 @ 4.20 SELL 4.25 TO Ali")
        buy_rate, sell_rate = first_rate, second_rate
    return dict(kind=kind, currency=currency, foreign_amount=amount.replace(",", ""),
                buy_rate=buy_rate, sell_rate=sell_rate, contact_name=name.strip(),
                paid_amount=(paid or "0").replace(",", ""), branch_code=(branch or "MAIN").upper())


@app.get("/imports", response_class=HTMLResponse)
def imports_page(request: Request, batch: int | None=None, db: Session=Depends(db_session), user: User=Depends(require_user)):
    batches=db.scalars(select(ImportBatch).where(ImportBatch.organization_id==user.organization_id).order_by(ImportBatch.id.desc())).all(); selected=None; rows=[]
    if batch:
        selected=db.scalar(select(ImportBatch).where(ImportBatch.id==batch,ImportBatch.organization_id==user.organization_id))
        if selected: rows=db.scalars(select(ImportRow).where(ImportRow.batch_id==selected.id).order_by(ImportRow.row_number)).all()
    branches=db.scalars(select(Branch).where(Branch.id.in_(branch_ids(db,user))).order_by(Branch.name)).all()
    return render_page(request,"imports.html",{"user":user,"batches":batches,"selected":selected,"rows":rows,"branches":branches})

@app.get("/imports/template")
def import_template(user: User=Depends(require_user)):
    from openpyxl import Workbook
    wb=Workbook(); ws=wb.active; ws.title="Deals"; ws.append(["kind","currency","foreign_amount","buy_rate","sell_rate","contact_name","phone","paid_amount","notes"]); ws.append(["BUY","USD",1000,4.2,0,"Sample Supplier","",2000,"Opening import"]); ws.append(["SELL","USD",500,0,4.3,"Sample Customer","",2150,"Fully paid"]); stream=BytesIO(); wb.save(stream); stream.seek(0)
    return StreamingResponse(stream,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",headers={"Content-Disposition":"attachment; filename=fx-ledger-import-template.xlsx"})

@app.post("/imports/preview", dependencies=[Depends(require_csrf)])
async def preview_import(branch_id:int=Form(...), file:UploadFile=File(...), db:Session=Depends(db_session), user:User=Depends(require_user)):
    if user.role not in {"ADMIN","MANAGER"}: raise HTTPException(403,"Manager access required")
    if branch_id not in branch_ids(db,user): raise HTTPException(403,"Branch access denied")
    if not (file.filename or "").lower().endswith(".xlsx"): raise HTTPException(400,"Only .xlsx files are supported")
    from openpyxl import load_workbook
    try: wb=load_workbook(BytesIO(await file.read()),read_only=True,data_only=True); ws=wb.active; iterator=ws.iter_rows(values_only=True); headers=next(iterator)
    except Exception as exc: raise HTTPException(400,f"Invalid Excel workbook: {exc}")
    batch=ImportBatch(organization_id=user.organization_id,branch_id=branch_id,filename=(file.filename or "import.xlsx")[:200],created_by=user.id); db.add(batch); db.flush(); expected=Decimal("0"); total=valid=errors=0
    for number,values in enumerate(iterator,start=2):
        if not any(value is not None and str(value).strip() for value in values): continue
        total+=1
        try: clean,problems,row_total=validate_import_row(dict(zip(headers,values)))
        except Exception as exc: clean={str(k):v for k,v in zip(headers,values)}; problems=[str(exc)]; row_total=Decimal("0")
        status="ERROR" if problems else "VALID"; errors+=bool(problems); valid+=not problems; expected+=row_total if not problems else Decimal("0")
        db.add(ImportRow(batch_id=batch.id,row_number=number,status=status,raw_data=json.dumps(clean,default=str),error="; ".join(problems) or None))
    batch.total_rows=total; batch.valid_rows=valid; batch.error_rows=errors; batch.expected_local_total=money(expected); audit(db,user,"IMPORT_PREVIEW","IMPORT",batch.id,{"rows":total,"valid":valid,"errors":errors}); db.commit(); return RedirectResponse(f"/imports?batch={batch.id}",303)

@app.post("/imports/{batch_id}/commit", dependencies=[Depends(require_csrf)])
def commit_import(batch_id:int, db:Session=Depends(db_session), user:User=Depends(require_user)):
    if user.role not in {"ADMIN","MANAGER"}: raise HTTPException(403,"Manager access required")
    batch=db.scalar(select(ImportBatch).where(ImportBatch.id==batch_id,ImportBatch.organization_id==user.organization_id))
    if not batch or batch.status!="PREVIEW": raise HTTPException(409,"Import cannot be committed")
    if batch.error_rows: raise HTTPException(409,"Fix validation errors before committing")
    rows=db.scalars(select(ImportRow).where(ImportRow.batch_id==batch.id,ImportRow.status=="VALID").order_by(ImportRow.row_number)).all(); imported=Decimal("0")
    try:
        for row in rows:
            data=json.loads(row.raw_data); deal=create_deal(db,branch_id=batch.branch_id,source="EXCEL",external_id=f"import-{batch.id}-{row.row_number}",commit=False,use_rate_book=False,enforce_till=False,**data); row.deal_id=deal.id; row.status="IMPORTED"; imported+=Decimal(deal.local_total)
        batch.status="COMMITTED"; batch.imported_local_total=money(imported); batch.committed_at=datetime.now(timezone.utc); audit(db,user,"IMPORT_COMMITTED","IMPORT",batch.id,{"rows":len(rows),"expected":str(batch.expected_local_total),"imported":str(imported)}); db.commit()
    except Exception as exc: db.rollback(); raise HTTPException(400,f"Import rolled back: {exc}")
    return RedirectResponse(f"/imports?batch={batch.id}",303)


@app.get("/finance", response_class=HTMLResponse)
def finance_page(request: Request, db: Session = Depends(db_session), user: User = Depends(require_user)):
    allowed=branch_ids(db,user)
    accounts=db.scalars(select(FinancialAccount).where(FinancialAccount.organization_id==user.organization_id, FinancialAccount.active.is_(True)).order_by(FinancialAccount.name)).all()
    entries=db.scalars(select(AccountEntry).where(AccountEntry.organization_id==user.organization_id).order_by(AccountEntry.id.desc()).limit(200)).all()
    closes=db.scalars(select(DailyClose).where(DailyClose.organization_id==user.organization_id).order_by(DailyClose.id.desc()).limit(60)).all()
    branches=db.scalars(select(Branch).where(Branch.id.in_(allowed)).order_by(Branch.name)).all()
    return render_page(request,"finance.html",{"user":user,"accounts":accounts,"entries":entries,"closes":closes,"branches":branches,"base":BASE_CURRENCY})

@app.post("/finance/accounts", dependencies=[Depends(require_csrf)])
def create_account(name: str=Form(...), account_type: str=Form(...), currency: str=Form(...), branch_id: str=Form(""), db: Session=Depends(db_session), user: User=Depends(require_user)):
    if user.role not in {"ADMIN","MANAGER"}: raise HTTPException(403,"Manager access required")
    bid=int(branch_id) if branch_id else None
    if bid and bid not in branch_ids(db,user): raise HTTPException(403,"Branch access denied")
    if account_type.upper() not in {"CASH","TILL","VAULT","BANK","EWALLET"}: raise HTTPException(400,"Invalid account type")
    account_type = "TILL" if account_type.upper() == "CASH" else account_type.upper()
    account=FinancialAccount(organization_id=user.organization_id,branch_id=bid,name=name.strip(),account_type=account_type,currency=currency.upper(),balance=0,reconcile_enabled=True); db.add(account); db.flush(); audit(db,user,"ACCOUNT_CREATED","ACCOUNT",account.id,{"type":account_type}); db.commit(); return RedirectResponse("/finance",303)

@app.post("/finance/entries", dependencies=[Depends(require_csrf)])
def create_entry(account_id:int=Form(...), entry_type:str=Form(...), amount:str=Form(...), reference:str=Form(""), db:Session=Depends(db_session), user:User=Depends(require_user)):
    if user.role=="AUDITOR": raise HTTPException(403,"Read-only auditor account")
    if entry_type not in {"DEPOSIT","WITHDRAWAL","EXPENSE","ADJUSTMENT"}: raise HTTPException(400,"Invalid entry type")
    value=money(amount)
    if value<=0: raise HTTPException(400,"Amount must be positive")
    signed=value if entry_type in {"DEPOSIT","ADJUSTMENT"} else -value
    try: post_account_entry(db,user,account_id,signed,entry_type,reference or None); db.commit()
    except ValueError as exc: db.rollback(); raise HTTPException(400,str(exc))
    return RedirectResponse("/finance",303)

@app.post("/finance/transfers", dependencies=[Depends(require_csrf)])
def transfer_funds(from_account:int=Form(...), to_account:int=Form(...), amount:str=Form(...), reference:str=Form(""), db:Session=Depends(db_session), user:User=Depends(require_user)):
    if user.role=="AUDITOR": raise HTTPException(403,"Read-only auditor account")
    source,target=db.get(FinancialAccount,from_account),db.get(FinancialAccount,to_account); value=money(amount)
    if not source or not target or source.organization_id!=user.organization_id or target.organization_id!=user.organization_id or source.currency!=target.currency or source.id==target.id: raise HTTPException(400,"Invalid transfer accounts")
    if value<=0 or money(source.balance)<value: raise HTTPException(400,"Insufficient balance")
    key=secrets.token_hex(12); post_account_entry(db,user,source.id,-value,"TRANSFER_OUT",reference or None,transfer_key=key); post_account_entry(db,user,target.id,value,"TRANSFER_IN",reference or None,transfer_key=key); audit(db,user,"TRANSFER","ACCOUNT",source.id,{"to":target.id,"amount":str(value)}); db.commit(); return RedirectResponse("/finance",303)

@app.post("/finance/close", dependencies=[Depends(require_csrf)])
def close_account(account_id:int=Form(...), actual_balance:str=Form(...), notes:str=Form(""), db:Session=Depends(db_session), user:User=Depends(require_user)):
    if user.role not in {"ADMIN","MANAGER"}: raise HTTPException(403,"Manager access required")
    account=db.get(FinancialAccount,account_id)
    if not account or account.organization_id!=user.organization_id: raise HTTPException(404,"Account not found")
    today=date.today()
    if db.scalar(select(DailyClose.id).where(DailyClose.account_id==account_id,DailyClose.close_date==today)): raise HTTPException(409,"Account already closed today")
    actual=money(actual_balance); expected=money(account.balance); close=DailyClose(organization_id=user.organization_id,account_id=account.id,close_date=today,expected_balance=expected,actual_balance=actual,variance=actual-expected,notes=notes or None,closed_by=user.id); db.add(close); db.flush(); audit(db,user,"DAILY_CLOSE","ACCOUNT",account.id,{"expected":str(expected),"actual":str(actual),"variance":str(actual-expected)}); db.commit(); return RedirectResponse("/finance",303)


@app.get("/compliance", response_class=HTMLResponse)
def compliance_page(request: Request, db: Session = Depends(db_session), user: User = Depends(require_user)):
    contacts = db.scalars(select(Contact).join(OrganizationContact, OrganizationContact.contact_id == Contact.id).where(OrganizationContact.organization_id == user.organization_id).order_by(Contact.name)).all()
    profiles = db.scalars(select(KYCProfile).where(KYCProfile.organization_id == user.organization_id)).all()
    reversals = db.scalars(select(ReversalRequest).where(ReversalRequest.organization_id == user.organization_id).order_by(ReversalRequest.id.desc())).all()
    logs = db.scalars(select(AuditLog).where(AuditLog.organization_id == user.organization_id).order_by(AuditLog.id.desc()).limit(200)).all()
    return render_page(request, "compliance.html", {"user": user, "contacts": contacts, "kyc": {p.contact_id:p for p in profiles}, "reversals": reversals, "logs": logs, "kyc_enabled": kyc_enabled(db, user)})

@app.post("/compliance/kyc", dependencies=[Depends(require_csrf)])
def save_kyc(contact_id: int = Form(...), id_type: str = Form(""), id_number: str = Form(""), nationality: str = Form(""), risk_level: str = Form("STANDARD"), status: str = Form("PENDING"), db: Session = Depends(db_session), user: User = Depends(require_user)):
    if user.role not in {"ADMIN","MANAGER"}: raise HTTPException(403, "Manager access required")
    if not kyc_enabled(db, user): raise HTTPException(403, "KYC is optional and currently turned off for this shop")
    if not db.get(OrganizationContact, (user.organization_id, contact_id)): raise HTTPException(404, "Contact not found")
    profile = db.scalar(select(KYCProfile).where(KYCProfile.organization_id == user.organization_id, KYCProfile.contact_id == contact_id))
    if not profile: profile = KYCProfile(organization_id=user.organization_id, contact_id=contact_id, updated_by=user.id); db.add(profile)
    profile.id_type=id_type or None; profile.id_number=id_number or None; profile.nationality=nationality or None; profile.risk_level=risk_level; profile.status=status; profile.updated_by=user.id
    audit(db,user,"KYC_UPDATED","CONTACT",contact_id,{"risk":risk_level,"status":status}); db.commit(); return RedirectResponse("/compliance",303)

@app.post("/deals/{deal_id}/reversal", dependencies=[Depends(require_csrf)])
def request_reversal(deal_id: int, reason: str = Form(...), db: Session = Depends(db_session), user: User = Depends(require_user)):
    if user.role == "AUDITOR": raise HTTPException(403,"Read-only auditor account")
    deal=db.get(Deal,deal_id)
    if not deal or deal.branch_id not in branch_ids(db,user): raise HTTPException(404,"Deal not found")
    if db.scalar(select(ReversalRequest.id).where(ReversalRequest.deal_id==deal_id)): raise HTTPException(409,"Reversal already requested")
    item=ReversalRequest(organization_id=user.organization_id,deal_id=deal_id,requested_by=user.id,reason=reason.strip()); db.add(item); db.flush(); audit(db,user,"REVERSAL_REQUESTED","DEAL",deal_id,{"reason":reason}); db.commit(); return RedirectResponse("/compliance",303)

@app.post("/reversals/{request_id}/approve", dependencies=[Depends(require_csrf)])
def approve_reversal_route(request_id: int, db: Session = Depends(db_session), user: User = Depends(require_user)):
    try:
        from services.deals import approve_reversal

        approve_reversal(db, request_id=request_id, user=user)
    except ValueError as exc:
        msg = str(exc)
        code = 403 if "Manager" in msg else (409 if "already" in msg or "different" in msg else 404)
        raise HTTPException(code, msg) from exc
    return RedirectResponse("/compliance", 303)


@app.get("/account", response_class=HTMLResponse)
def account_page(request: Request, db: Session = Depends(db_session), user: User = Depends(require_user)):
    verified = db.get(UserVerification, user.id) is not None
    return render_page(request, "account.html", {"user": user, "verified": verified, "message": None, "action_url": None, "kyc_enabled": kyc_enabled(db, user)})

@app.post("/account/kyc", dependencies=[Depends(require_csrf)])
def toggle_kyc(enabled: str = Form("off"), db: Session = Depends(db_session), user: User = Depends(require_user)):
    if user.role != "ADMIN":
        raise HTTPException(403, "Administrator access required")
    org = db.get(Organization, user.organization_id)
    org.kyc_enabled = enabled.lower() in {"on", "true", "1", "yes"}
    audit(db, user, "KYC_SETTING", "ORGANIZATION", org.id, {"kyc_enabled": org.kyc_enabled})
    db.commit()
    return RedirectResponse("/account", 303)

@app.post("/account/password", dependencies=[Depends(require_csrf)])
def change_password(request: Request, current_password: str = Form(...), new_password: str = Form(...), db: Session = Depends(db_session), user: User = Depends(require_user)):
    if not password_valid(current_password, user.password_hash):
        return render_page(request, "account.html", {"user": user, "verified": db.get(UserVerification, user.id) is not None, "message": "Current password is incorrect.", "action_url": None, "kyc_enabled": kyc_enabled(db, user)}, 400)
    user.password_hash = password_hash(new_password)
    db.query(LoginSession).filter(LoginSession.user_id == user.id).delete()
    db.commit()
    response = RedirectResponse("/login", 303); response.delete_cookie("fx_session"); return response

@app.post("/account/send-verification", dependencies=[Depends(require_csrf)])
def send_verification(request: Request, db: Session = Depends(db_session), user: User = Depends(require_user)):
    raw = issue_security_token(db, user.id, "VERIFY", 24)
    url = str(request.base_url).rstrip("/") + f"/verify-email?token={raw}"
    sent = send_email(user.email, "Verify your FX Ledger email", f"Verify your account: {url}")
    return render_page(request, "account.html", {"user": user, "verified": False, "message": "Verification email sent." if sent else "SMTP is not configured; use this development link.", "action_url": None if sent else url, "kyc_enabled": kyc_enabled(db, user)})

@app.get("/verify-email")
def verify_email(token: str, db: Session = Depends(db_session)):
    user = consume_security_token(db, token, "VERIFY")
    if not user: raise HTTPException(400, "Verification link is invalid or expired")
    if not db.get(UserVerification, user.id): db.add(UserVerification(user_id=user.id)); db.commit()
    return RedirectResponse("/account", 303)

@app.get("/forgot-password", response_class=HTMLResponse)
def forgot_page(request: Request):
    return render_page(request, "recover.html", {"title": "Forgot password", "action": "/forgot-password", "button": "Send reset link", "token": None, "message": None, "action_url": None})

@app.post("/forgot-password", dependencies=[Depends(require_csrf)])
def forgot_password(request: Request, email: str = Form(...), db: Session = Depends(db_session)):
    user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    url = None
    if user:
        raw = issue_security_token(db, user.id, "RESET", 1); url = str(request.base_url).rstrip("/") + f"/reset-password?token={raw}"
        sent = send_email(user.email, "Reset your FX Ledger password", f"Reset your password: {url}")
        if sent: url = None
    return render_page(request, "recover.html", {"title": "Check your email", "action": "/forgot-password", "button": "Send again", "token": None, "message": "If that account exists, a reset link has been created.", "action_url": url})

@app.get("/reset-password", response_class=HTMLResponse)
def reset_page(request: Request, token: str):
    return render_page(request, "recover.html", {"title": "Choose a new password", "action": "/reset-password", "button": "Reset password", "token": token, "message": None, "action_url": None})

@app.post("/reset-password", dependencies=[Depends(require_csrf)])
def reset_password(token: str = Form(...), password: str = Form(...), db: Session = Depends(db_session)):
    user = consume_security_token(db, token, "RESET")
    if not user: raise HTTPException(400, "Reset link is invalid or expired")
    user.password_hash = password_hash(password); db.query(LoginSession).filter(LoginSession.user_id == user.id).delete(); db.commit()
    return RedirectResponse("/login", 303)


@app.get("/receipts/{deal_id}")
def receipt_for_deal(deal_id: int, db: Session = Depends(db_session), user: User = Depends(require_user)):
    deal = db.get(Deal, deal_id)
    if not deal or deal.branch_id not in branch_ids(db, user):
        raise HTTPException(404, "Receipt not found")
    receipt = db.scalar(select(Receipt).where(Receipt.deal_id == deal_id, Receipt.organization_id == user.organization_id))
    if not receipt:
        raise HTTPException(404, "Receipt not found")
    return RedirectResponse(f"/r/{receipt.public_token}", 303)


@app.get("/r/{token}", response_class=HTMLResponse)
def public_receipt(token: str, request: Request, db: Session = Depends(db_session)):
    receipt = db.scalar(select(Receipt).where(Receipt.public_token == token))
    if not receipt:
        raise HTTPException(404, "Receipt not found")
    deal = db.get(Deal, receipt.deal_id)
    return render_page(request, "receipt.html", {"receipt": receipt, "deal": deal,
        "organization": db.get(Organization, receipt.organization_id), "base": BASE_CURRENCY})


@app.get("/team", response_class=HTMLResponse)
def team_page(request: Request, db: Session = Depends(db_session), user: User = Depends(require_user)):
    if user.role not in {"ADMIN", "MANAGER"}:
        raise HTTPException(403, "Manager access required")
    users = db.scalars(select(User).where(User.organization_id == user.organization_id).order_by(User.name)).all()
    branches = db.scalars(select(Branch).where(Branch.id.in_(branch_ids(db, user))).order_by(Branch.name)).all()
    return render_page(request, "team.html", {"user": user, "users": users, "branches": branches})


@app.post("/team", dependencies=[Depends(require_csrf)])
def add_team_member(name: str = Form(...), email: str = Form(...), password: str = Form(...), role: str = Form(...), branch_id: str = Form(""), db: Session = Depends(db_session), user: User = Depends(require_user)):
    if user.role != "ADMIN" or role not in {"ADMIN", "MANAGER", "CASHIER", "AUDITOR"}:
        raise HTTPException(403, "Administrator access required")
    if db.scalar(select(func.count(User.id)).where(User.organization_id == user.organization_id)) >= plan_limit(db, user, "users"):
        raise HTTPException(402, "Your plan user limit has been reached")
    selected_branch = int(branch_id) if branch_id else None
    if selected_branch and selected_branch not in branch_ids(db, user):
        raise HTTPException(403, "Branch access denied")
    member = User(organization_id=user.organization_id, branch_id=selected_branch, name=name.strip(), email=email.strip().lower(), password_hash=password_hash(password), role=role)
    db.add(member); db.flush(); audit(db, user, "USER_CREATED", "USER", member.id, {"role": role, "branch_id": selected_branch}); db.commit()
    return RedirectResponse("/team", 303)


@app.get("/webhooks/whatsapp")
def verify_whatsapp(request: Request):
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and hmac.compare_digest(
            params.get("hub.verify_token", ""), os.getenv("WHATSAPP_VERIFY_TOKEN", "change-me")):
        return PlainTextResponse(params.get("hub.challenge", ""))
    raise HTTPException(403, "Invalid verify token")


@app.post("/webhooks/whatsapp-legacy")
async def whatsapp_webhook_legacy():
    """Disabled — use tenant-scoped POST /webhooks/whatsapp only."""
    raise HTTPException(410, "Legacy WhatsApp webhook removed. Configure Meta to POST /webhooks/whatsapp")


@app.get("/health")
def health():
    return {"status": "ok"}



@app.get("/billing", response_class=HTMLResponse)
def billing_page(request: Request, db: Session = Depends(db_session), user: User = Depends(require_user)):
    subscription=tenant_subscription(db,user.organization_id)
    if not subscription:
        subscription=Subscription(organization_id=user.organization_id,plan="TRIAL",status="TRIALING",trial_ends_at=datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(days=14)); db.add(subscription); db.commit()
    return render_page(request,"billing.html",{"user":user,"subscription":subscription,"limits":PLAN_LIMITS.get(subscription.plan,PLAN_LIMITS["TRIAL"]),"PLAN_LIMITS":PLAN_LIMITS,"branch_count":len(branch_ids(db,user)),"user_count":db.scalar(select(func.count(User.id)).where(User.organization_id==user.organization_id)),"stripe_ready":bool(os.getenv("STRIPE_SECRET_KEY") and os.getenv("STRIPE_WEBHOOK_SECRET"))})

@app.post("/billing/checkout", dependencies=[Depends(require_csrf)])
def billing_checkout(request:Request,plan:str=Form(...),user:User=Depends(require_user)):
    if user.role!="ADMIN": raise HTTPException(403,"Administrator access required")
    plan=plan.upper()
    if plan not in {"STARTER","PRO","ENTERPRISE"}: raise HTTPException(400,"Invalid plan")
    secret,price=os.getenv("STRIPE_SECRET_KEY",""),os.getenv(f"STRIPE_PRICE_{plan}","")
    if not secret or not price: raise HTTPException(503,"Stripe billing is not configured")
    base=str(request.base_url).rstrip("/"); fields=[("mode","subscription"),("line_items[0][price]",price),("line_items[0][quantity]","1"),("success_url",f"{base}/billing?success=1"),("cancel_url",f"{base}/billing?cancelled=1"),("client_reference_id",str(user.organization_id)),("customer_email",user.email),("metadata[organization_id]",str(user.organization_id)),("metadata[plan]",plan),("subscription_data[metadata][organization_id]",str(user.organization_id)),("subscription_data[metadata][plan]",plan)]
    try:
        response=httpx.post("https://api.stripe.com/v1/checkout/sessions",auth=(secret,""),data=fields,timeout=20); response.raise_for_status(); return RedirectResponse(response.json()["url"],303)
    except (httpx.HTTPError,KeyError) as exc: raise HTTPException(502,f"Unable to start billing checkout: {exc}")

def stripe_signature_valid(raw:bytes,signature:str,secret:str):
    values={}
    for part in signature.split(","):
        if "=" in part: key,value=part.split("=",1); values.setdefault(key,[]).append(value)
    try: timestamp=int(values.get("t",["0"])[0])
    except ValueError: return False
    if abs(datetime.now(timezone.utc).timestamp()-timestamp)>300: return False
    expected=hmac.new(secret.encode(),str(timestamp).encode()+b"."+raw,hashlib.sha256).hexdigest(); return any(hmac.compare_digest(expected,item) for item in values.get("v1",[]))

@app.post("/webhooks/stripe")
async def stripe_webhook(request:Request,db:Session=Depends(db_session)):
    raw=await request.body(); secret=os.getenv("STRIPE_WEBHOOK_SECRET","")
    if not secret or not stripe_signature_valid(raw,request.headers.get("stripe-signature",""),secret): raise HTTPException(401,"Invalid Stripe signature")
    event=json.loads(raw or b"{}"); event_id,event_type=str(event.get("id","")),str(event.get("type",""))
    if not event_id: raise HTTPException(400,"Missing event ID")
    if db.scalar(select(BillingEvent.id).where(BillingEvent.provider_event_id==event_id)): return {"received":True,"duplicate":True}
    obj=event.get("data",{}).get("object",{})
    if event_type=="checkout.session.completed":
        metadata=obj.get("metadata") or {}; subscription=tenant_subscription(db,int(obj.get("client_reference_id") or metadata.get("organization_id") or 0))
        if subscription: subscription.plan=str(metadata.get("plan") or subscription.plan).upper(); subscription.status="ACTIVE"; subscription.provider="STRIPE"; subscription.provider_customer_id=obj.get("customer"); subscription.provider_subscription_id=obj.get("subscription")
    elif event_type.startswith("customer.subscription."):
        subscription=db.scalar(select(Subscription).where(Subscription.provider_subscription_id==obj.get("id")))
        if subscription:
            statuses={"trialing":"TRIALING","active":"ACTIVE","past_due":"PAST_DUE","unpaid":"PAST_DUE","canceled":"CANCELED","incomplete":"INCOMPLETE"}; subscription.status="CANCELED" if event_type.endswith(".deleted") else statuses.get(obj.get("status"),str(obj.get("status","UNKNOWN")).upper()); metadata=obj.get("metadata") or {}
            if metadata.get("plan") in PLAN_LIMITS: subscription.plan=metadata["plan"]
            if obj.get("current_period_end"): subscription.current_period_end=datetime.fromtimestamp(obj["current_period_end"],timezone.utc).replace(tzinfo=None)
    elif event_type=="invoice.payment_failed":
        subscription=db.scalar(select(Subscription).where(Subscription.provider_subscription_id==obj.get("subscription")))
        if subscription: subscription.status="PAST_DUE"
    db.add(BillingEvent(provider_event_id=event_id,event_type=event_type,payload=raw.decode())); db.commit(); return {"received":True}

@app.get("/platform", response_class=HTMLResponse)
def platform_page(request:Request,db:Session=Depends(db_session),user:User=Depends(require_user)):
    if not is_platform_admin(user): raise HTTPException(403,"Platform administrator access required")
    organizations=db.scalars(select(Organization).order_by(Organization.created_at.desc())).all(); subscriptions={s.organization_id:s for s in db.scalars(select(Subscription))}; return render_page(request,"platform.html",{"user":user,"organizations":organizations,"subscriptions":subscriptions,"total_users":db.scalar(select(func.count(User.id))),"total_deals":db.scalar(select(func.count(Deal.id)))})

@app.post("/platform/organizations/{organization_id}/toggle", dependencies=[Depends(require_csrf)])
def toggle_organization(organization_id:int,db:Session=Depends(db_session),user:User=Depends(require_user)):
    if not is_platform_admin(user): raise HTTPException(403,"Platform administrator access required")
    organization=db.get(Organization,organization_id)
    if not organization: raise HTTPException(404,"Organization not found")
    if organization.id==user.organization_id: raise HTTPException(409,"The platform administrator tenant cannot be suspended")
    organization.active=not organization.active; audit(db,user,"TENANT_STATUS_CHANGED","ORGANIZATION",organization.id,{"active":organization.active},organization_id=organization.id); db.commit(); return RedirectResponse("/platform",303)


def token_cipher():
    key=os.getenv("APP_ENCRYPTION_KEY","")
    if not key: raise ValueError("APP_ENCRYPTION_KEY is required")
    try: return Fernet(key.encode())
    except ValueError: raise ValueError("APP_ENCRYPTION_KEY must be a Fernet key")

@app.get("/integrations/whatsapp",response_class=HTMLResponse)
def whatsapp_settings(request:Request,db:Session=Depends(db_session),user:User=Depends(require_user)):
    if user.role not in {"ADMIN","MANAGER"}: raise HTTPException(403,"Manager access required")
    branches=db.scalars(select(Branch).where(Branch.id.in_(branch_ids(db,user)))).all(); connections=db.scalars(select(WhatsAppConnection).where(WhatsAppConnection.organization_id==user.organization_id)).all(); inbox=db.scalars(select(TenantInboxMessage).where(TenantInboxMessage.organization_id==user.organization_id).order_by(TenantInboxMessage.id.desc()).limit(100)).all(); return render_page(request,"integrations.html",{"user":user,"branches":branches,"connections":connections,"inbox":inbox})

@app.post("/integrations/whatsapp",dependencies=[Depends(require_csrf)])
def save_whatsapp_connection(branch_id:int=Form(...),phone_number_id:str=Form(...),business_phone:str=Form(""),access_token:str=Form(...),db:Session=Depends(db_session),user:User=Depends(require_user)):
    if user.role!="ADMIN" or branch_id not in branch_ids(db,user): raise HTTPException(403,"Administrator and branch access required")
    try: encrypted=token_cipher().encrypt(access_token.strip().encode()).decode()
    except ValueError as exc: raise HTTPException(503,str(exc))
    connection=db.scalar(select(WhatsAppConnection).where(WhatsAppConnection.phone_number_id==phone_number_id.strip()))
    if connection and connection.organization_id!=user.organization_id: raise HTTPException(409,"Number belongs to another tenant")
    if not connection: connection=WhatsAppConnection(organization_id=user.organization_id,branch_id=branch_id,phone_number_id=phone_number_id.strip(),business_phone=business_phone.strip() or None,access_token_encrypted=encrypted); db.add(connection)
    else: connection.branch_id=branch_id; connection.business_phone=business_phone.strip() or None; connection.access_token_encrypted=encrypted; connection.active=True
    audit(db,user,"WHATSAPP_CONNECTED","INTEGRATION",phone_number_id,{"branch_id":branch_id}); db.commit(); return RedirectResponse("/integrations/whatsapp",303)

@app.post("/webhooks/whatsapp")
async def tenant_whatsapp_webhook(request:Request,db:Session=Depends(db_session)):
    raw=await request.body(); secret=os.getenv("WHATSAPP_APP_SECRET","")
    if secret and not hmac.compare_digest("sha256="+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest(),request.headers.get("x-hub-signature-256","")): raise HTTPException(401,"Invalid signature")
    for entry in json.loads(raw or b"{}").get("entry",[]):
        for change in entry.get("changes",[]):
            value=change.get("value",{}); pid=str((value.get("metadata") or {}).get("phone_number_id","")); connection=db.scalar(select(WhatsAppConnection).where(WhatsAppConnection.phone_number_id==pid,WhatsAppConnection.active.is_(True)))
            if not connection: continue
            for message in value.get("messages",[]):
                if message.get("type")!="text" or db.scalar(select(TenantInboxMessage.id).where(TenantInboxMessage.message_id==message.get("id"))): continue
                mid,phone,body=message.get("id",""),message.get("from",""),message.get("text",{}).get("body",""); inbox=TenantInboxMessage(organization_id=connection.organization_id,branch_id=connection.branch_id,message_id=mid,phone=phone,body=body); db.add(inbox)
                try: data=parse_whatsapp(body); data.pop("branch_code"); create_deal(db,branch_id=connection.branch_id,phone=phone,source="WHATSAPP",external_id=mid,notes=f"WhatsApp: {body}",commit=False,use_rate_book=True,enforce_till=False,**data); inbox.status="IMPORTED"
                except Exception as exc: inbox.status="NEEDS_REVIEW"; inbox.error=str(exc)
                db.commit()
    return {"status":"ok"}

@app.post("/receipts/{deal_id}/send",dependencies=[Depends(require_csrf)])
def send_receipt(deal_id:int,request:Request,channel:str=Form(...),destination:str=Form(...),db:Session=Depends(db_session),user:User=Depends(require_user)):
    deal=db.get(Deal,deal_id); receipt=db.scalar(select(Receipt).where(Receipt.deal_id==deal_id,Receipt.organization_id==user.organization_id))
    if not deal or deal.branch_id not in branch_ids(db,user) or not receipt: raise HTTPException(404,"Receipt not found")
    url=str(request.base_url).rstrip("/")+f"/r/{receipt.public_token}"; delivery=ReceiptDelivery(organization_id=user.organization_id,receipt_id=receipt.id,channel=channel.upper(),destination=destination.strip(),status="PENDING",sent_by=user.id); db.add(delivery)
    try:
        if channel.upper()=="EMAIL":
            if not send_email(destination.strip(),f"Receipt {receipt.receipt_number}",f"Your receipt: {url}"): raise ValueError("SMTP is not configured")
        elif channel.upper()=="WHATSAPP":
            connection=db.scalar(select(WhatsAppConnection).where(WhatsAppConnection.organization_id==user.organization_id,WhatsAppConnection.branch_id==deal.branch_id,WhatsAppConnection.active.is_(True)))
            if not connection: raise ValueError("No WhatsApp number for this branch")
            token=token_cipher().decrypt(connection.access_token_encrypted.encode()).decode(); response=httpx.post(f"https://graph.facebook.com/{os.getenv("WHATSAPP_GRAPH_VERSION","v23.0")}/{connection.phone_number_id}/messages",headers={"Authorization":f"Bearer {token}"},json={"messaging_product":"whatsapp","to":destination.strip(),"type":"text","text":{"body":f"Receipt {receipt.receipt_number}: {url}"}},timeout=20); response.raise_for_status(); delivery.provider_reference=response.json().get("messages",[{}])[0].get("id")
        else: raise ValueError("Channel must be EMAIL or WHATSAPP")
        delivery.status="SENT"
    except Exception as exc: delivery.status="FAILED"; delivery.error=str(exc); db.commit(); raise HTTPException(502,str(exc))
    audit(db,user,"RECEIPT_SENT","RECEIPT",receipt.id,{"channel":channel.upper()}); db.commit(); return RedirectResponse(f"/r/{receipt.public_token}",303)


@app.middleware("http")
async def security_headers(request:Request,call_next):
    response=await call_next(request); response.headers["X-Content-Type-Options"]="nosniff"; response.headers["X-Frame-Options"]="DENY"; response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"; response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    if os.getenv("COOKIE_SECURE","false").lower()=="true": response.headers["Strict-Transport-Security"]="max-age=31536000; includeSubDomains"
    return response


# Mount JSON API after app helpers exist (avoids circular import with api_v1).
import api_v1  # noqa: E402

app.include_router(api_v1.router)
