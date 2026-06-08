import json
from typing import Any, Dict, List, Optional

from besser.BUML.metamodel.policy_aware import PolicyRule
from besser.BUML.metamodel.policy_aware.agent_aware import AgentPolicyExtension, DelegationRule
from besser.generators import GeneratorInterface


class AgentPolicyExtensionJSONGenerator(GeneratorInterface):
    """Generate an agent_policy_extension.json document for delegated AI access control."""

    def __init__(self, model: AgentPolicyExtension, output_dir: str = None):
        if not isinstance(model, AgentPolicyExtension):
            raise TypeError("AgentPolicyExtensionJSONGenerator expects an AgentPolicyExtension instance")
        self._extension = model
        super().__init__(model, output_dir)

    def generate(self):
        payload = self._build_document()
        file_path = self.build_generation_path("agent_policy_extension.json")
        with open(file_path, "w", encoding="utf-8") as outfile:
            json.dump(payload, outfile, indent=2, ensure_ascii=False)

    def _build_document(self) -> Dict[str, Any]:
        return {
            "extension_id": self._extension.id,
            "extension_name": self._extension.name,
            "agents": [
                {
                    "id": agent.id,
                    "name": agent.name,
                    "autonomous_mode": bool(getattr(agent, "autonomous_mode", False)),
                }
                for agent in self._extension.agents
            ],
            "user_policy": self._serialize_policy(self._extension.user_policy),
            "agent_policy": self._serialize_policy(self._extension.agent_policy),
            "delegation_rules": [self._serialize_delegation_rule(rule) for rule in self._extension.delegation_rules],
        }

    def _serialize_policy(self, policy) -> Dict[str, Any]:
        return {
            "id": policy.id,
            "name": policy.name,
            "priority": policy.priority,
            "rules": [self._serialize_policy_rule(rule) for rule in getattr(policy, "rules", []) if isinstance(rule, PolicyRule)],
        }

    def _serialize_policy_rule(self, rule: PolicyRule) -> Dict[str, Any]:
        return {
            "id": rule.id,
            "name": rule.name,
            "effect": rule.effect.value,
            "subject": getattr(rule.subject, "id", None),
            "subject_name": getattr(rule.subject, "name", None),
            "resource": self._serialize_resource(rule.resource),
            "permission": rule.permission.permission_type.value,
        }

    def _serialize_delegation_rule(self, rule: DelegationRule) -> Dict[str, Any]:
        return {
            "id": rule.id,
            "name": rule.name,
            "delegator": getattr(rule.delegator, "id", None),
            "delegator_name": getattr(rule.delegator, "name", None),
            "agent": getattr(rule.agent, "id", None),
            "agent_name": getattr(rule.agent, "name", None),
            "resource": self._serialize_resource(rule.resource),
            "permission": rule.permission.permission_type.value,
            "constraints": {
                "delegation_approved": bool(getattr(rule.constraints, "delegation_approved", True)),
                "allow_autonomous_mode": bool(getattr(rule.constraints, "allow_autonomous_mode", True)),
                "requires_human_confirmation": bool(getattr(rule.constraints, "requires_human_confirmation", False)),
                "note": getattr(rule.constraints, "note", None),
            },
        }

    def _serialize_resource(self, resource: Any) -> Any:
        if isinstance(resource, (list, tuple, set)):
            return [self._serialize_resource(item) for item in resource]
        resource_id = getattr(resource, "id", None)
        if resource_id:
            return resource_id
        resource_name = getattr(resource, "name", None)
        if resource_name:
            return resource_name
        return str(resource)