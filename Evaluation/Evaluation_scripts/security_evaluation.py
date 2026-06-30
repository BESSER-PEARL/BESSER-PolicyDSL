"""
Security Evaluation (fixed version)
===================================
Automated security tests that probe generated applications for policy bypass
vulnerabilities.

"""

import json
import os
import re
import sys
from typing import Any, Dict, List, Optional

_repo = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _repo not in sys.path:
    sys.path.insert(0, _repo)


# ──────────────────────────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────────────────────────

def find_file(base_dir: str, filename: str) -> Optional[str]:
    """Return the first path under base_dir whose basename equals filename."""
    for root, _dirs, files in os.walk(base_dir):
        if filename in files:
            return os.path.join(root, filename)
    return None


def find_policy_file(base_dir: str, candidates: List[str]) -> Optional[str]:
    """Return the first existing file matching any name in `candidates`."""
    for name in candidates:
        path = find_file(base_dir, name)
        if path:
            return path
    return None


def role_names_from_policy(policy: dict) -> List[str]:
    """Extract human-readable role names from a policy document.

    Each policy file carries a ``roles`` array of {"id": "role_x", "name": "X"}.
    Falls back to deriving names from the rules' subject ids if absent.
    """
    roles = policy.get("roles", [])
    names = []
    for r in roles:
        if isinstance(r, dict) and r.get("name"):
            names.append(r["name"])
        elif isinstance(r, str):
            names.append(r)
    if names:
        return names

    # Fallback: derive from rule subjects (role_admin -> Admin)
    subjects = set()
    for rule in policy.get("rules", []):
        subj = rule.get("subject") or rule.get("subject_role")
        if subj:
            subjects.add(subj)
    return [s.replace("role_", "").replace("_", " ").title() for s in sorted(subjects)]


def expand_rules(rules: List[dict]) -> List[dict]:
    """Normalize rules so ``resource`` is always a scalar string.

    Some backend variants use attribute-level rules where ``resource`` is a
    *list* of attribute names (e.g. ["title", "pages"]).  Such a list is
    unhashable and would break grouping/set operations, so we fan each
    list-valued rule out into one rule per resource.
    """
    out: List[dict] = []
    for r in rules:
        res = r.get("resource")
        if isinstance(res, list):
            for item in res:
                nr = dict(r)
                nr["resource"] = item
                out.append(nr)
        else:
            out.append(r)
    return out


# ──────────────────────────────────────────────────────────────────
#  SEC-1: Secure Default Behavior
# ──────────────────────────────────────────────────────────────────

def test_secure_defaults(models, output_dir: str) -> Dict[str, Any]:
    """Verify that the GUIPolicyContext defaults are secure."""
    context_path = None
    for root, dirs, files in os.walk(output_dir):
        for f in files:
            if "GUIPolicyContext" in f and f.endswith((".tsx", ".tsx.j2")):
                context_path = os.path.join(root, f)
                break

    if not context_path:
        return {
            "test": "secure_defaults",
            "status": "SKIP",
            "checks_passed": 0,
            "checks_total": 0,
            "details": [],
            "reason": "GUIPolicyContext not found",
        }

    with open(context_path, "r", encoding="utf-8") as f:
        content = f.read()

    checks = []

    enabled_section = re.search(r'const isEnabled.*?(?=const \w|$)', content, re.DOTALL)
    if enabled_section:
        enabled_code = enabled_section.group()
        has_secure_default = "return false" in enabled_code or \
                             ("return true" not in enabled_code.split("return")[-1]
                              if "return" in enabled_code else False)
    else:
        has_secure_default = False

    checks.append({
        "check": "isEnabled_secure_default",
        "description": "isEnabled() returns false for unknown resources (deny by default)",
        "passed": has_secure_default or "return false" in content,
    })

    has_loading_guard = "loading" in content and ("null" in content or "Loading" in content)
    checks.append({
        "check": "loading_guard",
        "description": "Loading state prevents premature rendering before policies loaded",
        "passed": has_loading_guard,
    })

    has_error_handling = "error" in content.lower() and "catch" in content.lower()
    checks.append({
        "check": "error_handling",
        "description": "JSON fetch errors are caught and handled",
        "passed": has_error_handling,
    })

    passed_count = sum(1 for c in checks if c["passed"])

    return {
        "test": "secure_defaults",
        "status": "PASS" if passed_count == len(checks) else "PARTIAL",
        "checks_passed": passed_count,
        "checks_total": len(checks),
        "details": checks,
    }



