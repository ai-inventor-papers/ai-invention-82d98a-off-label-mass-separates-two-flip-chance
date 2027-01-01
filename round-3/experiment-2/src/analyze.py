#!/usr/bin/env python3
"""Analysis of paired first-token logprob calls.

Writes:
  OUT.jsonl            one JSON object per dataset item (30 lines, dataset order)
  calibration_results.json  protocol, inputs, calls, audit, frequency counts, pair-level
                            comparison of the off-label-aware gap D and the exhaustive-binary
                            complement S_gc against observed counts, verdict.
Reads raw_calls.jsonl (never edits it) and the staged full_data_out.json.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import core  # noqa: E402

OUT_PATH = BASE / "OUT.jsonl"
CAL_PATH = BASE / "calibration_results.json"
RAW_PATH = BASE / "raw_calls.jsonl"
PILOT_GATE_PATH = BASE / "pilot_gate.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def stat_block(obs: float, exp: float, sd: float, diff_name_suffix: str = "diff") -> dict:
    delta = obs - exp
    z = (delta / sd) if sd > 0.0 else None
    abs_z = abs(z) if z is not None else None
    return {
        "observed": obs,
        "expected": exp,
        "sd": sd,
        diff_name_suffix: delta,
        "z": z,
        "abs_z": abs_z,
        "test_exists": sd > core.ZERO_EPS,
    }


def write_out_jsonl(out_rows: list[dict]) -> None:
    with OUT_PATH.open("w", encoding="utf-8") as handle:
        for row in out_rows:
            handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush()


def load_analysis_inputs():
    verification = core.verify_dataset()
    if not verification.get("passed"):
        raise ValueError("dataset verification failed: " + "; ".join(verification.get("errors", [])))
    data = core.load_dataset()
    examples = data["datasets"][0]["examples"]
    metadata = data.get("metadata") or {}

    records, raw_info = core.load_raw_records(RAW_PATH)
    by_id, duplicate_ids = core.records_by_id(records)
    if duplicate_ids:
        raise ValueError("raw_calls.jsonl has duplicate ids: {}".format(sorted(set(duplicate_ids))))
    planned_ids = verification["planned_call_ids"]
    unexpected = sorted([rid for rid in by_id if rid not in planned_ids])
    if unexpected:
        raise ValueError("raw_calls.jsonl has ids outside the planned set: {}".format(unexpected))
    return verification, examples, metadata, records, raw_info, by_id


def planned_call_ids_ordered(examples: list[dict]) -> list[str]:
    ids = []
    for ex in examples:
        ids.append(str(ex["metadata_call_id_a"]))
        ids.append(str(ex["metadata_call_id_b"]))
    return ids


def calls_from_out(out_rows: list[dict], planned_ids: list[str]) -> list[dict]:
    """All called records in planned call-id order (uncalled ids omitted)."""
    lookup = {}
    for row in out_rows:
        lookup[row["call_a"]["call_id"]] = row["call_a"]
        lookup[row["call_b"]["call_id"]] = row["call_b"]
    return [lookup[cid] for cid in planned_ids if lookup[cid].get("called") is True]


def compute_class_frequency(readable_calls: list[dict]) -> dict:
    """Marginal Yes/No frequency vs listed class-mass sums (readable calls)."""
    def marginal(class_name: str, mass_key: str):
        subset = [c for c in readable_calls if c.get(mass_key) is not None]
        n_calls = len(subset)
        obs = sum(1 for c in subset if c.get("sampled_class") == class_name)
        exp = sum(float(c[mass_key]) for c in subset)
        sd = core.sd_poisson([float(c[mass_key]) for c in subset])
        delta = obs - exp
        z = (delta / sd) if sd > 0.0 else None
        return {
            "n_calls": n_calls,
            "C_" + class_name[0]: obs,
            "E_" + class_name[0]: exp,
            "SD_" + class_name[0]: sd,
            "diff_" + class_name[0]: delta,
            "z_" + class_name[0]: z,
            "test_exists": sd > core.ZERO_EPS,
        }

    yes_block = marginal("Yes", "y")
    no_block = marginal("No", "n")
    missing_yes = sum(1 for c in readable_calls if c.get("y") is None)
    missing_no = sum(1 for c in readable_calls if c.get("n") is None)
    missing_any = sum(1 for c in readable_calls if c.get("y") is None or c.get("n") is None)
    return {
        "Yes": yes_block,
        "No": no_block,
        "missing_yes_calls": missing_yes,
        "missing_no_calls": missing_no,
        "readable_calls_with_any_missing": missing_any,
    }


def compute_invalid_token_counts(readable_calls: list[dict]) -> dict:
    audit_pass_calls = [c for c in readable_calls if c.get("audit_pass") is True]
    audit_fail_calls = [c for c in readable_calls if c.get("audit_pass") is False]

    inv_ap = [c for c in audit_pass_calls if c.get("sampled_class") == "invalid"]
    rs_ap = [float(c["r"]) for c in audit_pass_calls if c.get("r") is not None]
    n_calls_ap = len(audit_pass_calls)
    c_i_a = len(inv_ap)
    e_i_a = sum(rs_ap)
    sd_i_a = core.sd_poisson(rs_ap)
    diff = c_i_a - e_i_a
    z_ia = (diff / sd_i_a) if sd_i_a > 0.0 else None

    inv_af = [c for c in audit_fail_calls if c.get("sampled_class") == "invalid"]

    return {
        "audit_pass": {
            "n_calls": n_calls_ap,
            "C_I_A": c_i_a,
            "E_I_A": e_i_a,
            "SD_I_A": sd_i_a,
            "diff_I_A": diff,
            "z_I_A": z_ia,
            "test_exists": sd_i_a > core.ZERO_EPS,
            "sampled_invalid_tokens": [
                {"call_id": c["call_id"], "sampled_token": c.get("sampled_token")}
                for c in inv_ap
            ],
            "sampled_invalid_call_ids": [c["call_id"] for c in inv_ap],
        },
        "audit_fail": {
            "n_calls": len(audit_fail_calls),
            "C_I_F": len(inv_af),
            "sampled_invalid_tokens": [
                {"call_id": c["call_id"], "sampled_token": c.get("sampled_token")}
                for c in inv_af
            ],
            "sampled_invalid_call_ids": [c["call_id"] for c in inv_af],
            "call_ids": [c["call_id"] for c in inv_af],
            "not_compared": True,
            "note": "Invalid sampled tokens on audit-failing calls are reported separately and not compared with accepted residual mass.",
        },
    }


def compute_audit_block(readable_calls: list[dict]) -> dict:
    fail_reason_counts: dict[str, int] = {}
    fail_by_call = []
    for c in readable_calls:
        reasons = c.get("audit_fail_reasons") or []
        for reason in reasons:
            fail_reason_counts[reason] = fail_reason_counts.get(reason, 0) + 1
        if reasons:
            fail_by_call.append({"call_id": c["call_id"], "reasons": list(reasons)})

    counts_dist: dict[str, int] = {}
    for c in readable_calls:
        count = c.get("top_logprobs_count")
        key = str(count)
        counts_dist[key] = counts_dist.get(key, 0) + 1

    L_vals = [float(c["L"]) for c in readable_calls if c.get("L") is not None]
    T_vals = [float(c["T"]) for c in readable_calls if c.get("T") is not None]
    y_vals = [float(c["y"]) for c in readable_calls if c.get("y") is not None]
    n_vals = [float(c["n"]) for c in readable_calls if c.get("n") is not None]
    r_vals = [float(c["r"]) for c in readable_calls if c.get("r") is not None]

    def dist_stats(vals: list[float]) -> dict:
        if not vals:
            return {"n": 0, "min": None, "max": None, "mean": None}
        return {"n": len(vals), "min": min(vals), "max": max(vals), "mean": sum(vals) / len(vals)}

    sentinel_calls = [c["call_id"] for c in readable_calls if (c.get("sentinel_entry_count") or 0) > 0]
    dup_token_calls = [c["call_id"] for c in readable_calls if (c.get("duplicate_listed_tokens") or 0) > 0]
    above_zero_calls = [c["call_id"] for c in readable_calls if (c.get("above_zero_logprob_count") or 0) > 0]
    malformed_calls = [
        c["call_id"] for c in readable_calls
        if "malformed_logprob_or_token_entry" in (c.get("audit_fail_reasons") or [])
    ]

    return {
        "readable_count": len(readable_calls),
        "audit_pass_count": sum(1 for c in readable_calls if c.get("audit_pass") is True),
        "audit_fail_count": sum(1 for c in readable_calls if c.get("audit_pass") is False),
        "audit_pass_call_ids": [c["call_id"] for c in readable_calls if c.get("audit_pass") is True],
        "audit_fail_call_ids": fail_by_call and [x["call_id"] for x in fail_by_call],
        "fail_reason_counts": dict(sorted(fail_reason_counts.items())),
        "audit_fail_reasons_by_call": fail_by_call,
        "top_logprobs_count_distribution": dict(sorted(counts_dist.items(), key=lambda kv: int(kv[0]))),
        "calls_with_fewer_than_20_entries": sum(1 for c in readable_calls if (c.get("top_logprobs_count") or 0) < core.TOPN),
        "calls_with_more_than_20_entries": sum(1 for c in readable_calls if (c.get("top_logprobs_count") or 0) > core.TOPN),
        "L_distribution": dist_stats(L_vals),
        "T_distribution": dist_stats(T_vals),
        "y_distribution": dist_stats(y_vals),
        "n_distribution": dist_stats(n_vals),
        "accepted_r_distribution": dist_stats(r_vals),
        "listed_mass_tail_threshold": core.T_THRESHOLD,
        "listed_mass_exceeds_one_min_T": core.T_MIN,
        "class_presence_counts": {
            "readable_calls_with_yes_present": sum(1 for c in readable_calls if c.get("y") is not None),
            "readable_calls_with_no_present": sum(1 for c in readable_calls if c.get("n") is not None),
            "readable_calls_missing_yes": sum(1 for c in readable_calls if c.get("y") is None),
            "readable_calls_missing_no": sum(1 for c in readable_calls if c.get("n") is None),
        },
        "sentinel_entries_total": sum(int(c.get("sentinel_entry_count") or 0) for c in readable_calls),
        "calls_with_sentinel_entries": sentinel_calls,
        "duplicate_listed_token_calls": dup_token_calls,
        "duplicate_exact_entries_total": sum(int(c.get("duplicate_exact_entries") or 0) for c in readable_calls),
        "above_zero_logprob_calls": above_zero_calls,
        "malformed_entry_calls": malformed_calls,
        "first_entry_is_sampled_count": sum(1 for c in readable_calls if c.get("first_entry_is_sampled") is True),
        "T_above_threshold_call_ids": [
            c["call_id"] for c in readable_calls
            if c.get("T") is not None and float(c["T"]) > core.T_THRESHOLD + 1e-12
        ],
        "T_below_min_call_ids": [
            c["call_id"] for c in readable_calls
            if c.get("T") is not None and float(c["T"]) < core.T_MIN
        ],
    }


def compute_integrity_block(readable_calls: list[dict]) -> dict:
    in_list_failures = [c for c in readable_calls if c.get("sampled_in_top_logprobs") is False]
    exp_failures = [c for c in readable_calls if c.get("sampled_exp_logprob_match") is False]
    mismatches = []
    for c in readable_calls:
        for d in c.get("tokenizer_identity_mismatches") or []:
            mismatches.append({"call_id": c["call_id"], **d})

    return {
        "sampled_token_in_list_failures": {
            "count": len(in_list_failures),
            "call_ids": [c["call_id"] for c in in_list_failures],
            "sampled_tokens": [c.get("sampled_token") for c in in_list_failures],
            "note": "diagnostic only; not an audit-pass criterion",
        },
        "sampled_exp_match_failures": {
            "count": len(exp_failures),
            "call_ids": [c["call_id"] for c in exp_failures],
            "note": "diagnostic only; not an audit-pass criterion",
        },
        "tokenizer_identity_mismatches": {
            "count": len(mismatches),
            "details": mismatches,
            "note": "text normalization rule governs the class assignment; mismatch recorded as a diagnostic only",
        },
        "sampled_token_in_list_count": sum(1 for c in readable_calls if c.get("sampled_in_top_logprobs") is True),
        "sampled_exp_match_count": sum(1 for c in readable_calls if c.get("sampled_exp_logprob_match") is True),
        "sampled_match_details_present_count": sum(
            1 for c in readable_calls if c.get("sampled_match_details")
        ),
    }


def compute_usable_block(out_rows: list[dict]) -> dict:
    usable_ids = []
    excluded = []
    outcome_counts: dict[str, int] = {}
    for row in out_rows:
        if row["usable_audited_item"]:
            usable_ids.append(row["item_id"])
            outcome = row["pair_outcome"]
            outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1
        else:
            reasons = []
            for label, call_key, audit_key in (("call_a", "call_a", "audit_pass_a"),
                                               ("call_b", "call_b", "audit_pass_b")):
                call = row[call_key]
                if not call.get("called"):
                    reasons.append(label + ":not_called")
                elif not call.get("readable"):
                    reasons.append(label + ":unreadable:" + str(call.get("readable_reason")))
                elif not row[audit_key]:
                    reasons.append(label + ":audit_fail:" + ",".join(call.get("audit_fail_reasons") or []))
            excluded.append({"item_id": row["item_id"], "row_index": row["row_index"],
                             "reason": "; ".join(reasons)})
    return {
        "item_ids": usable_ids,
        "n_items": len(usable_ids),
        "excluded_items": excluded,
        "usable_outcome_counts": dict(sorted(outcome_counts.items())),
    }


def compute_pair_level(out_rows: list[dict]) -> dict:
    usable_rows = [r for r in out_rows if r["usable_audited_item"]]
    g_vals = [float(r["g"]) for r in usable_rows]
    gc_vals = [float(r["g_c"]) for r in usable_rows]
    d_vals = [float(r["d"]) for r in usable_rows]

    K = sum(1 for r in usable_rows if r["counts_into_K"])
    C_comp = sum(1 for r in usable_rows if r["counts_into_Ccomp"])
    E_off = sum(1 for r in usable_rows if r["counts_into_Eoff"])

    S_g = sum(g_vals)
    SD_g = core.sd_poisson(g_vals)
    S_gc = sum(gc_vals)
    SD_gc = core.sd_poisson(gc_vals)
    D = sum(d_vals)
    SD_D = core.sd_poisson(d_vals)

    z_g = ((K - S_g) / SD_g) if SD_g > 0.0 else None
    z_Ccomp = ((C_comp - S_gc) / SD_gc) if SD_gc > 0.0 else None
    z_Eoff = ((E_off - D) / SD_D) if SD_D > 0.0 else None

    identity_residuals = [
        abs((float(r["g_c"]) - float(r["g"])) - float(r["d"])) for r in usable_rows
    ]
    max_identity_residual = max(identity_residuals) if identity_residuals else 0.0

    per_item = []
    for r in out_rows:
        per_item.append({
            "item_id": r["item_id"],
            "row_index": r["row_index"],
            "outcome": r["pair_outcome"],
            "g": r["g"],
            "g_c": r["g_c"],
            "d": r["d"],
            "counts_into_K": r["counts_into_K"],
            "counts_into_Ccomp": r["counts_into_Ccomp"],
            "counts_into_Eoff": r["counts_into_Eoff"],
            "usable_audited_item": r["usable_audited_item"],
        })

    def item_brief(r):
        return {"item_id": r["item_id"], "g": r["g"], "g_c": r["g_c"], "d": r["d"],
                "outcome": r["pair_outcome"]}

    flips_items = [item_brief(r) for r in usable_rows if r["counts_into_K"]]
    complement_items = [item_brief(r) for r in usable_rows if r["counts_into_Ccomp"]]
    offlabel_items = [item_brief(r) for r in usable_rows if r["counts_into_Eoff"]]
    top_g = sorted(
        ({"item_id": r["item_id"], "g": float(r["g"]), "outcome": r["pair_outcome"]} for r in usable_rows),
        key=lambda x: (-x["g"], x["item_id"]),
    )

    return {
        "n_items": len(usable_rows),
        "K": K,
        "S_g": S_g,
        "SD_g": SD_g,
        "diff_K_minus_S_g": K - S_g,
        "z_g": z_g,
        "C_comp": C_comp,
        "S_gc": S_gc,
        "SD_gc": SD_gc,
        "diff_Ccomp_minus_S_gc": C_comp - S_gc,
        "z_Ccomp": z_Ccomp,
        "E_off": E_off,
        "D": D,
        "SD_D": SD_D,
        "diff_Eoff_minus_D": E_off - D,
        "z_Eoff": z_Eoff,
        "per_item": per_item,
        "flips_items_counting_into_K": flips_items,
        "complement_items_counting_into_Ccomp": complement_items,
        "offlabel_items_counting_into_Eoff": offlabel_items,
        "top_g_items_sorted_desc": top_g,
        "identity_checks": {
            "E_off_equals_C_comp_minus_K": (E_off == C_comp - K),
            "max_abs_residual_g_c_minus_g_minus_d": max_identity_residual,
            "identity_tolerance": 1e-8,
        },
    }


def compute_auxiliary(out_rows: list[dict], readable_calls: list[dict]) -> dict:
    called_items = sum(1 for r in out_rows if r["called_a"] or r["called_b"])
    both_readable_items = sum(1 for r in out_rows if r["both_readable"])
    usable_rows = [r for r in out_rows if r["usable_audited_item"]]

    same_label_all = sum(1 for r in out_rows if r["same_label_flag"])
    same_label_usable = sum(1 for r in usable_rows if r["same_label_flag"])
    same_text_all = sum(1 for r in out_rows if r["same_answer_text_flag"])
    same_text_usable = sum(1 for r in usable_rows if r["same_answer_text_flag"])
    same_token_all = sum(1 for r in out_rows if r["same_first_token_flag"])
    same_token_usable = sum(1 for r in usable_rows if r["same_first_token_flag"])
    valid_pairs_all = sum(1 for r in out_rows if r["valid_pair"])
    valid_pairs_usable = sum(1 for r in usable_rows if r["valid_pair"])
    flips_all_valid = sum(1 for r in out_rows if r["flip_flag"])
    flips_usable = sum(1 for r in usable_rows if r["flip_flag_usable_audited"])
    invalid_readable_calls = sum(1 for c in readable_calls if c.get("sampled_class") == "invalid")

    # items whose two calls are readable but at least one fails the listed-mass audit
    readable_not_audited = [
        r for r in out_rows
        if r["both_readable"] and not (r["audit_pass_a"] is True and r["audit_pass_b"] is True)
    ]

    return {
        "called_items": called_items,
        "items_both_readable": both_readable_items,
        "same_label_twice_count": same_label_all,
        "same_label_twice_usable_audited": same_label_usable,
        "same_answer_text_twice_count": same_text_all,
        "same_answer_text_twice_usable_audited": same_text_usable,
        "same_first_token_twice_count": same_token_all,
        "same_first_token_twice_usable_audited": same_token_usable,
        "valid_pairs_all_readable_items": valid_pairs_all,
        "valid_pairs_usable_audited_items": valid_pairs_usable,
        "flip_count_all_valid_pairs": flips_all_valid,
        "flip_count_usable_audited_items": flips_usable,
        "invalid_first_tokens_all_readable_calls": invalid_readable_calls,
        "agreement_rate_same_label": core.wilson_ci(same_label_all, both_readable_items),
        "agreement_rate_same_text": core.wilson_ci(same_text_all, both_readable_items),
        "agreement_rate_same_label_usable_audited": core.wilson_ci(same_label_usable, len(usable_rows)),
        "flip_rate_all_valid_pairs": core.wilson_ci(flips_all_valid, valid_pairs_all),
        "flip_rate_usable_audited_items": core.wilson_ci(flips_usable, len(usable_rows)),
        "readable_items_not_both_audit_passed": {
            "count": len(readable_not_audited),
            "item_ids": [r["item_id"] for r in readable_not_audited],
            "same_label_twice_count": sum(1 for r in readable_not_audited if r["same_label_flag"]),
            "same_answer_text_twice_count": sum(1 for r in readable_not_audited if r["same_answer_text_flag"]),
            "valid_pairs_count": sum(1 for r in readable_not_audited if r["valid_pair"]),
            "flip_count_valid_pairs": sum(1 for r in readable_not_audited if r["flip_flag"]),
            "invalid_first_tokens_readable_calls": sum(
                1 for r in readable_not_audited for c in (r["call_a"], r["call_b"])
                if c.get("readable") and c.get("sampled_class") == "invalid"
            ),
        },
        "wilson_ci_z": core.WILSON_Z,
    }


def compute_calls_block(out_rows: list[dict], planned_ids: list[str], records: list[dict],
                        raw_info: dict, by_id: dict) -> dict:
    lookup = {}
    for row in out_rows:
        lookup[row["call_a"]["call_id"]] = row["call_a"]
        lookup[row["call_b"]["call_id"]] = row["call_b"]

    called_calls = calls_from_out(out_rows, planned_ids)
    ok_true_records = [rec for rec in records if rec.get("ok") is True]
    ok_false_records = [rec for rec in records if rec.get("ok") is not True]

    ok_true_ids = [rec["id"] for rec in ok_true_records]
    ok_false_ids = [rec["id"] for rec in ok_false_records]
    missing_ids = [cid for cid in planned_ids if cid not in by_id]

    ok_true_without_readable = []
    for rec in ok_true_records:
        readable, _first, reason = core.readable_top_logprobs(rec)
        if not readable:
            ok_true_without_readable.append({"call_id": rec["id"], "reason": reason})

    provider_values = []
    for rec in ok_true_records:
        v = rec.get("provider")
        if not any(v == existing and type(v) is type(existing) for existing in provider_values):
            provider_values.append(v)
    provider_values_sorted = sorted(provider_values, key=lambda v: (v is None, str(v)))

    provider_counts: dict[str, int] = {}
    for rec in ok_true_records:
        key = "None" if rec.get("provider") is None else str(rec.get("provider"))
        provider_counts[key] = provider_counts.get(key, 0) + 1
    provider_present_count = sum(1 for rec in ok_true_records if rec.get("provider") not in (None, ""))

    provider_pin_holds = all(
        isinstance(rec.get("provider"), str) and core.provider_is_parasail(rec["provider"])
        for rec in ok_true_records
    )

    total_cost = sum(float(c.get("cost_usd")) for c in called_calls if core._real_finite(c.get("cost_usd")))
    total_est = sum(float(c.get("cost_estimate_usd")) for c in called_calls
                    if core._real_finite(c.get("cost_estimate_usd")))
    usage_prompt = sum(float(c.get("usage_prompt_tokens") or 0.0) for c in called_calls)
    usage_completion = sum(float(c.get("usage_completion_tokens") or 0.0) for c in called_calls)

    per_call_costs = []
    for cid in planned_ids:
        call = lookup[cid]
        if call.get("called"):
            per_call_costs.append({
                "call_id": cid,
                "called": True,
                "ok": call.get("ok"),
                "provider": call.get("provider"),
                "cost_usd": call.get("cost_usd"),
                "cost_estimate_usd": call.get("cost_estimate_usd"),
                "usage_prompt_tokens": call.get("usage_prompt_tokens"),
                "usage_completion_tokens": call.get("usage_completion_tokens"),
                "readable": call.get("readable"),
                "audit_pass": call.get("audit_pass"),
                "sampled_token": call.get("sampled_token"),
                "sampled_class": call.get("sampled_class"),
            })
        else:
            per_call_costs.append({
                "call_id": cid, "called": False, "ok": None, "provider": None,
                "cost_usd": None, "cost_estimate_usd": None,
                "usage_prompt_tokens": None, "usage_completion_tokens": None,
                "readable": None, "audit_pass": None,
                "sampled_token": None, "sampled_class": None,
            })

    return {
        "paid_record_count": len(records),
        "records_present_count": len(records),
        "planned_count": len(planned_ids),
        "ok_true_count": len(ok_true_records),
        "ok_false_count": len(ok_false_records),
        "ok_true_ids": ok_true_ids,
        "ok_false_ids": ok_false_ids,
        "missing_ids": missing_ids,
        "unexpected_ids": [],
        "readable_call_count": sum(1 for c in called_calls if c.get("readable") is True),
        "ok_true_without_readable_top_logprobs": {
            "count": len(ok_true_without_readable),
            "call_ids": [x["call_id"] for x in ok_true_without_readable],
            "details": ok_true_without_readable,
        },
        "provider_raw_values": provider_values_sorted,
        "provider_value_counts": dict(sorted(provider_counts.items())),
        "provider_field_present_count": provider_present_count,
        "provider_pin_holds": provider_pin_holds,
        "total_cost_usd": total_cost,
        "total_cost_estimate_usd": total_est,
        "usage_totals": {"prompt_tokens": usage_prompt, "completion_tokens": usage_completion},
        "per_call_costs": per_call_costs,
        "raw_file_info": raw_info,
    }


def compute_verdict(pilot_gate: dict, pilot_gate_stored: dict | None, calls_block: dict,
                    audit_block: dict, integrity_block: dict, usable_block: dict,
                    class_freq: dict, invalid_counts: dict, pair_level: dict) -> dict:
    cannot_reasons = []
    if not pilot_gate.get("gate"):
        cannot_reasons.append("pilot_gate_failed")
    if audit_block["readable_count"] == 0:
        cannot_reasons.append("no_readable_top_logprobs")
    if calls_block["ok_true_without_readable_top_logprobs"]["count"] > 0:
        cannot_reasons.append("top_logprobs_absent_in_some_successful_calls")
    if not calls_block["provider_pin_holds"]:
        cannot_reasons.append("provider_field_not_parasail")
    if usable_block["n_items"] < core.MIN_USABLE_ITEMS:
        cannot_reasons.append("fewer_than_24_usable_audited_items")
    if class_freq["readable_calls_with_any_missing"] > core.MAX_MISSING_CLASS_CALLS:
        cannot_reasons.append("more_than_10_readable_calls_with_missing_class")

    specs = [
        ("yes_marginal", class_freq["Yes"]["C_Y"], class_freq["Yes"]["E_Y"],
         class_freq["Yes"]["SD_Y"]),
        ("no_marginal", class_freq["No"]["C_N"], class_freq["No"]["E_N"],
         class_freq["No"]["SD_N"]),
        ("invalid_audit_pass", invalid_counts["audit_pass"]["C_I_A"],
         invalid_counts["audit_pass"]["E_I_A"], invalid_counts["audit_pass"]["SD_I_A"]),
        ("offlabel_gap", pair_level["E_off"], pair_level["D"], pair_level["SD_D"]),
        ("complement", pair_level["C_comp"], pair_level["S_gc"], pair_level["SD_gc"]),
    ]

    tests = []
    departures = []
    for name, obs, exp, sd in specs:
        obs_f = float(obs)
        exp_f = float(exp)
        sd_f = float(sd)
        delta = obs_f - exp_f
        z = (delta / sd_f) if sd_f > 0.0 else None
        abs_z = abs(z) if z is not None else None
        test = {
            "name": name,
            "observed": obs_f,
            "expected": exp_f,
            "sd": sd_f,
            "delta": delta,
            "z": z,
            "abs_z": abs_z,
            "test_exists": sd_f > core.ZERO_EPS,
            "status": None,
            "departure_kind": None,
        }
        if sd_f > core.ZERO_EPS:
            if z is not None and abs_z > core.Z_LIMIT + 1e-12:
                test["status"] = "departure"
                test["departure_kind"] = "abs_z_gt_2"
                departures.append({"name": name, "kind": "abs_z_gt_2", "z": z})
            else:
                test["status"] = "within_2sd"
        else:
            if abs(delta) <= core.MISSING_TOL:
                test["status"] = "degenerate_no_test"
            else:
                test["status"] = "departure"
                test["departure_kind"] = "zero_spread_mismatch"
                departures.append({"name": name, "kind": "zero_spread_mismatch", "delta": delta})
        tests.append(test)
    tests_by_name = {t["name"]: t for t in tests}

    ey = class_freq["Yes"]["E_Y"]
    sdy = class_freq["Yes"]["SD_Y"]
    cy = class_freq["Yes"]["C_Y"]
    en = class_freq["No"]["E_N"]
    sdn = class_freq["No"]["SD_N"]
    cn = class_freq["No"]["C_N"]
    eia = invalid_counts["audit_pass"]["E_I_A"]
    sdia = invalid_counts["audit_pass"]["SD_I_A"]
    cia = invalid_counts["audit_pass"]["C_I_A"]
    d_sum = pair_level["D"]
    sdd = pair_level["SD_D"]
    eoff = pair_level["E_off"]
    sg = pair_level["S_g"]
    sgc = pair_level["S_gc"]

    yes_zero = abs(ey) <= core.NEAR_ZERO and abs(sdy) <= core.ZERO_EPS and cy == 0
    no_zero = abs(en) <= core.NEAR_ZERO and abs(sdn) <= core.ZERO_EPS and cn == 0
    off_absent = (
        abs(eia) <= core.NEAR_ZERO and abs(sdia) <= core.ZERO_EPS and cia == 0
        and abs(d_sum) <= core.NEAR_ZERO and abs(sdd) <= core.ZERO_EPS
        and eoff == 0 and abs(sgc - sg) <= 1e-9
    )

    decisive_eoff = False
    decisive_invalid = False
    depart_names = [d["name"] for d in departures]

    if cannot_reasons:
        verdict_value = "cannot tell"
        reasons = list(cannot_reasons)
    elif departures:
        verdict_value = "contradicted"
        reasons = ["{}:{}".format(d["name"], d["kind"]) for d in departures]
        decisive_eoff = (d_sum > 1e-6 and "offlabel_gap" in depart_names)
        decisive_invalid = (
            invalid_counts["audit_pass"]["E_I_A"] > 1e-6
            and invalid_counts["audit_pass"]["C_I_A"] < invalid_counts["audit_pass"]["E_I_A"]
            and "invalid_audit_pass" in depart_names
        )
    elif yes_zero or no_zero or off_absent:
        verdict_value = "no difference"
        reasons = []
        if yes_zero:
            reasons.append("yes_zero:E_Y<=1e-6,SD_Y<=1e-12,C_Y=0")
        if no_zero:
            reasons.append("no_zero:E_N<=1e-6,SD_N<=1e-12,C_N=0")
        if off_absent:
            reasons.append(
                "offlabel_absent:E_I_A<=1e-6,SD_I_A<=1e-12,C_I_A=0,D<=1e-6,SD_D<=1e-12,E_off=0,|S_gc-S_g|<=1e-9"
            )
        reasons.append("no_departure_among_scored_tests")
    else:
        verdict_value = "consistent"
        reasons = [
            "{}:{}".format(t["name"], t["status"]) for t in tests
        ] + ["structural_checks_passed"]

    stored_flag = None
    if pilot_gate_stored is not None:
        stored_flag = pilot_gate_stored.get("gate") if isinstance(pilot_gate_stored, dict) else pilot_gate_stored
    stored_matches = (stored_flag is None) or (bool(stored_flag) == bool(pilot_gate.get("gate")))

    return {
        "value": verdict_value,
        "reasons": reasons,
        "tests": tests,
        "departures": departures,
        "decisive_Eoff_far_from_positive_D": bool(decisive_eoff),
        "decisive_invalid_far_below_sum_r": bool(decisive_invalid),
        "zero_flags": {"yes_zero": bool(yes_zero), "no_zero": bool(no_zero), "off_absent": bool(off_absent)},
        "precedence": "cannot tell > contradicted > no difference > consistent",
        "structural_checks": {
            "pilot_gate_passed": bool(pilot_gate.get("gate")),
            "provider_pin_holds": bool(calls_block["provider_pin_holds"]),
            "ok_true_without_readable_top_logprobs": calls_block["ok_true_without_readable_top_logprobs"]["count"],
            "readable_calls_count": audit_block["readable_count"],
            "usable_audited_items": usable_block["n_items"],
            "readable_calls_with_any_missing_class": class_freq["readable_calls_with_any_missing"],
            "z_limit": core.Z_LIMIT,
            "near_zero_tolerance": core.NEAR_ZERO,
            "zero_spread_epsilon": core.ZERO_EPS,
            "zero_spread_mismatch_tolerance": core.MISSING_TOL,
            "min_usable_items": core.MIN_USABLE_ITEMS,
            "max_missing_class_calls": core.MAX_MISSING_CLASS_CALLS,
            "pilot_gate_stored_matches_records": stored_matches,
        },
    }


def compute_secondary_flip_check(pair_level: dict) -> dict:
    K = pair_level["K"]
    S_g = pair_level["S_g"]
    SD_g = pair_level["SD_g"]
    diff = K - S_g
    z = (diff / SD_g) if SD_g > 0.0 else None
    if SD_g > core.ZERO_EPS:
        verdict = "consistent" if (z is not None and abs(z) <= core.Z_LIMIT + 1e-12) else "departed"
    elif abs(diff) <= 1e-9:
        verdict = "no test"
    else:
        verdict = "zero spread mismatch"
    return {
        "K": K, "S_g": S_g, "SD_g": SD_g, "diff": diff, "z_g": z,
        "verdict": verdict,
        "z_limit": core.Z_LIMIT,
        "degenerate_equality_tolerance": 1e-9,
    }


def build_verdict_notes(pilot_gate: dict, audit_block: dict, integrity_block: dict,
                        calls_block: dict, verdict: dict, secondary: dict) -> dict:
    notes = {
        "sampled_token_in_list_failures": integrity_block["sampled_token_in_list_failures"],
        "sampled_exp_match_failures": integrity_block["sampled_exp_match_failures"],
        "tokenizer_identity_mismatches": integrity_block["tokenizer_identity_mismatches"],
        "top_logprobs_count_distribution": audit_block["top_logprobs_count_distribution"],
        "calls_with_fewer_than_20_entries": audit_block["calls_with_fewer_than_20_entries"],
        "calls_with_more_than_20_entries": audit_block["calls_with_more_than_20_entries"],
        "sentinel_entries_total": audit_block["sentinel_entries_total"],
        "calls_with_sentinel_entries": audit_block["calls_with_sentinel_entries"],
        "duplicate_listed_token_calls": audit_block["duplicate_listed_token_calls"],
        "duplicate_exact_entries_total": audit_block["duplicate_exact_entries_total"],
        "above_zero_logprob_calls": audit_block["above_zero_logprob_calls"],
        "malformed_entry_calls": audit_block["malformed_entry_calls"],
        "first_entry_is_sampled_count": audit_block["first_entry_is_sampled_count"],
        "pilot_gate_gate": pilot_gate.get("gate"),
        "pilot_gate_diagnostics": pilot_gate.get("diagnostics"),
        "secondary_flip_check_verdict": secondary["verdict"],
    }
    if verdict["value"] == "consistent" and secondary["verdict"] == "departed":
        notes["explicit_note"] = "secondary_flip_check_departed_while_verdict_consistent_verdict_kept_by_fixed_rule"
    if verdict["value"] == "consistent" and secondary["verdict"] != "consistent":
        notes["explicit_note"] = "secondary_flip_check_verdict_{}_while_verdict_consistent".format(
            secondary["verdict"].replace(" ", "_"))
    notes["verdict_value"] = verdict["value"]
    return notes


def compute_inputs_block(verification: dict, metadata: dict, examples: list[dict]) -> dict:
    source = metadata.get("source") or {}
    selection = metadata.get("selection") or {}
    prompt = metadata.get("prompt") or {}
    vc = metadata.get("variant_classes") or {}
    ref = metadata.get("protocol_reference") or {}
    tokenizer = vc.get("tokenizer") or {}

    item_ids = [str(ex.get("metadata_item_id", ex["metadata_row_index"])) for ex in examples]
    pilot_item_ids = item_ids[: core.PILOT_ROWS]

    return {
        "dataset": "google/boolq",
        "config": source.get("config", "default"),
        "split": source.get("split", "validation"),
        "revision": source.get("revision"),
        "source_summary": {
            "repo": source.get("repo"),
            "config": source.get("config"),
            "split": source.get("split"),
            "revision": source.get("revision"),
            "revision_status": source.get("revision_status"),
            "pinned": True,
        },
        "reference_counts": ref.get("reference_values"),
        "selection": {
            "seed": selection.get("seed"),
            "n": selection.get("n"),
            "gold_yes": selection.get("gold_yes"),
            "gold_no": selection.get("gold_no"),
            "rule_text": selection.get("rule_text"),
            "hash_formula": selection.get("hash_formula"),
        },
        "fold_k": metadata.get("fold_k"),
        "prompt": {
            "template": prompt.get("template"),
            "message_role": prompt.get("message_role"),
            "messages_per_call": prompt.get("messages_per_call"),
            "no_system_message": prompt.get("no_system_message"),
            "max_prompt_bytes": verification.get("max_prompt_bytes"),
            "sha256_encoding": prompt.get("sha256_encoding"),
        },
        "n_items": len(examples),
        "gold_yes_selected": sum(1 for ex in examples if ex.get("output") == "Yes"),
        "gold_no_selected": sum(1 for ex in examples if ex.get("output") == "No"),
        "item_ids": item_ids,
        "row_indices": verification.get("row_ids"),
        "pilot_item_ids": pilot_item_ids,
        "pilot_call_ids": verification.get("pilot_call_ids"),
        "planned_call_ids_count": len(verification.get("planned_call_ids") or []),
        "prompts_byte_identical_all_rows": all(
            ex.get("metadata_prompts_byte_identical") is True for ex in examples
        ),
        "prompt_pair_sha256_match_all_rows": all(
            ex.get("metadata_prompt_sha256_a") == ex.get("metadata_prompt_sha256_b") for ex in examples
        ),
        "yes_ids": verification.get("yes_ids"),
        "no_ids": verification.get("no_ids"),
        "variant_classes_rule_text": vc.get("rule_text"),
        "table_sha256": verification.get("table_sha256_recomputed"),
        "table_sha256_expected": verification.get("table_sha256_expected"),
        "table_sha256_definition": vc.get("table_sha256_definition"),
        "tokenizer": {
            "repo_id": tokenizer.get("repo_id"),
            "revision": tokenizer.get("revision"),
        },
        "dataset_verification_passed": verification.get("passed"),
        "dataset_verification_checks": verification.get("checks"),
    }


def compute_protocol_block(metadata: dict) -> dict:
    return {
        "hypothesis_title": "Do stray tokens explain disagreements between repeated answers?",
        "question": (
            "When the same yes-or-no question is asked twice, does the probability the model puts on "
            "tokens that are neither Yes nor No explain the observed disagreement rate better than "
            "treating every non-Yes token as No?"
        ),
        "hypothesis_version": "version two of the off-label flip-chance hypothesis",
        "model": core.MODEL,
        "endpoint_pin": core.PARASAIL_PIN,
        "provider_fields": ["only", "order", "allow_fallbacks"],
        "sampling_parameters_sent": core.EXTRA,
        "sampling_parameters_absent": ["presence_penalty", "frequency_penalty", "repetition_penalty",
                                       "top_k", "min_p", "seed", "stop", "response_format", "tools"],
        "message_shape": [{"role": "user", "content": "<prompt>"}],
        "calls_per_item": 2,
        "planned_call_ids_total": 60,
        "pilot_calls": 8,
        "remaining_calls": 52,
        "call_id_pattern": "<row>a and <row>b, byte-identical messages, independent calls",
        "temperature": 1.0,
        "top_p": 1.0,
        "max_tokens": core.MAX_OUT,
        "logprobs": True,
        "top_logprobs": core.TOPN,
        "seed": (metadata.get("selection") or {}).get("seed"),
        "tail_threshold": core.T_THRESHOLD,
        "tail_min": core.T_MIN,
        "listed_mass_definition": "L = sum over all listed top_logprobs entries of exp(logprob); T = 1 - L",
        "class_mass_definition": "y = sum exp(logprob) over listed Yes-class entries; n likewise for No; absent class is null, never zero",
        "visible_offlabel_mass": "O = L - y - n; raw residual raw_r = 1 - y - n = O + T",
        "residual_rule": (
            "r = 1 - y - n (clamped at 0 only for rounding-level negatives) is accepted as realized off-label "
            "mass only when the listed-mass audit passes; an audit-failing call has r = null, never zero"
        ),
        "audit_rule": (
            "audit passes iff readable, no malformed entry, no logprob above zero, no duplicate listed token, "
            "both declared classes present among listed entries, T <= 0.01 (with +1e-12 tolerance), and T >= -1e-9"
        ),
        "usable_audited_item_rule": "both calls readable and both audit pass",
        "invalid_token_rule": "sampled first token whose normalized text is neither yes nor no; recorded separately",
        "valid_pair_rule": "both calls readable and both sampled first tokens belong to the declared classes",
        "flip_rule": "valid pair with one sampled Yes and one sampled No",
        "baseline_rule_complement": "g^c = y1(1-y2) + (1-y1)y2 (all non-Yes draws counted as No; exhaustive-binary model)",
        "two_label_rule": "g = y1 n2 + n1 y2",
        "offlabel_gap_rule": "D = sum_i (y1_i r2_i + y2_i r1_i); d_i = y1_i r2_i + y2_i r1_i",
        "pair_identity": "g^c_i - g_i = d_i when r = 1 - y - n",
        "scored_tests": ["yes_marginal", "no_marginal", "invalid_audit_pass", "offlabel_gap", "complement"],
        "secondary_flip_check": "K vs S_g = sum_i g_i (not used for verdict precedence)",
        "sd_rule": "SD = sqrt(sum p(1-p)) (Poisson-binomial)",
        "z_rule": "z = (observed - expected) / SD",
        "verdict_precedence": ["cannot tell", "contradicted", "no difference", "consistent"],
        "verdict_triggers": {
            "cannot_tell": [
                "pilot_gate_failed",
                "no_readable_top_logprobs",
                "top_logprobs_absent_in_some_successful_calls",
                "provider_field_not_parasail",
                "fewer_than_24_usable_audited_items",
                "more_than_10_readable_calls_with_missing_class",
            ],
            "contradicted": "any scored test with SD > 1e-12 and |z| > 2 (plus 1e-12 guard), or SD <= 1e-12 and |observed-expected| > 1e-7",
            "no_difference": "no departure, and E_Y / E_N / off-label sums near zero with zero SD: E_Y<=1e-6,SD_Y<=1e-12,C_Y=0; or E_N<=1e-6,SD_N<=1e-12,C_N=0; or E_I_A<=1e-6,SD_I_A<=1e-12,C_I_A=0,D<=1e-6,SD_D<=1e-12,E_off=0,|S_gc-S_g|<=1e-9",
            "consistent": "no cannot-tell trigger, no departure, and not a no-difference trigger; all existing scored tests within 2 SD",
        },
        "z_limit": core.Z_LIMIT,
        "near_zero_tolerance": core.NEAR_ZERO,
        "zero_spread_epsilon": core.ZERO_EPS,
        "zero_spread_mismatch_tolerance": core.MISSING_TOL,
        "wilson_ci_z": core.WILSON_Z,
        "price_snapshot_usd_per_million_token": {
            "date": "2027-01-01 UTC",
            "catalog_prompt": 0.0290,
            "catalog_completion": 0.0300,
            "parasail_fp8_prompt": 0.0300,
            "parasail_fp8_completion": 0.0300,
            "source": "staged research artifact art_gEfokrwiUqF6 live snapshot",
        },
        "cost_estimate_rule": (
            "(usage.prompt_tokens * 0.0300 + usage.completion_tokens * 0.0300) / 1e6 per call"
        ),
        "cost_cap_usd": core.COST_CAP_USD,
        "dataset_provenance": {
            "dataset_artifact": "art_rkd7nUXicD3K (dataset_iter2_dir2_1)",
            "research_artifact": "art_gEfokrwiUqF6 (research_iter2_dir1)",
            "staged_input": "full_data_out.json",
        },
    }


def compute_results(examples: list[dict], metadata: dict, out_rows: list[dict], records: list[dict],
                    raw_info: dict, by_id: dict, verification: dict) -> dict:
    planned_ids = verification["planned_call_ids"]
    pilot_ids = verification["pilot_call_ids"]
    yes_ids = verification["yes_ids"]
    no_ids = verification["no_ids"]

    calls_block = compute_calls_block(out_rows, planned_ids, records, raw_info, by_id)
    called_calls = calls_from_out(out_rows, planned_ids)
    readable_calls = [c for c in called_calls if c.get("readable") is True]

    audit_block = compute_audit_block(readable_calls)
    integrity_block = compute_integrity_block(readable_calls)
    class_freq = compute_class_frequency(readable_calls)
    invalid_counts = compute_invalid_token_counts(readable_calls)
    usable_block = compute_usable_block(out_rows)
    pair_level = compute_pair_level(out_rows)
    auxiliary = compute_auxiliary(out_rows, readable_calls)

    pilot_gate = core.compute_pilot_gate(by_id, pilot_ids, yes_ids, no_ids)
    pilot_gate_stored = None
    if PILOT_GATE_PATH.exists():
        try:
            pilot_gate_stored = json.loads(PILOT_GATE_PATH.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            pilot_gate_stored = None

    verdict = compute_verdict(pilot_gate, pilot_gate_stored, calls_block, audit_block,
                              integrity_block, usable_block, class_freq, invalid_counts, pair_level)
    secondary = compute_secondary_flip_check(pair_level)
    verdict_notes = build_verdict_notes(pilot_gate, audit_block, integrity_block, calls_block,
                                        verdict, secondary)

    recorded = calls_block["total_cost_usd"]
    estimated = calls_block["total_cost_estimate_usd"]
    per_call_bound = (verification["max_prompt_bytes"] * core.PRICE_PROMPT_USD_PER_M
                      + core.MAX_OUT * core.PRICE_COMP_USD_PER_M) / 1e6
    conservative_bound = 60 * per_call_bound

    cost_summary = {
        "recorded_cost_usd": recorded,
        "estimated_cost_usd": estimated,
        "cap_usd": core.COST_CAP_USD,
        "recorded_under_cap": recorded < core.COST_CAP_USD,
        "estimated_under_cap": estimated < core.COST_CAP_USD,
        "both_under_cap": recorded < core.COST_CAP_USD and estimated < core.COST_CAP_USD,
        "conservative_worst_case_bound_60_calls_usd": conservative_bound,
        "conservative_bound_basis": (
            "60 calls x (max_prompt_bytes {} as token upper bound x $0.0300/M + 16 output tokens x $0.0300/M)"
            .format(verification["max_prompt_bytes"])
        ),
        "usage_totals": calls_block["usage_totals"],
    }

    limitations = {
        "scope_limits": [
            "single model: mistralai/mistral-nemo",
            "single endpoint pin: Parasail fp8 via OpenRouter provider routing",
            "single benchmark: google/boolq validation",
            "30 items with two independent calls each",
        ],
        "sample": {
            "n_items": 30,
            "gold_yes": 15,
            "gold_no": 15,
            "note": "stratified 15/15 draw; BoolQ validation prevalence is 2033 Yes / 1237 No (62%/38%); results are not a dataset-wide rate",
        },
        "statistical_strength": {
            "usable_audited_items": usable_block["n_items"],
            "acceptance_band": "|z| <= 2",
            "note": "small paired-call check; consistent within 2 SD is weak confirmation; the null cannot be read as absence beyond the stated band",
        },
        "provider_semantics": {
            "note": "reading T as the full-vocabulary unlisted tail and r as full-vocabulary off-label odds is conditional on Parasail runtime matching stock vLLM raw_logprobs defaults; the per-call audit T <= 0.01 is the guard, and a conditional inference is not a vendor guarantee",
        },
        "calibration_of_correctness": {
            "note": "not computed; gold BoolQ labels only stratify the draw; the predicted outcome is two-call agreement/disagreement, not answer correctness",
        },
        "external_validity": {
            "note": "fp8 endpoint results may not transfer to fp16 or other Mistral-Nemo endpoints or providers",
        },
        "single_benchmark": {
            "note": "one benchmark and one model; no multi-task or multi-model comparison",
        },
    }

    return {
        "generated_at_utc": utc_now(),
        "protocol": compute_protocol_block(metadata),
        "inputs": compute_inputs_block(verification, metadata, examples),
        "calls": calls_block,
        "audit": audit_block,
        "integrity": integrity_block,
        "class_frequency": class_freq,
        "invalid_token_counts": invalid_counts,
        "usable_audited": usable_block,
        "pair_level": pair_level,
        "auxiliary": auxiliary,
        "verdict": verdict,
        "secondary_flip_check": secondary,
        "verdict_notes": verdict_notes,
        "cost": cost_summary,
        "limitations": limitations,
        "pilot_gate": pilot_gate,
        "pilot_gate_stored": pilot_gate_stored,
        "files": {
            "out_jsonl": "OUT.jsonl",
            "raw_calls_jsonl": "raw_calls.jsonl",
            "readable_output": "OUT.jsonl (30 rows, dataset order)",
        },
        "dataset_file_sha256": core.johnson_sha256(
            (BASE / "full_data_out.json").read_text(encoding="utf-8")
        ),
    }


def run_analysis():
    verification, examples, metadata, records, raw_info, by_id = load_analysis_inputs()
    out_rows = [
        core.make_out_item(ex, by_id, verification["yes_ids"], verification["no_ids"])
        for ex in examples
    ]
    write_out_jsonl(out_rows)
    results = compute_results(examples, metadata, out_rows, records, raw_info, by_id, verification)
    core.write_json(CAL_PATH, results)
    return results, out_rows


def main(argv=None) -> int:
    results, out_rows = run_analysis()
    v = results["verdict"]
    summary = {
        "verdict": v["value"],
        "verdict_reasons": v["reasons"],
        "usable_audited_items": results["usable_audited"]["n_items"],
        "audit_pass_calls": results["audit"]["audit_pass_count"],
        "audit_fail_calls": results["audit"]["audit_fail_count"],
        "readable_calls": results["audit"]["readable_count"],
        "records_present": results["calls"]["records_present_count"],
        "ok_true": results["calls"]["ok_true_count"],
        "ok_false": results["calls"]["ok_false_count"],
        "total_cost_usd": results["cost"]["recorded_cost_usd"],
        "total_cost_estimate_usd": results["cost"]["estimated_cost_usd"],
        "K": results["pair_level"]["K"],
        "S_g": results["pair_level"]["S_g"],
        "C_comp": results["pair_level"]["C_comp"],
        "S_gc": results["pair_level"]["S_gc"],
        "E_off": results["pair_level"]["E_off"],
        "D": results["pair_level"]["D"],
        "same_label_twice_count": results["auxiliary"]["same_label_twice_count"],
        "same_answer_text_twice_count": results["auxiliary"]["same_answer_text_twice_count"],
        "out_rows_written": len(out_rows),
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
