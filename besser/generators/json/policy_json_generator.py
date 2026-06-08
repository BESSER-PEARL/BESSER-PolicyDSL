import json
from types import ModuleType
from typing import Any, Dict, Iterable, List, Optional

from besser.BUML.metamodel.policy_aware import Permission, Policy, PolicyRule, Resource, Role
from besser.generators import GeneratorInterface


class PolicyJSONGenerator(GeneratorInterface):
    """Generate a policies.json document from BESSER policy-aware Python models."""

    def __init__(
        self,
        model: Any,
        output_dir: str = None,
        roles: Optional[Iterable[Role]] = None,
        permissions: Optional[Iterable[Permission]] = None,
        resources: Optional[Iterable[Resource]] = None,
    ):
        self._policies: List[Policy] = self._extract_policies(model)
        if not self._policies:
            raise TypeError("PolicyJSONGenerator expects at least one Policy instance")

        discovered_roles, discovered_permissions, discovered_resources = self._extract_declared_elements(model)

        self._provided_roles = list(roles) if roles is not None else discovered_roles
        self._provided_permissions = list(permissions) if permissions is not None else discovered_permissions
        self._provided_resources = list(resources) if resources is not None else discovered_resources

        super().__init__(model, output_dir)

    def generate(self):
        payload = self._build_document()
        file_path = self.build_generation_path("policies.json")
        with open(file_path, "w", encoding="utf-8") as outfile:
            json.dump(payload, outfile, indent=2, ensure_ascii=False)

    def _build_document(self) -> Dict[str, Any]:
        role_by_id: Dict[str, Role] = {}
        permission_types: List[str] = []
        resource_by_id: Dict[str, Resource] = {}
        rules_payload: List[Dict[str, Any]] = []
        seen_rule_ids = set()

        for role in self._provided_roles:
            role_by_id[role.id] = role

        for permission in self._provided_permissions:
            perm_type = permission.permission_type.value
            if perm_type not in permission_types:
                permission_types.append(perm_type)

        for resource in self._provided_resources:
            resource_by_id[resource.id] = resource

        for policy in self._policies:
            for rule in self._safe_iterable(policy.rules):
                if not isinstance(rule, PolicyRule):
                    continue

                if getattr(rule.subject, "id", None):
                    role_by_id[rule.subject.id] = rule.subject

                perm_type = rule.permission.permission_type.value
                if perm_type not in permission_types:
                    permission_types.append(perm_type)

                rule_resource, referenced_resources = self._serialize_rule_resource(rule.resource)
                for res in referenced_resources:
                    resource_by_id[res.id] = res

                if rule.id in seen_rule_ids:
                    continue
                seen_rule_ids.add(rule.id)

                rules_payload.append(
                    {
                        "id": rule.id,
                        "name": rule.name,
                        "effect": rule.effect.value,
                        "subject": rule.subject.id,
                        "resource": rule_resource,
                        "permission": perm_type,
                    }
                )

        policies_payload = []
        for policy in self._policies:
            policies_payload.append(
                {
                    "id": policy.id,
                    "name": policy.name,
                    "priority": policy.priority,
                    "rules": [
                        rule.id
                        for rule in self._safe_iterable(policy.rules)
                        if isinstance(rule, PolicyRule)
                    ],
                }
            )

        resources_payload = []
        for resource in sorted(resource_by_id.values(), key=lambda item: item.id):
            item: Dict[str, Any] = {
                "id": resource.id,
                "name": resource.name,
                "type": resource.resource_type.value,
            }
            entity = self._infer_entity(resource)
            if entity:
                item["entity"] = entity
            resources_payload.append(item)

        payload = {
            "roles": [
                {"id": role.id, "name": role.name}
                for role in sorted(role_by_id.values(), key=lambda item: item.id)
            ],
            "permissions": [{"type": perm_type} for perm_type in permission_types],
            "resources": resources_payload,
            "rules": rules_payload,
            "policies": policies_payload,
        }

        return payload

    def _extract_policies(self, model: Any) -> List[Policy]:
        if isinstance(model, Policy):
            return [model]

        if isinstance(model, ModuleType):
            values = vars(model).values()
            return [item for item in values if isinstance(item, Policy)]

        if isinstance(model, (list, tuple, set)):
            items = [item for item in model if isinstance(item, Policy)]
            if len(items) != len(model):
                raise TypeError("All items must be Policy instances")
            return items

        if hasattr(model, "policies"):
            policies = getattr(model, "policies")
            if isinstance(policies, Policy):
                return [policies]
            if isinstance(policies, (list, tuple, set)):
                items = [item for item in policies if isinstance(item, Policy)]
                if len(items) != len(policies):
                    raise TypeError("All model.policies items must be Policy instances")
                return items

        if hasattr(model, "__dict__"):
            return [item for item in vars(model).values() if isinstance(item, Policy)]

        return []

    def _extract_declared_elements(self, model: Any):
        values = []

        if isinstance(model, ModuleType):
            values = list(vars(model).values())
        elif hasattr(model, "__dict__"):
            values = list(vars(model).values())

        roles = []
        permissions = []
        resources = []

        for item in values:
            if isinstance(item, Role):
                roles.append(item)
            elif isinstance(item, Permission):
                permissions.append(item)
            elif isinstance(item, Resource):
                resources.append(item)

        return roles, permissions, resources

    def _serialize_rule_resource(self, resource: Any) -> tuple[Any, List[Resource]]:
        if isinstance(resource, Resource):
            return resource.id, [resource]

        if isinstance(resource, (list, tuple, set)):
            return [self._extract_attribute_name(item) for item in resource], []

        return self._extract_attribute_name(resource), []

    def _extract_attribute_name(self, item: Any) -> str:
        name = getattr(item, "name", None)
        if name:
            return name
        identifier = getattr(item, "id", None)
        if identifier:
            return identifier
        return str(item)

    def _infer_entity(self, resource: Resource) -> Optional[str]:
        name = getattr(resource, "name", "") or ""
        for suffix in ("ListPage", "CreatePage", "EditPage", "DetailPage"):
            if name.endswith(suffix):
                return name[: -len(suffix)] or None

        resource_id = getattr(resource, "id", "") or ""
        if "_" in resource_id:
            token = resource_id.split("_", 1)[0]
            if token:
                return token.capitalize()

        return None

    def _safe_iterable(self, items):
        if items is None:
            return []
        if isinstance(items, (list, tuple, set)):
            return items
        return [items]