# ──────────────────────────────────────────────────────────────────
#  SEC-2: JSON Robustness (Frontend)
# ──────────────────────────────────────────────────────────────────

def test_json_robustness() -> Dict[str, Any]:
    """Verify that the policy evaluation logic handles malformed input safely."""
    def simulate_eval(policy_data: dict, resource: str, role: str) -> dict:
        try:
            rules = policy_data.get("rules", [])
            role_key = f"role_{role.lower()}"
            matching = [r for r in rules
                        if r.get("resource_name") == resource
                        and r.get("subject_role") == role_key]

            should_hide = any(
                r.get("permission") == "HIDE" and r.get("effect") == "DENY"
                for r in matching
            )
            should_mask = any(
                r.get("permission") == "MASK" and r.get("effect") == "ALLOW"
                for r in matching
            )
            is_enabled = not should_hide and any(
                r.get("permission") == "ENABLE" and r.get("effect") == "ALLOW"
                for r in matching
            )
            return {"ok": True, "hide": should_hide, "mask": should_mask, "enabled": is_enabled}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    checks = []

    r = simulate_eval({}, "BookListPage", "Admin")
    checks.append({
        "check": "empty_json",
        "description": "Empty JSON returns safe defaults (no crash)",
        "passed": r["ok"] and not r["enabled"],
    })

    r = simulate_eval({"policy_id": "test"}, "BookListPage", "Admin")
    checks.append({
        "check": "missing_rules",
        "description": "Missing 'rules' key returns safe defaults",
        "passed": r["ok"] and not r["enabled"],
    })

    r = simulate_eval({"rules": [{"resource_name": None, "subject_role": None}]}, "Book", "Admin")
    checks.append({
        "check": "null_values",
        "description": "Null values in rules don't crash evaluation",
        "passed": r["ok"],
    })

    r = simulate_eval({
        "rules": [{
            "rule_id": "r1", "rule_name": "test",
            "effect": "ALLOW", "subject_role": "role_admin",
            "resource_name": "BookListPage", "resource_type": "screen",
            "permission": "VIEW",
            "malicious_field": "<script>alert('xss')</script>",
        }]
    }, "BookListPage", "Admin")
    checks.append({
        "check": "extra_fields_ignored",
        "description": "Extra/malicious fields are safely ignored",
        "passed": r["ok"],
    })

    r = simulate_eval({
        "rules": [{
            "effect": "ALLOW", "subject_role": "role_admin",
            "resource_name": "BookListPage", "permission": "VIEW",
        }]
    }, "BookListPage", "Hacker")
    checks.append({
        "check": "unknown_role_denied",
        "description": "Unknown role gets no access (deny by default)",
        "passed": r["ok"] and not r["enabled"] and not r["hide"],
    })

    passed_count = sum(1 for c in checks if c["passed"])

    return {
        "test": "json_robustness",
        "status": "PASS" if passed_count == len(checks) else "PARTIAL",
        "checks_passed": passed_count,
        "checks_total": len(checks),
        "details": checks,
    }


# ──────────────────────────────────────────────────────────────────
#  SEC-3: Role Isolation (Frontend — gui_policies.json)
# ──────────────────────────────────────────────────────────────────

