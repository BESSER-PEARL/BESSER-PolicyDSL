"""
Run-time Overhead Benchmark over ALL 200 variants (RQ3).
========================================================
Extends runtime_overhead_benchmark.py to both enforcement scenarios so every
variant in the dataset is covered:

  * Scenario A (back-end, 100 variants) - end-to-end request latency measured
    in-process with TestClient (real FastAPI routing + SQLite I/O), baseline
    (no policy guard) vs policy-aware (real evaluate_policy: reads policies.json
    + matches rules). Also records the isolated policy-layer latency.

  * Scenario B (front-end, 100 variants) - the React GUIPolicyContext enforces
    locally in the browser; there is no server round-trip. We therefore measure
    the isolated policy-decision latency of the GUIPolicyContext semantics
    (deny-by-default hide/mask/enable) over the variant's gui_policies.json,
    which is exactly the work the UI performs per guarded element.

A uniform per-decision "policy-layer latency" (policy_eval_ms) is reported for
all 200 variants; the end-to-end baseline/policy request columns apply to
Scenario A only (blank for B).

Output: runtime_overhead_all.csv

Run:
    python runtime_overhead_all.py
"""

import csv
import importlib.util
import json
import os
import sys
import time

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
_EVAL = os.path.abspath(os.path.join(_SCRIPTS, ".."))
_BE_BASE = os.path.join(_EVAL, "Datasets", "scenario_1_backend_first_case_studies")
_FE_BASE = os.path.join(_EVAL, "Datasets", "scenario_2_frontend_only_case_studies")

REPEATS = 40
WARMUP = 5
EVAL_REPEATS = 200

CREATE_ENDPOINTS = [
    ("library_create_action", "/library/", {"address": "A", "name": "L"}),
    ("author_create_action",  "/author/",  {"name": "N", "email": "e@x.io"}),
]


def median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def variants(base):
    return sorted(d for d in os.listdir(base)
                  if d.startswith("v") and os.path.isdir(os.path.join(base, d)))


# ──────────────────────────────────────────────────────────────────
#  Scenario A — back-end end-to-end
# ──────────────────────────────────────────────────────────────────

def load_host_app(variant_dir):
    backend = os.path.join(variant_dir, "generated_app", "backend")
    for m in ("main_api", "pydantic_classes", "sql_alchemy"):
        sys.modules.pop(m, None)
    sys.path.insert(0, backend)
    os.environ["DATABASE_URL"] = "sqlite:///./data/bench.db"
    spec = importlib.util.spec_from_file_location("main_api", os.path.join(backend, "main_api.py"))
    mod = importlib.util.module_from_spec(spec)
    cwd = os.getcwd()
    os.chdir(backend)
    try:
        spec.loader.exec_module(mod)
    finally:
        os.chdir(cwd)
    return mod, mod.app


def allowed_create(policy_path):
    pol = json.load(open(policy_path, encoding="utf-8"))
    rules = pol.get("rules", [])
    for res_id, path, body in CREATE_ENDPOINTS:
        for r in rules:
            res = r.get("resource")
            match = (res == res_id) or (isinstance(res, list) and res_id in res)
            if match and str(r.get("permission", "")).upper() == "CREATE" \
                    and str(r.get("effect", "")).upper() == "ALLOW":
                denied = any(
                    rr.get("subject") == r["subject"]
                    and ((rr.get("resource") == res_id) or (isinstance(rr.get("resource"), list) and res_id in rr.get("resource")))
                    and str(rr.get("permission", "")).upper() == "CREATE"
                    and str(rr.get("effect", "")).upper() == "DENY"
                    for rr in rules)
                if not denied:
                    return r["subject"].replace("role_", ""), res_id, path, body, len(rules)
    return None


def time_requests(client, path, headers, body):
    times = []
    for i in range(WARMUP + REPEATS):
        t0 = time.perf_counter()
        client.post(path, json=body, headers=headers)
        if i >= WARMUP:
            times.append((time.perf_counter() - t0) * 1000.0)
    return median(times)


