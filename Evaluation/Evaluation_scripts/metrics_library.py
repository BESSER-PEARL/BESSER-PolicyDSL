from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from besser.BUML.metamodel.policy_aware.policy_aware import Policy, PolicyRule, Resource


# ---------------------------------------------------------------------
#  Policy expectations
# ---------------------------------------------------------------------


def _gui_resource_name(rule: PolicyRule) -> str:
    from besser.BUML.metamodel.structural import Class, Property
    from besser.BUML.metamodel.gui import Button, Screen

    res = rule.resource
    if isinstance(res, Screen):
        return res.name
    if isinstance(res, Class):
        return res.name
    if isinstance(res, Button):
        return res.name
    if isinstance(res, Property):
        owner_name = getattr(res.owner, "name", "") if getattr(res, "owner", None) else ""
        return f"{owner_name}_{res.name}" if owner_name else res.name
    if hasattr(res, "name"):
        return str(res.name)
    return str(res)


def build_expected_gui_rules(policy: Policy) -> Dict[Tuple[str, str, str], str]:
    """Return expected effects keyed by (subject_role_id, resource_name, permission)."""
    expected: Dict[Tuple[str, str, str], str] = {}
    rules = policy.rules if isinstance(policy.rules, (list, tuple, set)) else [policy.rules]
    for rule in rules:
        if not isinstance(rule, PolicyRule):
            continue
        subject = rule.subject.id
        resource_name = _gui_resource_name(rule)
        permission = rule.permission.permission_type.value
        expected[(subject, resource_name, permission)] = rule.effect.value
    return expected


def build_expected_backend_rules(policy: Policy) -> Dict[Tuple[str, str, str], str]:
    """Return expected effects keyed by (subject_role_id, resource_id_or_attr, permission)."""
    expected: Dict[Tuple[str, str, str], str] = {}
    rules = policy.rules if isinstance(policy.rules, (list, tuple, set)) else [policy.rules]
    for rule in rules:
        if not isinstance(rule, PolicyRule):
            continue

        subject = rule.subject.id
        permission = rule.permission.permission_type.value

        res = rule.resource
        if isinstance(res, Resource):
            key_res = res.id
            expected[(subject, key_res, permission)] = rule.effect.value
        elif isinstance(res, (list, tuple, set)):
            for item in res:
                name = getattr(item, "name", None) or getattr(item, "id", None) or str(item)
                expected[(subject, str(name), permission)] = rule.effect.value
        else:
            name = getattr(res, "name", None) or getattr(res, "id", None) or str(res)
            expected[(subject, str(name), permission)] = rule.effect.value

    return expected


# ---------------------------------------------------------------------
#  Correctness checks (JSON + static code checks)
# ---------------------------------------------------------------------


def verify_gui_json(policy: Policy, json_path: str) -> Dict[str, Any]:
    expected = build_expected_gui_rules(policy)
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    got = {}
    for r in data.get("rules", []):
        key = (r.get("subject_role"), r.get("resource_name"), r.get("permission"))
        got[key] = r.get("effect")

    total = len(expected)
    matched = 0
    missing = 0
    mismatched = 0
    failures = []

    for key, eff in expected.items():
        if key not in got:
            missing += 1
            if len(failures) < 20:
                failures.append({"status": "MISSING", "key": key, "expected_effect": eff})
            continue
        if got[key] != eff:
            mismatched += 1
            if len(failures) < 20:
                failures.append({"status": "MISMATCH", "key": key, "expected_effect": eff, "actual_effect": got[key]})
        else:
            matched += 1

    return {
        "metric": "gui_json_correctness",
        "total_expected": total,
        "matched": matched,
        "missing": missing,
        "mismatched": mismatched,
        "accuracy_pct": round(matched / max(total, 1) * 100, 2),
        "failures": failures,
        "json_size_bytes": os.path.getsize(json_path) if os.path.exists(json_path) else None,
    }


def verify_backend_json(policy: Policy, json_path: str) -> Dict[str, Any]:
    expected = build_expected_backend_rules(policy)
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    def _explode(v):
        if isinstance(v, list):
            return v
        return [v]

    got: Dict[Tuple[Any, Any, Any], Any] = {}
    for r in data.get("rules", []):
        subjects = _explode(r.get("subject"))
        resources = _explode(r.get("resource"))
        permissions = _explode(r.get("permission"))
        for subj in subjects:
            for res in resources:
                for perm in permissions:
                    key = (subj, res, perm)
                    got[key] = r.get("effect")

    total = len(expected)
    matched = 0
    missing = 0
    mismatched = 0
    failures = []

    for key, eff in expected.items():
        if key not in got:
            missing += 1
            if len(failures) < 20:
                failures.append({"status": "MISSING", "key": key, "expected_effect": eff})
            continue
        if got[key] != eff:
            mismatched += 1
            if len(failures) < 20:
                failures.append({"status": "MISMATCH", "key": key, "expected_effect": eff, "actual_effect": got[key]})
        else:
            matched += 1

    return {
        "metric": "backend_json_correctness",
        "total_expected": total,
        "matched": matched,
        "missing": missing,
        "mismatched": mismatched,
        "accuracy_pct": round(matched / max(total, 1) * 100, 2),
        "failures": failures,
        "json_size_bytes": os.path.getsize(json_path) if os.path.exists(json_path) else None,
    }


