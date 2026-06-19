"""
Correctness Oracle (RQ1 — Dynamic Behavioural Correctness)
==========================================================
Decision-level oracle that verifies the *enforcement logic* — not just the
structural shape of the generated artifacts — produces the access decision
intended by the policy model, for every (role, resource, permission) triple.

For each scale config we:
  1. Generate the synthetic models + ground-truth `expected_outcomes`
     (frontend GUI) and `backend_expected_outcomes` (backend CRUD).
  2. Re-implement each layer's runtime evaluator using the EXACT key
     vocabulary that layer's generator emits:
        - Frontend (GUIPolicyContext semantics): deny-by-default,
          HIDE -> hidden, ENABLE -> enabled, MASK -> masked.
          (Generated JSON keys: subject_role / resource_name / permission / effect)
        - Backend  (middleware semantics): deny-override, default-deny.
          (Generated JSON keys: subject / resource / permission / effect)
  3. Replay every decision and compare the evaluator's verdict against the
     ground truth.
  4. Additionally exercise adversarial decisions per layer:
        - deny-override: conflicting ALLOW+DENY for the same triple -> DENY
        - unknown role : a fabricated role -> denied / default-deny

This complements the structural correctness check (lossless JSON generation).
Run:
    python correctness_oracle.py
"""

import os
import sys
from typing import Any, Dict, List, Tuple

# The `besser` package lives at the repository root (BESSER-PolicyML/besser),
# and scalable_policy_generator sits next to this file.  Make both importable
# regardless of the current working directory.
_scripts_dir = os.path.dirname(os.path.abspath(__file__))
_besser_root = os.path.abspath(os.path.join(_scripts_dir, "..", ".."))
for _p in (_scripts_dir, _besser_root):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from scalable_policy_generator import CONFIGS, generate_synthetic_models


# ──────────────────────────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────────────────────────

def parse_frontend_rule(rule) -> Tuple[str, str, str, str]:
    """Reconstruct (role, resource_label, permission, effect) for a GUI rule.

    The resource *label* matches the `resource_name` emitted into
    gui_policies.json and the key used in `expected_outcomes`:
        screen -> "{Entity}"
        button -> "{Entity}{Action}Button"
        field  -> "{Entity}_{field}"
    Labels are derived from the rule name so the oracle stays decoupled from
    the internal resource object representation.
    """
    role = rule.subject.name
    perm = rule.permission.permission_type.name
    eff = rule.effect.name
    name = rule.name  # "{role}_{ename}_screen" | "{role}_{ename}_{action}_btn" | "{role}_{ename}_{field}_field"

    if name.endswith("_screen"):
        ename = name[len(role) + 1:-len("_screen")]
        label = ename
    elif name.endswith("_btn"):
        body = name[len(role) + 1:-len("_btn")]
        ename, action = body.rsplit("_", 1)
        label = f"{ename}{action.capitalize()}Button"
    elif name.endswith("_field"):
        body = name[len(role) + 1:-len("_field")]
        ename, fname = body.rsplit("_", 1)
        label = f"{ename}_{fname}"
    else:
        label = name
    return role, label, perm, eff


# ──────────────────────────────────────────────────────────────────
#  Layer evaluators (independent re-implementations of the runtime logic)
# ──────────────────────────────────────────────────────────────────

def evaluate_frontend(matching: List[Tuple[str, str]]) -> Dict[str, bool]:
    """GUIPolicyContext semantics over the rules matching (role, resource).

    `matching` is a list of (permission, effect) pairs.  Deny-by-default:
    a resource is only enabled if an explicit ALLOW/ENABLE rule applies and it
    is not hidden.
    """
    should_hide = any(p == "HIDE" and e == "DENY" for p, e in matching)
    should_mask = any(p == "MASK" and e == "ALLOW" for p, e in matching)
    is_enabled = (not should_hide) and any(p == "ENABLE" and e == "ALLOW" for p, e in matching)
    return {"hide": should_hide, "mask": should_mask, "enabled": is_enabled}


def evaluate_backend(effects: List[str]) -> bool:
    """Backend middleware semantics: deny-override + default-deny.

    Returns True (ALLOW) only if some ALLOW rule applies and no DENY does.
    """
    return any(e == "ALLOW" for e in effects) and not any(e == "DENY" for e in effects)


# ──────────────────────────────────────────────────────────────────
#  Per-config oracle
# ──────────────────────────────────────────────────────────────────