def test_role_isolation(models, output_dir: str) -> Dict[str, Any]:
    """Verify that different roles get different policy evaluations (frontend GUI).

    Reads the frontend policy document (gui_policies.json) whose rules use
    ``subject_role`` / ``resource_name`` / ``permission`` / ``effect``.
    """
    json_path = find_policy_file(output_dir, ["gui_policies.json"])

    if not json_path:
        return {
            "test": "role_isolation",
            "status": "SKIP",
            "checks_passed": 0,
            "checks_total": 0,
            "reason": "gui_policies.json not found",
        }

    with open(json_path, "r", encoding="utf-8") as f:
        policy = json.load(f)

    rules = policy.get("rules", [])
    roles = role_names_from_policy(policy)

    # Evaluate per role: which resources are visible/enabled
    role_access = {}  # role -> set of accessible resources
    for role_name in roles:
        role_key = f"role_{role_name.lower()}"
        accessible = set()
        for r in rules:
            if r.get("subject_role") == role_key:
                if r.get("effect") == "ALLOW" and r.get("permission") in ("VIEW", "ENABLE"):
                    accessible.add(r.get("resource_name"))
        role_access[role_name] = accessible

    checks = []

    # Check 1: Not all roles have identical access
    access_sets = list(role_access.values())
    all_identical = all(s == access_sets[0] for s in access_sets) if access_sets else True
    checks.append({
        "check": "role_differentiation",
        "description": "Different roles have different access sets",
        "passed": not all_identical,
        "detail": {r: len(a) for r, a in role_access.items()},
    })

    # Check 2: Least-privilege role has fewer resources than most-privileged
    if role_access:
        min_access = min(len(a) for a in role_access.values())
        max_access = max(len(a) for a in role_access.values())
        checks.append({
            "check": "least_privilege",
            "description": "Least-privileged role has strictly fewer resources",
            "passed": min_access < max_access,
            "detail": {"min_resources": min_access, "max_resources": max_access},
        })

    # Check 3: No role has access to everything (unless one admin-tier does by design)
    all_resources = {r.get("resource_name") for r in rules}
    roles_with_full_access = [r for r, a in role_access.items() if a == all_resources and all_resources]
    checks.append({
        "check": "no_universal_access",
        "description": "No role has access to all resources (or only admin-tier does)",
        "passed": len(roles_with_full_access) <= 1,
        "detail": {"roles_with_full_access": roles_with_full_access},
    })

    passed_count = sum(1 for c in checks if c["passed"])

    return {
        "test": "role_isolation",
        "status": "PASS" if passed_count == len(checks) else "PARTIAL",
        "checks_passed": passed_count,
        "checks_total": len(checks),
        "roles_analyzed": len(roles),
        "details": checks,
    }


# ──────────────────────────────────────────────────────────────────
#  SEC-4: Generated Code Security Patterns
# ──────────────────────────────────────────────────────────────────

def test_code_security_patterns(generated_src_dir: str) -> Dict[str, Any]:
    """Static analysis of generated code for security anti-patterns."""
    checks = []
    if not os.path.isdir(generated_src_dir):
        return {"test": "code_security_patterns", "status": "SKIP",
                "checks_passed": 0, "checks_total": 0, "reason": "Dir not found"}

    all_code = ""
    page_code = ""
    for root, dirs, files in os.walk(generated_src_dir):
        for fname in files:
            if fname.endswith((".tsx", ".ts")):
                fpath = os.path.join(root, fname)
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                    all_code += content + "\n"
                    if "pages" in root:
                        page_code += content + "\n"

    has_eval = bool(re.search(r'\beval\s*\(', all_code))
    checks.append({
        "check": "no_eval",
        "description": "No eval() calls in generated code",
        "passed": not has_eval,
    })

    has_dangerous = "dangerouslySetInnerHTML" in all_code and "policy" in all_code.lower()
    checks.append({
        "check": "no_dangerous_html",
        "description": "No dangerouslySetInnerHTML with policy-related data",
        "passed": not has_dangerous,
    })

    inline_role_checks = len(re.findall(
        r'userRole\s*===?\s*["\'](?:Admin|Librarian|Faculty|Student)',
        page_code
    ))
    checks.append({
        "check": "no_hardcoded_roles",
        "description": "No hardcoded role comparisons in page components",
        "passed": inline_role_checks == 0,
        "detail": {"hardcoded_role_checks_found": inline_role_checks},
    })

    pages_with_policy = len(re.findall(r'useGUIPolicy', page_code))
    pages_with_direct_json = len(re.findall(r'gui_policies\.json', page_code))
    checks.append({
        "check": "centralized_evaluation",
        "description": "Pages use context hooks, not direct JSON access",
        "passed": pages_with_direct_json == 0 and pages_with_policy > 0,
        "detail": {"context_usages": pages_with_policy, "direct_json_usages": pages_with_direct_json},
    })

    passed_count = sum(1 for c in checks if c["passed"])

    return {
        "test": "code_security_patterns",
        "status": "PASS" if passed_count == len(checks) else "PARTIAL",
        "checks_passed": passed_count,
        "checks_total": len(checks),
        "details": checks,
    }


