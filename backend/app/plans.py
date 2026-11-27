"""Subscription plans, quotas and feature gates (DPR section 26).

Limits are per calendar month (UTC). Tune them against measured AI cost per
user so that heavy users cannot make a tier unprofitable (DPR section 27).
"""

from __future__ import annotations

from dataclasses import dataclass

PLAN_ORDER = ["free", "starter", "pro", "premium"]


@dataclass(frozen=True)
class Plan:
    id: str
    name: str
    price_inr_month: int
    chat_messages_per_month: int
    agent_runs_per_month: int
    memory_items_max: int
    features: frozenset[str]


PLANS: dict[str, Plan] = {
    "free": Plan("free", "Free", 0, 100, 10, 20, frozenset({"tasks", "reminders"})),
    "starter": Plan("starter", "Starter", 199, 1000, 100, 200,
                    frozenset({"tasks", "reminders", "calendar"})),
    "pro": Plan("pro", "Pro", 499, 3000, 400, 1000,
                frozenset({"tasks", "reminders", "calendar", "email"})),
    "premium": Plan("premium", "Premium", 999, 10000, 1500, 5000,
                    frozenset({"tasks", "reminders", "calendar", "email", "priority"})),
}

# Store product ids -> plan. Create the same ids in Play Console and App Store Connect.
PRODUCT_TO_PLAN = {
    "starter_monthly": "starter", "starter_annual": "starter",
    "pro_monthly": "pro", "pro_annual": "pro",
    "premium_monthly": "premium", "premium_annual": "premium",
}


def plan_at_least(plan: str, minimum: str) -> bool:
    return PLAN_ORDER.index(plan) >= PLAN_ORDER.index(minimum)


def get_plan(plan_id: str) -> Plan:
    return PLANS.get(plan_id, PLANS["free"])