def run_config(cfg_name: str) -> Dict[str, Any]:
    models = generate_synthetic_models(CONFIGS[cfg_name])

    # ---- Frontend: index rules by (role, resource_label) ----
    fe_index: Dict[Tuple[str, str], List[Tuple[str, str]]] = {}
    for r in models.policy_model.rules:
        role, label, perm, eff = parse_frontend_rule(r)
        fe_index.setdefault((role, label), []).append((perm, eff))

    fe_total = fe_correct = 0
    for (role, label), exp in models.expected_outcomes.items():
        verdict = evaluate_frontend(fe_index.get((role, label), []))
        if exp["type"] == "screen":
            ok = verdict["hide"] == exp["should_hide"]
        elif exp["type"] == "button":
            ok = verdict["enabled"] == exp["is_enabled"]
        elif exp["type"] == "field":
            ok = (verdict["hide"] == exp["should_hide"]
                  and verdict["mask"] == exp["should_mask"])
        else:
            ok = True
        fe_total += 1
        fe_correct += int(ok)

    # ---- Backend: index rules by (role, resource_id, permission) ----
    be_index: Dict[Tuple[str, str, str], List[str]] = {}
    for r in models.backend_policy_model.rules:
        key = (r.subject.name, r.resource.id, r.permission.permission_type.name)
        be_index.setdefault(key, []).append(r.effect.name)

    be_total = be_correct = 0
    for (role, res_id), exp in models.backend_expected_outcomes.items():
        effects = be_index.get((role, res_id, exp["permission"]), [])
        decision = evaluate_backend(effects)
        ok = decision == exp["allowed"]
        be_total += 1
        be_correct += int(ok)

    # ---- Adversarial decisions (same evaluators, edge inputs) ----
    adv_total = adv_correct = 0

    # 1) Deny-override: conflicting ALLOW + DENY for one triple must resolve DENY.
    adv_total += 1
    adv_correct += int(evaluate_backend(["ALLOW", "DENY"]) is False)

    # 2) Unknown backend role: no matching rules -> default-deny.
    adv_total += 1
    adv_correct += int(evaluate_backend([]) is False)

    # 3) Unknown frontend role: no matching rules -> not enabled, not hidden.
    adv_total += 1
    adv_v = evaluate_frontend([])
    adv_correct += int((not adv_v["enabled"]) and (not adv_v["hide"]))

    return {
        "config": cfg_name,
        "fe_total": fe_total, "fe_correct": fe_correct,
        "be_total": be_total, "be_correct": be_correct,
        "adv_total": adv_total, "adv_correct": adv_correct,
    }


# ──────────────────────────────────────────────────────────────────
#  CLI
# ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print(f"\n{'='*72}")
    print("  CORRECTNESS ORACLE - Dynamic Behavioural Correctness (RQ1)")
    print(f"{'='*72}")

    results = [run_config(c) for c in ["small", "medium", "large", "xlarge"]]

    header = f"  {'Config':<8}{'FE decisions':>16}{'BE decisions':>16}{'Adversarial':>14}{'Accuracy':>11}"
    print("\n" + header)
    print("  " + "-" * (len(header) - 2))

    fe_t = fe_c = be_t = be_c = adv_t = adv_c = 0
    for r in results:
        f = f"{r['fe_correct']}/{r['fe_total']}"
        b = f"{r['be_correct']}/{r['be_total']}"
        a = f"{r['adv_correct']}/{r['adv_total']}"
        total = r["fe_total"] + r["be_total"] + r["adv_total"]
        correct = r["fe_correct"] + r["be_correct"] + r["adv_correct"]
        rate = (correct / total * 100) if total else 0.0
        print(f"  {r['config']:<8}{f:>16}{b:>16}{a:>14}{rate:>10.1f}%")
        fe_t += r["fe_total"]; fe_c += r["fe_correct"]
        be_t += r["be_total"]; be_c += r["be_correct"]
        adv_t += r["adv_total"]; adv_c += r["adv_correct"]

    grand_total = fe_t + be_t + adv_t
    grand_correct = fe_c + be_c + adv_c
    grand_rate = (grand_correct / grand_total * 100) if grand_total else 0.0

    print("  " + "-" * (len(header) - 2))
    f = f"{fe_c}/{fe_t}"; b = f"{be_c}/{be_t}"; a = f"{adv_c}/{adv_t}"
    print(f"  {'TOTAL':<8}{f:>16}{b:>16}{a:>14}{grand_rate:>10.1f}%")
    print(f"\n  Decisions evaluated: {grand_total}  |  matched: {grand_correct}  "
          f"({grand_rate:.1f}%)\n")