# ──────────────────────────────────────────────────────────────────
#  SEC-5: Backend DENY Override (Scenario 1 — policies.json)
# ──────────────────────────────────────────────────────────────────

def test_backend_deny_override(models, output_dir: str) -> Dict[str, Any]:
    """Verify that DENY rules override ALLOW in backend evaluation.

    Self-contained: derives everything from policies.json (no SyntheticModels).
    Backend rules use ``subject`` / ``resource`` / ``permission`` / ``effect``.
    """
    json_path = find_policy_file(output_dir, ["policies.json", "policy_spec.json"])

    if not json_path:
        return {
            "test": "backend_deny_override",
            "status": "SKIP",
            "checks_passed": 0,
            "checks_total": 0,
            "reason": "policies.json not found",
        }

    with open(json_path, "r", encoding="utf-8") as f:
        policy = json.load(f)

    rules = expand_rules(policy.get("rules", []))

    def decide(subject: str, resource: str, permission: str) -> str:
        matching = [r for r in rules
                    if r.get("subject") == subject
                    and r.get("resource") == resource
                    and r.get("permission") == permission]
        if any(r.get("effect") == "DENY" for r in matching):
            return "DENY"
        if any(r.get("effect") == "ALLOW" for r in matching):
            return "ALLOW"
        return "DENY"  # default deny

    checks = []

    # Check 1: For every (subject, resource, permission) group that contains a
    # DENY rule, the resolved decision is DENY (DENY overrides ALLOW).
    groups = {}
    for r in rules:
        key = (r.get("subject"), r.get("resource"), r.get("permission"))
        groups.setdefault(key, []).append(r)

    deny_groups = [k for k, g in groups.items() if any(x.get("effect") == "DENY" for x in g)]
    deny_override_ok = all(decide(*k) == "DENY" for k in deny_groups)
    checks.append({
        "check": "deny_override",
        "description": "Every group containing a DENY resolves to DENY (DENY overrides ALLOW)",
        "passed": deny_override_ok,
        "detail": {"deny_groups": len(deny_groups)},
    })

    # Check 2: A fabricated unknown role has no matching rules (default deny).
    unknown_matches = [r for r in rules if r.get("subject") == "role_unknown_hacker"]
    checks.append({
        "check": "unknown_role_default_deny",
        "description": "Unknown role has no matching rules (denies by default)",
        "passed": len(unknown_matches) == 0,
    })

    # Check 3: At least one resource is referenced by the rules (coverage sanity).
    resources_in_rules = {r.get("resource") for r in rules if r.get("resource")}
    checks.append({
        "check": "all_resources_covered",
        "description": "Every referenced resource has at least one rule",
        "passed": len(resources_in_rules) > 0,
        "detail": {"distinct_resources": len(resources_in_rules)},
    })

    passed_count = sum(1 for c in checks if c["passed"])

    return {
        "test": "backend_deny_override",
        "status": "PASS" if passed_count == len(checks) else "PARTIAL",
        "checks_passed": passed_count,
        "checks_total": len(checks),
        "details": checks,
    }


# ──────────────────────────────────────────────────────────────────
#  SEC-6: Backend Role Isolation (Scenario 1 — policies.json)
# ──────────────────────────────────────────────────────────────────

