"""Domain services — single write path for deals, ledger, inventory, rates."""

from services.deals import create_deal, record_payment, approve_reversal
from services.inventory import average_cost, inventory, refresh_inventory_position
from services.ledger import post_account_entry, transfer_funds, clear_entry
from services.rates import get_rate_snapshot, list_rates, upsert_rate
from services.tills import accept_till_close, close_till, open_till

__all__ = [
    "accept_till_close",
    "average_cost",
    "approve_reversal",
    "clear_entry",
    "close_till",
    "create_deal",
    "get_rate_snapshot",
    "inventory",
    "list_rates",
    "open_till",
    "post_account_entry",
    "record_payment",
    "refresh_inventory_position",
    "transfer_funds",
    "upsert_rate",
]
