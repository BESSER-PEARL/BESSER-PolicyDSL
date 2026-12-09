"""Convert authored per-class access policies (Class Diagram JSON) into a BUML
policy-aware :class:`Policy` model.

The web editor stores an access-control matrix on each class element under a
``policies`` key (see the ``UMLClassifier`` frontend change)::

    "policies": {
        "rules": {
            "Librarian": {
                "view": "allow", "create": "allow",
                "edit": "allow", "delete": "allow",
                "fields": ["title", "pages", "release"]
            },
            "Student": { "view": "allow", "edit": "deny", ... }
        }
    }

This module walks those matrices and produces a single :class:`Policy` whose
rules use the *conventional resource id strings* the generated app matches
against (mirrors ``scripts/policy_model_new_version.py``):

    ``<entity>_list_view`` (VIEW), ``<entity>_create_action`` (CREATE),
    ``<entity>_edit_action`` (EDIT), ``<entity>_delete_action`` (DELETE)

Field-visibility rules carry a *list* of resources whose ``.name`` are the
viewable attribute names; :class:`PolicyJSONGenerator` serializes those to a
JSON array. ``BackendResource``/``FieldResource`` are lightweight shims because
the metamodel no longer defines a ``Resource`` class.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from besser.BUML.metamodel.policy_aware.policy_aware import (
    EffectType, PermissionType, Policy, PolicyRule, Role,
)

logger = logging.getLogger(__name__)


# Matrix column -> (resource id suffix, permission). ``view`` maps to the
# list-view screen resource; the others to the corresponding action buttons.
_ACTION_SPEC = {
    "view": ("list_view", PermissionType.VIEW),
    "create": ("create_action", PermissionType.CREATE),
    "edit": ("edit_action", PermissionType.EDIT),
    "delete": ("delete_action", PermissionType.DELETE),
}


class _NamedResource:
    """Minimal resource shim carrying a stable ``id``/``name`` string."""

    def __init__(self, id: str, name: Optional[str] = None):
        self.id = id
        self.name = name or id

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"_NamedResource(id='{self.id}')"


def _slug(value: str) -> str:
    """Lowercase, filesystem/identifier-safe slug (``Book`` -> ``book``)."""
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value).strip("_")
    return value or "resource"


def _role_id(role_name: str) -> str:
    return f"role_{_slug(role_name)}"


def _attribute_names(class_element: dict, elements: Dict[str, Any]) -> List[str]:
    """Resolve a class element's attribute display names from the element map."""
    names: List[str] = []
    for attr_id in class_element.get("attributes", []) or []:
        attr = elements.get(attr_id)
        if not attr:
            continue
        raw = (attr.get("name") or "").strip()
        if not raw:
            continue
        # Legacy names may look like "+ title: str"; keep just the identifier.
        raw = raw.lstrip("+-#~ ").strip()
        raw = raw.split(":", 1)[0].strip()
        if raw:
            names.append(raw)
    return names


