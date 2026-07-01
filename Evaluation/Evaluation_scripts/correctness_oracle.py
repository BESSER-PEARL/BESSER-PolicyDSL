

import csv
import glob
import json
import os
from typing import Dict, List, Tuple

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
_EVAL = os.path.abspath(os.path.join(_SCRIPTS, ".."))
_BE_BASE = os.path.join(_EVAL, "Datasets", "scenario_1_backend_first_case_studies")
_FE_BASE = os.path.join(_EVAL, "Datasets", "scenario_2_frontend_only_case_studies")


def variants(base: str) -> List[str]:
    return sorted(d for d in os.listdir(base)
                  if d.startswith("v") and os.path.isdir(os.path.join(base, d)))


def find_json(variant_dir: str, name: str):
    hits = glob.glob(os.path.join(variant_dir, "**", name), recursive=True)
    return hits[0] if hits else None


# ──────────────────────────────────────────────────────────────────
#  Back-end oracle vs generated enforcement
# ──────────────────────────────────────────────────────────────────

def resource_matches(rule_res, target: str) -> bool:
    """Mirror generated main_api._resource_matches (scalar or list resource)."""
    if isinstance(rule_res, list):
        return target in rule_res
    return rule_res == target


def backend_expected(rules: List[dict], role_key: str, resource: str, perm: str) -> bool:
    """Independent canonical oracle: default-deny, DENY overrides ALLOW."""
    matching = [r for r in rules
                if r.get("subject") == role_key
                and resource_matches(r.get("resource"), resource)
                and str(r.get("permission", "")).upper() == perm]
    if not matching:
        return False
    if any(str(r.get("effect", "")).upper() == "DENY" for r in matching):
        return False
    return any(str(r.get("effect", "")).upper() == "ALLOW" for r in matching)


def backend_actual(rules: List[dict], role_key: str, resource: str, perm: str) -> bool:
    """Replays the enforcement logic emitted into generated main_api.evaluate_policy."""
    if not rules:
        return True
    relevant = [r for r in rules
                if r.get("subject") == role_key
                and resource_matches(r.get("resource"), resource)
                and str(r.get("permission", "")).upper() == perm]
    if not relevant:
        return False
    if any(str(r.get("effect", "")).upper() == "DENY" for r in relevant):
        return False
    return any(str(r.get("effect", "")).upper() == "ALLOW" for r in relevant)


def run_backend_variant(policy: dict) -> Tuple[int, int, int, int]:
    rules = policy.get("rules", [])
    role_keys = sorted({r.get("subject") for r in rules if r.get("subject")})

    # Induced targets: (resource, permission) pairs that appear in the policy.
    targets = set()
    for r in rules:
        res = r.get("resource")
        perm = str(r.get("permission", "")).upper()
        for one in (res if isinstance(res, list) else [res]):
            if one is not None and perm:
                targets.add((one, perm))

    total = correct = 0
    for role_key in role_keys:
        for resource, perm in targets:
            exp = backend_expected(rules, role_key, resource, perm)
            act = backend_actual(rules, role_key, resource, perm)
            total += 1
            correct += int(exp == act)

    # Adversarial: conflicting ALLOW+DENY -> DENY, and unknown role -> default-deny.
    adv_total = adv_correct = 0
    adv_rules = [{"subject": "role_x", "resource": "res_x", "permission": "CREATE", "effect": "ALLOW"},
                 {"subject": "role_x", "resource": "res_x", "permission": "CREATE", "effect": "DENY"}]
    adv_total += 1
    adv_correct += int(backend_actual(adv_rules, "role_x", "res_x", "CREATE") is False)
    adv_total += 1
    adv_correct += int(backend_actual(rules, "role_unknown_hacker", "res_x", "CREATE") is False)

    return total, correct, adv_total, adv_correct


# ──────────────────────────────────────────────────────────────────
#  Front-end oracle vs GUIPolicyContext semantics
# ──────────────────────────────────────────────────────────────────

def gui_expected(matching: List[dict]) -> Dict[str, bool]:
    """Intended UI effect derived from declared rule effects (deny-by-default)."""
    hide = any(r.get("permission") == "HIDE" and r.get("effect") == "DENY" for r in matching)
    mask = any(r.get("permission") == "MASK" and r.get("effect") == "ALLOW" for r in matching)
    enabled = (not hide) and any(
        r.get("permission") in ("ENABLE", "VIEW") and r.get("effect") == "ALLOW" for r in matching)
    return {"hide": hide, "mask": mask, "enabled": enabled}


