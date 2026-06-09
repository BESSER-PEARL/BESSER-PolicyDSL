"""
PolicyML Policy Validator
=========================
Validates a PolicyML Policy object for conflicts, logical inconsistencies,
and common authoring mistakes. Reports errors (must fix) and warnings
(should review) to the user before code generation.

Usage:
    from policy_validator import validate_policy
    issues = validate_policy(my_policy)
    # issues is a list of dicts: {"level": "ERROR"|"WARNING", "code": "...", "message": "..."}

Or run standalone:
    python policy_validator.py
"""

from __future__ import annotations

import sys
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from besser.BUML.metamodel.structural import Class, Property

try:
    from besser.BUML.metamodel.gui import Button, Screen
except ImportError:  # pragma: no cover
    Button = None  # type: ignore[assignment]
    Screen = None  # type: ignore[assignment]

from besser.BUML.metamodel.policy_aware.policy_aware import (
    EffectType,
    PermissionType,
    Policy,
    PolicyRule,
)

# ── Resource classification (mirrors GUIPolicyJSONGenerator logic) ──────

def _classify_resource(resource: Any) -> Tuple[str, str]:
    """Classify a policy rule resource into (name, type)."""
    name = str(resource)
    res_type = "unknown"

    if Screen and isinstance(resource, Screen):
        name = resource.name
        res_type = "screen"
    elif isinstance(resource, Class):
        name = resource.name
        res_type = "screen"
    elif Button and isinstance(resource, Button):
        name = resource.name
        res_type = "button"
    elif isinstance(resource, Property):
        owner_name = getattr(resource.owner, "name", "") if resource.owner else ""
        name = f"{owner_name}_{resource.name}" if owner_name else resource.name
        res_type = "field"
    elif isinstance(resource, (list, tuple, set)):
        name = "<attribute-list>"
        res_type = "field-list"
    elif hasattr(resource, "name"):
        name = resource.name
        res_type = "component"

    return name, res_type


def _get_resource_entity(resource: Any) -> Optional[str]:
    """Infer the entity (screen) a resource belongs to."""
    if isinstance(resource, Class):
        return resource.name
    if isinstance(resource, Property):
        owner = getattr(resource, "owner", None)
        return owner.name if owner and hasattr(owner, "name") else None
    if Button and isinstance(resource, Button):
        name_lower = resource.name.lower()
        # Try to extract entity from button name (e.g. "bookEditButton" -> "book")
        for suffix in ("editbutton", "addbutton", "addingbutton", "deletebutton",
                        "createbutton", "removebutton"):
            if name_lower.endswith(suffix):
                return name_lower[: -len(suffix)].capitalize() or None
        return None
    if Screen and isinstance(resource, Screen):
        return resource.name
    return None


# ── Permission semantics ─────────────────────────────────────────────────

# Permissions that imply read/view access to a resource
_WRITE_PERMISSIONS = {
    PermissionType.EDIT,
    PermissionType.CREATE,
    PermissionType.DELETE,
    PermissionType.EXECUTE,
}

# Permissions that grant visibility
_VIEW_PERMISSIONS = {PermissionType.VIEW, PermissionType.ENABLE}

# Permissions that deny visibility
_HIDE_PERMISSIONS = {PermissionType.HIDE}

# Permission pairs that are semantically contradictory on the same resource
_CONTRADICTORY_PAIRS = [
    (PermissionType.VIEW, PermissionType.HIDE),
    (PermissionType.ENABLE, PermissionType.DISABLE),
    (PermissionType.ENABLE, PermissionType.HIDE),
]


# ── Validator ────────────────────────────────────────────────────────────

def validate_policy(policy: Policy) -> List[Dict[str, str]]:
    """
    Validate a PolicyML Policy and return a list of issues.

    Each issue is a dict with keys:
        level   - "ERROR" or "WARNING"
        code    - short identifier (e.g. "CONFLICT-001")
        message - human-readable description

    Checks performed:
        1. Duplicate rule IDs
        2. Same-effect contradictions (ALLOW+DENY on exact same subject/resource/permission)
        3. Contradictory permission pairs (e.g. VIEW+HIDE for same subject/resource)
        4. Write without view (EDIT/DELETE/CREATE on a screen but no VIEW for that screen)
        5. Button enabled on a hidden screen
        6. Field visible on a hidden screen
        7. Orphan ALLOW with overriding DENY on same subject/resource
    """
    issues: List[Dict[str, str]] = []
    rules = _iter_rules(policy)

    if not rules:
        issues.append({
            "level": "WARNING",
            "code": "EMPTY-001",
            "message": "Policy has no rules.",
        })
        return issues

    _check_duplicate_ids(rules, issues)

    # Build lookup: (subject_id, resource_name, resource_type) -> list of rules
    grouped = _group_rules(rules)

    _check_same_permission_conflicts(grouped, issues)
    _check_contradictory_permission_pairs(grouped, issues)

    # Build screen-level knowledge for cross-level checks
    screen_access = _build_screen_access_map(rules)

    _check_write_without_view(rules, screen_access, issues)
    _check_button_on_hidden_screen(rules, screen_access, issues)
    _check_field_on_hidden_screen(rules, screen_access, issues)
    _check_deny_shadows_allow(grouped, issues)

    return issues


