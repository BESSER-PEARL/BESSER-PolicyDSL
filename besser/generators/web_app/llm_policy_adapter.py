"""LLM-assisted natural-language policy adapter for policy-aware web apps.

This module keeps the LLM integration as an optional front-end for the existing
policy-aware pipeline. The intended flow is:

1. Natural-language policy description
2. LLM-generated structured policy-model draft
3. Construction of BESSER ``Policy`` / ``PolicyRule`` objects
4. Validation of the resulting policy model
5. JSON generation through the existing JSON generators
6. Remaining application generation steps

The LLM output is only an intermediate structured transport format. It is not
the runtime JSON artifact consumed by the generated app.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional

try:
    import requests
except ImportError:  # pragma: no cover - optional dependency path
    requests = None

from besser.BUML.metamodel.gui import Button, ButtonActionType, ButtonType, GUIModel, Screen
from besser.BUML.metamodel.policy_aware import (
    EffectType,
    PermissionType,
    Policy,
    PolicyRule,
    Role,
)
from besser.BUML.metamodel.structural import Class, DomainModel, Property
from besser.generators.web_app.policy_validator import validate_policy


class _BackendResource:
    """Lightweight stand-in for a backend resource.

    The policy_aware metamodel no longer defines a ``Resource`` class, but the
    NL-driven backend pipeline still needs to represent entity-level views and
    actions by a stable ``id`` (e.g. ``book_list_view`` / ``book_edit_action``)
    so the downstream GUI-synthesis step can infer screens and buttons from the
    id suffix. This carries just ``id`` and ``name``.
    """

    def __init__(self, id: str, name: str):
        self.id = id
        self.name = name

    def __repr__(self):
        return f"_BackendResource(id='{self.id}', name='{self.name}')"


CompletionFn = Callable[[str], str]


class PolicySpecificationError(ValueError):
    """Raised when an LLM response cannot be mapped to the policy metamodel."""


@dataclass(frozen=True)
class OpenAICompatibleChatClient:
    """Tiny OpenAI-compatible chat client used as an optional adapter.

    The main policy adapter accepts any ``Callable[[str], str]``. This client is
    provided only as a convenience for quick experiments and examples.
    """

    api_key: str
    model: str = "gpt-4.1-mini"
    base_url: str = "https://api.openai.com/v1/chat/completions"
    system_prompt: str = (
        "You are a precise assistant that converts natural-language access-control "
        "requirements into valid JSON that follows the requested schema exactly."
    )
    temperature: float = 0.0

    def __call__(self, prompt: str) -> str:
        """Execute a chat-completions request and return the text content."""
        if requests is None:
            raise RuntimeError(
                "The optional 'requests' dependency is required to use "
                "OpenAICompatibleChatClient."
            )

        response = requests.post(
            self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "temperature": self.temperature,
                "messages": [
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=60,
        )
        response.raise_for_status()
        payload = response.json()
        try:
            return payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:  # pragma: no cover - defensive
            raise RuntimeError("Unexpected OpenAI-compatible response payload") from exc


class LLMPolicyAdapter:
    """Convert NL policy descriptions into validated BESSER policy models."""

    def backend_policy_model_from_nl(
        self,
        policy_description: str,
        domain_model: DomainModel,
        completion_fn: CompletionFn,
        policy_name: str = "GeneratedBackendPolicy",
    ) -> Policy:
        """Generate a backend ``Policy`` model from NL input via an LLM callable."""
        prompt = self.build_backend_prompt(policy_description, domain_model, policy_name)
        raw_response = completion_fn(prompt)
        spec = self._parse_json_payload(raw_response)
        return self.backend_policy_from_spec(spec, domain_model, default_policy_name=policy_name)

    def validated_backend_policy_model_from_nl(
        self,
        policy_description: str,
        domain_model: DomainModel,
        completion_fn: CompletionFn,
        policy_name: str = "GeneratedBackendPolicy",
    ) -> tuple[Policy, List[Dict[str, str]]]:
        """Generate and validate a backend policy model from NL input.

        This method implements the intended pipeline stage:
        NL -> LLM draft -> BESSER Policy model -> validation.
        Runtime JSON generation is performed later by the existing generators.
        """
        policy = self.backend_policy_model_from_nl(
            policy_description,
            domain_model,
            completion_fn,
            policy_name=policy_name,
        )
        issues = self.validate_policy_model(policy, label="Backend policy model")
        return policy, issues

    def validate_policy_model(self, policy: Policy, label: str = "Policy model") -> List[Dict[str, str]]:
        """Validate a generated policy model and raise on blocking errors.

        Warnings are returned to the caller for reporting, but ``ERROR`` issues
        stop the NL-to-policy pipeline before runtime JSON generation.
        """
        issues = validate_policy(policy)
        errors = [issue for issue in issues if issue.get("level") == "ERROR"]
        if errors:
            raise PolicySpecificationError(
                f"{label} contains validation errors and cannot proceed to JSON generation."
            )
        return issues

    def build_backend_prompt(
        self,
        policy_description: str,
        domain_model: DomainModel,
        policy_name: str = "GeneratedBackendPolicy",
    ) -> str:
        """Build a constrained prompt for backend policy-model drafting."""
        entities = self._domain_classes(domain_model)
        entity_lines = []
        for class_name, class_obj in sorted(entities.items()):
            fields = sorted(attr.name for attr in getattr(class_obj, "attributes", []) or [])
            entity_lines.append(f"- {class_name}: fields={fields}")

        return (
            "Task: Convert the following natural-language backend access-control "
            "description into a structured policy-model draft for BESSER.\n\n"
            f"Policy name: {policy_name}\n"
            "Available entities and fields:\n"
            + "\n".join(entity_lines)
            + "\n\n"
            "Return JSON only as an intermediate structured representation. "
            "Do not include explanations or markdown fences.\n"
            "This JSON will be converted into BESSER Policy objects, validated, "
            "and only then serialized into runtime JSON artifacts.\n"
            "Allowed rule resource kinds:\n"
            "- entity_view: requires entity\n"
            "- entity_action: requires entity and action in {create, edit, delete}\n"
            "- field: requires entity and field\n"
            "- field_set: requires entity and fields\n\n"
            "Allowed effects: ALLOW, DENY\n"
            "Allowed permissions: VIEW, CREATE, EDIT, DELETE\n\n"
            "Return this intermediate schema exactly:\n"
            "{\n"
            '  "policy_id": "optional string",\n'
            '  "policy_name": "optional string",\n'
            '  "priority": 1,\n'
            '  "roles": ["RoleName"],\n'
            '  "rules": [\n'
            "    {\n"
            '      "id": "optional string",\n'
            '      "name": "optional string",\n'
            '      "role": "RoleName",\n'
            '      "effect": "ALLOW",\n'
            '      "permission": "VIEW",\n'
            '      "resource_kind": "entity_view",\n'
            '      "entity": "EntityName"\n'
            "    }\n"
            "  ]\n"
            "}\n\n"
            "Natural-language policy description:\n"
            f"{policy_description}\n"
        )

    def build_gui_prompt(
        self,
        policy_description: str,
        gui_model: GUIModel,
        domain_model: Optional[DomainModel] = None,
        policy_name: str = "GeneratedGUIPolicy",
    ) -> str:
        """Build a constrained prompt for GUI policy-model drafting."""
        screens = sorted(self._gui_screens(gui_model))
        fields = []
        if domain_model is not None:
            for class_name, class_obj in sorted(self._domain_classes(domain_model).items()):
                for attr in sorted(getattr(class_obj, "attributes", []) or [], key=lambda item: item.name):
                    fields.append(f"{class_name}.{attr.name}")

        return (
            "Task: Convert the following natural-language GUI policy description "
            "into a structured GUI policy-model draft for BESSER.\n\n"
            f"Policy name: {policy_name}\n"
            f"Available screens: {screens}\n"
            f"Available data fields: {fields}\n\n"
            "Return JSON only as an intermediate structured representation. "
            "Do not include explanations or markdown fences.\n"
            "This JSON will be converted into BESSER Policy objects, validated, "
            "and only then serialized into gui_policies.json.\n"
            "Allowed rule resource kinds:\n"
            "- screen: requires screen\n"
            "- field: requires entity and field\n"
            "- button: requires button_name and optional button_label\n\n"
            "Allowed effects: ALLOW, DENY\n"
            "Allowed permissions: VIEW, HIDE, ENABLE, DISABLE, MASK\n\n"
            "Return this intermediate schema exactly:\n"
            "{\n"
            '  "policy_id": "optional string",\n'
            '  "policy_name": "optional string",\n'
            '  "priority": 1,\n'
            '  "roles": ["RoleName"],\n'
            '  "rules": [\n'
            "    {\n"
            '      "id": "optional string",\n'
            '      "name": "optional string",\n'
            '      "role": "RoleName",\n'
            '      "effect": "ALLOW",\n'
            '      "permission": "VIEW",\n'
            '      "resource_kind": "screen",\n'
            '      "screen": "ScreenName"\n'
            "    }\n"
            "  ]\n"
            "}\n\n"
            "Natural-language policy description:\n"
            f"{policy_description}\n"
        )

    def backend_policy_from_nl(
        self,
        policy_description: str,
        domain_model: DomainModel,
        completion_fn: CompletionFn,
        policy_name: str = "GeneratedBackendPolicy",
    ) -> Policy:
        """Backward-compatible alias for ``backend_policy_model_from_nl``."""
        return self.backend_policy_model_from_nl(
            policy_description,
            domain_model,
            completion_fn,
            policy_name=policy_name,
        )

    def validated_backend_policy_from_nl(
        self,
        policy_description: str,
        domain_model: DomainModel,
        completion_fn: CompletionFn,
        policy_name: str = "GeneratedBackendPolicy",
    ) -> tuple[Policy, List[Dict[str, str]]]:
        """Backward-compatible alias for ``validated_backend_policy_model_from_nl``."""
        return self.validated_backend_policy_model_from_nl(
            policy_description,
            domain_model,
            completion_fn,
            policy_name=policy_name,
        )

    def gui_policy_model_from_nl(
        self,
        policy_description: str,
        gui_model: GUIModel,
        completion_fn: CompletionFn,
        domain_model: Optional[DomainModel] = None,
        policy_name: str = "GeneratedGUIPolicy",
        extra_buttons: Optional[Mapping[str, Button]] = None,
    ) -> Policy:
        """Generate a GUI ``Policy`` model from NL input via an LLM callable."""
        # pylint: disable=too-many-arguments
        prompt = self.build_gui_prompt(policy_description, gui_model, domain_model, policy_name)
        raw_response = completion_fn(prompt)
        spec = self._parse_json_payload(raw_response)
        return self.gui_policy_from_spec(
            spec,
            gui_model,
            domain_model=domain_model,
            default_policy_name=policy_name,
            extra_buttons=extra_buttons,
        )

    def gui_policy_from_nl(
        self,
        policy_description: str,
        gui_model: GUIModel,
        completion_fn: CompletionFn,
        domain_model: Optional[DomainModel] = None,
        policy_name: str = "GeneratedGUIPolicy",
        extra_buttons: Optional[Mapping[str, Button]] = None,
    ) -> Policy:
        """Backward-compatible alias for ``gui_policy_model_from_nl``."""
        return self.gui_policy_model_from_nl(
            policy_description,
            gui_model,
            completion_fn,
            domain_model=domain_model,
            policy_name=policy_name,
            extra_buttons=extra_buttons,
        )

    def validated_gui_policy_model_from_nl(
        self,
        policy_description: str,
        gui_model: GUIModel,
        completion_fn: CompletionFn,
        domain_model: Optional[DomainModel] = None,
        policy_name: str = "GeneratedGUIPolicy",
        extra_buttons: Optional[Mapping[str, Button]] = None,
    ) -> tuple[Policy, List[Dict[str, str]]]:
        """Generate and validate a GUI policy model from NL input.

        This method implements the intended pipeline stage:
        NL -> LLM draft -> BESSER Policy model -> validation.
        Runtime JSON generation is performed later by the existing generators.
        """
        policy = self.gui_policy_model_from_nl(
            policy_description,
            gui_model,
            completion_fn,
            domain_model=domain_model,
            policy_name=policy_name,
            extra_buttons=extra_buttons,
        )
        issues = self.validate_policy_model(policy, label="GUI policy model")
        return policy, issues

    def validated_gui_policy_from_nl(
        self,
        policy_description: str,
        gui_model: GUIModel,
        completion_fn: CompletionFn,
        domain_model: Optional[DomainModel] = None,
        policy_name: str = "GeneratedGUIPolicy",
        extra_buttons: Optional[Mapping[str, Button]] = None,
    ) -> tuple[Policy, List[Dict[str, str]]]:
        """Backward-compatible alias for ``validated_gui_policy_model_from_nl``."""
        return self.validated_gui_policy_model_from_nl(
            policy_description,
            gui_model,
            completion_fn,
            domain_model=domain_model,
            policy_name=policy_name,
            extra_buttons=extra_buttons,
        )

    def backend_policy_from_spec(
        self,
        spec: Mapping[str, Any],
        domain_model: DomainModel,
        default_policy_name: str = "GeneratedBackendPolicy",
    ) -> Policy:
        """Build a backend ``Policy`` from a structured JSON-like spec."""
        # pylint: disable=too-many-locals
        entity_map = self._domain_classes(domain_model)
        property_map = self._domain_properties(domain_model)
        roles = self._build_roles(spec.get("roles", []), spec.get("rules", []))
        rules = []

        for index, rule_spec in enumerate(spec.get("rules", []), start=1):
            role_name = self._require_value(rule_spec, "role")
            role = roles[self._role_key(role_name)]
            permission = self._enum_value(PermissionType, self._require_value(rule_spec, "permission"))
            effect = self._enum_value(EffectType, self._require_value(rule_spec, "effect"))
            resource_kind = self._require_value(rule_spec, "resource_kind")
            resource = self._resolve_backend_resource(resource_kind, rule_spec, entity_map, property_map)

            rules.append(
                PolicyRule(
                    id=rule_spec.get("id") or f"backend_rule_{index}",
                    name=rule_spec.get("name") or f"BackendRule{index}",
                    effect=effect,
                    subject=role,
                    resource=resource,
                    permission=permission,
                )
            )

        return Policy(
            id=spec.get("policy_id") or self._slug(default_policy_name, prefix="policy"),
            name=spec.get("policy_name") or default_policy_name,
            priority=int(spec.get("priority", 1)),
            rules=rules,
        )

    def gui_policy_from_spec(
        self,
        spec: Mapping[str, Any],
        gui_model: GUIModel,
        domain_model: Optional[DomainModel] = None,
        default_policy_name: str = "GeneratedGUIPolicy",
        extra_buttons: Optional[Mapping[str, Button]] = None,
    ) -> Policy:
        """Build a GUI ``Policy`` from a structured JSON-like spec."""
        # pylint: disable=too-many-arguments,too-many-locals
        screen_map = self._gui_screen_map(gui_model)
        class_map = self._domain_classes(domain_model) if domain_model is not None else {}
        property_map = self._domain_properties(domain_model) if domain_model is not None else {}
        button_map = dict(extra_buttons or {})
        roles = self._build_roles(spec.get("roles", []), spec.get("rules", []))
        rules = []

        for index, rule_spec in enumerate(spec.get("rules", []), start=1):
            role_name = self._require_value(rule_spec, "role")
            role = roles[self._role_key(role_name)]
            permission = self._enum_value(PermissionType, self._require_value(rule_spec, "permission"))
            effect = self._enum_value(EffectType, self._require_value(rule_spec, "effect"))
            resource_kind = self._require_value(rule_spec, "resource_kind")
            resource = self._resolve_gui_resource(
                resource_kind,
                rule_spec,
                screen_map,
                class_map,
                property_map,
                button_map,
            )

            rules.append(
                PolicyRule(
                    id=rule_spec.get("id") or f"gui_rule_{index}",
                    name=rule_spec.get("name") or f"GuiRule{index}",
                    effect=effect,
                    subject=role,
                    resource=resource,
                    permission=permission,
                )
            )

        return Policy(
            id=spec.get("policy_id") or self._slug(default_policy_name, prefix="policy"),
            name=spec.get("policy_name") or default_policy_name,
            priority=int(spec.get("priority", 1)),
            rules=rules,
        )

    def _resolve_backend_resource(
        self,
        resource_kind: str,
        rule_spec: Mapping[str, Any],
        entity_map: Mapping[str, Class],
        property_map: Mapping[str, Property],
    ) -> Any:
        resource_kind = resource_kind.strip().lower()

        if resource_kind == "entity_view":
            entity_name = self._require_value(rule_spec, "entity")
            entity = self._lookup(entity_map, entity_name, "entity")
            return _BackendResource(
                id=f"{self._slug(entity.name)}_list_view",
                name=entity.name,
            )

        if resource_kind == "entity_action":
            entity_name = self._require_value(rule_spec, "entity")
            action_name = self._require_value(rule_spec, "action").strip().lower()
            if action_name not in {"create", "edit", "delete"}:
                raise PolicySpecificationError(
                    f"Unsupported backend action '{action_name}'. "
                    "Expected one of create/edit/delete."
                )
            entity = self._lookup(entity_map, entity_name, "entity")
            return _BackendResource(
                id=f"{self._slug(entity.name)}_{action_name}_action",
                name=entity.name,
            )

        if resource_kind == "field":
            entity_name = self._require_value(rule_spec, "entity")
            field_name = self._require_value(rule_spec, "field")
            return self._lookup(property_map, f"{entity_name}.{field_name}", "field")

        if resource_kind == "field_set":
            entity_name = self._require_value(rule_spec, "entity")
            fields = rule_spec.get("fields") or []
            if not isinstance(fields, list) or not fields:
                raise PolicySpecificationError("field_set requires a non-empty 'fields' list")
            return [self._lookup(property_map, f"{entity_name}.{field_name}", "field") for field_name in fields]

        raise PolicySpecificationError(f"Unsupported backend resource_kind '{resource_kind}'")

    def _resolve_gui_resource(
        self,
        resource_kind: str,
        rule_spec: Mapping[str, Any],
        screen_map: Mapping[str, Screen],
        class_map: Mapping[str, Class],
        property_map: Mapping[str, Property],
        button_map: Dict[str, Button],
    ) -> Any:
        # pylint: disable=too-many-arguments
        resource_kind = resource_kind.strip().lower()

        if resource_kind == "screen":
            screen_name = self._require_value(rule_spec, "screen")
            if self._key(screen_name) in screen_map:
                return screen_map[self._key(screen_name)]
            if self._key(screen_name) in class_map:
                return class_map[self._key(screen_name)]
            raise PolicySpecificationError(f"Unknown screen '{screen_name}'")

        if resource_kind == "field":
            entity_name = self._require_value(rule_spec, "entity")
            field_name = self._require_value(rule_spec, "field")
            return self._lookup(property_map, f"{entity_name}.{field_name}", "field")

        if resource_kind == "button":
            button_name = self._require_value(rule_spec, "button_name")
            key = self._key(button_name)
            if key not in button_map:
                button_map[key] = Button(
                    name=button_name,
                    description="Generated from natural-language GUI policy input",
                    label=rule_spec.get("button_label") or button_name,
                    buttonType=ButtonType.CustomizableButton,
                    actionType=ButtonActionType.Navigate,
                )
            return button_map[key]

        raise PolicySpecificationError(f"Unsupported GUI resource_kind '{resource_kind}'")

    def _build_roles(
        self,
        raw_roles: Iterable[Any],
        raw_rules: Iterable[Mapping[str, Any]],
    ) -> Dict[str, Role]:
        roles: Dict[str, Role] = {}

        for role_item in raw_roles:
            if isinstance(role_item, str):
                role_name = role_item
                role_id = self._role_id(role_name)
            elif isinstance(role_item, Mapping):
                role_name = self._require_value(role_item, "name")
                role_id = role_item.get("id") or self._role_id(role_name)
            else:
                raise PolicySpecificationError("Roles must be strings or objects with a 'name'")
            roles[self._role_key(role_name)] = Role(id=role_id, name=role_name)

        for rule_item in raw_rules:
            role_name = rule_item.get("role")
            if role_name and self._role_key(role_name) not in roles:
                roles[self._role_key(role_name)] = Role(id=self._role_id(role_name), name=role_name)

        if not roles:
            raise PolicySpecificationError("At least one role is required in the generated policy")
        return roles

    def _parse_json_payload(self, raw_response: str) -> Dict[str, Any]:
        """Parse the intermediate structured draft returned by the LLM.

        The LLM returns JSON only as a transport format for a policy-model draft.
        This is not the final runtime JSON artifact used by the generated app.
        """
        match = re.search(r"```json\s*(\{.*?\})\s*```", raw_response, flags=re.DOTALL)
        candidate = match.group(1) if match else raw_response.strip()
        try:
            payload = json.loads(candidate)
        except json.JSONDecodeError as exc:
            raise PolicySpecificationError("LLM response is not valid JSON") from exc
        if not isinstance(payload, dict):
            raise PolicySpecificationError("LLM response must decode to a JSON object")
        return payload

    def _domain_classes(self, domain_model: Optional[DomainModel]) -> Dict[str, Class]:
        if domain_model is None:
            return {}
        classes = {}
        for item in getattr(domain_model, "types", []) or []:
            if isinstance(item, Class):
                classes[self._key(item.name)] = item
        return classes

    def _domain_properties(self, domain_model: Optional[DomainModel]) -> Dict[str, Property]:
        properties = {}
        for class_obj in self._domain_classes(domain_model).values():
            for attr in getattr(class_obj, "attributes", []) or []:
                attr.owner = class_obj
                properties[self._key(f"{class_obj.name}.{attr.name}")] = attr
        return properties

    def _gui_screen_map(self, gui_model: GUIModel) -> Dict[str, Screen]:
        screens = {}
        for module in getattr(gui_model, "modules", []) or []:
            for screen in getattr(module, "screens", []) or []:
                screens[self._key(screen.name)] = screen
        return screens

    def _gui_screens(self, gui_model: GUIModel) -> List[str]:
        return [screen.name for screen in self._gui_screen_map(gui_model).values()]

    @staticmethod
    def _require_value(payload: Mapping[str, Any], key: str) -> Any:
        value = payload.get(key)
        if value in (None, ""):
            raise PolicySpecificationError(f"Missing required field '{key}' in LLM policy spec")
        return value

    @staticmethod
    def _enum_value(enum_cls, raw_value: str):
        try:
            return enum_cls[str(raw_value).strip().upper()]
        except KeyError as exc:
            allowed = ", ".join(item.name for item in enum_cls)
            raise PolicySpecificationError(
                f"Unsupported value '{raw_value}' for {enum_cls.__name__}. Allowed: {allowed}"
            ) from exc

    def _lookup(self, mapping: Mapping[str, Any], raw_key: str, label: str) -> Any:
        key = self._key(raw_key)
        if key not in mapping:
            allowed = ", ".join(sorted(mapping.keys()))
            raise PolicySpecificationError(f"Unknown {label} '{raw_key}'. Known values: {allowed}")
        return mapping[key]

    @staticmethod
    def _key(value: str) -> str:
        return str(value).strip().lower().replace("_", " ").replace(".", " ").replace("-", " ")

    def _role_key(self, value: str) -> str:
        return self._key(value)

    def _role_id(self, role_name: str) -> str:
        return self._slug(role_name, prefix="role")

    @staticmethod
    def _slug(value: str, prefix: Optional[str] = None) -> str:
        token = re.sub(r"[^a-zA-Z0-9]+", "_", str(value).strip()).strip("_").lower() or "generated"
        return f"{prefix}_{token}" if prefix else token


def load_openai_client_from_env(
    model: str = "gpt-4.1-mini",
    api_key_env: str = "OPENAI_API_KEY",
    base_url_env: str = "OPENAI_BASE_URL",
) -> OpenAICompatibleChatClient:
    """Create an OpenAI-compatible client from environment variables."""
    api_key = os.environ.get(api_key_env)
    if not api_key:
        raise RuntimeError(f"Environment variable {api_key_env} is required")
    base_url = os.environ.get(base_url_env, OpenAICompatibleChatClient.base_url)
    return OpenAICompatibleChatClient(api_key=api_key, model=model, base_url=base_url)
