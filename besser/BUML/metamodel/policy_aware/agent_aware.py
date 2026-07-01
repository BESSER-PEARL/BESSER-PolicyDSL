from __future__ import annotations

from typing import List, Optional

from .policy_aware import Identifiable, PermissionType, Policy, Subject


class AIAgent(Subject):
    """Represents an AI agent acting as an application delegate."""

    def __init__(self, id: str, name: str, autonomous_mode: bool = False):
        """Initialize an AI agent subject.

        Args:
            id (str): Unique identifier of the agent.
            name (str): Human-readable agent name.
            autonomous_mode (bool): Whether the agent is currently configured
                to operate without direct user intervention.
        """
        super().__init__(id, name)
        self.autonomous_mode = autonomous_mode

    def __repr__(self):
        """Return a debug-friendly representation of the agent."""
        return (
            f"AIAgent(id='{self.id}', name='{self.name}', "
            f"autonomous_mode={self.autonomous_mode})"
        )


class DelegationConstraint:
    """Describes the runtime conditions attached to a delegation grant."""

    def __init__(
        self,
        delegation_approved: bool = True,
        allow_autonomous_mode: bool = True,
        requires_human_confirmation: bool = False,
        note: Optional[str] = None,
    ):
        """Initialize delegation guard conditions.

        Args:
            delegation_approved (bool): Whether explicit delegation approval is
                required and currently satisfied.
            allow_autonomous_mode (bool): Whether the delegated action may be
                executed while the agent runs autonomously.
            requires_human_confirmation (bool): Whether a human must confirm the
                delegated action at runtime.
            note (Optional[str]): Optional explanation or governance note for
                the delegation rule.
        """
        self.delegation_approved = delegation_approved
        self.allow_autonomous_mode = allow_autonomous_mode
        self.requires_human_confirmation = requires_human_confirmation
        self.note = note

    def __repr__(self):
        """Return a debug-friendly representation of the constraint."""
        return (
            "DelegationConstraint("
            f"delegation_approved={self.delegation_approved}, "
            f"allow_autonomous_mode={self.allow_autonomous_mode}, "
            f"requires_human_confirmation={self.requires_human_confirmation}, "
            f"note={self.note!r})"
        )


class DelegationRule(Identifiable):
    """Delegation grant from a human subject to an AI agent."""

    def __init__(
        self,
        id: str,
        name: str,
        delegator: Subject,
        agent: AIAgent,
        resource,
        permission: PermissionType,
        constraints: Optional[DelegationConstraint] = None,
    ):
        """Initialize a delegation rule.

        Args:
            id (str): Unique identifier of the delegation rule.
            name (str): Human-readable name of the delegation rule.
            delegator (Subject): Human subject that delegates an action.
            agent (AIAgent): AI agent allowed to execute the delegated action.
            resource: Protected resource targeted by the delegated action.
            permission (Permission): Permission delegated to the agent.
            constraints (Optional[DelegationConstraint]): Runtime conditions that
                must hold for the delegation to be valid.
        """
        super().__init__(id, name)
        self.delegator = delegator
        self.agent = agent
        self.resource = resource
        self.permission = permission
        self.constraints = constraints or DelegationConstraint()

    def __repr__(self):
        """Return a debug-friendly representation of the delegation rule."""
        return (
            f"DelegationRule(id='{self.id}', name='{self.name}', "
            f"delegator={self.delegator}, agent={self.agent}, resource={self.resource}, "
            f"permission={self.permission}, constraints={self.constraints})"
        )


class AgentPolicyExtension(Identifiable):
    """Optional extension bundle for agent-aware access control.

    Keeps delegated AI-agent governance separate from the base Policy model while
    allowing the generation pipeline to serialize and validate it.
    """

    def __init__(
        self,
        id: str,
        name: str,
        user_policy: Policy,
        agent_policy: Policy,
        delegation_rules: Optional[List[DelegationRule]] = None,
        agents: Optional[List[AIAgent]] = None,
    ):
        """Initialize an agent-aware policy extension bundle.

        Args:
            id (str): Unique identifier of the extension bundle.
            name (str): Human-readable name of the extension bundle.
            user_policy (Policy): Base policy governing the initiating user.
            agent_policy (Policy): Policy that governs what the AI agents may do.
            delegation_rules (Optional[List[DelegationRule]]): Delegation rules
                connecting users, agents, resources, and permissions.
            agents (Optional[List[AIAgent]]): Registered AI agents referenced by
                the extension.
        """
        super().__init__(id, name)
        self.user_policy = user_policy
        self.agent_policy = agent_policy
        self.delegation_rules = list(delegation_rules or [])
        self.agents = list(agents or [])

    def add_agent(self, agent: AIAgent) -> AgentPolicyExtension:
        """Register an AI agent in the extension and return the extension.

        Args:
            agent (AIAgent): Agent instance to register.

        Returns:
            AgentPolicyExtension: The current extension to support fluent calls.
        """
        self.agents.append(agent)
        return self

    def add_delegation_rule(self, rule: DelegationRule) -> AgentPolicyExtension:
        """Register a delegation rule in the extension and return the extension.

        Args:
            rule (DelegationRule): Delegation rule to append.

        Returns:
            AgentPolicyExtension: The current extension to support fluent calls.
        """
        self.delegation_rules.append(rule)
        return self

    def __repr__(self):
        """Return a debug-friendly representation of the extension bundle."""
        return (
            f"AgentPolicyExtension(id='{self.id}', name='{self.name}', user_policy={self.user_policy}, "
            f"agent_policy={self.agent_policy}, delegation_rules={self.delegation_rules}, agents={self.agents})"
        )