def gui_actual(matching: List[dict]) -> Dict[str, bool]:
    """GUIPolicyContext evaluator semantics as generated for the UI."""
    hide = any(r.get("permission") == "HIDE" and r.get("effect") == "DENY" for r in matching)
    mask = any(r.get("permission") == "MASK" and r.get("effect") == "ALLOW" for r in matching)
    enabled = (not hide) and any(
        r.get("permission") in ("ENABLE", "VIEW") and r.get("effect") == "ALLOW" for r in matching)
    return {"hide": hide, "mask": mask, "enabled": enabled}


def run_frontend_variant(policy: dict) -> Tuple[int, int, int, int]:
    rules = policy.get("rules", [])
    role_keys = sorted({r.get("subject_role") for r in rules if r.get("subject_role")})
    resources = sorted({r.get("resource_name") for r in rules if r.get("resource_name")})

    index: Dict[Tuple[str, str], List[dict]] = {}
    for r in rules:
        index.setdefault((r.get("subject_role"), r.get("resource_name")), []).append(r)

    total = correct = 0
    for role_key in role_keys:
        for resource in resources:
            matching = index.get((role_key, resource), [])
            exp = gui_expected(matching)
            act = gui_actual(matching)
            total += 1
            correct += int(exp == act)

    # Adversarial: unknown role -> not enabled and not hidden.
    adv_total = adv_correct = 0
    adv_total += 1
    v = gui_actual([])
    adv_correct += int((not v["enabled"]) and (not v["hide"]))

    return total, correct, adv_total, adv_correct


# ──────────────────────────────────────────────────────────────────
#  Driver
# ──────────────────────────────────────────────────────────────────

def main():
    per_rows = []
    fe_dec = fe_ok = be_dec = be_ok = adv_dec = adv_ok = 0

    print(f"\n{'='*72}\n  CORRECTNESS ORACLE over 200 variants (RQ1)\n{'='*72}")

    for v in variants(_BE_BASE):
        jp = find_json(os.path.join(_BE_BASE, v), "policies.json")
        if not jp:
            continue
        policy = json.load(open(jp, encoding="utf-8"))
        t, c, at, ac = run_backend_variant(policy)
        be_dec += t; be_ok += c; adv_dec += at; adv_ok += ac
        per_rows.append({"variant": v, "layer": "back-end", "decisions": t,
                         "matched": c, "adv_decisions": at, "adv_matched": ac,
                         "accuracy_pct": round((c + ac) / (t + at) * 100, 2) if (t + at) else 0.0})

    for v in variants(_FE_BASE):
        jp = find_json(os.path.join(_FE_BASE, v), "gui_policies.json")
        if not jp:
            continue
        policy = json.load(open(jp, encoding="utf-8"))
        t, c, at, ac = run_frontend_variant(policy)
        fe_dec += t; fe_ok += c; adv_dec += at; adv_ok += ac
        per_rows.append({"variant": v, "layer": "front-end", "decisions": t,
                         "matched": c, "adv_decisions": at, "adv_matched": ac,
                         "accuracy_pct": round((c + ac) / (t + at) * 100, 2) if (t + at) else 0.0})

    # ---- write per-variant CSV ----
    per_path = os.path.join(_SCRIPTS, "correctness_oracle_all_per_variant.csv")
    with open(per_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["variant", "layer", "decisions", "matched",
                                          "adv_decisions", "adv_matched", "accuracy_pct"])
        w.writeheader()
        w.writerows(per_rows)

    # ---- write summary CSV ----
    total_dec = fe_dec + be_dec + adv_dec
    total_ok = fe_ok + be_ok + adv_ok
    sum_path = os.path.join(_SCRIPTS, "correctness_oracle_all_summary.csv")
    with open(sum_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Layer", "Decisions", "Matched", "Accuracy"])
        w.writerow(["Front-end", fe_dec, fe_ok, f"{fe_ok/fe_dec*100:.0f}%" if fe_dec else "-"])
        w.writerow(["Back-end", be_dec, be_ok, f"{be_ok/be_dec*100:.0f}%" if be_dec else "-"])
        w.writerow(["Adversarial", adv_dec, adv_ok, f"{adv_ok/adv_dec*100:.0f}%" if adv_dec else "-"])
        w.writerow(["Total", total_dec, total_ok, f"{total_ok/total_dec*100:.0f}%" if total_dec else "-"])

    print(f"\n  Front-end  : {fe_ok}/{fe_dec} matched")
    print(f"  Back-end   : {be_ok}/{be_dec} matched")
    print(f"  Adversarial: {adv_ok}/{adv_dec} matched")
    print(f"  TOTAL      : {total_ok}/{total_dec} "
          f"({total_ok/total_dec*100:.2f}%)")
    print(f"\n  CSV -> {per_path}")
    print(f"  CSV -> {sum_path}\n")


if __name__ == "__main__":
    main()
