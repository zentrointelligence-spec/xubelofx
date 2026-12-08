"""
FX Ledger — product development map as LangGraph StateGraphs.

Run:
  ../.venv/bin/python langgraph_product_map.py

Prints domain maturity, compiles operational graphs, and emits Mermaid.
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages


class Maturity(str, Enum):
    DONE = "done"
    PARTIAL = "partial"
    GAP = "gap"
    NOT_STARTED = "not_started"


# ── Domain inventory (where we are) ──────────────────────────────────────────

DOMAINS: dict[str, dict] = {
    "platform_core": {
        "title": "Platform / multi-tenant core",
        "maturity": Maturity.DONE,
        "pct": 95,
        "built": [
            "Organization + slug signup",
            "Branch scoping via organization_branches",
            "Roles: ADMIN / MANAGER / CASHIER / AUDITOR",
            "Plan limits (TRIAL→ENTERPRISE)",
            "Platform super-admin tenant toggle",
        ],
        "gaps": ["No Alembic migration history (create_all only)"],
    },
    "auth_security": {
        "title": "Auth & security",
        "maturity": Maturity.DONE,
        "pct": 90,
        "built": [
            "Signup / login / logout",
            "PBKDF2 passwords, httpOnly session cookies",
            "CSRF, login rate limit",
            "Email verify + password reset tokens",
            "Security headers middleware",
        ],
        "gaps": ["SMTP optional in dev; production secrets must be rotated"],
    },
    "deals_inventory": {
        "title": "Deals & inventory costing",
        "maturity": Maturity.DONE,
        "pct": 95,
        "built": [
            "BUY / SELL / MATCHED",
            "Weighted-average cost on SELL",
            "Partial payments + receivable/payable",
            "Auto receipt on deal create",
        ],
        "gaps": ["No multi-currency base conversion beyond BASE_CURRENCY"],
    },
    "analytics": {
        "title": "Profit & ops analytics",
        "maturity": Maturity.DONE,
        "pct": 85,
        "built": [
            "14-day profit trend",
            "By currency / branch",
            "Aging buckets for outstanding",
        ],
        "gaps": ["No export/PDF reports; dashboard charts are template-only"],
    },
    "finance_ledger": {
        "title": "Financial accounts & closing",
        "maturity": Maturity.DONE,
        "pct": 90,
        "built": [
            "CASH / BANK / EWALLET accounts",
            "Immutable account entries",
            "Transfers with transfer_key",
            "Daily close + variance",
        ],
        "gaps": ["No full double-entry GL / P&L statements"],
    },
    "compliance": {
        "title": "Audit + optional KYC",
        "maturity": Maturity.DONE,
        "pct": 85,
        "built": [
            "KYC off by default (not required to trade)",
            "Admin toggle under My account",
            "Reversal request + second-approver",
            "Tenant audit log",
        ],
        "gaps": [
            "Country-specific AML rules not configured",
            "No retention / SAR workflow",
            "No ID document storage",
        ],
    },
    "excel_import": {
        "title": "Excel import & reconciliation",
        "maturity": Maturity.DONE,
        "pct": 90,
        "built": [
            "Template download",
            "Preview + row errors",
            "Atomic commit + import history",
        ],
        "gaps": ["No CSV; no undo of committed batch"],
    },
    "receipts": {
        "title": "Receipts & delivery",
        "maturity": Maturity.DONE,
        "pct": 90,
        "built": [
            "Public token receipt pages",
            "Email delivery tracking",
            "Official WhatsApp send via Graph API",
        ],
        "gaps": ["No PDF attachment; text link only"],
    },
    "whatsapp": {
        "title": "WhatsApp automation",
        "maturity": Maturity.DONE,
        "pct": 85,
        "built": [
            "Per-tenant encrypted tokens",
            "Signed + idempotent webhook",
            "Parse BUY/SELL/MATCHED commands",
            "NEEDS_REVIEW inbox path",
        ],
        "gaps": [
            "Legacy webhook still present",
            "Dashboard hardcodes inbox: []",
            "No interactive reply templates",
        ],
    },
    "billing": {
        "title": "SaaS billing (Stripe)",
        "maturity": Maturity.DONE,
        "pct": 85,
        "built": [
            "Trial + plan UI",
            "Checkout session",
            "Webhook signature + idempotency",
            "Subscription state machine",
        ],
        "gaps": ["Customer portal / cancel flow not built; prices must be configured"],
    },
    "ops_deploy": {
        "title": "Ops / deploy",
        "maturity": Maturity.PARTIAL,
        "pct": 75,
        "built": [
            "Docker Compose (Postgres + app)",
            "Caddy HTTPS profile",
            "Backup / restore scripts",
            "Health checks",
        ],
        "gaps": [
            "No off-site backup destination wired",
            "No APM / error monitoring",
            "No CI pipeline in repo",
        ],
    },
    "testing": {
        "title": "Automated tests",
        "maturity": Maturity.PARTIAL,
        "pct": 55,
        "built": [
            "test_saas.py (tenant isolation)",
            "test_remaining.py (billing + WhatsApp)",
        ],
        "gaps": ["No pytest suite coverage for finance/compliance/import"],
    },
    "frontend_ux": {
        "title": "UI / mobile-first UX",
        "maturity": Maturity.PARTIAL,
        "pct": 65,
        "built": [
            "Jinja templates for all major surfaces",
            "app.css + saas.css",
        ],
        "gaps": [
            "Server-rendered monolith; no SPA/API split",
            "Mobile polish uneven across pages",
        ],
    },
}


# ── Shared state for operational graphs ──────────────────────────────────────

class ProductState(TypedDict, total=False):
    stage: str
    status: str
    notes: Annotated[list[str], add_messages]
    deal_kind: str
    channel: Literal["APP", "WHATSAPP", "EXCEL"]
    error: str | None


def _node(name: str, status: str = "ok"):
    def run(state: ProductState) -> ProductState:
        return {"stage": name, "status": status, "notes": [f"entered:{name}"]}

    run.__name__ = name
    return run


# ── Graph 1: Tenant onboarding ───────────────────────────────────────────────

def build_onboarding_graph():
    g = StateGraph(ProductState)
    for n in ("signup", "seed_org_branch_cash", "start_trial", "session_cookie", "optional_email_verify"):
        g.add_node(n, _node(n))
    g.add_edge(START, "signup")
    g.add_edge("signup", "seed_org_branch_cash")
    g.add_edge("seed_org_branch_cash", "start_trial")
    g.add_edge("start_trial", "session_cookie")
    g.add_edge("session_cookie", "optional_email_verify")
    g.add_edge("optional_email_verify", END)
    return g.compile()


# ── Graph 2: Deal lifecycle (core FX ops) ────────────────────────────────────

def route_after_create(state: ProductState) -> str:
    kind = (state.get("deal_kind") or "BUY").upper()
    if kind == "BUY":
        return "update_inventory_in"
    if kind == "SELL":
        return "apply_wac_and_profit"
    return "matched_spread_only"


def build_deal_graph():
    g = StateGraph(ProductState)
    nodes = (
        "authenticate_csrf",
        "validate_branch_role",
        "create_deal",
        "update_inventory_in",
        "apply_wac_and_profit",
        "matched_spread_only",
        "issue_receipt",
        "optional_cash_settlement",
        "audit_log",
        "done",
    )
    for n in nodes:
        g.add_node(n, _node(n))
    g.add_edge(START, "authenticate_csrf")
    g.add_edge("authenticate_csrf", "validate_branch_role")
    g.add_edge("validate_branch_role", "create_deal")
    g.add_conditional_edges(
        "create_deal",
        route_after_create,
        {
            "update_inventory_in": "update_inventory_in",
            "apply_wac_and_profit": "apply_wac_and_profit",
            "matched_spread_only": "matched_spread_only",
        },
    )
    for mid in ("update_inventory_in", "apply_wac_and_profit", "matched_spread_only"):
        g.add_edge(mid, "issue_receipt")
    g.add_edge("issue_receipt", "optional_cash_settlement")
    g.add_edge("optional_cash_settlement", "audit_log")
    g.add_edge("audit_log", "done")
    g.add_edge("done", END)
    return g.compile()


# ── Graph 3: WhatsApp ingest ─────────────────────────────────────────────────

def route_wa(state: ProductState) -> str:
    if state.get("error"):
        return "needs_review"
    return "import_deal"


def build_whatsapp_graph():
    g = StateGraph(ProductState)
    for n in (
        "verify_signature",
        "resolve_tenant_connection",
        "idempotent_inbox",
        "parse_command",
        "import_deal",
        "needs_review",
        "ack_ok",
    ):
        g.add_node(n, _node(n))
    g.add_edge(START, "verify_signature")
    g.add_edge("verify_signature", "resolve_tenant_connection")
    g.add_edge("resolve_tenant_connection", "idempotent_inbox")
    g.add_edge("idempotent_inbox", "parse_command")
    g.add_conditional_edges(
        "parse_command",
        route_wa,
        {"import_deal": "import_deal", "needs_review": "needs_review"},
    )
    g.add_edge("import_deal", "ack_ok")
    g.add_edge("needs_review", "ack_ok")
    g.add_edge("ack_ok", END)
    return g.compile()


# ── Graph 4: Excel import ────────────────────────────────────────────────────

def route_import(state: ProductState) -> str:
    if state.get("status") == "has_errors":
        return "block_commit"
    return "atomic_commit"


def build_import_graph():
    g = StateGraph(ProductState)
    for n in ("upload_xlsx", "preview_validate", "block_commit", "atomic_commit", "reconcile_totals"):
        g.add_node(n, _node(n))
    g.add_edge(START, "upload_xlsx")
    g.add_edge("upload_xlsx", "preview_validate")
    g.add_conditional_edges(
        "preview_validate",
        route_import,
        {"block_commit": "block_commit", "atomic_commit": "atomic_commit"},
    )
    g.add_edge("block_commit", END)
    g.add_edge("atomic_commit", "reconcile_totals")
    g.add_edge("reconcile_totals", END)
    return g.compile()


# ── Graph 5: Billing ─────────────────────────────────────────────────────────

def build_billing_graph():
    g = StateGraph(ProductState)
    for n in (
        "trialing",
        "checkout_session",
        "stripe_webhook",
        "activate_plan",
        "past_due",
        "canceled",
        "enforce_limits",
    ):
        g.add_node(n, _node(n))
    g.add_edge(START, "trialing")
    g.add_edge("trialing", "checkout_session")
    g.add_edge("checkout_session", "stripe_webhook")
    g.add_edge("stripe_webhook", "activate_plan")
    g.add_edge("activate_plan", "enforce_limits")
    g.add_edge("enforce_limits", END)
    # lifecycle side paths modeled as reachable nodes for the map
    g.add_edge("stripe_webhook", "past_due")
    g.add_edge("stripe_webhook", "canceled")
    g.add_edge("past_due", END)
    g.add_edge("canceled", END)
    return g.compile()


# ── Graph 6: Product development roadmap (meta) ──────────────────────────────

class RoadmapState(TypedDict):
    phase: str
    completed: list[str]
    next: list[str]


def phase_scaffold(state: RoadmapState) -> RoadmapState:
    return {
        "phase": "1_scaffold_done",
        "completed": ["monolith FastAPI app", "models", "docker", "templates"],
        "next": [],
    }


def phase_saas(state: RoadmapState) -> RoadmapState:
    return {
        "phase": "2_saas_core_done",
        "completed": state["completed"]
        + ["multi-tenant", "auth", "deals", "finance", "whatsapp", "stripe"],
        "next": [],
    }


def phase_harden(state: RoadmapState) -> RoadmapState:
    return {
        "phase": "3_harden_in_progress",
        "completed": state["completed"],
        "next": [
            "Alembic migrations",
            "Country AML/KYC rules",
            "Off-site backups + restore drills",
            "Monitoring / alerting",
            "Broader pytest coverage",
            "Remove legacy WhatsApp webhook",
            "Wire dashboard WhatsApp inbox",
            "Stripe customer portal",
        ],
    }


def phase_launch(state: RoadmapState) -> RoadmapState:
    return {
        "phase": "4_launch_ready_pending",
        "completed": state["completed"],
        "next": state["next"]
        + [
            "Production secrets + DNS/TLS",
            "Legal retention policy",
            "Pilot with real FX branch",
        ],
    }


def build_roadmap_graph():
    g = StateGraph(RoadmapState)
    g.add_node("scaffold", phase_scaffold)
    g.add_node("saas_core", phase_saas)
    g.add_node("harden", phase_harden)
    g.add_node("launch", phase_launch)
    g.add_edge(START, "scaffold")
    g.add_edge("scaffold", "saas_core")
    g.add_edge("saas_core", "harden")
    g.add_edge("harden", "launch")
    g.add_edge("launch", END)
    return g.compile()


# ── Domain dependency graph (product architecture) ───────────────────────────

def build_domain_dependency_graph():
    """Maps how product domains depend on each other — architecture DAG."""
    g = StateGraph(ProductState)
    order = [
        "platform_core",
        "auth_security",
        "deals_inventory",
        "analytics",
        "finance_ledger",
        "compliance",
        "excel_import",
        "receipts",
        "whatsapp",
        "billing",
        "ops_deploy",
        "testing",
        "frontend_ux",
    ]
    for name in order:
        g.add_node(name, _node(name, DOMAINS[name]["maturity"].value))

    g.add_edge(START, "platform_core")
    g.add_edge("platform_core", "auth_security")
    g.add_edge("auth_security", "deals_inventory")
    g.add_edge("deals_inventory", "analytics")
    g.add_edge("deals_inventory", "finance_ledger")
    g.add_edge("deals_inventory", "compliance")
    g.add_edge("deals_inventory", "excel_import")
    g.add_edge("deals_inventory", "receipts")
    g.add_edge("auth_security", "whatsapp")
    g.add_edge("whatsapp", "deals_inventory")
    g.add_edge("receipts", "whatsapp")
    g.add_edge("platform_core", "billing")
    g.add_edge("billing", "ops_deploy")
    g.add_edge("ops_deploy", "testing")
    g.add_edge("auth_security", "frontend_ux")
    g.add_edge("frontend_ux", END)
    g.add_edge("analytics", END)
    g.add_edge("finance_ledger", END)
    g.add_edge("compliance", END)
    g.add_edge("excel_import", END)
    g.add_edge("testing", END)
    return g.compile()


def maturity_summary() -> dict:
    buckets: dict[str, list[str]] = {m.value: [] for m in Maturity}
    total = 0
    weighted = 0
    for key, meta in DOMAINS.items():
        buckets[meta["maturity"].value].append(key)
        total += 1
        weighted += meta["pct"]
    return {
        "overall_pct": round(weighted / total),
        "phase": "Phase 3 — Harden toward launch",
        "buckets": buckets,
        "domain_count": total,
    }


def print_status():
    summary = maturity_summary()
    print("=" * 64)
    print("FX LEDGER — DEVELOPMENT STATUS")
    print("=" * 64)
    print(f"Overall maturity: ~{summary['overall_pct']}%")
    print(f"Current phase:    {summary['phase']}")
    print()
    for key, meta in DOMAINS.items():
        bar = "█" * (meta["pct"] // 10) + "░" * (10 - meta["pct"] // 10)
        print(f"  [{meta['maturity'].value:11}] {bar} {meta['pct']:3}%  {meta['title']}")
        for gap in meta["gaps"]:
            print(f"      gap → {gap}")
    print()
    roadmap = build_roadmap_graph().invoke({"phase": "", "completed": [], "next": []})
    print(f"Roadmap phase: {roadmap['phase']}")
    print("Next up:")
    for item in roadmap["next"]:
        print(f"  • {item}")
    print()


def print_mermaid():
    """Emit Mermaid from domain maturity for docs / Notion."""
    print("```mermaid")
    print("flowchart TB")
    print("  subgraph phase[Phase 3 Harden]")
    for key, meta in DOMAINS.items():
        label = f"{meta['title']}<br/>{meta['pct']}% {meta['maturity'].value}"
        print(f"    {key}[\"{label}\"]")
    print("  end")
    print("  platform_core --> auth_security")
    print("  auth_security --> deals_inventory")
    print("  deals_inventory --> analytics")
    print("  deals_inventory --> finance_ledger")
    print("  deals_inventory --> compliance")
    print("  deals_inventory --> excel_import")
    print("  deals_inventory --> receipts")
    print("  auth_security --> whatsapp")
    print("  whatsapp --> deals_inventory")
    print("  platform_core --> billing")
    print("  billing --> ops_deploy")
    print("  ops_deploy --> testing")
    print("  auth_security --> frontend_ux")
    print("```")


def smoke_compile():
    graphs = {
        "onboarding": build_onboarding_graph(),
        "deal": build_deal_graph(),
        "whatsapp": build_whatsapp_graph(),
        "import": build_import_graph(),
        "billing": build_billing_graph(),
        "roadmap": build_roadmap_graph(),
        "domains": build_domain_dependency_graph(),
    }
    result = build_deal_graph().invoke({"deal_kind": "SELL", "channel": "APP"})
    assert result["stage"] == "done"
    print(f"Compiled {len(graphs)} LangGraph graphs. Deal SELL smoke → stage={result['stage']}")
    return graphs


if __name__ == "__main__":
    print_status()
    smoke_compile()
    print()
    print_mermaid()