def verify_backend_enforcement_static(backend_main_api_path: str, entity_slugs: Sequence[str]) -> Dict[str, Any]:
    if not os.path.exists(backend_main_api_path):
        return {"metric": "backend_static_enforcement", "status": "ERROR", "error": "main_api.py not found"}

    with open(backend_main_api_path, "r", encoding="utf-8") as f:
        code = f.read()

    expected_calls = []
    for slug in entity_slugs:
        expected_calls.extend(
            [
                f'require_policy(current_user, "{slug}_create_action", "CREATE")',
                f'require_policy(current_user, "{slug}_edit_action", "EDIT")',
                f'require_policy(current_user, "{slug}_delete_action", "DELETE")',
            ]
        )

    missing = [c for c in expected_calls if c not in code]

    return {
        "metric": "backend_static_enforcement",
        "expected_checks": len(expected_calls),
        "missing_checks": len(missing),
        "missing_samples": missing[:10],
        "status": "PASS" if not missing else "PARTIAL",
    }


def verify_frontend_context_static(frontend_src_dir: str, context_kind: str) -> Dict[str, Any]:
    """Check that generated frontend includes the expected policy context wiring."""
    contexts_dir = os.path.join(frontend_src_dir, "contexts")
    app_path = os.path.join(frontend_src_dir, "App.tsx")

    expected_context_file = {
        "backend": os.path.join(contexts_dir, "PolicyContext.tsx"),
        "gui": os.path.join(contexts_dir, "GUIPolicyContext.tsx"),
    }.get(context_kind)

    if not expected_context_file:
        return {"metric": "frontend_static_context", "status": "ERROR", "error": f"unknown context_kind={context_kind}"}

    missing = []
    if not os.path.exists(expected_context_file):
        missing.append(os.path.basename(expected_context_file))

    app_import_ok = None
    if os.path.exists(app_path):
        with open(app_path, "r", encoding="utf-8") as f:
            app_code = f.read()
        if context_kind == "backend":
            app_import_ok = "PolicyProvider" in app_code
        else:
            app_import_ok = "GUIPolicyProvider" in app_code

    return {
        "metric": "frontend_static_context",
        "context_kind": context_kind,
        "missing_files": missing,
        "app_has_provider": bool(app_import_ok) if app_import_ok is not None else None,
        "status": "PASS" if not missing and app_import_ok else "PARTIAL",
    }


# ---------------------------------------------------------------------
#  Usability + scalability helper metrics
# ---------------------------------------------------------------------


def measure_policy_cognitive_complexity(policy: Policy) -> Dict[str, Any]:
    rules = [r for r in (policy.rules if isinstance(policy.rules, (list, tuple, set)) else [policy.rules]) if isinstance(r, PolicyRule)]
    roles = {r.subject.id for r in rules}
    permissions = {r.permission.permission_type.value for r in rules}
    effects = {r.effect.value for r in rules}

    resources = set()
    for r in rules:
        try:
            resources.add(_gui_resource_name(r))
        except Exception:
            resources.add(str(getattr(r.resource, "id", None) or getattr(r.resource, "name", None) or r.resource))

    # Simple cognitive-weight proxy: number of distinct concepts
    score = len(roles) + len(permissions) + len(effects) + len(resources)

    return {
        "metric": "policy_cognitive_complexity",
        "n_rules": len(rules),
        "distinct_roles": len(roles),
        "distinct_resources": len(resources),
        "distinct_permissions": len(permissions),
        "distinct_effects": len(effects),
        "concept_count": score,
    }


def count_frontend_enforcement_points(frontend_src_dir: str) -> Dict[str, Any]:
    """Counts occurrences of key enforcement helpers in generated TS/TSX."""
    if not os.path.isdir(frontend_src_dir):
        return {"metric": "frontend_enforcement_points", "status": "ERROR", "error": "frontend src dir missing"}

    patterns = {
        "shouldHide": re.compile(r"\bshouldHide\s*\(", re.MULTILINE),
        "shouldMask": re.compile(r"\bshouldMask\s*\(", re.MULTILINE),
        "isEnabled": re.compile(r"\bisEnabled\s*\(", re.MULTILINE),
        "getButtonEffect": re.compile(r"\bgetButtonEffect\s*\(", re.MULTILINE),
        "getFieldEffect": re.compile(r"\bgetFieldEffect\s*\(", re.MULTILINE),
        "canPerformAction": re.compile(r"\bcanPerformAction\s*\(", re.MULTILINE),
        "getUIEffect": re.compile(r"\bgetUIEffect\s*\(", re.MULTILINE),
    }

    counts = {k: 0 for k in patterns}

    for root, _, files in os.walk(frontend_src_dir):
        for fn in files:
            if not (fn.endswith(".ts") or fn.endswith(".tsx")):
                continue
            path = os.path.join(root, fn)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    text = f.read()
            except Exception:
                continue
            for k, pat in patterns.items():
                counts[k] += len(pat.findall(text))

    return {
        "metric": "frontend_enforcement_points",
        "counts": counts,
        "total": sum(counts.values()),
        "status": "OK",
    }