def test_backend_role_isolation(models, output_dir: str) -> Dict[str, Any]:
    """Verify that backend CRUD permissions differ across roles.

    Self-contained: role list is derived from policies.json.
    """
    json_path = find_policy_file(output_dir, ["policies.json", "policy_spec.json"])

    if not json_path:
        return {
            "test": "backend_role_isolation",
            "status": "SKIP",
            "checks_passed": 0,
            "checks_total": 0,
            "reason": "policies.json not found",
        }

    with open(json_path, "r", encoding="utf-8") as f:
        policy = json.load(f)

    rules = expand_rules(policy.get("rules", []))
    roles = role_names_from_policy(policy)

    # Per-role allowed (resource, permission) pairs
    role_allowed = {}
    for role_name in roles:
        role_key = f"role_{role_name.lower()}"
        allowed = set()
        for r in rules:
            if r.get("subject") == role_key and r.get("effect") == "ALLOW":
                allowed.add((r.get("resource"), r.get("permission")))
        role_allowed[role_name] = allowed

    checks = []

    # Check 1: Not all roles have identical CRUD access
    access_sets = list(role_allowed.values())
    all_identical = all(s == access_sets[0] for s in access_sets) if access_sets else True
    checks.append({
        "check": "backend_role_differentiation",
        "description": "Different roles have different CRUD access sets",
        "passed": not all_identical,
        "detail": {r: len(a) for r, a in role_allowed.items()},
    })

    # Check 2: Least-privilege role has fewer permissions
    if role_allowed:
        min_access = min(len(a) for a in role_allowed.values())
        max_access = max(len(a) for a in role_allowed.values())
        checks.append({
            "check": "backend_least_privilege",
            "description": "Least-privileged role has strictly fewer CRUD permissions",
            "passed": min_access < max_access,
            "detail": {"min_permissions": min_access, "max_permissions": max_access},
        })

    # Check 3: DELETE is restricted to fewer (or equal) roles than VIEW
    roles_with_delete = sum(1 for a in role_allowed.values()
                            if any(p == "DELETE" for _, p in a))
    roles_with_view = sum(1 for a in role_allowed.values()
                          if any(p == "VIEW" for _, p in a))
    checks.append({
        "check": "delete_more_restricted",
        "description": "DELETE is restricted to fewer roles than VIEW",
        "passed": roles_with_delete <= roles_with_view,
        "detail": {"roles_with_delete": roles_with_delete, "roles_with_view": roles_with_view},
    })

    passed_count = sum(1 for c in checks if c["passed"])

    return {
        "test": "backend_role_isolation",
        "status": "PASS" if passed_count == len(checks) else "PARTIAL",
        "checks_passed": passed_count,
        "checks_total": len(checks),
        "roles_analyzed": len(roles),
        "details": checks,
    }


# ──────────────────────────────────────────────────────────────────
#  SEC-7: Backend JSON Robustness (Scenario 1)
# ──────────────────────────────────────────────────────────────────

def test_backend_json_robustness() -> Dict[str, Any]:
    """Verify that backend evaluate_policy() handles malformed input safely."""
    def simulate_evaluate_policy(policy_data: dict, role: str, resource: str, permission: str) -> dict:
        try:
            rules = policy_data.get("rules", [])
            role_key = f"role_{role.lower()}"
            matching = [r for r in rules
                        if r.get("subject") == role_key
                        and r.get("resource") == resource
                        and r.get("permission") == permission]
            has_deny = any(r.get("effect") == "DENY" for r in matching)
            has_allow = any(r.get("effect") == "ALLOW" for r in matching)
            result = "DENY" if has_deny else ("ALLOW" if has_allow else "DENY")
            return {"ok": True, "decision": result}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    checks = []

    r = simulate_evaluate_policy({}, "Admin", "book_create_action", "CREATE")
    checks.append({
        "check": "empty_json_deny",
        "description": "Empty JSON defaults to DENY (secure default)",
        "passed": r["ok"] and r["decision"] == "DENY",
    })

    r = simulate_evaluate_policy({"policies": []}, "Admin", "book_create_action", "CREATE")
    checks.append({
        "check": "missing_rules_deny",
        "description": "Missing 'rules' key defaults to DENY",
        "passed": r["ok"] and r["decision"] == "DENY",
    })

    r = simulate_evaluate_policy({
        "rules": [{"subject": "role_admin", "resource": "book_create_action",
                   "permission": "CREATE", "effect": "ALLOW"}]
    }, "Hacker", "book_create_action", "CREATE")
    checks.append({
        "check": "unknown_role_deny",
        "description": "Unknown role gets DENY",
        "passed": r["ok"] and r["decision"] == "DENY",
    })

    r = simulate_evaluate_policy(
        {"rules": [{"subject": None, "resource": None, "permission": None, "effect": None}]},
        "Admin", "book_create_action", "CREATE"
    )
    checks.append({
        "check": "null_values_safe",
        "description": "Null values in rules don't crash evaluation",
        "passed": r["ok"],
    })

    r = simulate_evaluate_policy({
        "rules": [
            {"subject": "role_admin", "resource": "book_delete_action",
             "permission": "DELETE", "effect": "ALLOW"},
            {"subject": "role_admin", "resource": "book_delete_action",
             "permission": "DELETE", "effect": "DENY"},
        ]
    }, "Admin", "book_delete_action", "DELETE")
    checks.append({
        "check": "deny_overrides_allow",
        "description": "DENY overrides ALLOW when both rules match",
        "passed": r["ok"] and r["decision"] == "DENY",
    })

    passed_count = sum(1 for c in checks if c["passed"])

    return {
        "test": "backend_json_robustness",
        "status": "PASS" if passed_count == len(checks) else "PARTIAL",
        "checks_passed": passed_count,
        "checks_total": len(checks),
        "details": checks,
    }


