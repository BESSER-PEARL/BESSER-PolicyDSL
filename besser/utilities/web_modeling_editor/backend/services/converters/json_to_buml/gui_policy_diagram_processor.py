"""Convert the ``guiPolicy`` field authored in the WME GUI No-Code diagram into
a BUML GUI-level :class:`Policy` model.

The WME stores GUI access-control rules on the ``GUINoCodeDiagram`` object (next
to its GrapesJS ``model`` field) using the following shape::

    "guiPolicy": {
        "customRoles": ["CustomRole"],   # extra roles not in the class diagram
        "rules": [
            {
                "elementName": "Book",          # page / button label / field name
                "elementType": "screen",        # "screen" | "button" | "field"
                "roleName": "Student",
                "effect": "DENY",               # "ALLOW" | "DENY"
                "permission": "VIEW"            # "VIEW" | "MASK" | "ENABLE"
            }
        ]
    }

The produced :class:`Policy` uses ``_GuiResource`` shims whose
``_gui_resource_type`` attribute is recognised by the duck-typing fallback
added to ``GUIPolicyJSONGenerator._classify_resource()``.  The generator then
produces ``gui_policies.json`` and ``page_builder.py`` emits the corresponding
``useGUIPolicy()`` hooks in the generated React pages.
"""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Optional

from besser.BUML.metamodel.policy_aware.policy_aware import (
    EffectType, PermissionType, Policy, PolicyRule, Role,
)

logger = logging.getLogger(__name__)

_PERMISSION_MAP: Dict[str, PermissionType] = {
    "VIEW": PermissionType.VIEW,
    "MASK": PermissionType.MASK,
    "ENABLE": PermissionType.ENABLE,
}

_EFFECT_MAP: Dict[str, EffectType] = {
    "ALLOW": EffectType.ALLOW,
    "DENY": EffectType.DENY,
}


class _GuiResource:
    """Lightweight resource shim for GUI policy elements.

    Recognised by the duck-typing fallback in
    ``GUIPolicyJSONGenerator._classify_resource()`` via the
    ``_gui_resource_type`` attribute.
    """

    def __init__(self, name: str, resource_type: str) -> None:
        self.name = name
        self._gui_resource_type = resource_type  # "screen" | "button" | "field"

    def __repr__(self) -> str:
        return f"_GuiResource(name={self.name!r}, type={self._gui_resource_type!r})"


def _slug(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value).strip("_")
    return value or "resource"


def _role_id(role_name: str) -> str:
    return f"role_{_slug(role_name)}"


def build_gui_policy_from_gui_diagram(gui_diagram_data: dict) -> Optional[Policy]:
    """Build a BESSER GUI :class:`Policy` from a WME GUI diagram's ``guiPolicy`` field.

    Parameters
    ----------
    gui_diagram_data:
        The ``model_dump()`` of a ``ProjectDiagram`` (GUINoCodeDiagram).
        Expected to contain a top-level ``"guiPolicy"`` key.

    Returns
    -------
    Policy | None
        A populated :class:`Policy` if any GUI policy rules were found,
        ``None`` otherwise.
    """
    gui_policy = gui_diagram_data.get("guiPolicy") or gui_diagram_data.get("gui_policy")
    if not gui_policy:
        return None

    raw_rules: List[dict] = gui_policy.get("rules") or []
    if not raw_rules:
        return None

    # Collect unique roles in declaration order.
    role_objects: Dict[str, Role] = {}

    def _get_or_create_role(role_name: str) -> Role:
        if role_name not in role_objects:
            role_objects[role_name] = Role(id=_role_id(role_name), name=role_name)
        return role_objects[role_name]

    policy_rules: List[PolicyRule] = []
    rule_counter: Dict[str, int] = {}

    for raw in raw_rules:
        element_name: str = raw.get("elementName") or ""
        element_type: str = raw.get("elementType") or "screen"  # screen|button|field|widget
        role_name: str = raw.get("roleName") or ""
        effect_str: str = (raw.get("effect") or "DENY").upper()
        permission_str: str = (raw.get("permission") or "VIEW").upper()

        if not element_name or not role_name:
            logger.warning("Skipping GUI policy rule with missing elementName or roleName: %s", raw)
            continue

        effect = _EFFECT_MAP.get(effect_str)
        permission = _PERMISSION_MAP.get(permission_str)
        if effect is None or permission is None:
            logger.warning(
                "Skipping GUI policy rule with unknown effect=%r or permission=%r",
                effect_str, permission_str,
            )
            continue

        role = _get_or_create_role(role_name)
        resource = _GuiResource(name=element_name, resource_type=element_type)

        # Build a deterministic rule id.
        base_id = f"gui_{_slug(role_name)}_{permission_str.lower()}_{_slug(element_name)}"
        rule_counter[base_id] = rule_counter.get(base_id, 0) + 1
        count = rule_counter[base_id]
        rule_id = base_id if count == 1 else f"{base_id}_{count}"

        policy_rules.append(PolicyRule(
            id=rule_id,
            name=rule_id.replace("_", " ").title(),
            effect=effect,
            subject=role,
            resource=resource,
            permission=permission,
        ))

    if not policy_rules:
        return None

    # Collect the complete role list in priority order:
    # 1. allRoles (saved by GUI panel: full union of diagram + custom roles at save time)
    # 2. customRoles (user-added roles in GUI panel)
    # 3. roles derived from rules
    # This ensures roles with no GUI rules still appear in the generated app.
    all_roles_field: List[str] = gui_policy.get("allRoles") or []
    custom_roles_list: List[str] = gui_policy.get("customRoles") or []
    all_role_names: List[str] = list(dict.fromkeys(
        list(role_objects.keys())
        + [r for r in all_roles_field if r not in role_objects]
        + [r for r in custom_roles_list if r not in role_objects]
    ))

    logger.info(
        "Built GUI policy with %d rule(s) for roles: %s",
        len(policy_rules),
        all_role_names,
    )

    policy = Policy(
        id="gui_policy_generated",
        name="GUIPolicyGenerated",
        priority=1,
        rules=policy_rules,
    )
    policy._gui_all_role_names = all_role_names
    return policy
