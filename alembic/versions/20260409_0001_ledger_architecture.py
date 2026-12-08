"""ledger architecture: org-scoped deals, rates, inventory, cleared entries

Revision ID: 20260409_0001
Revises:
Create Date: 2026-04-09
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260409_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return False
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("organizations", "base_currency"):
        op.add_column("organizations", sa.Column("base_currency", sa.String(3), server_default="MYR"))
    if not _has_column("branches", "timezone"):
        op.add_column("branches", sa.Column("timezone", sa.String(60), server_default="Asia/Kuala_Lumpur"))
    if not _has_column("deals", "organization_id"):
        op.add_column("deals", sa.Column("organization_id", sa.Integer(), nullable=True))
    if not _has_column("deals", "posted_at"):
        op.add_column("deals", sa.Column("posted_at", sa.DateTime(), nullable=True))
    if not _has_column("deals", "deal_status"):
        op.add_column("deals", sa.Column("deal_status", sa.String(20), server_default="POSTED"))
    if not _has_column("payments", "account_id"):
        op.add_column("payments", sa.Column("account_id", sa.Integer(), nullable=True))
    if not _has_column("financial_accounts", "reconcile_enabled"):
        op.add_column("financial_accounts", sa.Column("reconcile_enabled", sa.Boolean(), server_default=sa.true()))
    if not _has_column("account_entries", "cleared_at"):
        op.add_column("account_entries", sa.Column("cleared_at", sa.DateTime(), nullable=True))
    if not _has_column("account_entries", "currency_code"):
        op.add_column("account_entries", sa.Column("currency_code", sa.String(3), nullable=True))

    bind = op.get_bind()
    insp = sa.inspect(bind)
    if "fx_rates" not in insp.get_table_names():
        op.create_table(
            "fx_rates",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), nullable=False),
            sa.Column("branch_id", sa.Integer(), nullable=True),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("buy_rate", sa.Numeric(18, 6), nullable=False),
            sa.Column("sell_rate", sa.Numeric(18, 6), nullable=False),
            sa.Column("effective_at", sa.DateTime(), nullable=False),
            sa.Column("source", sa.String(30), nullable=False),
            sa.Column("created_by", sa.Integer(), nullable=True),
        )
    if "inventory_positions" not in insp.get_table_names():
        op.create_table(
            "inventory_positions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), nullable=False),
            sa.Column("branch_id", sa.Integer(), nullable=False),
            sa.Column("currency_code", sa.String(3), nullable=False),
            sa.Column("qty", sa.Numeric(18, 4), nullable=False),
            sa.Column("cost", sa.Numeric(18, 2), nullable=False),
            sa.Column("avg_rate", sa.Numeric(18, 6), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("inventory_positions")
    op.drop_table("fx_rates")
