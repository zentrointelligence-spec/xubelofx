from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal


def build_analytics(deals):
    today = datetime.now(timezone.utc).date()
    daily = defaultdict(lambda: {"profit": Decimal("0"), "volume": Decimal("0"), "count": 0})
    currencies = defaultdict(lambda: {"profit": Decimal("0"), "volume": Decimal("0"), "count": 0})
    branches = defaultdict(lambda: {"profit": Decimal("0"), "volume": Decimal("0"), "count": 0})
    aging = {"Current": Decimal("0"), "8-30 days": Decimal("0"),
             "31-60 days": Decimal("0"), "60+ days": Decimal("0")}
    for deal in deals:
        day = deal.created_at.date()
        profit, volume = Decimal(deal.profit), Decimal(deal.local_total)
        for bucket in (daily[day], currencies[deal.currency], branches[deal.branch.code]):
            bucket["profit"] += profit
            bucket["volume"] += volume
            bucket["count"] += 1
        if deal.due:
            age = (today - day).days
            label = "Current" if age <= 7 else "8-30 days" if age <= 30 else "31-60 days" if age <= 60 else "60+ days"
            aging[label] += deal.due
    days = []
    for offset in range(13, -1, -1):
        day = today - timedelta(days=offset)
        days.append({"label": day.strftime("%d %b"), **daily[day]})
    top = max((abs(row["profit"]) for row in days), default=Decimal("1")) or Decimal("1")
    for row in days:
        row["height"] = max(3, int(abs(row["profit"]) / top * 100))
    return {
        "days": days,
        "currencies": sorted(({"label": key, **value} for key, value in currencies.items()),
                             key=lambda row: row["volume"], reverse=True),
        "branches": sorted(({"label": key, **value} for key, value in branches.items()),
                           key=lambda row: row["profit"], reverse=True),
        "aging": [{"label": key, "amount": value} for key, value in aging.items()],
    }


