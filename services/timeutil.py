"""Business calendar helpers — Malaysia shops run on Asia/Kuala_Lumpur days."""

from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

BUSINESS_TZ = ZoneInfo("Asia/Kuala_Lumpur")


def business_today() -> date:
    return datetime.now(BUSINESS_TZ).date()


def as_business_date(dt: datetime | None) -> date | None:
    """Map a stored UTC (often naive) timestamp onto the shop's calendar day."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(BUSINESS_TZ).date()