def run_backend(rows):
    from fastapi.testclient import TestClient
    vs = variants(_BE_BASE)
    mod, app = load_host_app(os.path.join(_BE_BASE, vs[0]))
    real_eval = mod.evaluate_policy
    client = TestClient(app)
    mod.evaluate_policy = lambda role, resource, permission: True
    client.post("/library/", json={"address": "Seed", "name": "Seed"}, headers={"x-role": "ADMIN"})

    for v in vs:
        policy_path = os.path.join(_BE_BASE, v, "generated_app", "backend", "policies.json")
        if not os.path.isfile(policy_path):
            continue
        pick = allowed_create(policy_path)
        if not pick:
            continue
        role, res_id, path, body, n_rules = pick
        mod._policy_file_path = (lambda p=policy_path: __import__("pathlib").Path(p))
        headers = {"x-role": role}

        mod.evaluate_policy = lambda role, resource, permission: True
        t_base = time_requests(client, path, headers, body)
        mod.evaluate_policy = real_eval
        t_pol = time_requests(client, path, headers, body)

        et = []
        for i in range(WARMUP + EVAL_REPEATS):
            t0 = time.perf_counter()
            real_eval(role, res_id, "CREATE")
            if i >= WARMUP:
                et.append((time.perf_counter() - t0) * 1000.0)
        t_eval = median(et)

        ov = t_pol - t_base
        rows.append({
            "variant": v, "scenario": "A-backend", "n_rules": n_rules,
            "baseline_ms": round(t_base, 4), "policy_ms": round(t_pol, 4),
            "overhead_ms": round(ov, 4),
            "overhead_pct": round(ov / t_base * 100.0, 2) if t_base else 0.0,
            "policy_eval_ms": round(t_eval, 5),
        })
        print(f"  [A] {v}: rules={n_rules:4d} base={t_base:.2f} pol={t_pol:.2f} eval={t_eval:.4f}ms")


# ──────────────────────────────────────────────────────────────────
#  Scenario B — front-end GUIPolicyContext (in-memory, as in browser)
# ──────────────────────────────────────────────────────────────────

def evaluate_gui(rules, role_key, resource):
    matching = [r for r in rules
                if r.get("resource_name") == resource and r.get("subject_role") == role_key]
    should_hide = any(r.get("permission") == "HIDE" and r.get("effect") == "DENY" for r in matching)
    should_mask = any(r.get("permission") == "MASK" and r.get("effect") == "ALLOW" for r in matching)
    is_enabled = (not should_hide) and any(
        r.get("permission") == "ENABLE" and r.get("effect") == "ALLOW" for r in matching)
    return should_hide, should_mask, is_enabled


def run_frontend(rows):
    for v in variants(_FE_BASE):
        jp = os.path.join(_FE_BASE, v, "generated_app", "frontend", "public", "gui_policies.json")
        if not os.path.isfile(jp):
            continue
        pol = json.load(open(jp, encoding="utf-8"))
        rules = pol.get("rules", [])
        if not rules:
            continue
        # The UI loads gui_policies.json once into React state, then evaluates in
        # memory per guarded element. Measure that in-memory decision cost.
        role_key = rules[0]["subject_role"]
        resource = rules[0]["resource_name"]
        et = []
        for i in range(WARMUP + EVAL_REPEATS):
            t0 = time.perf_counter()
            evaluate_gui(rules, role_key, resource)
            if i >= WARMUP:
                et.append((time.perf_counter() - t0) * 1000.0)
        t_eval = median(et)
        rows.append({
            "variant": v, "scenario": "B-frontend", "n_rules": len(rules),
            "baseline_ms": "", "policy_ms": "", "overhead_ms": "", "overhead_pct": "",
            "policy_eval_ms": round(t_eval, 5),
        })
        print(f"  [B] {v}: rules={len(rules):4d} eval={t_eval:.5f}ms (in-memory)")


def main():
    rows = []
    run_backend(rows)
    run_frontend(rows)

    out = os.path.join(_SCRIPTS, "runtime_overhead_all.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["variant", "scenario", "n_rules",
                                          "baseline_ms", "policy_ms", "overhead_ms",
                                          "overhead_pct", "policy_eval_ms"])
        w.writeheader()
        w.writerows(rows)

    be = [r for r in rows if r["scenario"] == "A-backend"]
    fe = [r for r in rows if r["scenario"] == "B-frontend"]
    print(f"\n  Total variants: {len(rows)}  (A={len(be)}, B={len(fe)})")
    if be:
        bs = [r["baseline_ms"] for r in be]; ps = [r["policy_ms"] for r in be]
        ev = [r["policy_eval_ms"] for r in be]
        print(f"  [A] baseline median {median(bs):.3f}ms | policy median {median(ps):.3f}ms"
              f" | layer median {median(ev):.4f}ms (max {max(ev):.4f})")
    if fe:
        ev = [r["policy_eval_ms"] for r in fe]
        print(f"  [B] layer median {median(ev):.5f}ms (max {max(ev):.5f})")
    print(f"\n  CSV -> {out}")


if __name__ == "__main__":
    main()