# ── Internal helpers ─────────────────────────────────────────────────────

def _iter_rules(policy: Policy) -> List[PolicyRule]:
    rules_iter = policy.rules
    if isinstance(rules_iter, set):
        rules_iter = sorted(rules_iter, key=lambda r: r.id if hasattr(r, "id") else "")
    return [r for r in rules_iter if isinstance(r, PolicyRule)]


RuleKey = Tuple[str, str, str]  # (subject_id, resource_name, resource_type)


def _rule_key(rule: PolicyRule) -> RuleKey:
    res_name, res_type = _classify_resource(rule.resource)
    return (rule.subject.id, res_name, res_type)


def _group_rules(rules: List[PolicyRule]) -> Dict[RuleKey, List[PolicyRule]]:
    grouped: Dict[RuleKey, List[PolicyRule]] = defaultdict(list)
    for rule in rules:
        grouped[_rule_key(rule)].append(rule)
    return grouped


def _check_duplicate_ids(rules: List[PolicyRule], issues: List[Dict[str, str]]):
    """Check for rules sharing the same id."""
    seen: Dict[str, PolicyRule] = {}
    for rule in rules:
        if rule.id in seen:
            issues.append({
                "level": "ERROR",
                "code": "DUP-001",
                "message": (
                    f"Duplicate rule ID '{rule.id}': "
                    f"'{rule.name}' and '{seen[rule.id].name}' share the same ID."
                ),
            })
        else:
            seen[rule.id] = rule


def _check_same_permission_conflicts(
    grouped: Dict[RuleKey, List[PolicyRule]], issues: List[Dict[str, str]]
):
    """
    Check for rules on the same (subject, resource) with the same
    permission type but contradictory effects (ALLOW vs DENY).
    """
    for key, rules_for_key in grouped.items():
        _subject_id, res_name, res_type = key
        perm_effects: Dict[str, List[PolicyRule]] = defaultdict(list)
        for rule in rules_for_key:
            perm_effects[rule.permission.permission_type.value].append(rule)

        for perm_val, perm_rules in perm_effects.items():
            effects = {r.effect for r in perm_rules}
            if EffectType.ALLOW in effects and EffectType.DENY in effects:
                allow_names = [r.name for r in perm_rules if r.effect == EffectType.ALLOW]
                deny_names = [r.name for r in perm_rules if r.effect == EffectType.DENY]
                subject_name = perm_rules[0].subject.name
                issues.append({
                    "level": "ERROR",
                    "code": "CONFLICT-001",
                    "message": (
                        f"Conflicting effects for subject '{subject_name}' on "
                        f"resource '{res_name}' ({res_type}), permission {perm_val}: "
                        f"ALLOW rules [{', '.join(allow_names)}] vs "
                        f"DENY rules [{', '.join(deny_names)}]. "
                        f"DENY will override ALLOW at runtime, but this likely "
                        f"indicates an authoring mistake."
                    ),
                })


def _check_contradictory_permission_pairs(
    grouped: Dict[RuleKey, List[PolicyRule]], issues: List[Dict[str, str]]
):
    """
    Check for contradictory permission combinations on the same
    (subject, resource), e.g. VIEW+HIDE or ENABLE+DISABLE.
    """
    for key, rules_for_key in grouped.items():
        _subject_id, res_name, res_type = key
        perms_present = {r.permission.permission_type for r in rules_for_key}
        effects_by_perm = {}
        for r in rules_for_key:
            effects_by_perm[r.permission.permission_type] = r.effect

        for perm_a, perm_b in _CONTRADICTORY_PAIRS:
            if perm_a in perms_present and perm_b in perms_present:
                rules_a = [r for r in rules_for_key if r.permission.permission_type == perm_a]
                rules_b = [r for r in rules_for_key if r.permission.permission_type == perm_b]
                subject_name = rules_for_key[0].subject.name
                issues.append({
                    "level": "WARNING",
                    "code": "CONFLICT-002",
                    "message": (
                        f"Contradictory permissions for subject '{subject_name}' on "
                        f"resource '{res_name}' ({res_type}): "
                        f"{perm_a.value} (rules: {', '.join(r.name for r in rules_a)}) "
                        f"and {perm_b.value} (rules: {', '.join(r.name for r in rules_b)}). "
                        f"These permissions are semantically opposed."
                    ),
                })


