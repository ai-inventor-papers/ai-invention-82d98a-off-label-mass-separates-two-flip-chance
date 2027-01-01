#!/usr/bin/env python3
"""Independent re-derivation of the experiment's headline numbers.

This script deliberately does not import core.py, analyze.py or verify_outputs.py
and does not read the aggregate fields of calibration_results.json as input.
Every quantity below is rebuilt from raw_calls.jsonl and full_data_out.json,
then compared with the stored aggregate values only as a final cross-check.
"""
from __future__ import annotations

import json
import math
import random
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PROMED_M = 0.0300
COMP_M = 0.0300
CAP_USD = 0.10
Z_LIMIT = 2.0
XSD = 1e-12


def normalize(token: str) -> str:
    s = str(token).strip().rstrip(".,!?;:").strip()
    return s.lower()


def token_class(token: str | None) -> str | None:
    if token is None:
        return None
    n = normalize(token)
    if n == "yes":
        return "Yes"
    if n == "no":
        return "No"
    return "invalid"


def entry_token(entry: dict) -> str | None:
    tok = entry.get("token")
    if isinstance(tok, str):
        return tok
    b = entry.get("bytes")
    if isinstance(b, list) and all(isinstance(x, int) and 0 <= x <= 255 for x in b):
        return bytes(b).decode("utf-8", "replace")
    return None


def wilson_interval(k: int, n: int, z: float = 1.96) -> dict | None:
    if n == 0:
        return None
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    return {
        "n": n,
        "k": k,
        "p": p,
        "z": z,
        "center": center,
        "half": half,
        "lo": center - half,
        "hi": center + half,
    }


def parse_call(rec: dict) -> dict:
    """Parse one raw OpenRouter record at the first generated position."""
    ok = rec.get("ok") is True
    provider = rec.get("provider")
    provider_ok = isinstance(provider, str) and provider.strip().lower().split()[0:1] == ["parasail"]
    text = rec.get("text")
    lp = rec.get("logprobs")
    content = lp.get("content") if isinstance(lp, dict) else None
    first = content[0] if isinstance(content, list) and content and isinstance(content[0], dict) else None
    top = first.get("top_logprobs") if first is not None else None

    out = {
        "call_id": rec.get("id"),
        "ok": ok,
        "provider": provider,
        "provider_ok": provider_ok,
        "text": text,
        "cost_usd": float(rec.get("cost_usd", 0.0)),
        "usage_prompt_tokens": rec.get("usage", {}).get("prompt_tokens"),
        "usage_completion_tokens": rec.get("usage", {}).get("completion_tokens"),
        "readable": False,
        "readable_reason": None,
        "sampled_token": None,
        "sampled_class": None,
        "sampled_logprob": None,
        "top_count": 0,
        "first_entry_is_sampled": False,
        "sampled_in_top": False,
        "sampled_exp_match": False,
        "L": None,
        "T": None,
        "y": None,
        "n": None,
        "raw_r": None,
        "r": None,
        "audit_pass": False,
        "audit_fail_reasons": [],
        "sentinel_count": 0,
        "above_zero_count": 0,
        "duplicate_token_count": 0,
    }
    if not ok:
        out["readable_reason"] = "call_failed"
        return out
    if not isinstance(lp, dict):
        out["readable_reason"] = "logprobs_absent"
        return out
    if not isinstance(content, list) or not content or not isinstance(content[0], dict):
        out["readable_reason"] = "content_logprobs_absent"
        return out
    if not isinstance(top, list) or not top:
        out["readable_reason"] = "top_logprobs_list_absent_or_empty"
        return out

    out["readable"] = True
    out["top_count"] = len(top)
    sampled_token = entry_token(first)
    sampled_logprob = first.get("logprob")
    sampled_class = token_class(sampled_token)

    out["sampled_token"] = sampled_token
    out["sampled_class"] = sampled_class
    out["sampled_logprob"] = sampled_logprob
    if sampled_token is not None and top:
        out["first_entry_is_sampled"] = entry_token(top[0]) == sampled_token

    # Read every listed entry independently, sorting nothing and clamping nothing.
    entries = []
    malformed = 0
    sentinel = 0
    above_zero = 0
    tokens = []
    for e in top:
        if not isinstance(e, dict):
            malformed += 1
            continue
        tok = entry_token(e)
        lp_e = e.get("logprob")
        if tok is None or not isinstance(lp_e, (int, float)) or not math.isfinite(float(lp_e)):
            malformed += 1
            continue
        lpf = float(lp_e)
        tokens.append(tok)
        if lpf <= -9999.0:
            sentinel += 1
        if lpf > 1e-12:
            above_zero += 1
        entries.append((tok, lpf, math.exp(lpf) if lpf > -745.0 else 0.0, token_class(tok)))
    duplicate = len(tokens) - len(set(tokens))

    out["sentinel_count"] = sentinel
    out["above_zero_count"] = above_zero
    out["duplicate_token_count"] = duplicate

    # Diagnostic sampled-token checks (not audit criteria).
    if sampled_token is not None:
        match = [x for x in entries if x[0] == sampled_token]
        out["sampled_in_top"] = bool(match)
        if match:
            p_s = math.exp(float(sampled_logprob)) if sampled_logprob is not None and float(sampled_logprob) > -745.0 else 0.0
            out["sampled_exp_match"] = any(
                abs(p_e - p_s) <= 1e-9 + 1e-6 * max(p_e, p_s) for _, _, p_e, _ in match
            )

    reasons = []
    if malformed:
        reasons.append("malformed_logprob_or_token_entry")
    if above_zero:
        reasons.append("logprob_above_zero")
    if duplicate:
        reasons.append("duplicate_listed_token")

    L = math.fsum(p for _, _, p, _ in entries) if not malformed else None
    yes_sum = math.fsum(p for _, _, p, c in entries if c == "Yes")
    no_sum = math.fsum(p for _, _, p, c in entries if c == "No")
    present_yes = any(c == "Yes" for _, _, _, c in entries)
    present_no = any(c == "No" for _, _, _, c in entries)
    y = yes_sum if present_yes else None
    n = no_sum if present_no else None
    if not present_yes:
        reasons.append("missing_yes_class")
    if not present_no:
        reasons.append("missing_no_class")

    T = 1.0 - L if L is not None else None
    if T is not None and T > 0.01 + XSD:
        reasons.append("tail_above_0.01")
    if T is not None and T < -1e-9:
        reasons.append("listed_mass_exceeds_one")
    if not reasons and y is not None and n is not None:
        raw_r = 1.0 - y - n
        out["audit_pass"] = True
        out["r"] = max(0.0, raw_r)
        out["raw_r"] = raw_r

    out["L"] = L
    out["T"] = T
    out["y"] = y
    out["n"] = n
    out["audit_fail_reasons"] = reasons
    return out


