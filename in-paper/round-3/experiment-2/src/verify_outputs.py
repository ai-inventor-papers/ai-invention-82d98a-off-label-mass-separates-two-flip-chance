#!/usr/bin/env python3
"""Independent re-check of OUT.jsonl, calibration_results.json and raw_calls.jsonl.

Recomputes masses from each call's listed_entries (within 1e-9), audit flags, pair
quantities, z scores, verdict category, costs and provider/cap constraints from the
written files.  Writes checks_report.json; exits nonzero when any check fails.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import analyze  # noqa: E402
import core  # noqa: E402

OUT_PATH = BASE / "OUT.jsonl"
CAL_PATH = BASE / "calibration_results.json"
RAW_PATH = BASE / "raw_calls.jsonl"
PILOT_GATE_PATH = BASE / "pilot_gate.json"
CHECKS_PATH = BASE / "checks_report.json"

CHECKS = []


def add_check(name: str, passed: bool, detail: str = "") -> None:
    CHECKS.append({"name": name, "passed": bool(passed), "detail": detail})


def close_num(a, b, tol: float = 1e-9) -> bool:
    if a is None or b is None:
        return a is None and b is None
    try:
        fa, fb = float(a), float(b)
    except (TypeError, ValueError):
        return False
    if not (math.isfinite(fa) and math.isfinite(fb)):
        return False
    return abs(fa - fb) <= tol + 1e-10 * max(1.0, abs(fa), abs(fb))


def strict_json_loads(text: str):
    def bad_constant(value):
        raise ValueError("non-finite JSON constant: " + str(value))
    return json.loads(text, parse_constant=bad_constant)


def fmt_errors(errors: list[str], limit: int = 5) -> str:
    if not errors:
        return "ok"
    shown = "; ".join(errors[:limit])
    extra = "" if len(errors) <= limit else f" (+{len(errors) - limit} more)"
    return shown + extra


def expected_audit_from_out_call(call: dict) -> dict:
    """Recompute audit classification from the OUT call's listed_entries, mirroring parse_call."""
    entries = call.get("listed_entries") or []
    malformed = False
    above_zero = False
    sentinel = 0
    tokens = []
    pairs = []
    L_sum = 0.0
    y_sum = 0.0
    n_sum = 0.0
    present_yes = False
    present_no = False
    for e in entries:
        tok = e.get("token")
        lp = e.get("logprob")
        malformed_entry = bool(e.get("malformed")) or tok is None or lp is None
        lp_num = lp if core._real_finite(lp) else None
        if lp_num is not None:
            if lp_num > 1e-12:
                above_zero = True
            if lp_num <= -9999.0:
                sentinel += 1
        if isinstance(tok, str):
            tokens.append(tok)
        if lp_num is not None:
            pairs.append((tok, lp_num))
        if malformed_entry:
            malformed = True
            continue
        tok = str(tok)
        cls = core.text_class(tok)
        p = 0.0 if lp_num <= -745.0 else math.exp(lp_num)
        L_sum += p
        if cls == "Yes":
            y_sum += p
            present_yes = True
        elif cls == "No":
            n_sum += p
            present_no = True
    L = None if malformed else L_sum
    y = y_sum if present_yes else None
    n = n_sum if present_no else None
    T = (1.0 - L) if L is not None else None
    dup_tokens = len(tokens) - len(set(tokens))
    reasons = []
    if malformed:
        reasons.append("malformed_logprob_or_token_entry")
    if above_zero:
        reasons.append("logprob_above_zero")
    if dup_tokens > 0:
        reasons.append("duplicate_listed_token")
    if not present_yes:
        reasons.append("missing_yes_class")
    if not present_no:
        reasons.append("missing_no_class")
    if T is not None and T > core.T_THRESHOLD + 1e-12:
        reasons.append("tail_above_0.01")
    if T is not None and T < core.T_MIN:
        reasons.append("listed_mass_exceeds_one")
    audit_pass = call.get("readable") is True and len(reasons) == 0
    raw_r = (1.0 - y - n) if (y is not None and n is not None) else None
    r = max(0.0, raw_r) if (audit_pass and raw_r is not None) else None
    return {
        "malformed": malformed,
        "above_zero": above_zero,
        "sentinel": sentinel,
        "duplicate_tokens": dup_tokens,
        "present_yes": present_yes,
        "present_no": present_no,
        "L": L,
        "T": T,
        "y": y,
        "n": n,
        "O": (L - y - n) if (L is not None and y is not None and n is not None) else None,
        "raw_r": raw_r,
        "r": r,
        "audit_pass": audit_pass,
        "audit_fail_reasons": reasons,
        "top_logprobs_count": len(entries),
    }


def compare_block_fields(errors: list[str], label: str, stored: dict, recomputed: dict, keys: list[str]):
    for key in keys:
        a = stored.get(key)
        b = recomputed.get(key)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
            if not close_num(a, b):
                errors.append(f"{label}.{key}: stored={a} recomputed={b}")
        elif isinstance(a, dict) and isinstance(b, dict):
            if set(a) != set(b):
                errors.append(f"{label}.{key}: key set differs")
            else:
                for k in a:
                    va, vb = a[k], b[k]
                    if isinstance(va, (int, float)) and isinstance(vb, (int, float)) and not isinstance(va, bool):
                        if not close_num(va, vb):
                            errors.append(f"{label}.{key}.{k}: stored={va} recomputed={vb}")
                    elif va != vb:
                        errors.append(f"{label}.{key}.{k}: stored={va} recomputed={vb}")
        elif a != b:
            errors.append(f"{label}.{key}: stored={a!r} recomputed={b!r}")