def _build_screen_access_map(
    rules: List[PolicyRule],
) -> Dict[Tuple[str, str], str]:
    """
    Build a map of (subject_id, screen_name) -> effective_access.
    Returns "hidden" if any HIDE/DENY rule exists, "visible" if VIEW/ALLOW exists,
    "unknown" otherwise.
    """
    screen_info: Dict[Tuple[str, str], Dict] = defaultdict(
        lambda: {"has_view_allow": False, "has_hide_deny": False}
    )

    for rule in rules:
        res_name, res_type = _classify_resource(rule.resource)
        if res_type != "screen":
            continue
        key = (rule.subject.id, res_name)
        perm = rule.permission.permission_type
        effect = rule.effect

        if perm == PermissionType.HIDE and effect == EffectType.DENY:
            screen_info[key]["has_hide_deny"] = True
        elif perm == PermissionType.VIEW and effect == EffectType.ALLOW:
            screen_info[key]["has_view_allow"] = True

    result: Dict[Tuple[str, str], str] = {}
    for key, info in screen_info.items():
        if info["has_hide_deny"]:
            result[key] = "hidden"
        elif info["has_view_allow"]:
            result[key] = "visible"
        else:
            result[key] = "unknown"

    return result


def _check_write_without_view(
    rules: List[PolicyRule],
    screen_access: Dict[Tuple[str, str], str],
    issues: List[Dict[str, str]],
):
    """
    Check if a subject has EDIT/DELETE/CREATE (ALLOW) on a resource related
    to a screen, but does not have VIEW access to that screen.
    """
    for rule in rules:
        if rule.effect != EffectType.ALLOW:
            continue
        perm = rule.permission.permission_type
        if perm not in _WRITE_PERMISSIONS:
            continue

        res_name, _res_type = _classify_resource(rule.resource)
        entity = _get_resource_entity(rule.resource)
        if not entity:
            continue

        subject_id = rule.subject.id
        subject_name = rule.subject.name

        # Check if this entity has a screen and if the subject can view it
        screen_key = (subject_id, entity)
        access = screen_access.get(screen_key)

        if access == "hidden":
            issues.append({
                "level": "ERROR",
                "code": "LOGIC-001",
                "message": (
                    f"Subject '{subject_name}' has {perm.value}/ALLOW on "
                    f"resource '{res_name}' (entity '{entity}'), but the "
                    f"'{entity}' screen is HIDDEN for this subject. "
                    f"The user will never be able to use this permission."
                ),
            })
        elif access is None:
            # No screen rule at all for this entity/subject
            issues.append({
                "level": "WARNING",
                "code": "LOGIC-002",
                "message": (
                    f"Subject '{subject_name}' has {perm.value}/ALLOW on "
                    f"resource '{res_name}' (entity '{entity}'), but no "
                    f"screen-level VIEW rule exists for '{entity}'. "
                    f"Consider adding a VIEW/ALLOW rule for the screen."
                ),
            })


def _check_button_on_hidden_screen(
    rules: List[PolicyRule],
    screen_access: Dict[Tuple[str, str], str],
    issues: List[Dict[str, str]],
):
    """
    Check if a button is ENABLED for a subject whose screen is HIDDEN.
    """
    for rule in rules:
        res_name, res_type = _classify_resource(rule.resource)
        if res_type != "button":
            continue
        if rule.effect != EffectType.ALLOW:
            continue
        perm = rule.permission.permission_type
        if perm not in (PermissionType.ENABLE, PermissionType.VIEW):
            continue

        entity = _get_resource_entity(rule.resource)
        if not entity:
            continue

        subject_id = rule.subject.id
        subject_name = rule.subject.name
        screen_key = (subject_id, entity)
        access = screen_access.get(screen_key)

        if access == "hidden":
            issues.append({
                "level": "WARNING",
                "code": "LOGIC-003",
                "message": (
                    f"Subject '{subject_name}' has {perm.value}/ALLOW on "
                    f"button '{res_name}', but the '{entity}' screen is HIDDEN "
                    f"for this subject. The button will never be visible."
                ),
            })


