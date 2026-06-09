from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import sys
import time
from dataclasses import asdict
from datetime import datetime
from statistics import mean, median
from typing import Any, Dict, List, Optional

# Ensure repo root is importable when executed as module.
_REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)

from besser.generators.web_app.web_app_generator import WebAppGenerator

from evaluation_results.library_policy_variants import (
    PolicyVariantSpec,
    build_backend_policy_variant,
    build_gui_policy_variant,
    generate_variant_specs,
    load_library_resources_for_scenario_1,
    load_library_resources_for_scenario_2,
)
from evaluation_results.metrics_library import (
    count_frontend_enforcement_points,
    measure_policy_cognitive_complexity,
    verify_backend_enforcement_static,
    verify_backend_json,
    verify_frontend_context_static,
    verify_gui_json,
)


def _safe_mkdir(path: str):
    os.makedirs(path, exist_ok=True)


def _copy_file(src: str, dst: str):
    _safe_mkdir(os.path.dirname(dst))
    shutil.copy2(src, dst)


def _copy_base_models(output_root: str):
    base_out = os.path.join(output_root, "base_models")
    _safe_mkdir(base_out)

    # Strategy 1 base (backend-first)
    s1_src_dir = os.path.join(_REPO, "besser", "generators", "web_app", "scripts_backedn_then_frontend")
    for fname in ["besser_model.py", "structural_model.py", "policies_model.py"]:
        src = os.path.join(s1_src_dir, fname)
        if os.path.exists(src):
            _copy_file(src, os.path.join(base_out, "scenario_1_backend_first", fname))

    # Strategy 2 base (frontend-only)
    s2_src_dir = os.path.join(_REPO, "besser", "generators", "web_app")
    for fname in ["besser_model_for_frontend.py", "structural_model.py", "script_frontend.py"]:
        src = os.path.join(s2_src_dir, fname)
        if os.path.exists(src):
            _copy_file(src, os.path.join(base_out, "scenario_2_frontend_only", fname))

    # Scenario 2 GUI model (used by exported policy python files)
    # Keep it within evaluation_results so it stays stable across generator changes.
    s2_gui_template = os.path.join(os.path.dirname(__file__), "base_models_templates", "scenario_2_frontend_only", "gui_model.py")
    if os.path.exists(s2_gui_template):
        _copy_file(s2_gui_template, os.path.join(base_out, "scenario_2_frontend_only", "gui_model.py"))


def _validate_policy(policy) -> Dict[str, Any]:
    from besser.generators.web_app.policy_validator import validate_policy

    issues = validate_policy(policy)
    errors = [i for i in issues if i.get("level") == "ERROR"]
    warnings = [i for i in issues if i.get("level") == "WARNING"]
    return {
        "issues_total": len(issues),
        "errors": errors[:20],
        "warnings": warnings[:20],
        "status": "PASS" if not errors else "FAIL",
    }


def _time_call(fn, repeats: int = 1) -> Dict[str, Any]:
    timings = []
    for _ in range(max(1, repeats)):
        t0 = time.perf_counter()
        fn()
        timings.append((time.perf_counter() - t0) * 1000)
    return {
        "repeats": len(timings),
        "mean_ms": round(mean(timings), 2),
        "median_ms": round(median(timings), 2),
        "min_ms": round(min(timings), 2),
        "max_ms": round(max(timings), 2),
        "samples_ms": [round(x, 2) for x in timings],
    }


def _write_json(path: str, payload: Any):
    _safe_mkdir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def _load_models_s1():
    from evaluation_results.utils_import import load_module_from_path

    model_path = os.path.join(
        _REPO,
        "besser",
        "generators",
        "web_app",
        "scripts_backedn_then_frontend",
        "besser_model.py",
    )
    mod = load_module_from_path("library_s1_besser_model", model_path)
    return mod.domain_model, mod.gui_model


def _load_models_s2():
    from evaluation_results.utils_import import load_module_from_path

    model_path = os.path.join(
        _REPO,
        "besser",
        "generators",
        "web_app",
        "besser_model_for_frontend.py",
    )
    mod = load_module_from_path("library_s2_besser_model_for_frontend", model_path)
    return mod.domain_model, mod.gui_model


