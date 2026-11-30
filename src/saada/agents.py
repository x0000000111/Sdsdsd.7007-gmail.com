"""Declarative, non-executing agent roles for SAADA.

This registry describes narrow local capabilities only. It does not create
agents, call models, authenticate principals, approve requests, access cloud
resources, or execute external actions.
"""
from dataclasses import dataclass

from .policy import PolicyDecision, evaluate_action


@dataclass(frozen=True)
class AgentDefinition:
    """A named agent role with an explicit set of local action capabilities."""

    agent_id: str
    purpose: str
    allowed_actions: frozenset[str]


AGENTS = (
    AgentDefinition(
        "discovery",
        "Collect and organize repository and service-status information.",
        frozenset({"status.read", "task.read"}),
    ),
    AgentDefinition(
        "security",
        "Review local security posture and append bounded audit events.",
        frozenset({"status.read", "task.read", "audit.append"}),
    ),
    AgentDefinition(
        "engineering",
        "Inspect tasks and prepare deterministic local task plans.",
        frozenset({"status.read", "task.read", "task.plan"}),
    ),
    AgentDefinition(
        "operations",
        "Inspect local operational status and task state.",
        frozenset({"status.read", "task.read"}),
    ),
    AgentDefinition(
        "governance",
        "Inspect governance state and record bounded audit events.",
        frozenset({"status.read", "task.read", "audit.append"}),
    ),
)

_AGENT_INDEX = {agent.agent_id: agent for agent in AGENTS}


def list_agents() -> tuple[AgentDefinition, ...]:
    """Return the immutable catalogue of declared agent roles."""
    return AGENTS


def get_agent(agent_id: str) -> AgentDefinition | None:
    """Return a known role, or None for an unknown identifier."""
    if not isinstance(agent_id, str):
        return None
    return _AGENT_INDEX.get(agent_id)


def authorize_agent_action(agent_id: str, action: str) -> PolicyDecision:
    """Check role scope and the global fail-closed policy; never execute.

    Agent roles cannot grant capabilities that the global policy denies.
    Unknown agents, out-of-scope actions, cloud operations, deployments,
    approvals, and data mutations remain denied.
    """
    agent = get_agent(agent_id)
    if agent is None:
        normalized = action.strip() if isinstance(action, str) else ""
        return PolicyDecision(False, normalized, "unknown_agent")

    decision = evaluate_action(action)
    if not decision.allowed:
        return decision
    if decision.action not in agent.allowed_actions:
        return PolicyDecision(False, decision.action, "agent_scope_denied")
    return decision
