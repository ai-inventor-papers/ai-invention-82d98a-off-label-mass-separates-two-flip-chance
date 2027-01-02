#!/usr/bin/env python3
"""End-to-end orchestrator for the off-label flip-law paired-call experiment.

Order of work (resume-safe; paid calls never resent for ids that have a record):
  0 dataset verification -> dataset_check.json (nonzero exit before any paid call on failure)
  1 offline contract tests (selftest.py) -> selftest_report.json
  2 free budget preflight (aii_openrouter_logged.py budget) -> preflight.json
  3 pilot: first 4 pairs = 8 calls at parallel 2, timeout 600 s -> pilot_gate.json
  4 rest: remaining 26 pairs = 52 calls at parallel 4, timeout 3600 s, only if pilot gate true
  5 analyze.py -> OUT.jsonl, calibration_results.json
  6 verify_outputs.py -> checks_report.json
  7 assemble full_method_out.json in the exp_gen_sol_out schema (metadata carries the
     wrapper fields: artifact, question, verdict, results verbatim, file names and checks).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import core  # noqa: E402

LOGS_DIR = BASE / "logs"
RAW_PATH = BASE / "raw_calls.jsonl"
OUT_PATH = BASE / "OUT.jsonl"
CAL_PATH = BASE / "calibration_results.json"
PILOT_GATE_PATH = BASE / "pilot_gate.json"
PREFLIGHT_PATH = BASE / "preflight.json"
DATASET_CHECK_PATH = BASE / "dataset_check.json"
SELFTEST_PATH = BASE / "selftest_report.json"
CHECKS_PATH = BASE / "checks_report.json"
PROSE_PATH = BASE / "prose.json"
FULL_OUT_PATH = BASE / "full_method_out.json"

PILOT_TIMEOUT_S = 600
REST_TIMEOUT_S = 3600
PREFLIGHT_MIN_REMAINING_USD = 0.02


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_log(name: str, command: list[str], rc, stdout: str, stderr: str, seconds: float) -> None:
    LOGS_DIR.mkdir(exist_ok=True)
    def scrub(text: str) -> str:
        return text.replace(str(BASE) + os.sep, "").replace(str(BASE), ".")
    text = (
        "required_at_utc={}\ncommand={}\nexit_code={}\nelapsed_s={:.3f}\n--- stdout ---\n{}\n--- stderr ---\n{}\n"
        .format(utc_now(), json.dumps([scrub(str(x)) for x in command], ensure_ascii=False), rc, seconds,
                scrub(stdout[-20000:]), scrub(stderr[-20000:]))
    )
    (LOGS_DIR / name).write_text(text, encoding="utf-8")


def run_step(command: list[str], log_name: str, timeout_s: float):
    t0 = time.time()
    try:
        proc = subprocess.run(
            command, cwd=str(BASE), capture_output=True, text=True, timeout=timeout_s
        )
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        rc = 124
        out = exc.stdout or ""
        err = (exc.stderr or "") + "\nsubprocess outer timeout after {:.0f}s".format(timeout_s)
    write_log(log_name, command, rc, out, err, time.time() - t0)
    return rc, out, err, time.time() - t0


# ------------------------------------------------------------------ stage 0

def stage_dataset() -> dict:
    result = core.verify_dataset()
    core.write_json(DATASET_CHECK_PATH, result)
    return result


# ------------------------------------------------------------------ stage 1

def stage_selftest() -> dict:
    if not (BASE / "selftest.py").exists():
        return {"all_passed": False, "error": "selftest.py missing"}
    rc, out, err, elapsed = run_step([sys.executable, str(BASE / "selftest.py")],
                                     "selftest.log", 240)
    report = {}
    if SELFTEST_PATH.exists():
        try:
            report = json.loads(SELFTEST_PATH.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            report = {}
    report["exit_code"] = rc
    report["elapsed_s"] = round(elapsed, 3)
    return report


# ------------------------------------------------------------------ stage 2

def stage_preflight() -> dict:
    base_set = bool(os.environ.get("OPENROUTER_BASE_URL", "").strip())
    key_set = bool(os.environ.get("OPENROUTER_API_KEY", "").strip())
    proc = subprocess.run(
        [sys.executable, str(BASE / "aii_openrouter_logged.py"), "budget"],
        cwd=str(BASE), capture_output=True, text=True, timeout=90,
    )
    out = proc.stdout + "\n" + proc.stderr
    spent = limit = remaining = None
    m_spent = re.search(r"spent_usd=([0-9.]+)", out)
    if m_spent:
        spent = float(m_spent.group(1))
    m_limit = re.search(r"limit_usd=([0-9.]+)", out)
    if m_limit:
        limit = float(m_limit.group(1))
    m_rem = re.search(r"remaining_usd=([0-9.]+)", out)
    if m_rem:
        remaining = float(m_rem.group(1))
    pot_match = re.search(r"pot=([A-Za-z0-9_-]+)", out)

    passed = (
        base_set and key_set and proc.returncode == 0
        and remaining is not None and remaining >= PREFLIGHT_MIN_REMAINING_USD
    )
    payload = {
        "checked_at_utc": utc_now(),
        "env_openrouter_base_url_set": base_set,
        "env_openrouter_api_key_set": key_set,
        "env_values_redacted": True,
        "budget_command": "python3 aii_openrouter_logged.py budget",
        "budget_exit_code": proc.returncode,
        "spent_usd": spent,
        "limit_usd": limit,
        "remaining_usd": remaining,
        "pot": pot_match.group(1) if pot_match else None,
        "min_remaining_required_usd": PREFLIGHT_MIN_REMAINING_USD,
        "conservative_worst_case_estimate_usd": 0.0023022,
        "passed": bool(passed),
        "message": (
            "preflight passed" if passed else
            "preflight failed (missing env or remaining budget below {:.2f} USD or budget command failed)"
            .format(PREFLIGHT_MIN_REMAINING_USD)
        ),
        "raw_stdout": out.strip()[-1000:],
    }
    core.write_json(PREFLIGHT_PATH, payload)
    return payload


# ------------------------------------------------------------ call phases

def _existing_phase_status(phase: str) -> dict | None:
    path = BASE / "phase_status_{}.json".format(phase)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def _missing_ids(planned_subset: list[str], by_id: dict) -> list[str]:
    return [cid for cid in planned_subset if cid not in by_id]


def run_pilot_if_needed(verification: dict) -> dict:
    """Run run_calls.py pilot only when pilot ids have no record and no prior refusal recorded."""
    records, _info = core.load_raw_records(RAW_PATH)
    by_id, _dups = core.records_by_id(records)
    pilot_ids = verification["pilot_call_ids"]
    missing = _missing_ids(pilot_ids, by_id)
    prior = _existing_phase_status("pilot")
    if prior and prior.get("refused") is True and prior.get("exit_code") == 3:
        return {"ran": False, "skipped": "prior_pilot_refusal_recorded", "prior": prior}
    if not missing:
        return {"ran": False, "skipped": "all_pilot_ids_have_records", "missing_ids": [],
                "existing_phase_status": prior}
    if len(records) >= 60:
        return {"ran": False, "skipped": "raw_record_cap_reached", "missing_ids": missing}
    rc, out, err, elapsed = run_step(
        ["timeout", str(PILOT_TIMEOUT_S), sys.executable, str(BASE / "run_calls.py"), "pilot"],
        "pilot.log", PILOT_TIMEOUT_S + 40,
    )
    status = _existing_phase_status("pilot")
    return {"ran": True, "exit_code": rc, "elapsed_s": round(elapsed, 3),
            "missing_before": missing, "phase_status": status,
            "stdout_tail": out.strip()[-800:]}


def run_rest_if_needed(verification: dict, pilot_gate: dict) -> dict:
    """Run run_calls.py rest only if pilot gate true, there are missing rest ids, and no refusal."""
    records, _info = core.load_raw_records(RAW_PATH)
    by_id, _dups = core.records_by_id(records)
    rest_ids = [cid for cid in verification["planned_call_ids"] if cid not in verification["pilot_call_ids"]]
    missing = _missing_ids(rest_ids, by_id)
    prior = _existing_phase_status("rest")
    if not pilot_gate.get("gate"):
        return {"ran": False, "skipped": "pilot_gate_false_stop_after_pilot", "missing_ids": missing}
    if prior and prior.get("refused") is True and prior.get("exit_code") == 3:
        return {"ran": False, "skipped": "prior_rest_refusal_recorded", "prior": prior}
    if not missing:
        return {"ran": False, "skipped": "all_rest_ids_have_records", "missing_ids": [],
                "existing_phase_status": prior}
    if len(records) >= 60:
        return {"ran": False, "skipped": "raw_record_cap_reached", "missing_ids": missing}
    rc, out, err, elapsed = run_step(
        ["timeout", str(REST_TIMEOUT_S), sys.executable, str(BASE / "run_calls.py"), "rest"],
        "rest.log", REST_TIMEOUT_S + 40,
    )
    status = _existing_phase_status("rest")
    return {"ran": True, "exit_code": rc, "elapsed_s": round(elapsed, 3),
            "missing_before": missing, "phase_status": status,
            "stdout_tail": out.strip()[-800:]}


# --------------------------------------------------------- analysis stages

def stage_analyze() -> tuple[int, str, str]:
    rc, out, err, elapsed = run_step([sys.executable, str(BASE / "analyze.py")],
                                     "analyze.log", 300)
    return rc, out, err, elapsed


def stage_verify() -> tuple[int, str, str, dict]:
    rc, out, err, elapsed = run_step([sys.executable, str(BASE / "verify_outputs.py")],
                                     "verify.log", 300)
    report = {}
    if CHECKS_PATH.exists():
        try:
            report = json.loads(CHECKS_PATH.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            report = {}
    report["exit_code"] = rc
    report["elapsed_s"] = round(elapsed, 3)
    return rc, out, err, report


# ------------------------------------------------------------ checks summary

def find_named_test(results_verdict: dict, name: str) -> dict | None:
    for t in results_verdict.get("tests") or []:
        if t.get("name") == name:
            return t
    return None


def build_checks(results: dict, dataset_check: dict, selftest_report: dict,
                 preflight: dict, pilot_gate: dict, verify_report: dict,
                 raw_records: list[dict], by_id: dict, planned_ids: list[str]) -> list[dict]:
    checks = []

    def add(name, value, limit, verdict, note=""):
        checks.append({"name": name, "value": value, "limit": limit,
                       "verdict": verdict, "note": note})

    ds_ok = dataset_check.get("passed")
    ds_checks_passed = sum(1 for c in dataset_check.get("checks") or [] if c.get("passed"))
    add("dataset_invariants",
        {"passed": ds_ok, "checks_passed": ds_checks_passed,
         "checks_total": len(dataset_check.get("checks") or []),
         "n_examples": len(dataset_check.get("row_ids") or []),
         "gold_strata": next((c.get("value") for c in (dataset_check.get("checks") or [])
                              if c.get("name") == "gold_strata_counts"), None),
         "max_prompt_bytes": dataset_check.get("max_prompt_bytes"),
         "table_sha256": dataset_check.get("table_sha256_recomputed")},
        "all STEP 1 invariants pass (30 rows, 15/15 strata, byte-identical prompt copies, max bytes <=1263, table sha 50b55c9...)",
        "pass" if ds_ok else "fail",
        "; ".join(dataset_check.get("errors") or []))

    st_ok = selftest_report.get("all_passed") is True and selftest_report.get("failed_count") == 0
    add("offline_selftest_contract_tests",
        {"total": selftest_report.get("total"),
         "passed": selftest_report.get("passed_count"),
         "failed": selftest_report.get("failed_count"),
         "exit_code": selftest_report.get("exit_code")},
        "all offline contract tests pass before any paid call",
        "pass" if st_ok else "fail",
        "; ".join(t.get("detail", "") for t in selftest_report.get("tests") or [] if not t.get("passed")))

    pf_ok = preflight.get("passed") is True
    add("free_budget_preflight",
        {"remaining_usd": preflight.get("remaining_usd"),
         "spent_usd": preflight.get("spent_usd"),
         "limit_usd": preflight.get("limit_usd"),
         "env_base_url_set": preflight.get("env_openrouter_base_url_set"),
         "env_api_key_set": preflight.get("env_openrouter_api_key_set"),
         "budget_exit_code": preflight.get("budget_exit_code")},
        "env present and remaining budget >= {:.2f} USD".format(PREFLIGHT_MIN_REMAINING_USD),
        "pass" if pf_ok else "fail",
        preflight.get("message", ""))

    pg = pilot_gate.get("gate")
    failed_ids = {cid: rs for cid, rs in (pilot_gate.get("reasons") or {}).items() if rs}
    add("pilot_gate",
        {"gate": pg, "paid_records_for_pilot_ids": pilot_gate.get("paid_calls_made_in_pilot_records"),
         "failed_ids": failed_ids, "decision": pilot_gate.get("decision")},
        "all 8 pilot records exist, ok True, readable top_logprobs and provider Parasail",
        "pass" if pg is True else "fail",
        "gate false stops the main phase after at most 8 paid calls" if pg is not True else "proceeded to main batch")

    pilot_ids = {cid for cid in planned_ids if cid.endswith("a") and int(cid[:-1]) in []}  # unused guard
    pilot_set = set(results.get("inputs", {}).get("pilot_call_ids") or [])
    rest_present = [cid for cid in (by_id.keys() if isinstance(by_id, dict) else []) if cid not in pilot_set]
    stop_rule_ok = (pg is True) or (len(rest_present) == 0)
    add("pilot_gate_stop_rule",
        {"rest_records_present": len(rest_present), "pilot_gate": pg},
        "no record outside the pilot ids when pilot gate is false (<=8 paid calls before stop)",
        "pass" if stop_rule_ok else "fail",
        "rule enforced by orchestrator and run_calls.py rest gate")

    raw_n = len(raw_records)
    unique_ids = set(by_id.keys()) if isinstance(by_id, dict) else set()
    unexpected = sorted([rid for rid in unique_ids if rid not in set(planned_ids)])
    duplicates = raw_n - len(unique_ids)
    add("paid_call_cap_and_one_record_per_id",
        {"raw_records": raw_n, "unique_ids": len(unique_ids),
         "planned_ids": len(planned_ids), "duplicates": duplicates,
         "unexpected_ids": unexpected},
        "records <= 60, one record per call id, all ids within the 60 planned call ids",
        "pass" if raw_n <= 60 and duplicates == 0 and not unexpected else "fail",
        "missing planned ids: {}".format(results.get("calls", {}).get("missing_ids")))

    ow = results.get("calls", {}).get("ok_true_without_readable_top_logprobs") or {}
    add("successful_calls_all_have_top_logprobs",
        {"count": ow.get("count"), "call_ids": ow.get("call_ids")},
        "0 ok True records lacking a readable top_logprobs list",
        "pass" if ow.get("count") == 0 else "fail",
        "trigger 'top_logprobs_absent_in_some_successful_calls' for cannot tell" if ow.get("count") else "")

    pin_holds = results.get("calls", {}).get("provider_pin_holds")
    add("provider_field_recorded_and_pin_holds",
        {"provider_raw_values": results.get("calls", {}).get("provider_raw_values"),
         "provider_value_counts": results.get("calls", {}).get("provider_value_counts"),
         "provider_field_present_count": results.get("calls", {}).get("provider_field_present_count"),
         "ok_true_count": results.get("calls", {}).get("ok_true_count"),
         "provider_pin_holds": pin_holds},
        "provider field present and Parasail on every ok True record",
        "pass" if pin_holds is True else "fail",
        "raw provider values reported per call in OUT.jsonl and pilot_gate.json")

    audit = results.get("audit", {})
    audit_ver_errs = [c for c in (verify_report.get("checks") or [])
                      if c.get("name") == "out_audit_flags_consistent" and not c.get("passed")]
    add("listed_mass_audit_rule_applied",
        {"readable_calls": audit.get("readable_count"),
         "audit_pass": audit.get("audit_pass_count"),
         "audit_fail": audit.get("audit_fail_count"),
         "fail_reason_counts": audit.get("fail_reason_counts"),
         "T_above_0.01_call_ids": audit.get("T_above_threshold_call_ids"),
         "T_min": audit.get("T_distribution", {}).get("min"),
         "T_max": audit.get("T_distribution", {}).get("max"),
         "top_logprobs_count_distribution": audit.get("top_logprobs_count_distribution")},
        "audit passes iff readable, clean listed entries, both declared classes present and T <= 0.01 (>= -1e-9); failures recorded per call",
        "pass" if not audit_ver_errs else "fail",
        "audit-failing calls have residual r = null; y and n still enter Yes/No frequency tests")

    usable = results.get("usable_audited", {})
    add("usable_audited_items_floor",
        {"n_items": usable.get("n_items"), "item_ids": usable.get("item_ids"),
         "excluded_count": len(usable.get("excluded_items") or [])},
        "at least 24 usable audited items (both calls readable and audit pass)",
        "pass" if usable.get("n_items", 0) >= core.MIN_USABLE_ITEMS else "fail",
        "excluded item reasons in usable_audited.excluded_items")

    cf = results.get("class_frequency", {})
    missing_any = cf.get("readable_calls_with_any_missing")
    add("missing_class_limit",
        {"readable_calls_with_any_missing": missing_any,
         "missing_yes_calls": cf.get("missing_yes_calls"),
         "missing_no_calls": cf.get("missing_no_calls")},
        "at most 10 readable calls with a missing Yes or No class",
        "pass" if missing_any is not None and missing_any <= core.MAX_MISSING_CLASS_CALLS else "fail",
        "absent class is null, never zero")

    verdict = results.get("verdict") or {}
    scored_names = ["yes_marginal", "no_marginal", "invalid_audit_pass", "offlabel_gap", "complement"]
    for name in scored_names:
        t = find_named_test(verdict, name)
        if t is None:
            add("scored_test_" + name, None, "|z| <= 2 or degenerate zero-spread equality",
                "fail", "scored test missing")
            continue
        value = {"observed": t.get("observed"), "expected": t.get("expected"),
                 "sd": t.get("sd"), "z": t.get("z"), "abs_z": t.get("abs_z"),
                 "status": t.get("status"), "departure_kind": t.get("departure_kind")}
        if t.get("status") == "departure":
            verdict_s = "fail"
        else:
            verdict_s = "pass"
        add("scored_test_" + name, value,
            "SD > 1e-12: |z| <= 2; SD <= 1e-12: |observed-expected| <= 1e-7 (degenerate_no_test)",
            verdict_s,
            "departure recorded; verdict follows precedence cannot tell > contradicted > no difference > consistent")

    sec = results.get("secondary_flip_check") or {}
    sec_ok = sec.get("verdict") in ("consistent", "no test")
    add("secondary_flip_check_K_vs_S_g",
        {"K": sec.get("K"), "S_g": sec.get("S_g"), "SD_g": sec.get("SD_g"),
         "z_g": sec.get("z_g"), "verdict": sec.get("verdict")},
        "K vs S_g within 2 SD or degenerate equality (not used for verdict precedence)",
        "pass" if sec_ok else "fail",
        "if departed while verdict consistent, verdict_notes records it explicitly")

    decisive_ok = True
    if verdict.get("value") != "contradicted" and (
        verdict.get("decisive_Eoff_far_from_positive_D") or verdict.get("decisive_invalid_far_below_sum_r")
    ):
        decisive_ok = False
    add("decisive_contradiction_flags",
        {"value": verdict.get("value"),
         "decisive_Eoff_far_from_positive_D": verdict.get("decisive_Eoff_far_from_positive_D"),
         "decisive_invalid_far_below_sum_r": verdict.get("decisive_invalid_far_below_sum_r")},
        "flags only true under a contradicted verdict",
        "pass" if decisive_ok else "fail",
        "decisive offlabel gap requires D > 1e-6 and offlabel_gap departure; decisive invalid requires C_I_A < sum r with sum r > 1e-6")

    pair = results.get("pair_level", {})
    identity_ok = pair.get("identity_checks", {}).get("E_off_equals_C_comp_minus_K") is True
    residual = pair.get("identity_checks", {}).get("max_abs_residual_g_c_minus_g_minus_d")
    add("pair_identity_E_off_eq_C_comp_minus_K",
        {"E_off": pair.get("E_off"), "C_comp": pair.get("C_comp"), "K": pair.get("K"),
         "identity_ok": identity_ok, "max_abs_residual_g_c_minus_g_minus_d": residual},
        "E_off == C_comp - K and |(g^c - g) - d| <= 1e-8 for every usable item",
        "pass" if identity_ok and residual is not None and residual <= 1e-8 else "fail",
        "")

    cost = results.get("cost", {})
    recorded = float(cost.get("recorded_cost_usd") or 0.0)
    estimated = float(cost.get("estimated_cost_usd") or 0.0)
    bound = float(cost.get("conservative_worst_case_bound_60_calls_usd") or 0.0)
    add("spend_recorded_usd", recorded, "recorded response cost < 0.10 USD",
        "pass" if recorded < core.COST_CAP_USD else "fail",
        "under_0.10_usd={}".format(cost.get("recorded_under_cap")))
    add("spend_estimated_usd", estimated, "token-based conservative estimate < 0.10 USD",
        "pass" if estimated < core.COST_CAP_USD else "fail",
        "under_0.10_usd={}".format(cost.get("estimated_under_cap")))
    add("spend_conservative_worst_case_bound",
        {"conservative_worst_case_bound_60_calls_usd": bound,
         "basis": cost.get("conservative_bound_basis")},
        "bound 60 calls at max prompt bytes + 16 output tokens < 0.10 USD",
        "pass" if bound < core.COST_CAP_USD else "fail",
        "prompt bytes used as token upper bound at $0.0300/M each side")

    conv_ok = verify_report.get("overall_pass") is True and verify_report.get("exit_code") == 0
    add("output_verifier_checks_report",
        {"overall_pass": verify_report.get("overall_pass"),
         "passed_count": verify_report.get("passed_count"),
         "failed_count": verify_report.get("failed_count"),
         "n_checks": verify_report.get("n_checks")},
        "all verify_outputs.py checks pass (masses within 1e-9, z/verdict recompute, costs, provider, raw integrity)",
        "pass" if conv_ok else "fail",
        "; ".join(c.get("detail", "") for c in verify_report.get("checks") or [] if not c.get("passed")))

    add("verdict_category_and_precedence",
        {"verdict": verdict.get("value"), "reasons": verdict.get("reasons"),
         "precedence": verdict.get("precedence"),
         "structural_checks": verdict.get("structural_checks")},
        "verdict in {consistent, contradicted, no difference, cannot tell}, precedence cannot tell > contradicted > no difference > consistent",
        "pass" if verdict.get("value") in ("consistent", "contradicted", "no difference", "cannot tell")
        and verify_report.get("overall_pass") else "fail",
        "category matches recomputed rule in checks_report")

    add("sample_frozen_30_items",
        {"item_ids": results.get("inputs", {}).get("item_ids"),
         "gold_yes_selected": results.get("inputs", {}).get("gold_yes_selected"),
         "gold_no_selected": results.get("inputs", {}).get("gold_no_selected"),
         "pilot_item_ids": results.get("inputs", {}).get("pilot_item_ids")},
        "exactly the 30 staged BoolQ validation rows (15 gold Yes / 15 gold No), no invented questions",
        "pass" if len(results.get("inputs", {}).get("item_ids") or []) == 30
        and results.get("inputs", {}).get("gold_yes_selected") == 15
        and results.get("inputs", {}).get("gold_no_selected") == 15 else "fail",
        "sample fingerprint recorded in metadata.sample_fingerprint")

    return checks


# --------------------------------------------------------- full output build

def fallback_summary(results: dict) -> str:
    v = results.get("verdict") or {}
    u = results.get("usable_audited") or {}
    pair = results.get("pair_level") or {}
    cf = results.get("class_frequency") or {}
    cost = results.get("cost") or {}
    aux = results.get("auxiliary") or {}
    return (
        "verdict={value}; usable_audited_items={u}; readable_calls={r}; audit_pass={ap}; audit_fail={af}; "
        "K={K}; S_g={sg}; C_comp={cc}; S_gc={sgc}; E_off={eo}; D={D}; same_label_twice_count={sl}; "
        "same_answer_text_twice_count={st}; recorded_cost_usd={rc}; estimated_cost_usd={ec}"
    ).format(
        value=v.get("value"), u=u.get("n_items"),
        r=results.get("audit", {}).get("readable_count"),
        ap=results.get("audit", {}).get("audit_pass_count"),
        af=results.get("audit", {}).get("audit_fail_count"),
        K=pair.get("K"), sg=pair.get("S_g"), cc=pair.get("C_comp"), sgc=pair.get("S_gc"),
        eo=pair.get("E_off"), D=pair.get("D"),
        sl=aux.get("same_label_twice_count"), st=aux.get("same_answer_text_twice_count"),
        rc=cost.get("recorded_cost_usd"), ec=cost.get("estimated_cost_usd"),
    )


def method_call_example(row: dict, slot: str) -> dict | None:
    """Return one prediction-bearing dataset example for an actual paid call.

    Only API-recorded calls become examples. The prediction fields are the
    realized first-token class and sampled token from that same call; no
    uncalled, simulated or invented response is emitted.
    """
    call = row.get("call_" + slot) or {}
    answer = row.get("answer_text_" + slot)
    if not row.get("called_" + slot) or not isinstance(answer, str):
        return None
    sampled_token = row.get("sampled_token_" + slot)
    sampled_class = row.get("sampled_class_" + slot)
    pred_token = sampled_token if isinstance(sampled_token, str) and sampled_token.strip() else "unreadable"
    pred_class = sampled_class if isinstance(sampled_class, str) and sampled_class.strip() else "unreadable"
    meta = {
        "metadata_item_id": str(row.get("item_id")),
        "metadata_row_index": row.get("row_index"),
        "metadata_question": row.get("question"),
        "metadata_passage": row.get("passage"),
        "metadata_gold_label": row.get("gold_label"),
        "metadata_gold_answer_bool": row.get("gold_answer_bool"),
        "metadata_prompt_sha256": row.get("prompt_sha256"),
        "metadata_prompt_bytes": row.get("prompt_bytes"),
        "metadata_call_id": call.get("call_id") or row.get("pair_call_id_" + slot),
        "metadata_call_slot": slot,
        "metadata_call_order": 0 if slot == "a" else 1,
        "metadata_pair_call_id_a": (row.get("call_a") or {}).get("call_id"),
        "metadata_pair_call_id_b": (row.get("call_b") or {}).get("call_id"),
        "metadata_called": row.get("called_" + slot),
        "metadata_answer_text": answer,
        "metadata_sampled_token": sampled_token,
        "metadata_sampled_class": sampled_class,
        "metadata_readable": call.get("readable"),
        "metadata_readable_reason": call.get("readable_reason"),
        "metadata_ok": call.get("ok"),
        "metadata_finish_reason": call.get("finish_reason"),
        "metadata_response_id": call.get("response_id"),
        "metadata_provider": row.get("provider_" + slot),
        "metadata_provider_is_parasail": call.get("provider_is_parasail"),
        "metadata_audit_pass": row.get("audit_pass_" + slot),
        "metadata_audit_fail_reasons": row.get("audit_fail_reasons_" + slot),
        "metadata_invalid_first_token": row.get("invalid_first_token_" + slot),
        "metadata_first_entry_is_sampled": call.get("first_entry_is_sampled"),
        "metadata_sampled_in_top_logprobs": call.get("sampled_in_top_logprobs"),
        "metadata_sampled_exp_logprob_match": call.get("sampled_exp_logprob_match"),
        "metadata_sampled_logprob": call.get("sampled_logprob"),
        "metadata_top_logprobs_count": call.get("top_logprobs_count"),
        "metadata_usage_prompt_tokens": call.get("usage_prompt_tokens"),
        "metadata_usage_completion_tokens": call.get("usage_completion_tokens"),
        "metadata_y": call.get("y"),
        "metadata_n": call.get("n"),
        "metadata_r": call.get("r"),
        "metadata_raw_r": call.get("raw_r"),
        "metadata_L": call.get("L"),
        "metadata_T": call.get("T"),
        "metadata_O": call.get("O"),
        "metadata_cost_usd": call.get("cost_usd"),
        "metadata_cost_estimate_usd": call.get("cost_estimate_usd"),
        "metadata_pair_outcome": row.get("pair_outcome"),
        "metadata_usable_audited_item": row.get("usable_audited_item"),
        "metadata_both_readable": row.get("both_readable"),
        "metadata_valid_pair": row.get("valid_pair"),
        "metadata_flip_flag": row.get("flip_flag"),
        "metadata_flip_flag_usable_audited": row.get("flip_flag_usable_audited"),
        "metadata_same_label_flag": row.get("same_label_flag"),
        "metadata_same_first_token_flag": row.get("same_first_token_flag"),
        "metadata_same_answer_text_flag": row.get("same_answer_text_flag"),
        "metadata_g": row.get("g"),
        "metadata_g_c": row.get("g_c"),
        "metadata_d": row.get("d"),
        "metadata_counts_into_K": row.get("counts_into_K"),
        "metadata_counts_into_Ccomp": row.get("counts_into_Ccomp"),
        "metadata_counts_into_Eoff": row.get("counts_into_Eoff"),
        "metadata_item_cost_usd": row.get("item_cost_usd"),
        "metadata_item_cost_estimate_usd": row.get("item_cost_estimate_usd"),
    }
    return {
        "input": row.get("prompt") if isinstance(row.get("prompt"), str) else "",
        "output": answer,
        "predict_first_token_class": pred_class,
        "predict_sampled_token": pred_token,
        **meta,
    }


def build_full_output(results: dict, out_rows: list[dict], dataset_examples: list[dict],
                      checks: list[dict], pilot_gate: dict, phase_summary: dict,
                      prose: dict | None, preflight: dict) -> dict:
    item_ids = [str(r.get("item_id")) for r in out_rows]
    fingerprint = core.sample_fingerprint(item_ids)
    fingerprint_lex = core.sample_fingerprint_lexicographic(item_ids)

    if prose and isinstance(prose.get("summary"), str) and prose["summary"].strip():
        summary = prose["summary"].strip()
        summary_source = "writer_subagent_prose_json"
    else:
        summary = fallback_summary(results)
        summary_source = "programmatic_fallback"

    limitations_text = []
    if prose and isinstance(prose.get("limitations_text"), list):
        limitations_text = [str(x) for x in prose["limitations_text"] if str(x).strip()]

    deviations = []
    deviations.append(
        "full_method_out.json wrapper fields (artifact, question, verdict, results, out_jsonl, raw_calls_jsonl) are carried under metadata, because the exp_gen_sol_out schema allows only metadata and datasets at top level and restricts example keys to input/output/metadata_*/predict_*."
    )
    deviations.append(
        "STEP 1's literal metadata_item_id == str(metadata_row_index) is evaluated as canonical decimal-string equality because the staged artifact stores metadata_item_id as an integer."
    )
    if not pilot_gate.get("gate"):
        deviations.append(
            "pilot gate did not hold: main phase stopped; remaining items carry null answers/costs and the verdict follows the fixed cannot-tell rules."
        )
    phase_pilot = phase_summary.get("pilot") or {}
    if phase_pilot.get("ran") and phase_pilot.get("exit_code") not in (0, None):
        deviations.append("pilot phase exited with code {}; partial records are retained and analysis covers what exists.".format(phase_pilot.get("exit_code")))
    phase_rest = phase_summary.get("rest") or {}
    if phase_rest.get("ran") and phase_rest.get("exit_code") not in (0, None):
        deviations.append("rest phase exited with code {}; partial records are retained and no recorded id is resent.".format(phase_rest.get("exit_code")))
    if not prose or summary_source != "writer_subagent_prose_json":
        deviations.append("metadata.summary was produced by the programmatic fallback because prose.json was unavailable at this run.")
    if results.get("verdict", {}).get("value") == "cannot tell":
        deviations.append("verdict is cannot tell; scored tests may be recorded but do not override the structural precedence.")
    deviations.append(
        "calibration-of-correctness measures (Brier/AUC/ECE/accuracy/calibration curves) are not computed because the predicted outcome is two-call disagreement, not answer correctness; gold labels only stratify the draw."
    )
    deviations.append(
        "full_method_out.json dataset examples are one row per actual paid call (60 here), not one row per question pair: input is the byte-identical prompt, output is that call's API-recorded completion text, and predict_first_token_class plus predict_sampled_token report the realized first-token class and token from that call. All 30 question pairs remain one row each in OUT.jsonl and their full metrics remain verbatim in metadata.results. No paid call, question, answer or prediction was added or simulated; call-level examples are formed only from records already saved."
    )

    filled_examples = []
    for row in out_rows:
        for slot in ("a", "b"):
            example = method_call_example(row, slot)
            if example is not None:
                filled_examples.append(example)

    verdict_block = results.get("verdict") or {}
    metadata = {
        "artifact": "gen_art_experiment_2",
        "artifact_type": "experiment",
        "title": results.get("protocol", {}).get("hypothesis_title") or "Do stray tokens explain disagreements between repeated answers?",
        "question": results.get("protocol", {}).get("question"),
        "verdict": verdict_block.get("value"),
        "verdict_reasons": verdict_block.get("reasons"),
        "results": results,
        "out_jsonl": "OUT.jsonl",
        "raw_calls_jsonl": "raw_calls.jsonl",
        "calibration_results_json": "calibration_results.json",
        "pilot_gate_json": "pilot_gate.json",
        "dataset_check_json": "dataset_check.json",
        "selftest_report_json": "selftest_report.json",
        "checks_report_json": "checks_report.json",
        "preflight_json": "preflight.json",
        "summary": summary,
        "summary_source": summary_source,
        "limitations_text": limitations_text,
        "checks": checks,
        "deviations": deviations,
        "sample_fingerprint": fingerprint,
        "sample_fingerprint_definition": "SHA-256 hex digest of UTF-8 text formed by sorting the 30 frozen decimal item ids in natural numeric order and joining them with newline characters (no trailing newline).",
        "sample_fingerprint_lexicographic": fingerprint_lex,
        "sample_fingerprint_lexicographic_definition": "Same digest over lexicographically sorted id strings (alternative reading of sorted).",
        "upload_ignore_regexes": [
            "(^|/)scratch/",
            "(^|/)__pycache__/",
            "(^|/)\\.venv/",
            "^\\.repl_agent\\.ptylog$",
            "^\\.aii_claude_session\\.json$",
        ],
        "reproducibility_json": "reproducibility.json",
        "pilot_gate": pilot_gate,
        "phases": phase_summary,
        "generated_at_utc": utc_now(),
        "budget_preflight": preflight,
        "protocol_snapshot": {
            "model": core.MODEL,
            "provider_pin": core.PARASAIL_PIN,
            "max_tokens": core.MAX_OUT,
            "temperature": 1.0,
            "top_p": 1.0,
            "logprobs": True,
            "top_logprobs": core.TOPN,
            "tail_threshold": core.T_THRESHOLD,
            "max_paid_calls": 60,
            "pilot_calls": 8,
            "rest_calls": 52,
            "cost_cap_usd": core.COST_CAP_USD,
            "min_usable_audited_items": core.MIN_USABLE_ITEMS,
            "max_missing_class_readable_calls": core.MAX_MISSING_CLASS_CALLS,
            "z_limit": core.Z_LIMIT,
        },
    }
    return {
        "metadata": metadata,
        "datasets": [
            {
                "dataset": "google/boolq",
                "examples": filled_examples,
            }
        ],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run full flip-law experiment pipeline.")
    parser.add_argument("--skip-calls", action="store_true",
                        help="skip paid phases (offline analysis of existing raw_calls.jsonl only)")
    args = parser.parse_args(argv)

    LOGS_DIR.mkdir(exist_ok=True)
    started = utc_now()

    dataset_check = stage_dataset()
    if not dataset_check.get("passed"):
        print("dataset verification FAILED:", dataset_check.get("errors"))
        return 1

    selftest_report = stage_selftest()
    offline_ok = selftest_report.get("all_passed") is True and selftest_report.get("failed_count") == 0
    preflight = stage_preflight()
    preflight_ok = preflight.get("passed") is True

    verification = dataset_check
    planned_ids = verification["planned_call_ids"]
    pilot_ids = verification["pilot_call_ids"]
    yes_ids = verification["yes_ids"]
    no_ids = verification["no_ids"]

    phase_summary = {"pilot": None, "rest": None}

    if args.skip_calls or not offline_ok or not preflight_ok:
        reason = "skip_calls_flag" if args.skip_calls else (
            "offline_selftest_not_passed" if not offline_ok else "budget_preflight_not_passed")
        print("paid phases skipped:", reason)
        phase_summary["pilot"] = {"ran": False, "skipped": reason}
        phase_summary["rest"] = {"ran": False, "skipped": reason}
    else:
        phase_summary["pilot"] = run_pilot_if_needed(verification)
        records, _info = core.load_raw_records(RAW_PATH)
        by_id_after_pilot, _dups = core.records_by_id(records)
        pilot_gate = core.compute_pilot_gate(by_id_after_pilot, pilot_ids, yes_ids, no_ids)
        # keep pilot_gate.json consistent with records regardless of subprocess completion
        stored_gate = None
        if PILOT_GATE_PATH.exists():
            try:
                stored_gate = json.loads(PILOT_GATE_PATH.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                stored_gate = None
        if not isinstance(stored_gate, dict) or stored_gate.get("gate") != pilot_gate.get("gate"):
            payload = {**pilot_gate, "computed_at": utc_now(),
                       "paid_records_for_pilot_ids": len([cid for cid in pilot_ids if cid in by_id_after_pilot])}
            core.write_json(PILOT_GATE_PATH, payload)
        phase_summary["rest"] = run_rest_if_needed(verification, pilot_gate)

    # pilot gate final view from records (authoritative)
    records, raw_info = core.load_raw_records(RAW_PATH)
    by_id, dups = core.records_by_id(records)
    pilot_gate = core.compute_pilot_gate(by_id, pilot_ids, yes_ids, no_ids)
    stored_gate = None
    if PILOT_GATE_PATH.exists():
        try:
            stored_gate = json.loads(PILOT_GATE_PATH.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            stored_gate = None
    if not isinstance(stored_gate, dict) or stored_gate.get("gate") != pilot_gate.get("gate"):
        core.write_json(PILOT_GATE_PATH, {**pilot_gate, "computed_at": utc_now(),
                                          "paid_records_for_pilot_ids": len([cid for cid in pilot_ids if cid in by_id])})

    rc_an, out_an, err_an, el_an = stage_analyze()
    if rc_an != 0:
        print("analyze.py FAILED rc", rc_an)
        print(err_an[-1500:])
        return rc_an if rc_an else 1

    rc_ver, out_ver, err_ver, verify_report = stage_verify()
    got_pass = verify_report.get("overall_pass") is True and rc_ver == 0

    results = json.loads(CAL_PATH.read_text(encoding="utf-8"))
    out_rows = []
    for line in OUT_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out_rows.append(json.loads(line))
    examples = core.load_dataset()["datasets"][0]["examples"]

    checks = build_checks(results, dataset_check, selftest_report, preflight, pilot_gate,
                          verify_report, records, by_id, planned_ids)

    prose = None
    if PROSE_PATH.exists():
        try:
            prose = json.loads(PROSE_PATH.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            prose = None

    full_output = build_full_output(results, out_rows, examples, checks, pilot_gate,
                                    phase_summary, prose, preflight)
    core.write_json(FULL_OUT_PATH, full_output)

    print(json.dumps({
        "verdict": results.get("verdict", {}).get("value"),
        "usable_audited_items": results.get("usable_audited", {}).get("n_items"),
        "records": len(records),
        "ok_true": results.get("calls", {}).get("ok_true_count"),
        "ok_false": results.get("calls", {}).get("ok_false_count"),
        "recorded_cost_usd": results.get("cost", {}).get("recorded_cost_usd"),
        "estimated_cost_usd": results.get("cost", {}).get("estimated_cost_usd"),
        "same_label_twice_count": results.get("auxiliary", {}).get("same_label_twice_count"),
        "verify_overall_pass": got_pass,
        "verify_failed_count": verify_report.get("failed_count"),
        "full_method_out_written": FULL_OUT_PATH.name,
        "checks_count": len(checks),
        "summary_source": full_output["metadata"]["summary_source"],
    }, ensure_ascii=False))
    print("started", started, "finished", utc_now())
    if not got_pass:
        for c in checks:
            if c.get("verdict") == "fail":
                print("CHECK FAIL:", c["name"], "::", c.get("note"))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