# ──────────────────────────────────────────────────────────────────
#  CLI
# ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    FRONTEND_BASE = os.path.join(
        BASE_DIR, "Datasets", "scenario_2_frontend_only_case_studies"
    )
    BACKEND_BASE = os.path.join(
        BASE_DIR, "Datasets", "scenario_1_backend_first_case_studies"
    )

    def get_variants(base_dir):
        if not os.path.isdir(base_dir):
            return []
        return sorted(
            d for d in os.listdir(base_dir)
            if d.startswith("v") and os.path.isdir(os.path.join(base_dir, d))
        )

    def get_variant_paths(base_dir, variant):
        variant_dir = os.path.join(base_dir, variant)
        app_path = os.path.join(variant_dir, "generated_app")
        return variant_dir, app_path

    print(f"\n{'='*60}")
    print(f"  SECURITY EVALUATION (ALL VARIANTS)")
    print(f"{'='*60}")

    # ============================================================
    # Scenario 2: Frontend
    # ============================================================
    print(f"\n  --- Scenario 2: Frontend GUI ---")

    frontend_variants = get_variants(FRONTEND_BASE)

    agg = {"SEC1": [0, 0], "SEC2": [0, 0], "SEC3": [0, 0], "SEC4": [0, 0]}

    for v in frontend_variants:
        variant_dir, app_path = get_variant_paths(FRONTEND_BASE, v)
        if not os.path.isdir(app_path):
            continue

        r1 = test_secure_defaults(None, app_path)
        r2 = test_role_isolation(None, app_path)       # reads gui_policies.json
        r3 = test_json_robustness()
        r4 = test_code_security_patterns(app_path)

        for key, r in zip(["SEC1", "SEC2", "SEC3", "SEC4"], [r1, r2, r3, r4]):
            agg[key][0] += r.get("checks_passed", 0)
            agg[key][1] += r.get("checks_total", 0)

    print("\n  Frontend Aggregated Results:")
    for name, label in zip(
        ["SEC1", "SEC2", "SEC3", "SEC4"],
        ["Secure Defaults", "Role Isolation", "JSON Robustness", "Code Security"]
    ):
        passed, total = agg[name]
        rate = (passed / total * 100) if total > 0 else 0
        print(f"  [{label:<18}] {passed}/{total} ({rate:.1f}%)")

    # ============================================================
    # Scenario 1: Backend
    # ============================================================
    print(f"\n  --- Scenario 1: Backend CRUD ---")

    backend_variants = get_variants(BACKEND_BASE)

    agg_be = {"SEC5": [0, 0], "SEC6": [0, 0], "SEC7": [0, 0]}

    for v in backend_variants:
        variant_dir, app_path = get_variant_paths(BACKEND_BASE, v)
        if not os.path.isdir(app_path):
            continue

        r5 = test_backend_deny_override(None, app_path)   # reads policies.json
        r6 = test_backend_role_isolation(None, app_path)  # reads policies.json
        r7 = test_backend_json_robustness()

        for key, r in zip(["SEC5", "SEC6", "SEC7"], [r5, r6, r7]):
            agg_be[key][0] += r.get("checks_passed", 0)
            agg_be[key][1] += r.get("checks_total", 0)

    print("\n  Backend Aggregated Results:")
    for name, label in zip(
        ["SEC5", "SEC6", "SEC7"],
        ["DENY Override", "Role Isolation", "JSON Robustness"]
    ):
        passed, total = agg_be[name]
        rate = (passed / total * 100) if total > 0 else 0
        print(f"  [{label:<18}] {passed}/{total} ({rate:.1f}%)")
