import json
import os
import re
from typing import Any, Dict, List

from besser.BUML.metamodel.policy_aware.policy_aware import Policy, PolicyRule
from besser.generators import GeneratorInterface
from besser.BUML.metamodel.structural import Class, Property
from besser.BUML.metamodel.gui import Button, Screen


def _slug(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value).strip("_")
    return value or "resource"


class GUIPolicyJSONGenerator(GeneratorInterface):
    """Generate a gui_policies.json document from a BESSER GUI policy model.

    The resulting JSON is intended to be loaded by the frontend (e.g. placed
    in the public/ directory of a React app) and consumed by a GUIPolicyContext.
    """

    def __init__(self, model: Any, output_dir: str = None):
        self._policy = self._extract_policy(model)
        super().__init__(model, output_dir)

    def generate(self):
        payload = self._build_document()
        file_path = self.build_generation_path("gui_policies.json")
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)

    @staticmethod
    def _extract_policy(model: Any) -> Policy:
        if isinstance(model, Policy):
            return model
        if isinstance(model, (list, tuple)):
            for item in model:
                if isinstance(item, Policy):
                    return item
        raise TypeError(
            "GUIPolicyJSONGenerator expects a Policy instance "
            "(or a list containing one)."
        )

    def _classify_resource(self, resource: Any) -> tuple:
        """Return (resource_name, resource_type) for a policy rule resource."""
        # Duck-typing fallback for _GuiResource shims produced by the WME converter.
        if hasattr(resource, "_gui_resource_type"):
            return resource.name, resource._gui_resource_type
        if isinstance(resource, Screen):
            return resource.name, "screen"
        if isinstance(resource, Class):
            return resource.name, "screen"
        if isinstance(resource, Button):
            return resource.name, "button"
        if isinstance(resource, Property):
            owner_name = getattr(resource.owner, "name", "") if resource.owner else ""
            name = f"{owner_name}_{resource.name}" if owner_name else resource.name
            return name, "field"
        if hasattr(resource, "name"):
            return resource.name, "component"
        return str(resource), "unknown"

    def _build_document(self) -> Dict[str, Any]:
        policy = self._policy
        roles: Dict[str, str] = {}
        rules_payload: List[Dict[str, Any]] = []

        rules_iter = policy.rules
        if isinstance(rules_iter, set):
            rules_iter = sorted(rules_iter, key=lambda r: r.id if hasattr(r, "id") else "")

        for rule in rules_iter:
            if not isinstance(rule, PolicyRule):
                continue

            role = rule.subject
            roles[role.id] = role.name

            resource_name, resource_type = self._classify_resource(rule.resource)

            rules_payload.append(
                {
                    "rule_id": rule.id,
                    "rule_name": rule.name,
                    "effect": rule.effect.value,
                    "subject_role": role.id,
                    "resource_name": resource_name,
                    "resource_type": resource_type,
                    "permission": rule.permission.value,
                }
            )

        # Include roles that have no rules (attached by gui_policy_diagram_processor).
        all_role_names = getattr(policy, "_gui_all_role_names", None)
        if all_role_names:
            for role_name in all_role_names:
                role_id = f"role_{_slug(role_name)}"
                if role_id not in roles:
                    roles[role_id] = role_name

        return {
            "policy_id": policy.id,
            "policy_name": policy.name,
            "roles": [{"id": rid, "name": rname} for rid, rname in roles.items()],
            "rules": rules_payload,
        }