def build_policy_from_class_diagram(class_diagram_json: dict) -> Optional[Policy]:
    """Build a backend :class:`Policy` from a Class Diagram JSON payload.

    Returns ``None`` when:
    - ``model.policyEnabled`` is explicitly ``False`` (access control toggled OFF in
      the editor — everyone has full access to all class data), or
    - no class carries an access-control matrix (no rules were defined).

    Callers receive ``None`` and generate a plain, unrestricted app unchanged.
    """
    if not isinstance(class_diagram_json, dict):
        return None

    model_root = class_diagram_json.get("model") or {}
    if not isinstance(model_root, dict):
        return None

    # Honour the diagram-level access-control toggle.  When the user has
    # explicitly disabled enforcement (policyEnabled=False) we skip policy
    # extraction entirely so the generated app has no access restrictions.
    policy_enabled = model_root.get("policyEnabled")
    if policy_enabled is False:
        logger.debug("Access-control enforcement is disabled for this diagram — skipping policy extraction")
        return None

    elements = model_root.get("elements", {}) or {}
    if not isinstance(elements, dict):
        return None

    roles_by_id: Dict[str, Role] = {}
    rules: List[PolicyRule] = []

    for element in elements.values():
        if not isinstance(element, dict):
            continue
        if element.get("type") not in ("Class", "AbstractClass"):
            continue

        policies = element.get("policies") or {}
        # Honour the per-element enabled flag set by the WME toggle.
        # enabled=False (explicitly set) means the user disabled access-control
        # for this element; enabled=None/True means "active" (default behaviour).
        if isinstance(policies, dict) and policies.get("enabled") is False:
            continue
        rule_map = policies.get("rules") if isinstance(policies, dict) else None
        if not isinstance(rule_map, dict) or not rule_map:
            continue

        entity = _slug(element.get("name", ""))
        all_fields = _attribute_names(element, elements)

        for raw_role_name, role_rules in rule_map.items():
            if not isinstance(role_rules, dict):
                continue
            # Normalize role names so the generated policy has a single,
            # authoritative role registry: trim whitespace, skip empties, and
            # dedupe case-insensitively via the slugged role id (e.g. "Faculty"
            # and "faculty" collapse to role_faculty).
            role_name = str(raw_role_name).strip()
            if not role_name:
                continue
            role = roles_by_id.get(_role_id(role_name))
            if role is None:
                role = Role(id=_role_id(role_name), name=role_name)
                roles_by_id[role.id] = role

            # Action rules (view/create/edit/delete).
            for action, (suffix, permission) in _ACTION_SPEC.items():
                effect_str = role_rules.get(action)
                if effect_str not in ("allow", "deny"):
                    continue
                effect = EffectType.ALLOW if effect_str == "allow" else EffectType.DENY
                resource_id = f"{entity}_{suffix}"
                rule_id = f"rule_{_slug(role_name)}_{action}_{entity}"
                rules.append(PolicyRule(
                    id=rule_id,
                    name=f"{role_name}_{action}_{entity}",
                    effect=effect,
                    subject=role,
                    resource=_NamedResource(id=resource_id),
                    permission=permission,
                ))

            # Field-visibility rule: default to all attributes when unspecified.
            fields = role_rules.get("fields")
            if not fields:
                fields = all_fields
            if fields:
                # Entity-scope each attribute (``author.name``) so the generated
                # app can distinguish field visibility per entity instead of
                # sharing a flat, global attribute allow-list across all pages.
                rules.append(PolicyRule(
                    id=f"rule_{_slug(role_name)}_fields_{entity}",
                    name=f"{role_name}_fields_{entity}",
                    effect=EffectType.ALLOW,
                    subject=role,
                    resource=[_NamedResource(id=f"{entity}.{f}", name=f"{entity}.{f}") for f in fields],
                    permission=PermissionType.VIEW,
                ))

    # Ensure every role declared in the user-role model exists in the registry.
    # This matters even when a role has no policy rules yet — the generated app
    # still needs to know the full role list for JWT token validation and GUI
    # policy enforcement.
    user_role_model = class_diagram_json.get("userRoleModel") or {}
    declared_roles: list = user_role_model.get("roles") or []
    for role_def in declared_roles:
        if not isinstance(role_def, dict):
            continue
        role_name = str(role_def.get("name") or "").strip()
        if not role_name:
            continue
        rid = _role_id(role_name)
        if rid not in roles_by_id:
            roles_by_id[rid] = Role(id=rid, name=role_name)

    if not rules and not roles_by_id:
        return None

    policy = Policy(
        id="policy_generated",
        name="GeneratedPolicy",
        priority=1,
        rules=rules,
    )

    # Attach user-role assignments as metadata so the WebAppGenerator can emit
    # a ``user_roles.json`` seed file (login defaults, test fixtures, etc.).
    declared_users: list = user_role_model.get("users") or []
    if declared_users:
        role_name_by_id = {rd.get("id"): rd.get("name") for rd in declared_roles if isinstance(rd, dict)}
        user_role_assignments = []
        for user_def in declared_users:
            if not isinstance(user_def, dict):
                continue
            user_name = str(user_def.get("name") or "").strip()
            if not user_name:
                continue
            user_email = str(user_def.get("email") or "").strip() or None
            assigned_role_names = [
                role_name_by_id.get(rid)
                for rid in (user_def.get("roleIds") or [])
                if role_name_by_id.get(rid)
            ]
            user_role_assignments.append({
                "username": user_name,
                "email": user_email,
                "roles": assigned_role_names,
            })
        policy._user_role_assignments = user_role_assignments  # type: ignore[attr-defined]

    # Attach all declared role names so generators can enumerate them without
    # traversing rules (useful for empty-role-set edge cases).
    policy._all_role_names = [r.name for r in roles_by_id.values()]  # type: ignore[attr-defined]

    logger.info("Built policy model with %d rules across %d roles (%d users assigned)",
                len(rules), len(roles_by_id),
                len(getattr(policy, "_user_role_assignments", [])))
    return policy
