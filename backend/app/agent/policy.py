"""Permission engine (DPR section 15 risk table).

The planner never decides whether something needs approval: it only names a
tool. Risk comes from the tool registry and this function is the only place
that maps risk (and the user's plan) to an execution decision.
"""

from __future__ import annotations

import enum

from app.agent.domain import RiskLevel, UserPolicy
from app.agent.tools.base import ToolSpec
from app.plans import plan_at_least


class Decision(str, enum.Enum):
    AUTO = "auto"
    REQUIRE_APPROVAL = "require_approval"
    BLOCK = "block"


def evaluate(spec: ToolSpec, user_policy: UserPolicy, plan: str = "free") -> tuple[Decision, str]:
    if spec.risk_level is RiskLevel.CRITICAL:
        return Decision.BLOCK, "critical-risk actions are not supported"
    if not plan_at_least(plan, spec.min_plan):
        return Decision.BLOCK, f"plan_upgrade_required: {spec.name} needs the {spec.min_plan} plan"
    if spec.risk_level is RiskLevel.HIGH:
        return Decision.REQUIRE_APPROVAL, "high-risk action always needs explicit approval"
    if spec.risk_level is RiskLevel.MEDIUM:
        if spec.name in user_policy.auto_approve_tools:
            return Decision.AUTO, "auto-approved by user policy"
        return Decision.REQUIRE_APPROVAL, "medium-risk action needs confirmation"
    return Decision.AUTO, "low-risk read/compute action"