def _baseline_generation(output_root: str, repeats: int) -> Dict[str, Any]:
    baselines_dir = os.path.join(output_root, "baselines")
    _safe_mkdir(baselines_dir)

    results = {"scenario_1_backend_first": {}, "scenario_2_frontend_only": {}}

    # Baseline for scenario 1: no policy model
    dm1, gm1 = _load_models_s1()
    out1 = os.path.join(baselines_dir, "scenario_1_backend_first", "generated_app")

    def _gen1():
        gen = WebAppGenerator(model=dm1, gui_model=gm1, output_dir=out1)
        gen.generate()

    results["scenario_1_backend_first"]["no_policy_codegen"] = _time_call(_gen1, repeats=repeats)

    # Baseline for scenario 2: no GUI policy model
    dm2, gm2 = _load_models_s2()
    out2 = os.path.join(baselines_dir, "scenario_2_frontend_only", "generated_app")

    def _gen2():
        gen = WebAppGenerator(model=dm2, gui_model=gm2, output_dir=out2)
        gen.generate()

    results["scenario_2_frontend_only"]["no_policy_codegen"] = _time_call(_gen2, repeats=repeats)

    return results


def run_variant_s1(
    *,
    spec: PolicyVariantSpec,
    output_root: str,
    resources,
    seed: int,
    repeats: int,
) -> Dict[str, Any]:
    variant_dir = os.path.join(output_root, "scenario_1_backend_first", spec.variant_id)
    app_dir = os.path.join(variant_dir, "generated_app")
    _safe_mkdir(variant_dir)

    dm, gm = _load_models_s1()
    policy = build_backend_policy_variant(spec, resources, seed=seed)

    # Save spec
    _write_json(os.path.join(variant_dir, "policy_spec.json"), asdict(spec))

    validation = _validate_policy(policy)

    def _generate():
        gen = WebAppGenerator(model=dm, gui_model=gm, output_dir=app_dir, policy_model=policy)
        gen.generate()

    timing = _time_call(_generate, repeats=repeats)

    backend_json_path = os.path.join(app_dir, "backend", "policies.json")
    backend_main_api = os.path.join(app_dir, "backend", "main_api.py")
    frontend_src = os.path.join(app_dir, "frontend", "src")

    correctness_json = verify_backend_json(policy, backend_json_path) if os.path.exists(backend_json_path) else {
        "metric": "backend_json_correctness",
        "status": "ERROR",
        "error": "policies.json not found",
    }
    enforcement = verify_backend_enforcement_static(backend_main_api, resources.entity_slugs)
    frontend_ctx = verify_frontend_context_static(frontend_src, context_kind="backend")

    enforcement_points = count_frontend_enforcement_points(frontend_src)
    cognitive = measure_policy_cognitive_complexity(policy)

    variant_meta = asdict(spec)
    variant_meta["complexity_label"] = spec.complexity_label
    return {
        "variant": variant_meta,
        "policy_validation": validation,
        "timing": timing,
        "correctness": {
            "json": correctness_json,
            "backend_static": enforcement,
            "frontend_static": frontend_ctx,
        },
        "usability": {
            "cognitive": cognitive,
            "enforcement_points": enforcement_points,
        },
        "artifacts": {
            "variant_dir": variant_dir,
            "backend_policies_json": backend_json_path if os.path.exists(backend_json_path) else None,
        },
    }


def run_variant_s2(
    *,
    spec: PolicyVariantSpec,
    output_root: str,
    resources,
    seed: int,
    repeats: int,
) -> Dict[str, Any]:
    variant_dir = os.path.join(output_root, "scenario_2_frontend_only", spec.variant_id)
    app_dir = os.path.join(variant_dir, "generated_app")
    _safe_mkdir(variant_dir)

    dm, gm = _load_models_s2()
    gui_policy = build_gui_policy_variant(spec, resources, seed=seed)

    _write_json(os.path.join(variant_dir, "policy_spec.json"), asdict(spec))

    validation = _validate_policy(gui_policy)

    def _generate():
        gen = WebAppGenerator(model=dm, gui_model=gm, output_dir=app_dir, gui_policy_model=gui_policy)
        gen.generate()

    timing = _time_call(_generate, repeats=repeats)

    gui_json_path = os.path.join(app_dir, "frontend", "public", "gui_policies.json")
    frontend_src = os.path.join(app_dir, "frontend", "src")

    correctness_json = verify_gui_json(gui_policy, gui_json_path) if os.path.exists(gui_json_path) else {
        "metric": "gui_json_correctness",
        "status": "ERROR",
        "error": "gui_policies.json not found",
    }
    frontend_ctx = verify_frontend_context_static(frontend_src, context_kind="gui")

    enforcement_points = count_frontend_enforcement_points(frontend_src)
    cognitive = measure_policy_cognitive_complexity(gui_policy)

    variant_meta = asdict(spec)
    variant_meta["complexity_label"] = spec.complexity_label
    return {
        "variant": variant_meta,
        "policy_validation": validation,
        "timing": timing,
        "correctness": {
            "json": correctness_json,
            "frontend_static": frontend_ctx,
        },
        "usability": {
            "cognitive": cognitive,
            "enforcement_points": enforcement_points,
        },
        "artifacts": {
            "variant_dir": variant_dir,
            "gui_policies_json": gui_json_path if os.path.exists(gui_json_path) else None,
        },
    }