def _check_field_on_hidden_screen(
    rules: List[PolicyRule],
    screen_access: Dict[Tuple[str, str], str],
    issues: List[Dict[str, str]],
):
    """
    Check if a field is VIEW/MASK for a subject whose screen is HIDDEN.
    """
    for rule in rules:
        res_name, res_type = _classify_resource(rule.resource)
        if res_type != "field":
            continue
        if rule.effect != EffectType.ALLOW:
            continue
        perm = rule.permission.permission_type
        if perm not in (PermissionType.VIEW, PermissionType.MASK):
            continue

        entity = _get_resource_entity(rule.resource)
        if not entity:
            continue

        subject_id = rule.subject.id
        subject_name = rule.subject.name
        screen_key = (subject_id, entity)
        access = screen_access.get(screen_key)

        if access == "hidden":
            issues.append({
                "level": "WARNING",
                "code": "LOGIC-004",
                "message": (
                    f"Subject '{subject_name}' has {perm.value}/ALLOW on "
                    f"field '{res_name}', but the '{entity}' screen is HIDDEN "
                    f"for this subject. The field will never be visible."
                ),
            })


def _check_deny_shadows_allow(
    grouped: Dict[RuleKey, List[PolicyRule]], issues: List[Dict[str, str]]
):
    """
    Warn when a DENY rule completely shadows an ALLOW rule on the same
    (subject, resource) for the same permission. This is not necessarily
    wrong (deny-overrides is the intended strategy), but can indicate
    redundant rules.
    """
    for key, rules_for_key in grouped.items():
        _subject_id, res_name, res_type = key
        perm_groups: Dict[str, List[PolicyRule]] = defaultdict(list)
        for rule in rules_for_key:
            perm_groups[rule.permission.permission_type.value].append(rule)

        for perm_val, perm_rules in perm_groups.items():
            allow_rules = [r for r in perm_rules if r.effect == EffectType.ALLOW]
            deny_rules = [r for r in perm_rules if r.effect == EffectType.DENY]
            if allow_rules and deny_rules:
                subject_name = perm_rules[0].subject.name
                issues.append({
                    "level": "WARNING",
                    "code": "SHADOW-001",
                    "message": (
                        f"DENY rule(s) [{', '.join(r.name for r in deny_rules)}] "
                        f"shadow ALLOW rule(s) [{', '.join(r.name for r in allow_rules)}] "
                        f"for subject '{subject_name}' on resource '{res_name}' "
                        f"({res_type}), permission {perm_val}. "
                        f"The ALLOW rule(s) will have no effect."
                    ),
                })


# ── Formatted output ─────────────────────────────────────────────────────

def print_validation_report(policy: Policy):
    """Validate the policy and print a formatted report to stdout."""
    issues = validate_policy(policy)

    errors = [i for i in issues if i["level"] == "ERROR"]
    warnings = [i for i in issues if i["level"] == "WARNING"]

    rule_count = len(_iter_rules(policy))
    subjects = {r.subject.name for r in _iter_rules(policy)}

    print("=" * 70)
    print("  PolicyML Validation Report")
    print(f"  Policy: {policy.name} (id: {policy.id})")
    print(f"  Rules:  {rule_count}  |  Subjects: {', '.join(sorted(subjects))}")
    print("=" * 70)

    if not issues:
        print("\n  \u2705 No issues found. The policy is well-formed.\n")
        return

    if errors:
        print(f"\n  \u274c ERRORS ({len(errors)}):")
        print("  " + "-" * 66)
        for i, issue in enumerate(errors, 1):
            print(f"  {i}. [{issue['code']}] {issue['message']}")
        print()

    if warnings:
        print(f"  \u26a0\ufe0f  WARNINGS ({len(warnings)}):")
        print("  " + "-" * 66)
        for i, issue in enumerate(warnings, 1):
            print(f"  {i}. [{issue['code']}] {issue['message']}")
        print()

    print("-" * 70)
    print(f"  Summary: {len(errors)} error(s), {len(warnings)} warning(s)")
    if errors:
        print("  \u274c Policy has errors that should be fixed before generation.")
    else:
        print("  \u2705 Policy is usable but review the warnings above.")
    print("-" * 70)


# ── Standalone execution ─────────────────────────────────────────────────

if __name__ == "__main__":
    import os
    # Add parent directory so local imports (structural_model, etc.) work
    script_dir = os.path.dirname(os.path.abspath(__file__))
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)

    # Default: validate the GUI policy model from scripts_just_frontend
    frontend_dir = os.path.join(
        script_dir, "scripts_just_frontend"
    )
    if os.path.isdir(frontend_dir) and frontend_dir not in sys.path:
        sys.path.insert(0, frontend_dir)

    try:
        from policy_model_gui import library_policy
        print_validation_report(library_policy)
    except ImportError as e:
        print(f"Could not import policy model: {e}")
        print("Run from the web_app generator directory or pass the policy module path.")
        sys.exit(1)
