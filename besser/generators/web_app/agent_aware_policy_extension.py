from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

from besser.BUML.metamodel.policy_aware import EffectType, PolicyRule
from besser.BUML.metamodel.policy_aware.agent_aware import AgentPolicyExtension


def _resource_key(resource: Any) -> str:
    if isinstance(resource, (list, tuple, set)):
        return ",".join(sorted(_resource_key(item) for item in resource))
    resource_id = getattr(resource, "id", None)
    if resource_id:
        return str(resource_id)
    resource_name = getattr(resource, "name", None)
    if resource_name:
        return str(resource_name)
    return str(resource)


def _rule_signature(rule: PolicyRule) -> tuple[str, str]:
    return (_resource_key(rule.resource), rule.permission.permission_type.value)


def validate_agent_policy_extension(extension: AgentPolicyExtension) -> List[Dict[str, str]]:
    issues: List[Dict[str, str]] = []

    agent_ids = {agent.id for agent in extension.agents}
    if not agent_ids:
        issues.append({
            "level": "WARNING",
            "code": "AGENT-EMPTY-001",
            "message": "Agent-aware extension defines no AI agents.",
        })

    delegation_pairs = set()
    user_allow_map = _allow_map(getattr(extension.user_policy, "rules", []))

    for rule in extension.delegation_rules:
        if rule.agent.id not in agent_ids:
            issues.append({
                "level": "ERROR",
                "code": "AGENT-VAL-001",
                "message": f"Delegation rule '{rule.name}' references unknown agent '{rule.agent.id}'.",
            })
        delegation_pairs.add((rule.agent.id, rule.delegator.id, _resource_key(rule.resource), rule.permission.permission_type.value))
        if _rule_signature(rule) not in user_allow_map.get(rule.delegator.id, set()):
            issues.append({
                "level": "ERROR",
                "code": "AGENT-ESC-001",
                "message": (
                    f"Delegation rule '{rule.name}' grants {rule.permission.permission_type.value} on "
                    f"'{_resource_key(rule.resource)}' beyond delegator '{rule.delegator.name}' permissions."
                ),
            })

    for policy_rule in getattr(extension.agent_policy, "rules", []):
        if not isinstance(policy_rule, PolicyRule):
            continue
        agent_id = getattr(policy_rule.subject, "id", "")
        if agent_id not in agent_ids:
            issues.append({
                "level": "ERROR",
                "code": "AGENT-VAL-002",
                "message": f"Agent policy rule '{policy_rule.name}' references unknown agent '{agent_id}'.",
            })
            continue
        if policy_rule.effect != EffectType.ALLOW:
            continue
        signature = _rule_signature(policy_rule)
        matching_delegations = [
            item for item in delegation_pairs
            if item[0] == agent_id and item[2] == signature[0] and item[3] == signature[1]
        ]
        if not matching_delegations:
            issues.append({
                "level": "ERROR",
                "code": "AGENT-DEL-001",
                "message": (
                    f"Agent policy rule '{policy_rule.name}' has no delegation rule for "
                    f"resource '{signature[0]}' and permission '{signature[1]}'."
                ),
            })
        for _agent_id, delegator_id, resource_key, permission_key in matching_delegations:
            if (resource_key, permission_key) not in user_allow_map.get(delegator_id, set()):
                issues.append({
                    "level": "ERROR",
                    "code": "AGENT-ESC-002",
                    "message": (
                        f"Agent '{agent_id}' would exceed delegator '{delegator_id}' permissions on "
                        f"'{resource_key}' ({permission_key})."
                    ),
                })

    return issues


def _allow_map(rules: List[PolicyRule]) -> Dict[str, set[tuple[str, str]]]:
    mapping: Dict[str, set[tuple[str, str]]] = {}
    for rule in rules:
        if not isinstance(rule, PolicyRule):
            continue
        subject_id = getattr(rule.subject, "id", None)
        if not subject_id:
            continue
        signature = _rule_signature(rule)
        bucket = mapping.setdefault(subject_id, set())
        if rule.effect == EffectType.ALLOW:
            bucket.add(signature)
        elif signature in bucket:
            bucket.remove(signature)
    return mapping


@dataclass
class AgentAuthorizationDecision:
    allowed: bool
    reason: str


def evaluate_agent_authorization_document(
    document: Dict[str, Any],
    *,
    user_subject: str,
    agent_id: str,
    resource: str,
    permission: str,
    delegation_approved: bool = True,
    autonomous_mode: bool = False,
) -> AgentAuthorizationDecision:
    permission_key = permission.upper()

    user_rules = _matching_rules(document.get("user_policy", {}).get("rules", []), user_subject, resource, permission_key)
    if not user_rules:
        return AgentAuthorizationDecision(False, "user_policy_missing")
    if any(rule.get("effect") == "DENY" for rule in user_rules):
        return AgentAuthorizationDecision(False, "user_policy_denied")
    if not any(rule.get("effect") == "ALLOW" for rule in user_rules):
        return AgentAuthorizationDecision(False, "user_policy_not_allowed")

    agent_rules = _matching_rules(document.get("agent_policy", {}).get("rules", []), agent_id, resource, permission_key)
    if not agent_rules:
        return AgentAuthorizationDecision(False, "agent_policy_missing")
    if any(rule.get("effect") == "DENY" for rule in agent_rules):
        return AgentAuthorizationDecision(False, "agent_policy_denied")
    if not any(rule.get("effect") == "ALLOW" for rule in agent_rules):
        return AgentAuthorizationDecision(False, "agent_policy_not_allowed")

    delegation_rules = [
        rule for rule in document.get("delegation_rules", [])
        if rule.get("delegator") == user_subject
        and rule.get("agent") == agent_id
        and str(rule.get("resource")) == resource
        and str(rule.get("permission", "")).upper() == permission_key
    ]
    if not delegation_rules:
        return AgentAuthorizationDecision(False, "delegation_missing")

    for delegation_rule in delegation_rules:
        constraints = delegation_rule.get("constraints", {})
        if constraints.get("delegation_approved", True) and not delegation_approved:
            continue
        if autonomous_mode and not constraints.get("allow_autonomous_mode", True):
            continue
        if constraints.get("requires_human_confirmation", False) and autonomous_mode:
            continue
        return AgentAuthorizationDecision(True, "allowed")

    return AgentAuthorizationDecision(False, "delegation_constraints_failed")


def _matching_rules(rules: List[Dict[str, Any]], subject: str, resource: str, permission: str) -> List[Dict[str, Any]]:
    return [
        rule for rule in rules
        if rule.get("subject") == subject
        and str(rule.get("resource")) == resource
        and str(rule.get("permission", "")).upper() == permission
    ]