def run_verification() -> dict:
    verification = core.verify_dataset()
    add_check(
        "dataset_invariants",
        verification.get("passed") is True,
        fmt_errors(verification.get("errors") or []),
    )
    examples = core.load_dataset()["datasets"][0]["examples"]
    planned_ids = verification["planned_call_ids"]
    pilot_ids = verification["pilot_call_ids"]
    yes_ids = verification["yes_ids"]
    no_ids = verification["no_ids"]

    # ---- OUT.jsonl ------------------------------------------------------
    out_errors = []
    out_rows = []
    if not OUT_PATH.exists():
        add_check("out_jsonl_30_lines_dataset_order", False, "OUT.jsonl missing")
    else:
        lines = OUT_PATH.read_text(encoding="utf-8").splitlines()
        if len(lines) != 30:
            out_errors.append(f"OUT.jsonl has {len(lines)} lines, expected 30")
        for lineno, line in enumerate(lines[:30], 1):
            if not line.strip():
                out_errors.append(f"OUT line {lineno} empty")
                continue
            try:
                row = strict_json_loads(line)
            except ValueError as exc:
                out_errors.append(f"OUT line {lineno} invalid JSON: {exc}")
                continue
            if not isinstance(row, dict):
                out_errors.append(f"OUT line {lineno} not an object")
                continue
            out_rows.append(row)
        add_check("out_jsonl_30_lines_dataset_order", len(lines) == 30 and len(out_rows) == 30, fmt_errors(out_errors))

    # dataset order and fixed fields
    order_errors = []
    if len(out_rows) == 30:
        for i, (row, ex) in enumerate(zip(out_rows, examples)):
            row_idx = ex["metadata_row_index"]
            if row.get("row_index") != row_idx:
                order_errors.append(f"row {i}: row_index {row.get('row_index')} != {row_idx}")
            if str(row.get("item_id")) != str(ex.get("metadata_item_id", row_idx)):
                order_errors.append(f"row {i}: item_id {row.get('item_id')} mismatch")
            if row.get("prompt") != ex.get("input"):
                order_errors.append(f"row {i}: prompt differs from staged input")
            if row.get("prompt_sha256") != ex.get("metadata_prompt_sha256_a"):
                order_errors.append(f"row {i}: prompt_sha256 mismatch")
            if row.get("prompt_bytes") != ex.get("metadata_prompt_bytes_a"):
                order_errors.append(f"row {i}: prompt_bytes mismatch")
            if row.get("question") != ex.get("metadata_question"):
                order_errors.append(f"row {i}: question mismatch")
            if row.get("passage") != ex.get("metadata_passage"):
                order_errors.append(f"row {i}: passage mismatch")
            if row.get("gold_label") != ex.get("output") or row.get("gold_answer_bool") != ex.get("metadata_gold_answer_bool"):
                order_errors.append(f"row {i}: gold label/bool mismatch")
            if row["call_a"].get("call_id") != str(ex["metadata_call_id_a"]) or row["call_b"].get("call_id") != str(ex["metadata_call_id_b"]):
                order_errors.append(f"row {i}: call ids mismatch")
    else:
        order_errors.append("OUT rows unavailable")
    add_check("out_item_fields_match_dataset", not order_errors, fmt_errors(order_errors))

    # raw records
    raw_records, raw_info = core.load_raw_records(RAW_PATH)
    raw_by_id, raw_dups = core.records_by_id(raw_records)
    raw_errors = []
    if raw_dups:
        raw_errors.append("duplicate raw record ids: " + ", ".join(sorted(set(raw_dups))))
    if len(raw_records) > 60:
        raw_errors.append(f"raw records {len(raw_records)} exceed cap 60")
    extra_ids = sorted([rid for rid in raw_by_id if rid not in planned_ids])
    if extra_ids:
        raw_errors.append("raw record ids outside planned set: " + ", ".join(extra_ids))
    if len(set(planned_ids)) != 60 or len(planned_ids) != 60:
        raw_errors.append("planned id set is not 60 unique ids")
    add_check("raw_records_unique_planned_le_60", not raw_errors and raw_info.get("invalid_middle_lines") == [], fmt_errors(raw_errors))

    # uncalled null fields and answer texts
    uncalled_errors = []
    answer_errors = []
    for row in out_rows:
        for slot in ("call_a", "call_b"):
            call = row[slot]
            cid = call.get("call_id")
            rec = raw_by_id.get(cid)
            if call.get("called") is True:
                if rec is None:
                    uncalled_errors.append(f"{cid}: called True but no raw record")
                    continue
                if call.get("ok") != rec.get("ok"):
                    uncalled_errors.append(f"{cid}: ok field differs from raw")
                expected_ans = rec.get("text") if rec.get("ok") is True else None
                got_ans = row["answer_text_a"] if slot == "call_a" else row["answer_text_b"]
                if got_ans != expected_ans:
                    answer_errors.append(f"{cid}: OUT answer_text {got_ans!r} != raw text {expected_ans!r}")
                if rec.get("ok") is not True and got_ans is not None:
                    answer_errors.append(f"{cid}: failed call has non-null answer_text")
            else:
                if rec is not None:
                    uncalled_errors.append(f"{cid}: uncalled in OUT but raw record exists")
                ans = row["answer_text_a"] if slot == "call_a" else row["answer_text_b"]
                if ans is not None:
                    uncalled_errors.append(f"{cid}: uncalled answer_text not null")
                numeric_checks = ["cost_usd", "usage_prompt_tokens", "usage_completion_tokens", "cost_estimate_usd",
                                  "y", "n", "L", "T", "O", "raw_r", "r", "top_logprobs_count",
                                  "sentinel_entry_count", "sampled_reported_probability", "sampled_logprob"]
                for key in numeric_checks:
                    if call.get(key) is not None:
                        uncalled_errors.append(f"{cid}: uncalled call field {key} is not null")
                flag_null_checks = ["sampled_token", "sampled_class", "provider", "provider_is_parasail",
                                    "audit_pass", "audit_fail_reasons", "ok"]
                for key in flag_null_checks:
                    if call.get(key) is not None:
                        uncalled_errors.append(f"{cid}: uncalled call field {key} is not null")
                if call.get("readable") is not False:
                    uncalled_errors.append(f"{cid}: uncalled readable should be False")
                if call.get("listed_entries") != []:
                    uncalled_errors.append(f"{cid}: uncalled listed_entries not empty")
        # item-level nulls if no calls made
        c_a = row["call_a"].get("called") is True
        c_b = row["call_b"].get("called") is True
        if not c_a and not c_b:
            for key in ("item_cost_usd", "item_cost_estimate_usd", "sampled_token_a", "sampled_token_b",
                        "sampled_class_a", "sampled_class_b", "g", "g_c", "d", "pair_outcome"):
                if row.get(key) is not None:
                    uncalled_errors.append(f"item {row.get('item_id')}: uncalled item field {key} not null")
            for key in ("invalid_first_token_a", "invalid_first_token_b"):
                if row.get(key) is not None:
                    uncalled_errors.append(f"item {row.get('item_id')}: uncalled {key} not null")
        # item costs recompute
        costs = []
        for slot in ("call_a", "call_b"):
            if row[slot].get("called") is True:
                c = row[slot].get("cost_usd")
                if c is None:
                    uncalled_errors.append(f"item {row.get('item_id')}: called {slot} cost_usd null")
                else:
                    costs.append(float(c))
        expected_item_cost = sum(costs) if costs else None
        if not close_num(row.get("item_cost_usd"), expected_item_cost):
            uncalled_errors.append(f"item {row.get('item_id')}: item_cost_usd mismatch")
        ests = []
        for slot in ("call_a", "call_b"):
            if row[slot].get("called") is True:
                ests.append(float(row[slot].get("cost_estimate_usd") or 0.0))
                pt = float(row[slot].get("usage_prompt_tokens") or 0.0)
                ct = float(row[slot].get("usage_completion_tokens") or 0.0)
                expected_est = (pt * core.PRICE_PROMPT_USD_PER_M + ct * core.PRICE_COMP_USD_PER_M) / 1e6
                if not close_num(row[slot].get("cost_estimate_usd"), expected_est):
                    uncalled_errors.append(f"{row['item_id']} {slot}: cost_estimate formula mismatch")
        expected_item_est = sum(ests) if ests else None
        if not close_num(row.get("item_cost_estimate_usd"), expected_item_est):
            uncalled_errors.append(f"item {row.get('item_id')}: item_cost_estimate mismatch")
    add_check("out_uncalled_null_fields_and_item_costs", not uncalled_errors, fmt_errors(uncalled_errors))
    add_check("out_answer_texts_match_raw", not answer_errors, fmt_errors(answer_errors))

    # masses recomputed from listed_entries
    mass_errors = []
    audit_errors = []
    integrity_errors = []
    for row in out_rows:
        for slot in ("call_a", "call_b"):
            call = row[slot]
            if call.get("called") is not True:
                continue
            cid = call.get("call_id")
            rec = raw_by_id.get(cid)
            # top-level cheap consistency with raw top_logprobs len
            if rec is not None and call.get("readable") is True:
                entries_raw = rec.get("logprobs", {}).get("content", [{}])[0].get("top_logprobs") or []
                if call.get("top_logprobs_count") != len(entries_raw):
                    mass_errors.append(f"{cid}: top_logprobs_count != raw entries len")
            if call.get("readable") is not True:
                if call.get("audit_pass") is not False:
                    audit_errors.append(f"{cid}: unreadable call audit_pass not False")
                if call.get("audit_fail_reasons") not in (["call_failed"], [call.get("readable_reason")]):
                    audit_errors.append(f"{cid}: unreadable reason list {call.get('audit_fail_reasons')} != readable_reason")
                for key in ("L", "T", "y", "n", "O", "raw_r", "r"):
                    if call.get(key) is not None:
                        audit_errors.append(f"{cid}: unreadable {key} should be null")
                continue
            expected = expected_audit_from_out_call(call)
            for key in ("L", "T", "y", "n", "O", "raw_r", "r"):
                got = call.get(key)
                exp_val = expected[key]
                if exp_val is None:
                    if got is not None:
                        mass_errors.append(f"{cid}: {key} should be null, got {got}")
                elif not close_num(got, exp_val, 1e-9):
                    mass_errors.append(f"{cid}: {key} stored={got} recomputed={exp_val}")
            for i, e in enumerate(call.get("listed_entries") or []):
                lp = e.get("logprob")
                p = e.get("p")
                if lp is None or p is None:
                    if not e.get("malformed"):
                        mass_errors.append(f"{cid}: entry {i} missing lp/p but not malformed")
                    continue
                exp_p = 0.0 if lp <= -745.0 else math.exp(lp)
                if not close_num(p, exp_p, 1e-9):
                    mass_errors.append(f"{cid}: entry {i} stored p={p} exp(lp)={exp_p}")
                tok = e.get("token")
                cls = e.get("class")
                if not isinstance(tok, str) or cls != core.text_class(tok):
                    mass_errors.append(f"{cid}: entry {i} class {cls} != text_class({tok!r})")
            if expected["audit_pass"] != call.get("audit_pass"):
                audit_errors.append(f"{cid}: audit_pass stored={call.get('audit_pass')} recomputed={expected['audit_pass']}")
            if expected["audit_fail_reasons"] != (call.get("audit_fail_reasons") or []):
                audit_errors.append(f"{cid}: reasons stored={call.get('audit_fail_reasons')} recomputed={expected['audit_fail_reasons']}")
            if expected["malformed"] != any(e.get("malformed") for e in call.get("listed_entries") or []):
                audit_errors.append(f"{cid}: malformed flag mismatch")
            if call.get("sentinel_entry_count") != expected["sentinel"]:
                audit_errors.append(f"{cid}: sentinel count stored={call.get('sentinel_entry_count')} recomputed={expected['sentinel']}")
            if call.get("duplicate_listed_tokens") != expected["duplicate_tokens"]:
                audit_errors.append(f"{cid}: duplicate token count mismatch")
            # sampler diagnostics vs raw
            if rec is not None:
                if call.get("sampled_token") != rec.get("logprobs", {}).get("content", [{}])[0].get("token") and rec.get("logprobs", {}).get("content", [{}])[0].get("token") is not None:
                    # raw token could be bytes-only; only flag when raw has a token string
                    if isinstance(rec.get("logprobs", {}).get("content", [{}])[0].get("token"), str):
                        integrity_errors.append(f"{cid}: sampled_token differs from raw first token")
                # tokenizer mismatch list should equal derived from entries
                derived = []
                for e in call.get("listed_entries") or []:
                    tid = e.get("token_id")
                    if isinstance(tid, int) and not isinstance(tid, bool) and e.get("token") is not None:
                        tid_cls = core.id_class(tid, yes_ids, no_ids)
                        if tid_cls != e.get("class"):
                            derived.append({"token_id": tid, "token": e.get("token"),
                                            "text_class": e.get("class"), "id_class": tid_cls})
                if derived != (call.get("tokenizer_identity_mismatches") or []):
                    integrity_errors.append(f"{cid}: tokenizer identity mismatch list differs")
            if call.get("provider_is_parasail") is not (core.provider_is_parasail(call.get("provider"))
                                                        if call.get("provider") not in (None, "") else None):
                integrity_errors.append(f"{cid}: provider_is_parasail inconsistent")
    add_check("out_readable_recompute_masses_within_1e9", not mass_errors, fmt_errors(mass_errors))
    add_check("out_audit_flags_consistent", not audit_errors and not integrity_errors, fmt_errors(audit_errors + integrity_errors))

    # pair flags and identity
    pair_flag_errors = []
    for row in out_rows:
        ca, cb = row["call_a"], row["call_b"]
        readable_a = ca.get("readable") is True
        readable_b = cb.get("readable") is True
        both = readable_a and readable_b
        audit_a = ca.get("audit_pass") is True
        audit_b = cb.get("audit_pass") is True
        usable = both and audit_a and audit_b
        if row["both_readable"] != both:
            pair_flag_errors.append(f"item {row['item_id']}: both_readable mismatch")
        if row["usable_audited_item"] != usable:
            pair_flag_errors.append(f"item {row['item_id']}: usable mismatch")
        sca = ca.get("sampled_class")
        scb = cb.get("sampled_class")
        valid = both and sca in ("Yes", "No") and scb in ("Yes", "No")
        if row["valid_pair"] != valid:
            pair_flag_errors.append(f"item {row['item_id']}: valid_pair mismatch")
        flip = valid and sca != scb
        if row["flip_flag"] != flip:
            pair_flag_errors.append(f"item {row['item_id']}: flip_flag mismatch")
        fl_usable = usable and flip
        if row["flip_flag_usable_audited"] != fl_usable:
            pair_flag_errors.append(f"item {row['item_id']}: flip_flag_usable mismatch")
        inv_a = None if not (ca.get("called") is True and readable_a) else (sca == "invalid")
        inv_b = None if not (cb.get("called") is True and readable_b) else (scb == "invalid")
        if row.get("invalid_first_token_a") != inv_a or row.get("invalid_first_token_b") != inv_b:
            pair_flag_errors.append(f"item {row['item_id']}: invalid_first_token flags mismatch")
        outcome = core.pair_outcome(sca, scb) if usable else None
        if row["pair_outcome"] != outcome:
            pair_flag_errors.append(f"item {row['item_id']}: outcome {row['pair_outcome']} != {outcome}")
        k = usable and outcome == "Yes+No"
        ccomp = usable and (((sca == "Yes") != (scb == "Yes")) and "Yes" in (sca, scb))
        eoff = usable and (((sca == "Yes" and scb == "invalid") or (scb == "Yes" and sca == "invalid")))
        if row["counts_into_K"] != k or row["counts_into_Ccomp"] != ccomp or row["counts_into_Eoff"] != eoff:
            pair_flag_errors.append(f"item {row['item_id']}: counts_into flags mismatch")
        same_label = both and sca == scb and sca in ("Yes", "No")
        same_tok = (both and ca.get("sampled_token") is not None and cb.get("sampled_token") is not None
                    and ca.get("sampled_token") == cb.get("sampled_token"))
        same_text = both and ca.get("answer_text") == cb.get("answer_text")
        if row["same_label_flag"] != same_label or row["same_first_token_flag"] != same_tok or row["same_answer_text_flag"] != same_text:
            pair_flag_errors.append(f"item {row['item_id']}: same_* flags mismatch")
        if usable:
            ya, na, yb, nb = ca.get("y"), ca.get("n"), cb.get("y"), cb.get("n")
            ra, rb = ca.get("r"), cb.get("r")
            if None in (ya, na, yb, nb, ra, rb):
                pair_flag_errors.append(f"item {row['item_id']}: usable but masses/residual missing")
                continue
            g = ya * nb + na * yb
            g_c = ya * (1 - yb) + (1 - ya) * yb
            d_raw = ya * rb + yb * ra
            if not close_num(row["g"], g) or not close_num(row["g_c"], g_c) or not close_num(row["d"], d_raw):
                pair_flag_errors.append(f"item {row['item_id']}: g/g_c/d mismatch stored {row['g']},{row['g_c']},{row['d']} vs {g},{g_c},{d_raw}")
            if abs((g_c - g) - d_raw) > 1e-8:
                pair_flag_errors.append(f"item {row['item_id']}: identity residual {abs((g_c-g)-d_raw)}")
        else:
            for key in ("g", "g_c", "d", "pair_outcome"):
                if row.get(key) is not None:
                    pair_flag_errors.append(f"item {row['item_id']}: nonusable field {key} not null")
    add_check("out_pair_flags_and_identity", not pair_flag_errors, fmt_errors(pair_flag_errors))

    # ---- calibration_results.json --------------------------------------
    cal_errors = []
    if not CAL_PATH.exists():
        add_check("calibration_results_present", False, "calibration_results.json missing")
        cal = {}
    else:
        try:
            cal = strict_json_loads(CAL_PATH.read_text(encoding="utf-8"))
        except ValueError as exc:
            add_check("calibration_results_present", False, str(exc))
            cal = {}
        else:
            add_check("calibration_results_present", isinstance(cal, dict), "loaded")

    required_top = ["protocol", "inputs", "calls", "audit", "integrity", "class_frequency",
                    "invalid_token_counts", "usable_audited", "pair_level", "auxiliary",
                    "verdict", "secondary_flip_check", "verdict_notes", "cost", "limitations"]
    missing_top = [k for k in required_top if not isinstance(cal, dict) or k not in cal]
    add_check("calibration_top_keys_present", not missing_top, fmt_errors(["missing: " + ", ".join(missing_top)]))

    if not cal:
        report = {
            "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "overall_pass": False,
            "n_checks": len(CHECKS),
            "failed_count": sum(1 for c in CHECKS if not c["passed"]),
            "checks": CHECKS,
        }
        core.write_json(CHECKS_PATH, report)
        return report

    # recompute blocks from OUT rows
    readable_calls = []
    for row in out_rows:
        for slot in ("call_a", "call_b"):
            c = row[slot]
            if c.get("called") is True and c.get("readable") is True:
                readable_calls.append(c)

    recomputed_audit = analyze.compute_audit_block(readable_calls)
    recomputed_integrity = analyze.compute_integrity_block(readable_calls)
    recomputed_class = analyze.compute_class_frequency(readable_calls)
    recomputed_invalid = analyze.compute_invalid_token_counts(readable_calls)
    recomputed_usable = analyze.compute_usable_block(out_rows)
    recomputed_pair = analyze.compute_pair_level(out_rows)
    recomputed_aux = analyze.compute_auxiliary(out_rows, readable_calls)

    audit_cmp_errors = []
    compare_block_fields(audit_cmp_errors, "audit", cal["audit"], recomputed_audit,
                         ["readable_count", "audit_pass_count", "audit_fail_count",
                          "fail_reason_counts", "audit_pass_call_ids", "audit_fail_call_ids",
                          "top_logprobs_count_distribution", "sentinel_entries_total",
                          "calls_with_sentinel_entries", "duplicate_listed_token_calls",
                          "first_entry_is_sampled_count", "class_presence_counts",
                          "calls_with_fewer_than_20_entries", "calls_with_more_than_20_entries"])
    compare_block_fields(audit_cmp_errors, "integrity", cal["integrity"], recomputed_integrity,
                         ["sampled_token_in_list_failures", "sampled_exp_match_failures",
                          "tokenizer_identity_mismatches"])
    add_check("audit_and_integrity_recompute_from_out", not audit_cmp_errors, fmt_errors(audit_cmp_errors))

    class_errors = []
    for cls_name in ("Yes", "No"):
        compare_block_fields(class_errors, "class_freq." + cls_name,
                             cal["class_frequency"][cls_name], recomputed_class[cls_name],
                             ["n_calls", "C_" + cls_name[0], "E_" + cls_name[0],
                              "SD_" + cls_name[0], "diff_" + cls_name[0], "z_" + cls_name[0]])
        ct = cal["class_frequency"][cls_name]
        check_exists = ct.get("SD_" + cls_name[0], 0.0) > core.ZERO_EPS
        if ct.get("test_exists") != check_exists:
            class_errors.append(f"class_freq.{cls_name}.test_exists inconsistent")
        sd = ct.get("SD_" + cls_name[0], 0.0)
        if sd > 0:
            expected_z = ct["diff_" + cls_name[0]] / sd
            if not close_num(ct.get("z_" + cls_name[0]), expected_z, 1e-9):
                class_errors.append(f"class_freq.{cls_name}.z recompute mismatch")
        elif ct.get("z_" + cls_name[0]) is not None:
            class_errors.append(f"class_freq.{cls_name}.z should be null when SD=0")
    for k in ("missing_yes_calls", "missing_no_calls", "readable_calls_with_any_missing"):
        if cal["class_frequency"].get(k) != recomputed_class[k]:
            class_errors.append(f"class_frequency.{k} mismatch")
    add_check("class_frequency_recompute", not class_errors, fmt_errors(class_errors))

    inv_errors = []
    ap = cal["invalid_token_counts"]["audit_pass"]
    rap = recomputed_invalid["audit_pass"]
    compare_block_fields(inv_errors, "invalid.audit_pass", ap, rap,
                         ["n_calls", "C_I_A", "E_I_A", "SD_I_A", "diff_I_A", "z_I_A",
                          "sampled_invalid_call_ids"])
    sd_ia = ap.get("SD_I_A", 0.0)
    if sd_ia > 0:
        if not close_num(ap.get("z_I_A"), ap["diff_I_A"] / sd_ia):
            inv_errors.append("invalid.audit_pass z recompute mismatch")
    elif ap.get("z_I_A") is not None:
        inv_errors.append("invalid.audit_pass z should be null")
    if ap.get("test_exists") != (sd_ia > core.ZERO_EPS):
        inv_errors.append("invalid.audit_pass test_exists mismatch")
    af = cal["invalid_token_counts"]["audit_fail"]
    raf = recomputed_invalid["audit_fail"]
    compare_block_fields(inv_errors, "invalid.audit_fail", af, raf,
                         ["n_calls", "C_I_F", "sampled_invalid_call_ids", "call_ids", "not_compared"])
    add_check("invalid_token_counts_recompute", not inv_errors, fmt_errors(inv_errors))

    usable_errors = []
    ucal = cal["usable_audited"]
    if ucal.get("n_items") != recomputed_usable["n_items"]:
        usable_errors.append(f"usable n_items {ucal.get('n_items')} != {recomputed_usable['n_items']}")
    if ucal.get("item_ids") != recomputed_usable["item_ids"]:
        usable_errors.append("usable item_ids differ")
    if ucal.get("usable_outcome_counts") != recomputed_usable["usable_outcome_counts"]:
        usable_errors.append("usable outcome counts differ")
    for ex_item, rec_item in zip(ucal.get("excluded_items") or [], recomputed_usable["excluded_items"]):
        if ex_item.get("item_id") != rec_item.get("item_id") or ex_item.get("reason") != rec_item.get("reason"):
            usable_errors.append("excluded items differ")
    add_check("usable_audited_recompute", not usable_errors, fmt_errors(usable_errors))

    # pair-level recompute, z values
    pair_errors = []
    pc = cal["pair_level"]
    rp = recomputed_pair
    keys_pair = ["n_items", "K", "S_g", "SD_g", "diff_K_minus_S_g", "z_g",
                 "C_comp", "S_gc", "SD_gc", "diff_Ccomp_minus_S_gc", "z_Ccomp",
                 "E_off", "D", "SD_D", "diff_Eoff_minus_D", "z_Eoff"]
    for key in keys_pair:
        if not close_num(pc.get(key), rp.get(key), 1e-9):
            pair_errors.append(f"pair_level.{key}: stored={pc.get(key)} recomputed={rp.get(key)}")
    if pc.get("K") != sum(1 for r in out_rows if r["counts_into_K"]):
        pair_errors.append("K != count counts_into_K")
    if pc.get("C_comp") != sum(1 for r in out_rows if r["counts_into_Ccomp"]):
        pair_errors.append("C_comp != count counts_into_Ccomp")
    if pc.get("E_off") != sum(1 for r in out_rows if r["counts_into_Eoff"]):
        pair_errors.append("E_off != count counts_into_Eoff")
    if pc.get("E_off") != pc.get("C_comp") - pc.get("K"):
        pair_errors.append("identity E_off != C_comp - K")
    if not pc.get("identity_checks", {}).get("E_off_equals_C_comp_minus_K"):
        pair_errors.append("pair_level identity flag false")
    if pc.get("identity_checks", {}).get("max_abs_residual_g_c_minus_g_minus_d", 0.0) > 1e-8:
        pair_errors.append("identity residual exceeds tolerance")
    # z recomputation from stored aggregates
    for zkey, obs_key, exp_key, sd_key in (
        ("z_g", "K", "S_g", "SD_g"),
        ("z_Ccomp", "C_comp", "S_gc", "SD_gc"),
        ("z_Eoff", "E_off", "D", "SD_D"),
    ):
        sd = float(pc.get(sd_key) or 0.0)
        delta = float(pc.get(obs_key) or 0.0) - float(pc.get(exp_key) or 0.0)
        if sd > 0:
            if not close_num(pc.get(zkey), delta / sd, 1e-9):
                pair_errors.append(f"pair_level.{zkey} z formula mismatch")
        elif pc.get(zkey) is not None:
            pair_errors.append(f"pair_level.{zkey} should be null with SD=0")
    usable_rows = [r for r in out_rows if r["usable_audited_item"]]
    if pc.get("K") != sum(1 for r in usable_rows if r["flip_flag_usable_audited"]):
        pair_errors.append("K != usable flip_flag count")
    add_check("pair_level_and_z_recompute", not pair_errors, fmt_errors(pair_errors))

    aux_errors = []
    ac = cal["auxiliary"]
    ra = recomputed_aux
    int_keys = ["called_items", "items_both_readable", "same_label_twice_count",
                "same_label_twice_usable_audited", "same_answer_text_twice_count",
                "same_answer_text_twice_usable_audited", "same_first_token_twice_count",
                "same_first_token_twice_usable_audited", "valid_pairs_all_readable_items",
                "valid_pairs_usable_audited_items", "flip_count_all_valid_pairs",
                "flip_count_usable_audited_items", "invalid_first_tokens_all_readable_calls"]
    for key in int_keys:
        if ac.get(key) != ra.get(key):
            aux_errors.append(f"auxiliary.{key}: stored={ac.get(key)} recomputed={ra.get(key)}")
    for key in ("agreement_rate_same_label", "agreement_rate_same_text",
                "agreement_rate_same_label_usable_audited", "flip_rate_all_valid_pairs",
                "flip_rate_usable_audited_items"):
        a, b = ac.get(key), ra.get(key)
        if a is None or b is None:
            if (a is None) != (b is None):
                aux_errors.append(f"auxiliary.{key} null mismatch")
            continue
        for sub in ("n", "k", "p", "center", "half", "lo", "hi"):
            if not close_num(a.get(sub), b.get(sub), 1e-9):
                aux_errors.append(f"auxiliary.{key}.{sub} mismatch")
    add_check("auxiliary_counts_and_rates_recompute", not aux_errors, fmt_errors(aux_errors))

    # calls block recompute and cost/provider consistency
    calls_errors = []
    recomputed_calls = analyze.compute_calls_block(out_rows, planned_ids, raw_records, raw_info, raw_by_id)
    cc = cal["calls"]
    for key in ("paid_record_count", "records_present_count", "planned_count", "ok_true_count",
                "ok_false_count"):
        if cc.get(key) != recomputed_calls[key]:
            calls_errors.append(f"calls.{key} stored={cc.get(key)} recomputed={recomputed_calls[key]}")
    if sorted(cc.get("ok_true_ids") or []) != sorted(recomputed_calls["ok_true_ids"]):
        calls_errors.append("ok_true_ids differ")
    if sorted(cc.get("ok_false_ids") or []) != sorted(recomputed_calls["ok_false_ids"]):
        calls_errors.append("ok_false_ids differ")
    if sorted(cc.get("missing_ids") or []) != sorted(recomputed_calls["missing_ids"]):
        calls_errors.append("missing_ids differ")
    if cc.get("readable_call_count") != recomputed_calls["readable_call_count"]:
        calls_errors.append("readable_call_count differs")
    ow = cc.get("ok_true_without_readable_top_logprobs") or {}
    if ow.get("count") != recomputed_calls["ok_true_without_readable_top_logprobs"]["count"]:
        calls_errors.append("ok_true_without_readable_top_logprobs count differs")
    if ow.get("call_ids") != recomputed_calls["ok_true_without_readable_top_logprobs"]["call_ids"]:
        calls_errors.append("ok_true_without_readable_top_logprobs ids differ")
    if sorted(cc.get("provider_raw_values") or [], key=str) != sorted(recomputed_calls["provider_raw_values"], key=str):
        calls_errors.append("provider_raw_values differ")
    if cc.get("provider_value_counts") != recomputed_calls["provider_value_counts"]:
        calls_errors.append("provider_value_counts differ")
    if cc.get("provider_field_present_count") != recomputed_calls["provider_field_present_count"]:
        calls_errors.append("provider_field_present_count differs")
    if cc.get("provider_pin_holds") != recomputed_calls["provider_pin_holds"]:
        calls_errors.append("provider_pin_holds differs")
    if cc.get("provider_pin_holds") != all(
        isinstance(r.get("provider"), str) and core.provider_is_parasail(r["provider"])
        for r in raw_records if r.get("ok") is True
    ):
        calls_errors.append("provider_pin_holds not equal to raw-provider check")
    for key in ("total_cost_usd", "total_cost_estimate_usd"):
        if not close_num(cc.get(key), recomputed_calls[key], 1e-9):
            calls_errors.append(f"calls.{key} mismatch stored={cc.get(key)} recomputed={recomputed_calls[key]}")
    for key in ("prompt_tokens", "completion_tokens"):
        if not close_num(cc.get("usage_totals", {}).get(key), recomputed_calls["usage_totals"][key], 1e-9):
            calls_errors.append(f"usage_totals.{key} mismatch")
    # per-call costs length 60 and cost/provider equal OUT
    per_list = cc.get("per_call_costs") or []
    if len(per_list) != 60:
        calls_errors.append(f"per_call_costs len {len(per_list)} != 60")
    lookup = {}
    for row in out_rows:
        lookup[row["call_a"]["call_id"]] = row["call_a"]
        lookup[row["call_b"]["call_id"]] = row["call_b"]
    for entry in per_list:
        cid = entry.get("call_id")
        call = lookup.get(cid)
        if call is None:
            calls_errors.append(f"per_call {cid} unknown")
            continue
        if entry.get("called") != (call.get("called") is True):
            calls_errors.append(f"per_call {cid} called flag mismatch")
        if call.get("called") is True:
            if not close_num(entry.get("cost_usd"), call.get("cost_usd"), 1e-12):
                calls_errors.append(f"per_call {cid} cost_usd mismatch")
            if not close_num(entry.get("cost_estimate_usd"), call.get("cost_estimate_usd"), 1e-12):
                calls_errors.append(f"per_call {cid} estimate mismatch")
            if entry.get("provider") != call.get("provider"):
                calls_errors.append(f"per_call {cid} provider mismatch")
        else:
            for k in ("cost_usd", "cost_estimate_usd", "ok", "provider"):
                if entry.get(k) is not None:
                    calls_errors.append(f"per_call {cid} uncalled {k} not null")
    # OUT provider fields equal raw record providers for called records
    for row in out_rows:
        for slot in ("call_a", "call_b"):
            cid = row[slot]["call_id"]
            rec = raw_by_id.get(cid)
            if row[slot].get("called") is True and rec is not None:
                if row[slot].get("provider") != rec.get("provider"):
                    calls_errors.append(f"{cid}: OUT provider != raw provider")
    add_check("calls_block_and_provider_recompute", not calls_errors, fmt_errors(calls_errors))

    # cost cap
    cost = cal["cost"]
    cost_errors = []
    recorded = float(cost.get("recorded_cost_usd") or 0.0)
    estimated = float(cost.get("estimated_cost_usd") or 0.0)
    if recorded >= 0.10 or not cost.get("recorded_under_cap"):
        cost_errors.append(f"recorded cost {recorded} not under cap")
    if estimated >= 0.10 or not cost.get("estimated_under_cap"):
        cost_errors.append(f"estimated cost {estimated} not under cap")
    if not cost.get("both_under_cap"):
        cost_errors.append("both_under_cap false")
    if not close_num(recorded, recomputed_calls["total_cost_usd"], 1e-9):
        cost_errors.append("cost.recorded_cost_usd != recomputed")
    if not close_num(estimated, recomputed_calls["total_cost_estimate_usd"], 1e-9):
        cost_errors.append("cost.estimated_cost_usd != recomputed")
    add_check("cost_totals_under_0.10_usd", not cost_errors, fmt_errors(cost_errors))

    # pilot gate recompute
    pilot_gate = core.compute_pilot_gate(raw_by_id, pilot_ids, yes_ids, no_ids)
    pilot_errors = []
    stored_file = None
    if PILOT_GATE_PATH.exists():
        try:
            stored_file = strict_json_loads(PILOT_GATE_PATH.read_text(encoding="utf-8"))
        except ValueError as exc:
            pilot_errors.append("pilot_gate.json invalid: " + str(exc))
    else:
        pilot_errors.append("pilot_gate.json missing")
    if stored_file is not None and stored_file.get("gate") != pilot_gate["gate"]:
        pilot_errors.append(f"pilot_gate.json gate {stored_file.get('gate')} != recomputed {pilot_gate['gate']}")
    if stored_file is not None and len(stored_file.get("diagnostics") or []) != 8:
        pilot_errors.append("pilot_gate.json diagnostics len != 8")
    if cal.get("pilot_gate", {}).get("gate") != pilot_gate["gate"]:
        pilot_errors.append("calibration_results.pilot_gate gate != recomputed")
    add_check("pilot_gate_matches_recompute", not pilot_errors, fmt_errors(pilot_errors))

    # verdict rule recompute
    verdict_errors = []
    recomputed_verdict = analyze.compute_verdict(
        pilot_gate, cal.get("pilot_gate_stored"), recomputed_calls, recomputed_audit,
        recomputed_integrity, recomputed_usable, recomputed_class, recomputed_invalid,
        recomputed_pair,
    )
    stored_verdict = cal.get("verdict") or {}
    if stored_verdict.get("value") not in ("consistent", "contradicted", "no difference", "cannot tell"):
        verdict_errors.append(f"verdict value {stored_verdict.get('value')!r} not in allowed categories")
    if stored_verdict.get("value") != recomputed_verdict["value"]:
        verdict_errors.append(f"verdict stored={stored_verdict.get('value')} recomputed={recomputed_verdict['value']}")
    if stored_verdict.get("reasons") != recomputed_verdict["reasons"]:
        verdict_errors.append(f"verdict reasons stored={stored_verdict.get('reasons')} recomputed={recomputed_verdict['reasons']}")
    if stored_verdict.get("decisive_Eoff_far_from_positive_D") != recomputed_verdict["decisive_Eoff_far_from_positive_D"]:
        verdict_errors.append("decisive Eoff flag mismatch")
    if stored_verdict.get("decisive_invalid_far_below_sum_r") != recomputed_verdict["decisive_invalid_far_below_sum_r"]:
        verdict_errors.append("decisive invalid flag mismatch")
    st_tests = {t.get("name"): t for t in stored_verdict.get("tests") or []}
    rt_tests = {t["name"]: t for t in recomputed_verdict["tests"]}
    if set(st_tests) != set(rt_tests):
        verdict_errors.append("verdict scored test names differ")
    else:
        for name, rt in rt_tests.items():
            stt = st_tests[name]
            for key in ("observed", "expected", "sd", "delta"):
                if not close_num(stt.get(key), rt[key], 1e-9):
                    verdict_errors.append(f"verdict test {name}.{key} mismatch")
            if (stt.get("z") is None) != (rt["z"] is None):
                verdict_errors.append(f"verdict test {name}.z null mismatch")
            elif stt.get("z") is not None and not close_num(stt["z"], rt["z"], 1e-9):
                verdict_errors.append(f"verdict test {name}.z mismatch")
            if stt.get("status") != rt["status"]:
                verdict_errors.append(f"verdict test {name}.status stored={stt.get('status')} recomputed={rt['status']}")
    # explicit precedence sanity from stored pieces
    val = stored_verdict.get("value")
    reasons = stored_verdict.get("reasons") or []
    departures = stored_verdict.get("departures") or []
    if val == "cannot tell":
        if not reasons or not all(r in ("pilot_gate_failed", "no_readable_top_logprobs",
                                         "top_logprobs_absent_in_some_successful_calls",
                                         "provider_field_not_parasail",
                                         "fewer_than_24_usable_audited_items",
                                         "more_than_10_readable_calls_with_missing_class")
                                        for r in reasons):
            verdict_errors.append("cannot tell reasons are not structural cannot codes")
    elif val == "contradicted" and not departures:
        verdict_errors.append("contradicted verdict without departures")
    elif val == "consistent" and departures:
        verdict_errors.append("consistent verdict with departures")
    add_check("verdict_category_matches_rule_recompute", not verdict_errors, fmt_errors(verdict_errors))

    # secondary flip check recompute
    sec_errors = []
    sec_stored = cal.get("secondary_flip_check") or {}
    sec_recomputed = analyze.compute_secondary_flip_check(recomputed_pair)
    for key in ("K", "S_g", "SD_g", "diff"):
        if not close_num(sec_stored.get(key), sec_recomputed[key], 1e-9):
            sec_errors.append(f"secondary.{key} mismatch")
    if (sec_stored.get("z_g") is None) != (sec_recomputed["z_g"] is None):
        sec_errors.append("secondary.z null mismatch")
    elif sec_stored.get("z_g") is not None and not close_num(sec_stored["z_g"], sec_recomputed["z_g"], 1e-9):
        sec_errors.append("secondary.z mismatch")
    if sec_stored.get("verdict") != sec_recomputed["verdict"]:
        sec_errors.append(f"secondary verdict stored={sec_stored.get('verdict')} recomputed={sec_recomputed['verdict']}")
    add_check("secondary_flip_check_recompute", not sec_errors, fmt_errors(sec_errors))

    # verdict_notes presence of key diagnostics
    note_errors = []
    notes = cal.get("verdict_notes") or {}
    for key in ("sampled_token_in_list_failures", "sampled_exp_match_failures",
                "tokenizer_identity_mismatches", "top_logprobs_count_distribution",
                "sentinel_entries_total", "duplicate_listed_token_calls", "pilot_gate_diagnostics",
                "secondary_flip_check_verdict"):
        if key not in notes:
            note_errors.append(f"verdict_notes missing {key}")
    if notes.get("verdict_value", cal.get("verdict", {}).get("value")) != cal.get("verdict", {}).get("value"):
        note_errors.append("verdict_notes.verdict_value != verdict.value")
    add_check("verdict_notes_diagnostics_present", not note_errors, fmt_errors(note_errors))

    # raw record structural sanity
    raw_errors2 = []
    for idx, rec in enumerate(raw_records):
        if not isinstance(rec.get("ok"), bool):
            raw_errors2.append(f"raw record {idx} ok not bool")
        if rec.get("ok") is True and rec.get("cost_usd") is None:
            raw_errors2.append(f"raw ok record {rec.get('id')} cost_usd missing")
        if rec.get("ok") is not True and rec.get("cost_usd") not in (None,):
            raw_errors2.append(f"raw failed record {rec.get('id')} has cost_usd")
    add_check("raw_record_fields_sane", not raw_errors2, fmt_errors(raw_errors2))

    passed = sum(1 for c in CHECKS if c["passed"])
    reported = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "overall_pass": passed == len(CHECKS),
        "n_checks": len(CHECKS),
        "passed_count": passed,
        "failed_count": len(CHECKS) - passed,
        "checks": CHECKS,
        "files_checked": ["OUT.jsonl", "calibration_results.json", "raw_calls.jsonl", "full_data_out.json", "pilot_gate.json"],
    }
    core.write_json(CHECKS_PATH, reported)
    return reported


def main(argv=None) -> int:
    report = run_verification()
    print(json.dumps({"overall_pass": report["overall_pass"], "n_checks": report["n_checks"],
                      "passed_count": report["passed_count"], "failed_count": report["failed_count"]}))
    if not report["overall_pass"]:
        for c in report["checks"]:
            if not c["passed"]:
                print("FAILED CHECK:", c["name"], "::", c["detail"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