def test_status(obs: float, exp: float, sd: float) -> dict:
    delta = obs - exp
    if sd > XSD:
        z = delta / sd
        status = "departure" if abs(z) > Z_LIMIT + XSD else "within_2sd"
        return {"observed": obs, "expected": exp, "sd": sd, "delta": delta, "z": z, "status": status}
    if abs(delta) <= 1e-7:
        return {"observed": obs, "expected": exp, "sd": sd, "delta": delta, "z": None, "status": "degenerate_no_test"}
    return {"observed": obs, "expected": exp, "sd": sd, "delta": delta, "z": None, "status": "departure_zero_spread_mismatch"}


def approx(a: float, b: float, tol: float = 1e-9) -> bool:
    return abs(float(a) - float(b)) <= tol * max(1.0, abs(float(a)), abs(float(b)))


def main() -> dict:
    dataset = json.loads((BASE / "full_data_out.json").read_text(encoding="utf-8"))
    examples = dataset["datasets"][0]["examples"]
    assert len(examples) == 30
    gold_yes = sum(ex["metadata_gold_label"] == "Yes" for ex in examples)
    gold_no = sum(ex["metadata_gold_label"] == "No" for ex in examples)
    assert gold_yes == 15 and gold_no == 15

    expected_ids = []
    for ex in examples:
        expected_ids.extend([ex["metadata_call_id_a"], ex["metadata_call_id_b"]])
    item_rows = {ex["metadata_item_id"]: ex for ex in examples}
    prompt_bytes = [int(ex["metadata_prompt_bytes_a"]) for ex in examples]
    identical_prompts = sum(
        ex["metadata_prompt_a"] == ex["metadata_prompt_b"] == ex["input"]
        and ex["metadata_prompts_byte_identical"] is True
        for ex in examples
    )

    raw = []
    for line in (BASE / "raw_calls.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            raw.append(json.loads(line))
    by_id = {rec["id"]: rec for rec in raw}
    assert len(raw) == len(by_id)

    parsed = {cid: parse_call(by_id[cid]) for cid in expected_ids if cid in by_id}

    missing_ids = [cid for cid in expected_ids if cid not in parsed]
    unexpected_ids = sorted(set(by_id) - set(expected_ids))
    ok_true = sum(rec.get("ok") is True for rec in raw)
    ok_false = sum(rec.get("ok") is False for rec in raw)
    provider_counts = Counter(str(rec.get("provider")) for rec in raw)
    provider_pin_holds = all(parsed[cid]["provider_ok"] for cid in expected_ids if cid in parsed) and len(parsed) == 60

    readable_ids = [cid for cid in expected_ids if parsed.get(cid, {}).get("readable")]
    ok_true_without_readable = sum(
        rec.get("ok") is True and not parsed.get(rec["id"], {}).get("readable", False)
        for rec in raw
        if rec["id"] in parsed
    )
    audit_pass = [p for p in parsed.values() if p["audit_pass"]]
    audit_fail = [p for p in parsed.values() if p["readable"] and not p["audit_pass"]]
    top_dist = Counter(str(p["top_count"]) for p in parsed.values() if p["readable"])
    fail_reason_counts = Counter(r for p in audit_fail for r in p["audit_fail_reasons"])
    L_vals = [p["L"] for p in parsed.values() if p["L"] is not None]
    T_vals = [p["T"] for p in parsed.values() if p["T"] is not None]
    max_T = max(T_vals) if T_vals else None
    sentinel_total = sum(p["sentinel_count"] for p in parsed.values())
    above_zero_total = sum(p["above_zero_count"] for p in parsed.values())
    duplicate_total = sum(p["duplicate_token_count"] for p in parsed.values())
    first_sampled = sum(p["first_entry_is_sampled"] for p in parsed.values() if p["readable"])
    sampled_in_list_count = sum(p["sampled_in_top"] for p in parsed.values() if p["readable"])
    sampled_exp_match_count = sum(p["sampled_exp_match"] for p in parsed.values() if p["readable"])
    missing_yes = sum(p["y"] is None for p in parsed.values() if p["readable"])
    missing_no = sum(p["n"] is None for p in parsed.values() if p["readable"])
    readable_missing_any = sum(
        p["y"] is None or p["n"] is None for p in parsed.values() if p["readable"]
    )

    # All readable calls with a numeric class mass enter the marginal comparisons.
    A_Y = [p for p in parsed.values() if p["readable"] and p["y"] is not None]
    A_N = [p for p in parsed.values() if p["readable"] and p["n"] is not None]
    C_Y = sum(p["sampled_class"] == "Yes" for p in A_Y)
    C_N = sum(p["sampled_class"] == "No" for p in A_N)
    E_Y = math.fsum(p["y"] for p in A_Y)
    E_N = math.fsum(p["n"] for p in A_N)
    SD_Y = math.sqrt(math.fsum(p["y"] * (1.0 - p["y"]) for p in A_Y))
    SD_N = math.sqrt(math.fsum(p["n"] * (1.0 - p["n"]) for p in A_N))
    yes_test = test_status(C_Y, E_Y, SD_Y)
    no_test = test_status(C_N, E_N, SD_N)
    yes_test["name"] = "yes_marginal"
    no_test["name"] = "no_marginal"

    AP = audit_pass
    C_I_A = sum(p["sampled_class"] == "invalid" for p in AP)
    E_I_A = math.fsum(p["r"] for p in AP if p["r"] is not None)
    SD_I_A = math.sqrt(math.fsum(p["r"] * (1.0 - p["r"]) for p in AP if p["r"] is not None))
    invalid_test = test_status(C_I_A, E_I_A, SD_I_A)
    invalid_test["name"] = "invalid_audit_pass"

    invalid_sampled_all = sum(p["sampled_class"] == "invalid" for p in parsed.values() if p["readable"])

    # Agreement / exact text / valid pairs, over both-readable items.
    items = []
    both_readable_count = 0
    same_label = 0
    same_label_usable = 0
    same_text = 0
    same_text_usable = 0
    same_first_token = 0
    valid_pairs = 0
    flip_count = 0
    outcome_counts = Counter()
    extra_word_records = []

    for ex in examples:
        item_id = ex["metadata_item_id"]
        a_id, b_id = ex["metadata_call_id_a"], ex["metadata_call_id_b"]
        pa, pb = parsed.get(a_id), parsed.get(b_id)
        both_readable = bool(pa and pb and pa["readable"] and pb["readable"])
        usable = bool(pa and pb and pa["audit_pass"] and pb["audit_pass"])
        ca = pa["sampled_class"] if pa else None
        cb = pb["sampled_class"] if pb else None
        txt_a = pa["text"] if pa else None
        txt_b = pb["text"] if pb else None
        tok_a = pa["sampled_token"] if pa else None
        tok_b = pb["sampled_token"] if pb else None

        sl = both_readable and ca in {"Yes", "No"} and ca == cb
        st = both_readable and txt_a == txt_b
        sf = both_readable and tok_a == tok_b
        valid = both_readable and ca in {"Yes", "No"} and cb in {"Yes", "No"}
        flip = valid and {ca, cb} == {"Yes", "No"}
        both_readable_count += int(both_readable)
        same_label += int(sl)
        same_label_usable += int(sl and usable)
        same_text += int(st)
        same_text_usable += int(st and usable)
        same_first_token += int(sf)
        valid_pairs += int(valid)
        flip_count += int(flip)
        order = {"Yes": 0, "No": 1, "invalid": 2}
        if usable:
            outcome = "+".join(sorted([ca, cb], key=lambda c: order.get(c, 3)))
            outcome_counts[outcome] += 1
        item = {
            "item_id": item_id,
            "a_id": a_id,
            "b_id": b_id,
            "class_a": ca,
            "class_b": cb,
            "text_a": txt_a,
            "text_b": txt_b,
            "usable": usable,
            "valid": valid,
            "flip": flip,
            "same_label": sl,
            "same_text": st,
            "same_first_token": sf,
        }
        items.append(item)

    # Extra words after the first word (punctuation alone is not an extra word).
    for rec in raw:
        if rec.get("ok") is True and isinstance(rec.get("text"), str):
            words = re.findall(r"[A-Za-z]+", rec["text"])
            if len(words) > 1:
                extra_word_records.append({"call_id": rec["id"], "text": rec["text"]})

    # Pair-level quantities over usable audited items.
    pair_rows = []
    S_g = 0.0
    var_g = 0.0
    S_gc = 0.0
    var_gc = 0.0
    D = 0.0
    var_d = 0.0
    K = 0
    C_comp = 0
    E_off = 0
    residual_identity = 0.0
    for item in items:
        if not item["usable"]:
            continue
        pa, pb = parsed[item["a_id"]], parsed[item["b_id"]]
        y1, n1, r1 = pa["y"], pa["n"], pa["r"]
        y2, n2, r2 = pb["y"], pb["n"], pb["r"]
        g = y1 * n2 + n1 * y2
        g_c = y1 * (1.0 - y2) + (1.0 - y1) * y2
        d = y1 * r2 + y2 * r1
        pair_rows.append({"item_id": item["item_id"], "g": g, "g_c": g_c, "d": d})
        S_g += g
        var_g += g * (1.0 - g)
        S_gc += g_c
        var_gc += g_c * (1.0 - g_c)
        D += d
        var_d += d * (1.0 - d)
        residual_identity = max(residual_identity, abs((g_c - g) - d))
        ca, cb = item["class_a"], item["class_b"]
        K += int({ca, cb} == {"Yes", "No"})
        C_comp += int((ca == "Yes") ^ (cb == "Yes"))
        E_off += int((ca == "Yes" and cb == "invalid") or (ca == "invalid" and cb == "Yes"))

    SD_g = math.sqrt(var_g)
    SD_gc = math.sqrt(var_gc)
    SD_D = math.sqrt(var_d)
    flip_test = test_status(K, S_g, SD_g)
    flip_test["name"] = "K_vs_S_g_secondary"
    comp_test = test_status(C_comp, S_gc, SD_gc)
    comp_test["name"] = "complement"
    off_test = test_status(E_off, D, SD_D)
    off_test["name"] = "offlabel_gap"
    scored_tests = [yes_test, no_test, invalid_test, off_test, comp_test]

    # Verdict by the stated precedence, computed only from these rebuilt quantities.
    structural = {
        "pilot_gate_passed": all(
            parsed.get(cid, {}).get("readable") and parsed.get(cid, {}).get("provider_ok")
            for ex in examples[:4]
            for cid in (ex["metadata_call_id_a"], ex["metadata_call_id_b"])
        ),
        "provider_pin_holds": provider_pin_holds,
        "ok_true_without_readable_top_logprobs": ok_true_without_readable,
        "readable_calls_count": len(readable_ids),
        "usable_audited_items": sum(item["usable"] for item in items),
        "readable_calls_with_any_missing_class": readable_missing_any,
    }
    cant: list[str] = []
    if not structural["pilot_gate_passed"]:
        cant.append("pilot_gate_failed")
    if structural["readable_calls_count"] == 0:
        cant.append("no_readable_top_logprobs")
    if structural["ok_true_without_readable_top_logprobs"] > 0:
        cant.append("top_logprobs_absent_in_some_successful_calls")
    if not structural["provider_pin_holds"]:
        cant.append("provider_field_not_parasail")
    if structural["usable_audited_items"] < 24:
        cant.append("fewer_than_24_usable_audited_items")
    if structural["readable_calls_with_any_missing_class"] > 10:
        cant.append("more_than_10_readable_calls_with_missing_class")

    departures = [t["name"] for t in scored_tests if t["status"] != "within_2sd" and t["status"] != "degenerate_no_test"]
    if cant:
        verdict_value = "cannot tell"
        verdict_reasons = cant
    elif departures:
        verdict_value = "contradicted"
        verdict_reasons = [
            f"{t['name']}:abs_z_gt_2" if t["status"] == "departure" else f"{t['name']}:{t['status']}"
            for t in scored_tests
            if t["status"] == "departure" or t["status"].startswith("departure")
        ]
    else:
        near = lambda x: abs(x) <= 1e-6
        zero = lambda x: abs(x) <= XSD
        yes_zero = near(E_Y) and zero(SD_Y) and C_Y == 0
        no_zero = near(E_N) and zero(SD_N) and C_N == 0
        off_absent = (
            near(E_I_A) and zero(SD_I_A) and C_I_A == 0 and near(D)
            and zero(SD_D) and E_off == 0 and abs(S_gc - S_g) <= 1e-9
        )
        if yes_zero or no_zero or off_absent:
            verdict_value = "no difference"
            verdict_reasons = [
                n for n, flag in (("yes_zero", yes_zero), ("no_zero", no_zero), ("off_absent", off_absent)) if flag
            ]
        else:
            verdict_value = "consistent"
            verdict_reasons = ["all existing tests within 2 SD and structural checks pass"]

    decisive_Eoff = D > 1e-6 and off_test["status"] != "within_2sd" and off_test["status"] != "degenerate_no_test"
    decisive_invalid = E_I_A > 1e-6 and C_I_A < E_I_A and invalid_test["status"] != "within_2sd" and invalid_test["status"] != "degenerate_no_test"

    # Costs and usage from raw records.
    recorded_cost = math.fsum(float(r.get("cost_usd", 0.0)) for r in raw)
    estimated_cost = math.fsum(
        (float(r["usage"]["prompt_tokens"]) * PROMED_M + float(r["usage"]["completion_tokens"]) * COMP_M) / 1e6
        for r in raw
    )
    prompt_tokens_total = sum(int(r["usage"]["prompt_tokens"]) for r in raw)
    completion_tokens_total = sum(int(r["usage"]["completion_tokens"]) for r in raw)
    worst_bound = len(expected_ids) * (max(prompt_bytes) * PROMED_M + 16.0 * COMP_M) / 1e6

    agreement_label_ci = wilson_interval(same_label, 30)
    agreement_text_ci = wilson_interval(same_text, 30)
    flip_ci = wilson_interval(flip_count, valid_pairs)

    flip_item_id = next((it["item_id"] for it in items if it["flip"]), None)
    flip_item_detail = None
    if flip_item_id is not None:
        ex = item_rows[flip_item_id]
        it = next(it for it in items if it["item_id"] == flip_item_id)
        flip_item_detail = {
            "item_id": flip_item_id,
            "question": ex["metadata_question"],
            "gold_label": ex["metadata_gold_label"],
            "sampled_class_a": it["class_a"],
            "sampled_class_b": it["class_b"],
            "answer_text_a": it["text_a"],
            "answer_text_b": it["text_b"],
        }
    extra_word_records.sort(key=lambda x: x["call_id"])
    extra_ids = [x["call_id"] for x in extra_word_records]

    # Random placebo: draw sampled classes from each call's recorded y/n/residual
    # instead of using the actual sampled class. This is only an audit control.
    def random_draw_assignments(seed: int) -> dict:
        rng = random.Random(seed)
        assigned = {}
        for cid in expected_ids:
            p = parsed[cid]
            y, n = p["y"], p["n"]
            r = max(0.0, 1.0 - y - n) if p["audit_pass"] else 0.0
            u = rng.random()
            if u < y:
                assigned[cid] = "Yes"
            elif u < y + n:
                assigned[cid] = "No"
            else:
                assigned[cid] = "invalid"
        return assigned

    def draw_test_values(assigned: dict) -> dict:
        dcy = sum(assigned[p["call_id"]] == "Yes" for p in A_Y)
        dcn = sum(assigned[p["call_id"]] == "No" for p in A_N)
        dci = sum(assigned[p["call_id"]] == "invalid" for p in AP)
        dy = test_status(dcy, E_Y, SD_Y)
        dn = test_status(dcn, E_N, SD_N)
        di = test_status(dci, E_I_A, SD_I_A)
        dK = dC = dE = 0
        for ex in examples:
            ca = assigned[ex["metadata_call_id_a"]]
            cb = assigned[ex["metadata_call_id_b"]]
            dK += int({ca, cb} == {"Yes", "No"})
            dC += int((ca == "Yes") ^ (cb == "Yes"))
            dE += int((ca == "Yes" and cb == "invalid") or (ca == "invalid" and cb == "Yes"))
        dg = test_status(dK, S_g, SD_g)
        dc = test_status(dC, S_gc, SD_gc)
        de = test_status(dE, D, SD_D)
        tests = [
            (dy, "yes_marginal"),
            (dn, "no_marginal"),
            (di, "invalid_audit_pass"),
            (dg, "K_vs_S_g_secondary"),
            (dc, "complement"),
            (de, "offlabel_gap"),
        ]
        return {
            "counts": {"C_Y": dcy, "C_N": dcn, "C_I_A": dci, "K": dK, "C_comp": dC, "E_off": dE},
            "z": {"yes_marginal": dy["z"], "no_marginal": dn["z"], "invalid_audit_pass": di["z"],
                   "K_vs_S_g_secondary": dg["z"], "complement": dc["z"], "offlabel_gap": de["z"]},
            "departures": [name for t, name in tests if t["status"] == "departure"],
        }

    placebo_seed = 20270101
    placebo = draw_test_values(random_draw_assignments(placebo_seed))

    # Across 200 fixed placebo seeds, count how often the contradiction condition
    # (a marginal departure beyond 2 SD) appears by chance.
    marginal_departure_seeds = 0
    for seed in range(1, 201):
        vals = draw_test_values(random_draw_assignments(seed))
        if "yes_marginal" in vals["departures"] or "no_marginal" in vals["departures"]:
            marginal_departure_seeds += 1

    # Shuffle the actual sampled class labels across the 60 call slots. Marginal
    # totals stay fixed; pair-level counts then no longer follow the paired masses.
    actual_classes = [parsed[c]["sampled_class"] for c in expected_ids]
    rng = random.Random(placebo_seed)
    shuffled_labels = list(actual_classes)
    rng.shuffle(shuffled_labels)
    shuffled = dict(zip(expected_ids, shuffled_labels))
    shK = shC = shE = 0
    for ex in examples:
        ca = shuffled[ex["metadata_call_id_a"]]
        cb = shuffled[ex["metadata_call_id_b"]]
        shK += int({ca, cb} == {"Yes", "No"})
        shC += int((ca == "Yes") ^ (cb == "Yes"))
        shE += int((ca == "Yes" and cb == "invalid") or (ca == "invalid" and cb == "Yes"))
    sh_tests = {
        "K_vs_S_g_secondary": test_status(shK, S_g, SD_g),
        "complement": test_status(shC, S_gc, SD_gc),
        "offlabel_gap": test_status(shE, D, SD_D),
    }
    shuffled_pair_departures = [n for n, t in sh_tests.items() if t["status"] == "departure"]

    # Final cross-check against the stored aggregate values (not used as source).
    cal = json.loads((BASE / "calibration_results.json").read_text(encoding="utf-8"))
    mismatches = []

    def expect(label: str, got, want, numeric: bool = False, tol: float = 1e-9):
        if numeric:
            ok = approx(got, want, tol)
        else:
            ok = got == want
        if not ok:
            mismatches.append({"field": label, "recomputed": got, "stored": want})

    expect("verdict.value", verdict_value, cal["verdict"]["value"])
    expect("verdict.reasons", verdict_reasons, cal["verdict"]["reasons"])
    stored_tests = {t["name"]: t for t in cal["verdict"]["tests"]}
    for t in scored_tests:
        st = stored_tests[t["name"]]
        expect(f"verdict.tests.{t['name']}.observed", t["observed"], st["observed"], True)
        expect(f"verdict.tests.{t['name']}.expected", t["expected"], st["expected"], True)
        expect(f"verdict.tests.{t['name']}.sd", t["sd"], st["sd"], True)
        expect(f"verdict.tests.{t['name']}.z", t["z"], st["z"], True)
        expect(f"verdict.tests.{t['name']}.status", t["status"], st["status"])

    cf = cal["class_frequency"]
    expect("class_frequency.Yes.C_Y", C_Y, cf["Yes"]["C_Y"])
    expect("class_frequency.Yes.E_Y", E_Y, cf["Yes"]["E_Y"], True)
    expect("class_frequency.Yes.SD_Y", SD_Y, cf["Yes"]["SD_Y"], True)
    expect("class_frequency.Yes.z_Y", yes_test["z"], cf["Yes"]["z_Y"], True)
    expect("class_frequency.No.C_N", C_N, cf["No"]["C_N"])
    expect("class_frequency.No.E_N", E_N, cf["No"]["E_N"], True)
    expect("class_frequency.No.SD_N", SD_N, cf["No"]["SD_N"], True)
    expect("class_frequency.No.z_N", no_test["z"], cf["No"]["z_N"], True)
    expect("class_frequency.missing_yes_calls", missing_yes, cf["missing_yes_calls"])
    expect("class_frequency.missing_no_calls", missing_no, cf["missing_no_calls"])
    expect("class_frequency.readable_calls_with_any_missing", readable_missing_any, cf["readable_calls_with_any_missing"])

    inv = cal["invalid_token_counts"]["audit_pass"]
    expect("invalid_token_counts.audit_pass.n_calls", len(AP), inv["n_calls"])
    expect("invalid_token_counts.audit_pass.C_I_A", C_I_A, inv["C_I_A"])
    expect("invalid_token_counts.audit_pass.E_I_A", E_I_A, inv["E_I_A"], True)
    expect("invalid_token_counts.audit_pass.SD_I_A", SD_I_A, inv["SD_I_A"], True)
    expect("invalid_token_counts.audit_pass.z_I_A", invalid_test["z"], inv["z_I_A"], True)

    pv = cal["pair_level"]
    expect("pair_level.n_items", sum(item["usable"] for item in items), pv["n_items"])
    expect("pair_level.K", K, pv["K"])
    expect("pair_level.S_g", S_g, pv["S_g"], True)
    expect("pair_level.SD_g", SD_g, pv["SD_g"], True)
    expect("pair_level.z_g", flip_test["z"], pv["z_g"], True)
    expect("pair_level.C_comp", C_comp, pv["C_comp"])
    expect("pair_level.S_gc", S_gc, pv["S_gc"], True)
    expect("pair_level.SD_gc", SD_gc, pv["SD_gc"], True)
    expect("pair_level.z_Ccomp", comp_test["z"], pv["z_Ccomp"], True)
    expect("pair_level.E_off", E_off, pv["E_off"])
    expect("pair_level.D", D, pv["D"], True)
    expect("pair_level.SD_D", SD_D, pv["SD_D"], True)
    expect("pair_level.z_Eoff", off_test["z"], pv["z_Eoff"], True)
    expect("pair_level.E_off_equals_C_comp_minus_K", E_off == C_comp - K, pv["identity_checks"]["E_off_equals_C_comp_minus_K"])

    au = cal["auxiliary"]
    expect("auxiliary.called_items", len(items), au["called_items"])
    expect("auxiliary.items_both_readable", both_readable_count, au["items_both_readable"])
    expect("auxiliary.same_label_twice_count", same_label, au["same_label_twice_count"])
    expect("auxiliary.same_label_twice_usable_audited", same_label_usable, au["same_label_twice_usable_audited"])
    expect("auxiliary.same_answer_text_twice_count", same_text, au["same_answer_text_twice_count"])
    expect("auxiliary.same_answer_text_twice_usable_audited", same_text_usable, au["same_answer_text_twice_usable_audited"])
    expect("auxiliary.same_first_token_twice_count", same_first_token, au["same_first_token_twice_count"])
    expect("auxiliary.valid_pairs_all_readable_items", valid_pairs, au["valid_pairs_all_readable_items"])
    expect("auxiliary.flip_count_all_valid_pairs", flip_count, au["flip_count_all_valid_pairs"])
    expect("auxiliary.invalid_first_tokens_all_readable_calls", invalid_sampled_all, au["invalid_first_tokens_all_readable_calls"])
    expect("auxiliary.same_label.lo", agreement_label_ci["lo"], au["agreement_rate_same_label"]["lo"], True)
    expect("auxiliary.same_label.hi", agreement_label_ci["hi"], au["agreement_rate_same_label"]["hi"], True)
    expect("auxiliary.same_text.lo", agreement_text_ci["lo"], au["agreement_rate_same_text"]["lo"], True)
    expect("auxiliary.same_text.hi", agreement_text_ci["hi"], au["agreement_rate_same_text"]["hi"], True)
    expect("auxiliary.flip.lo", flip_ci["lo"], au["flip_rate_all_valid_pairs"]["lo"], True)
    expect("auxiliary.flip.hi", flip_ci["hi"], au["flip_rate_all_valid_pairs"]["hi"], True)

    expect("useable_outcome_counts", dict(outcome_counts), cal["usable_audited"]["usable_outcome_counts"])
    expect("audit.readable_count", len(readable_ids), cal["audit"]["readable_count"])
    expect("audit.audit_pass_count", len(audit_pass), cal["audit"]["audit_pass_count"])
    expect("audit.audit_fail_count", len(audit_fail), cal["audit"]["audit_fail_count"])
    expect("audit.top_logprobs_count_distribution", dict(top_dist), cal["audit"]["top_logprobs_count_distribution"])
    expect("audit.T_distribution.max", max_T, cal["audit"]["T_distribution"]["max"], True)
    expect("audit.T_distribution.min", min(T_vals), cal["audit"]["T_distribution"]["min"], True)
    expect("audit.L_distribution.min", min(L_vals), cal["audit"]["L_distribution"]["min"], True)
    expect("audit.L_distribution.max", max(L_vals), cal["audit"]["L_distribution"]["max"], True)
    expect("audit.sentinel_entries_total", sentinel_total, cal["audit"]["sentinel_entries_total"])
    expect("audit.duplicate_exact_entries_total", duplicate_total, cal["audit"]["duplicate_exact_entries_total"])
    expect("audit.first_entry_is_sampled_count", first_sampled, cal["audit"]["first_entry_is_sampled_count"])
    expect("audit.fail_reason_counts", dict(fail_reason_counts), cal["audit"]["fail_reason_counts"])

    callsec = cal["calls"]
    expect("calls.paid_record_count", len(raw), callsec["paid_record_count"])
    expect("calls.ok_true_count", ok_true, callsec["ok_true_count"])
    expect("calls.ok_false_count", ok_false, callsec["ok_false_count"])
    expect("calls.readable_call_count", len(readable_ids), callsec["readable_call_count"])
    expect("calls.provider_pin_holds", provider_pin_holds, callsec["provider_pin_holds"])
    expect("calls.total_cost_usd", round(recorded_cost, 8), callsec["total_cost_usd"], True)
    expect("calls.total_cost_estimate_usd", round(estimated_cost, 8), callsec["total_cost_estimate_usd"], True)
    expect("calls.usage_totals.prompt_tokens", float(prompt_tokens_total), callsec["usage_totals"]["prompt_tokens"], True)
    expect("calls.usage_totals.completion_tokens", float(completion_tokens_total), callsec["usage_totals"]["completion_tokens"], True)

    cst = cal["cost"]
    expect("cost.recorded_cost_usd", round(recorded_cost, 8), cst["recorded_cost_usd"], True)
    expect("cost.estimated_cost_usd", round(estimated_cost, 8), cst["estimated_cost_usd"], True)
    expect("cost.conservative_worst_case_bound_60_calls_usd", round(worst_bound, 7),
           cst["conservative_worst_case_bound_60_calls_usd"], True)
    expect("cost.recorded_under_cap", recorded_cost < CAP_USD, cst["recorded_under_cap"])
    expect("cost.estimated_under_cap", estimated_cost < CAP_USD, cst["estimated_under_cap"])
    sfv = "consistent" if flip_test["status"] == "within_2sd" else (
        "departed" if flip_test["status"] == "departure" else "zero spread mismatch"
    )
    expect("secondary_flip_check.verdict", sfv, cal["secondary_flip_check"]["verdict"])
    expect("secondary_flip_check.z_g", flip_test["z"], cal["secondary_flip_check"]["z_g"], True)

    result = {
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "method": "independent stdlib parse of raw_calls.jsonl + full_data_out.json; no core/analyze/verify imports",
        "dataset": {
            "n_items": len(examples),
            "gold_yes": gold_yes,
            "gold_no": gold_no,
            "prompt_copies_byte_identical": identical_prompts,
            "max_prompt_bytes": max(prompt_bytes),
        },
        "call_checks": {
            "records_total": len(raw),
            "unique_record_ids": len(by_id),
            "planned_ids": len(expected_ids),
            "missing_ids": missing_ids,
            "unexpected_ids": unexpected_ids,
            "ok_true": ok_true,
            "ok_false": ok_false,
            "provider_counts": dict(provider_counts),
            "provider_pin_holds": provider_pin_holds,
            "readable_call_count": len(readable_ids),
            "ok_true_without_readable_top_logprobs": ok_true_without_readable,
            "top_logprobs_count_distribution": dict(top_dist),
            "first_entry_is_sampled_count": first_sampled,
            "sampled_token_in_list_failures": len(readable_ids) - sampled_in_list_count,
            "sampled_exp_match_failures": len(readable_ids) - sampled_exp_match_count,
            "audit_pass_count": len(audit_pass),
            "audit_fail_count": len(audit_fail),
            "audit_fail_reason_counts": dict(fail_reason_counts),
            "missing_yes_class_calls": missing_yes,
            "missing_no_class_calls": missing_no,
            "readable_calls_with_any_missing_class": readable_missing_any,
            "invalid_sampled_first_tokens": invalid_sampled_all,
            "sentinel_entries": sentinel_total,
            "above_zero_logprob_entries": above_zero_total,
            "duplicate_listed_tokens": duplicate_total,
            "L_min": min(L_vals),
            "L_max": max(L_vals),
            "T_min": min(T_vals),
            "T_max": max_T,
            "T_max_rounded_5dp": round(max_T, 5),
            "usable_audited_items": sum(item["usable"] for item in items),
            "unusable_audited_item_ids": [it["item_id"] for it in items if not it["usable"]],
            "audit_pass_call_ids": sorted(p["call_id"] for p in audit_pass),
        },
        "agreement": {
            "same_label_count": same_label,
            "same_label_rate": same_label / 30,
            "same_label_wilson_95": agreement_label_ci,
            "same_label_usable_count": same_label_usable,
            "same_answer_text_count": same_text,
            "same_answer_text_rate": same_text / 30,
            "same_answer_text_wilson_95": agreement_text_ci,
            "same_first_token_count": same_first_token,
            "valid_pairs": valid_pairs,
            "flip_count": flip_count,
            "flip_rate": flip_count / valid_pairs if valid_pairs else None,
            "flip_rate_wilson_95": flip_ci,
            "pair_outcome_counts": dict(outcome_counts),
            "flip_item": flip_item_detail,
            "extra_words_records": extra_word_records,
            "extra_words_call_ids": extra_ids,
        },
        "marginal_results": {
            "Yes": {"n_calls": len(A_Y), "C_Y": C_Y, "E_Y": E_Y, "SD_Y": SD_Y, "z_Y": yes_test["z"], "status": yes_test["status"]},
            "No": {"n_calls": len(A_N), "C_N": C_N, "E_N": E_N, "SD_N": SD_N, "z_N": no_test["z"], "status": no_test["status"]},
            "invalid_audit_pass": {"n_calls": len(AP), "C_I_A": C_I_A, "E_I_A": E_I_A, "SD_I_A": SD_I_A,
                                   "z_I_A": invalid_test["z"], "status": invalid_test["status"]},
        },
        "pair_results": {
            "n_items": sum(item["usable"] for item in items),
            "K": K, "S_g": S_g, "SD_g": SD_g, "z_g": flip_test["z"], "K_status": flip_test["status"],
            "C_comp": C_comp, "S_gc": S_gc, "SD_gc": SD_gc, "z_Ccomp": comp_test["z"], "C_comp_status": comp_test["status"],
            "E_off": E_off, "D": D, "SD_D": SD_D, "z_Eoff": off_test["z"], "E_off_status": off_test["status"],
            "identity_E_off_equals_C_comp_minus_K": E_off == C_comp - K,
            "max_abs_residual_gc_minus_g_minus_d": residual_identity,
            "flip_item_ids": [it["item_id"] for it in items if it["usable"] and it["flip"]],
        },
        "verdict": {
            "value": verdict_value,
            "reasons": verdict_reasons,
            "tests": scored_tests,
            "structural_checks": structural,
            "decisive_Eoff_far_from_positive_D": decisive_Eoff,
            "decisive_invalid_far_below_sum_r": decisive_invalid,
            "precedence": "cannot tell > contradicted > no difference > consistent",
        },
        "costs": {
            "price_snapshot_usd_per_million": {"prompt": PROMED_M, "completion": COMP_M},
            "total_paid_calls": len(raw),
            "recorded_cost_usd_sum": recorded_cost,
            "recorded_cost_usd_rounded": round(recorded_cost, 8),
            "estimated_cost_usd_sum": estimated_cost,
            "estimated_cost_usd_rounded": round(estimated_cost, 8),
            "recorded_under_cap": recorded_cost < CAP_USD,
            "estimated_under_cap": estimated_cost < CAP_USD,
            "usage_totals": {"prompt_tokens": prompt_tokens_total, "completion_tokens": completion_tokens_total},
            "conservative_worst_case_bound_60_calls_usd": round(worst_bound, 7),
        },
        "placebo_controls": {
            "fixed_seed": placebo_seed,
            "random_draw_from_recorded_masses": {
                "what": "draw each sampled class from its own recorded y, n and accepted residual probabilities; an audit control, never used for OUT answers",
                "counts": placebo["counts"],
                "z": placebo["z"],
                "departures": placebo["departures"],
                "no_marginal_departure": "yes_marginal" not in placebo["departures"] and "no_marginal" not in placebo["departures"],
                "contradiction_reproduced": (any(abs(placebo["z"][k] or 0.0) > 2.0 for k in ("yes_marginal", "no_marginal"))),
            },
            "marginal_departure_over_seeds_1_to_200": {
                "seeds_with_any_marginal_departure": marginal_departure_seeds,
                "seeds_without_marginal_departure": 200 - marginal_departure_seeds,
                "note": "the observed contradiction does not appear under the majority of independent placebo redraws",
            },
            "shuffled_actual_labels_across_call_slots": {
                "what": "permute the 60 actual sampled Yes/No labels across call slots, keeping paired masses fixed; overall Yes/No totals are unchanged",
                "K": shK, "C_comp": shC, "E_off": shE,
                "z": {k: v["z"] for k, v in sh_tests.items()},
                "status": {k: v["status"] for k, v in sh_tests.items()},
                "pair_level_departures": shuffled_pair_departures,
                "offlabel_gap_note": "E_off remains uninformative in this permutation because the actual sample contains zero invalid sampled tokens; it is not a sensitive off-label control",
            },
        },
        "published_crosscheck": {
            "compared_against": "calibration_results.json aggregate fields only after recomputation",
            "mismatch_count": len(mismatches),
            "mismatches": mismatches,
            "all_match": len(mismatches) == 0,
        },
    }

    # Specific headline sentence checks, computed directly.
    result["headline_claims"] = {
        "29_same_label_of_30": same_label == 29,
        "17_exact_text_of_30": same_text == 17,
        "1_flip_row_2298": flip_count == 1 and flip_item_id == "2298",
        "two_extra_word_completions_rows_901b_3072b": set(extra_ids) == {"901b", "3072b"} and len(extra_ids) == 2,
        "all_60_calls_ok_true": len(raw) == 60 and ok_true == 60 and ok_false == 0,
        "all_60_provider_parasail": provider_pin_holds and dict(provider_counts) == {"Parasail": 60},
        "all_60_audit_pass": len(audit_pass) == 60 and len(audit_fail) == 0,
        "all_30_usable": sum(item["usable"] for item in items) == 30,
        "all_have_20_top_entries": dict(top_dist) == {"20": 60},
        "all_sampled_token_first": first_sampled == 60,
        "largest_tail_rounds_to_0_00036": round(max_T, 5) == 0.00036,
        "no_invalid_sampled_tokens": invalid_sampled_all == 0,
        "no_missing_classes": readable_missing_any == 0,
        "yes_z_beyond_2": abs(yes_test["z"]) > 2.0,
        "no_z_beyond_2": abs(no_test["z"]) > 2.0,
        "verdict_contradicted": verdict_value == "contradicted",
        "recorded_cost_0_00028005": round(recorded_cost, 8) == 0.00028005,
        "usage_9166_169": prompt_tokens_total == 9166 and completion_tokens_total == 169,
        "worst_bound_0_0023022": round(worst_bound, 7) == 0.0023022,
    }

    out_path = BASE / "results" / "recompute_headline.json"
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "out": "results/recompute_headline.json",
        "verdict": verdict_value,
        "same_label": same_label,
        "same_answer_text": same_text,
        "flip_count": flip_count,
        "flip_item_id": flip_item_id,
        "recorded_cost_usd": round(recorded_cost, 8),
        "published_mismatch_count": len(mismatches),
    }, ensure_ascii=False))
    if mismatches:
        raise SystemExit(f"published overwrite mismatch: {mismatches}")
    return result


if __name__ == "__main__":
    main()