def _summarize(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    times = [r["timing"]["median_ms"] for r in results if r.get("timing")]
    accuracies = []
    for r in results:
        cj = r.get("correctness", {}).get("json", {})
        if isinstance(cj, dict) and "accuracy_pct" in cj:
            accuracies.append(cj["accuracy_pct"])

    return {
        "n": len(results),
        "generation_time_median_ms": round(median(times), 2) if times else None,
        "generation_time_mean_ms": round(mean(times), 2) if times else None,
        "json_accuracy_mean_pct": round(mean(accuracies), 2) if accuracies else None,
        "json_accuracy_min_pct": min(accuracies) if accuracies else None,
    }


def _write_csv_summary(
    path: str,
    s1: List[Dict[str, Any]],
    s2: List[Dict[str, Any]],
    *,
    n_entities_s1: int,
    n_entities_s2: int,
):
    _safe_mkdir(os.path.dirname(path))

    def _normalize_simplicity(rows: List[Dict[str, Any]], scenario: str) -> None:
        values = [r.get("complexity_score") for r in rows if r.get("scenario") == scenario and r.get("complexity_score") is not None]
        if not values:
            for r in rows:
                if r.get("scenario") == scenario:
                    r["simplicity_score"] = None
            return
        vmin = min(values)
        vmax = max(values)
        denom = (vmax - vmin)
        for r in rows:
            if r.get("scenario") != scenario:
                continue
            c = r.get("complexity_score")
            if c is None:
                r["simplicity_score"] = None
            elif denom == 0:
                r["simplicity_score"] = 1.0
            else:
                # Complexity behaves as a cost (lower is better), so invert during normalization.
                r["simplicity_score"] = round((vmax - float(c)) / float(denom), 6)

    def _rows(results, scenario):
        for r in results:
            v = r["variant"]
            cj = r.get("correctness", {}).get("json", {})
            cog = r.get("usability", {}).get("cognitive", {})
            ep = r.get("usability", {}).get("enforcement_points", {})
            gen_median_ms = r.get("timing", {}).get("median_ms")

            concept_count = cog.get("concept_count")
            enforcement_total = ep.get("total")
            complexity_score = None
            if concept_count is not None and enforcement_total is not None:
                complexity_score = int(concept_count) + int(enforcement_total)
            yield {
                "scenario": scenario,
                "variant_id": v["variant_id"],
                "complexity": v["complexity_label"],
                "n_roles": v["n_roles"],
                "n_entities": n_entities_s1 if scenario == "scenario_1_backend_first" else n_entities_s2,
                "include_screen": v["include_screen"],
                "include_buttons": v["include_buttons"],
                "include_fields": v["include_fields"],
                "deny_ratio": v["deny_ratio"],
                "gen_median_ms": gen_median_ms,
                "json_accuracy_pct": cj.get("accuracy_pct"),
                "policy_validation_status": r.get("policy_validation", {}).get("status"),
                "policy_issues_total": r.get("policy_validation", {}).get("issues_total"),
                "n_rules": cog.get("n_rules"),
                "distinct_roles": cog.get("distinct_roles"),
                "distinct_resources": cog.get("distinct_resources"),
                "distinct_permissions": cog.get("distinct_permissions"),
                "distinct_effects": cog.get("distinct_effects"),
                "concept_count": concept_count,
                "frontend_enforcement_points_total": enforcement_total,
                "frontend_shouldHide": (ep.get("counts") or {}).get("shouldHide"),
                "frontend_shouldMask": (ep.get("counts") or {}).get("shouldMask"),
                "frontend_isEnabled": (ep.get("counts") or {}).get("isEnabled"),
                "frontend_canPerformAction": (ep.get("counts") or {}).get("canPerformAction"),
                # Composite complexity score (one scalar) for convenience in analysis/plots.
                # Defined as: concept_count + frontend_enforcement_points_total.
                # NOTE: Previously exported as `usability_score`. We keep that column for backward compatibility.
                "complexity_score": complexity_score,
                "usability_score": complexity_score,
                # Normalized simplicity score in [0, 1], computed within each scenario.
                # Higher is better (simpler policy models).
                "simplicity_score": None,
                # NOTE: This is the per-variant generation runtime (seconds).
                # It reflects the timed WebAppGenerator.generate() call for that variant.
                "runtime_s": round((gen_median_ms or 0.0) / 1000.0, 6) if gen_median_ms is not None else None,
            }

    fieldnames = [
        "scenario",
        "variant_id",
        "complexity",
        "n_roles",
        "n_entities",
        "include_screen",
        "include_buttons",
        "include_fields",
        "deny_ratio",
        "gen_median_ms",
        "json_accuracy_pct",
        "policy_validation_status",
        "policy_issues_total",
        "n_rules",
        "distinct_roles",
        "distinct_resources",
        "distinct_permissions",
        "distinct_effects",
        "concept_count",
        "frontend_enforcement_points_total",
        "frontend_shouldHide",
        "frontend_shouldMask",
        "frontend_isEnabled",
        "frontend_canPerformAction",
        "complexity_score",
        "usability_score",
        "simplicity_score",
        "runtime_s",
    ]

    rows: List[Dict[str, Any]] = []
    rows.extend(list(_rows(s1, "scenario_1_backend_first")))
    rows.extend(list(_rows(s2, "scenario_2_frontend_only")))
    _normalize_simplicity(rows, "scenario_1_backend_first")
    _normalize_simplicity(rows, "scenario_2_frontend_only")

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for row in rows:
            w.writerow(row)


def main():
    ap = argparse.ArgumentParser(description="Library dual-strategy evaluation runner")
    ap.add_argument("--apps-per-scenario", type=int, default=100)
    ap.add_argument("--seed", type=int, default=1337)
    ap.add_argument("--repeats", type=int, default=1, help="Repeat codegen per variant for timing stability")
    ap.add_argument(
        "--output-dir",
        default=os.path.join(os.path.dirname(__file__), "output"),
        help="Folder where artifacts/results are written",
    )
    args = ap.parse_args()

    output_root = os.path.abspath(args.output_dir)
    _safe_mkdir(output_root)

    _copy_base_models(output_root)

    # Baseline runtime (no policies)
    baselines = _baseline_generation(output_root, repeats=max(1, args.repeats))
    _write_json(os.path.join(output_root, "results", "baselines.json"), baselines)

    specs = generate_variant_specs(n=args.apps_per_scenario, seed=args.seed)

    resources_s1 = load_library_resources_for_scenario_1()
    resources_s2 = load_library_resources_for_scenario_2()

    scenario_1_results: List[Dict[str, Any]] = []
    scenario_2_results: List[Dict[str, Any]] = []

    # Run Strategy 1
    for i, spec in enumerate(specs, start=1):
        res = run_variant_s1(
            spec=spec,
            output_root=output_root,
            resources=resources_s1,
            seed=args.seed + i,
            repeats=max(1, args.repeats),
        )
        scenario_1_results.append(res)

    # Run Strategy 2
    for i, spec in enumerate(specs, start=1):
        res = run_variant_s2(
            spec=spec,
            output_root=output_root,
            resources=resources_s2,
            seed=args.seed + 10_000 + i,
            repeats=max(1, args.repeats),
        )
        scenario_2_results.append(res)

    report = {
        "timestamp": datetime.now().isoformat(),
        "case_study": "library",
        "apps_per_scenario": args.apps_per_scenario,
        "seed": args.seed,
        "repeats": args.repeats,
        "baselines": baselines,
        "scenario_1_backend_first": {
            "summary": _summarize(scenario_1_results),
            "runs": scenario_1_results,
        },
        "scenario_2_frontend_only": {
            "summary": _summarize(scenario_2_results),
            "runs": scenario_2_results,
        },
    }

    report_path = os.path.join(output_root, "results", "library_dual_strategy_report.json")
    _write_json(report_path, report)

    csv_path = os.path.join(output_root, "results", "library_dual_strategy_summary.csv")
    _write_csv_summary(
        csv_path,
        scenario_1_results,
        scenario_2_results,
        n_entities_s1=len(resources_s1.entity_slugs),
        n_entities_s2=len(resources_s2.entity_slugs),
    )

    # DOCX report (paper-ready narrative)
    try:
        from evaluation_results.report_docx_library import build_doc

        default_docx_path = os.path.join(output_root, "Library_Dual_Strategy_Evaluation_Report.docx")
        docx_path = default_docx_path
        doc = build_doc(report)
        try:
            doc.save(docx_path)
        except PermissionError:
            safe_stamp = (report.get("timestamp") or "").replace(":", "-").replace(".", "-")
            if not safe_stamp:
                safe_stamp = datetime.now().isoformat().replace(":", "-").replace(".", "-")
            docx_path = os.path.join(output_root, f"Library_Dual_Strategy_Evaluation_Report_{safe_stamp}.docx")
            doc.save(docx_path)
        print(f"DOCX written to: {docx_path}")
    except Exception as exc:
        print(f"DOCX generation skipped/failed: {exc}")

    print(f"Report written to: {report_path}")
    print(f"CSV written to: {csv_path}")


if __name__ == "__main__":
    main()
