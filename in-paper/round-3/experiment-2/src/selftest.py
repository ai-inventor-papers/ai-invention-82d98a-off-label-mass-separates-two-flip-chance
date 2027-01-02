#!/usr/bin/env python3
"""Offline contract tests (zero paid calls, zero network).

Synthetic raw-shaped records exist only in memory and in selftest_report.json;
they are clearly labelled synthetic and never enter OUT.jsonl or raw_calls.jsonl.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import core  # noqa: E402

YES_IDS = [13059, 13830, 14842, 16860, 51935, 57445]
NO_IDS = [1836, 2649, 3501, 4753, 14089, 16071]
ORIGINAL_TOOL = Path(__file__).resolve().parents[3] / "tools/aii-openrouter/scripts/aii_openrouter.py"

TESTS = []


def lp(p: float) -> float:
    return math.log(p)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def close(a: float, b: float, tol: float = 1e-9) -> bool:
    return abs(a - b) <= tol + 1e-9 * max(1.0, abs(a), abs(b))


def run_test(name: str, fn) -> None:
    try:
        detail = fn()
        TESTS.append({"name": name, "passed": True, "detail": detail or ""})
    except Exception as exc:  # noqa: BLE001
        TESTS.append({"name": name, "passed": False, "detail": f"{type(exc).__name__}: {exc}"})
        print("FAIL", name, ":", exc)


def synth_record(entries, *, sampled_token="Yes", sampled_lp=None, sampled_bytes=None,
                 provider="Parasail", ok=True, cost_usd=0.000003, prompt_tokens=300,
                 completion_tokens=1, include_logprobs=True, logprobs_value=None,
                 content_override=None, call_id="synthetic-call"):
    first = {
        "token": sampled_token,
        "logprob": sampled_lp,
        "bytes": sampled_bytes if sampled_bytes is not None else list(str(sampled_token or "").encode("utf-8")),
        "top_logprobs": entries,
    }
    rec = {
        "id": call_id,
        "ok": ok,
        "request": "synthetic",
        "model": core.MODEL,
        "text": "Yes" if ok else None,
        "finish_reason": "stop" if ok else None,
        "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens},
        "cost_usd": cost_usd,
        "message": {},
        "provider": provider,
        "response_id": "gen-synthetic",
        "logprobs": {"content": content_override if content_override is not None else [first]},
    }
    if not include_logprobs:
        rec.pop("logprobs", None)
    if logprobs_value is not None:
        rec["logprobs"] = logprobs_value
    return rec


def normal_pass_entries():
    """Yes 0.8, No 0.1, 18 distinct invalid tokens sharing 0.1 -> L = 1.0, T = 0."""
    entries = [
        {"token": "Yes", "logprob": lp(0.8), "token_id": 16860},
        {"token": "No", "logprob": lp(0.1), "token_id": 4753},
    ]
    inv_each = 0.1 / 18.0
    for i in range(18):
        entries.append({"token": f"x{i}", "logprob": lp(inv_each)})
    return entries


def entries_with_mass(yes_p, no_p, offlabel_total, n_off=18, include_sentinel=False):
    entries = []
    if yes_p is not None:
        entries.append({"token": "Yes", "logprob": lp(yes_p), "token_id": 16860})
    if no_p is not None:
        entries.append({"token": "No", "logprob": lp(no_p), "token_id": 4753})
    remaining = n_off - (1 if include_sentinel else 0)
    share = offlabel_total / remaining if remaining else 0.0
    for i in range(remaining):
        entries.append({"token": f"z{i}", "logprob": lp(share)})
    if include_sentinel:
        entries.append({"token": "sentinel-token", "logprob": -9999.0})
    return entries


# ---------------------------------------------------------------- (i) class rules

def test_normalization_and_classes():
    probes_yes = ["yes", "Yes", "YES", " yes", " Yes", "yes.", " Yes!", " yes "]
    probes_no = ["no", "No", "NO", " no", " No", "no.", " No?", " no "]
    for s in probes_yes:
        check(core.text_class(s) == "Yes", f"{s!r} should be Yes")
    for s in probes_no:
        check(core.text_class(s) == "No", f"{s!r} should be No")
    check(core.text_class("Yes.") == "Yes", "trailing punctuation")
    check(core.text_class(" yes ") == "Yes", "surrounding whitespace")
    for bad in ["The", "\n", "1", "", "Maybe", "Yesplease", "no way"]:
        check(core.text_class(bad) == "invalid", f"{bad!r} should be invalid")
    check(core.text_class("yes ,") == "Yes", "trailing punct then whitespace still normalizes")
    check(core.text_class("ye,s") == "invalid", "internal punctuation is invalid")
    for tid in YES_IDS:
        check(core.id_class(tid, YES_IDS, NO_IDS) == "Yes", f"id {tid} should be Yes")
    for tid in NO_IDS:
        check(core.id_class(tid, YES_IDS, NO_IDS) == "No", f"id {tid} should be No")
    for tid in [0, 1, 100, 13060, 16859]:
        check(core.id_class(tid, YES_IDS, NO_IDS) == "invalid", f"id {tid} should be invalid")
    return "8 canonical probes and 12 declared class ids map correctly"


def test_provider_parser():
    for p in ["Parasail", "parasail", "Parasail fp8", "PARASAIL fp8", "parasail-fp8", " Parasail fp8 "]:
        check(core.provider_is_parasail(p) is True, f"{p!r} should be Parasail")
    for p in ["Mistral", "OpenRouter", "parasailx", "xparasail", None, "", 5]:
        check(core.provider_is_parasail(p) is False, f"{p!r} should not be Parasail")
    return "provider matcher accepts Parasail/parasail/Parasail fp8, rejects others"


def test_illustrative_hypothesis_arithmetic():
    y_a, n_a, r_a = 0.70, 0.20, 0.10
    y_b, n_b, r_b = 0.65, 0.25, 0.10
    g = y_a * n_b + n_a * y_b
    g_c = y_a * (1.0 - y_b) + (1.0 - y_a) * y_b
    d = y_a * r_b + y_b * r_a
    check(close(g, 0.305), f"g={g}")
    check(close(g_c, 0.440), f"g_c={g_c}")
    check(close(d, 0.135), f"d={d}")
    check(close(g_c - g, d), f"identity g_c-g={g_c - g} vs d={d}")
    sd_d = core.sd_poisson([d])
    expected_sd = math.sqrt(d * (1.0 - d))
    check(close(sd_d, expected_sd), f"SD_D={sd_d} vs {expected_sd}")
    sd_g = core.sd_poisson([g])
    check(close(sd_g, math.sqrt(g * (1.0 - g))), "SD_g formula")
    sd_gc = core.sd_poisson([g_c])
    check(close(sd_gc, math.sqrt(g_c * (1.0 - g_c))), "SD_gc formula")
    return f"g={g:.3f} g_c={g_c:.3f} d={d:.3f} SD_D={sd_d:.6f}"


def test_build_item_shape():
    item = core.build_item("17a", "abc")
    check(item["id"] == "17a" and item["model"] == core.MODEL and item["max_tokens"] == 16, "item basics")
    check(item["messages"] == [{"role": "user", "content": "abc"}], "one user message")
    check(item["temperature"] == 1.0 and item["top_p"] == 1.0, "sampling parameters")
    check(item["logprobs"] is True and item["top_logprobs"] == 20, "logprobs requested")
    check(item["provider"] == {"only": ["parasail"], "order": ["parasail"], "allow_fallbacks": False}, "provider pin")
    forbidden = {"presence_penalty", "frequency_penalty", "repetition_penalty", "top_k", "min_p",
                 "seed", "stop", "response_format", "tools"}
    check(not (forbidden & set(item)), "forbidden parameters absent")
    return "build_item has exact fixed fields and no forbidden keys"


# ------------------------------------------------------ (iii) audit/parse cases

def _parse(rec):
    return core.parse_call(rec, YES_IDS, NO_IDS)


def test_audit_normal_pass():
    entries = normal_pass_entries()
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8))
    c = _parse(rec)
    check(c["readable"] is True, "readable")
    check(c["audit_pass"] is True, f"audit should pass, reasons={c['audit_fail_reasons']}")
    check(c["top_logprobs_count"] == 20, "20 entries")
    check(close(c["L"], 1.0, 1e-12), f"L={c['L']}")
    check(abs(c["T"]) <= 1e-9, f"T={c['T']}")
    check(close(c["y"], 0.8), f"y={c['y']}")
    check(close(c["n"], 0.1), f"n={c['n']}")
    check(close(c["O"], 0.1), f"O={c['O']}")
    check(close(c["raw_r"], 0.1), f"raw_r={c['raw_r']}")
    check(close(c["r"], 0.1), f"r={c['r']}")
    check(c["sampled_in_top_logprobs"] is True and c["sampled_exp_logprob_match"] is True, "sampled checks")
    check(c["first_entry_is_sampled"] is True, "sampled token first entry diagnostic")
    check(c["sentinel_entry_count"] == 0 and c["duplicate_listed_tokens"] == 0, "clean diagnostics")
    check(close(c["sampled_reported_probability"], 0.8), "sampled reported probability")
    return "normal readable call passes audit; L,T,y,n,O,r consistent"


def test_audit_tail_above_threshold():
    entries = entries_with_mass(0.8, 0.1, 0.07)
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8))
    c = _parse(rec)
    check("tail_above_0.01" in c["audit_fail_reasons"], f"reasons={c['audit_fail_reasons']}")
    check(c["audit_pass"] is False and c["r"] is None, "audit fail -> r null")
    check(close(c["T"], 0.03, 1e-9), f"T={c['T']}")
    check(close(c["y"], 0.8) and close(c["n"], 0.1), "readable y/n still available on audit fail")
    check(close(c["raw_r"], 0.1), "raw_r still reported")
    return "T>0.01 fails audit; r null; y/n/raw_r retained"


def test_audit_listed_mass_exceeds_one():
    entries = entries_with_mass(0.8, 0.3, 0.3)
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8))
    c = _parse(rec)
    check("listed_mass_exceeds_one" in c["audit_fail_reasons"], f"reasons={c['audit_fail_reasons']}")
    check(c["audit_pass"] is False and c["r"] is None, "audit fail")
    check(c["T"] < -1e-9, f"T={c['T']}")
    return "L>1 (T<-1e-9) fails listed_mass_exceeds_one"


def test_audit_missing_classes_are_null_not_zero():
    entries = entries_with_mass(None, 0.9, 0.1)
    rec = synth_record(entries, sampled_token="No", sampled_lp=lp(0.9))
    c = _parse(rec)
    check("missing_yes_class" in c["audit_fail_reasons"], f"reasons={c['audit_fail_reasons']}")
    check(c["y"] is None and c["n"] is not None and close(c["n"], 0.9), "y null n computed")
    check(c["raw_r"] is None and c["r"] is None, "r unavailable without both classes")
    check(c["audit_pass"] is False, "audit fail")

    entries_both_missing = entries_with_mass(None, None, 1.0)
    rec2 = synth_record(entries_both_missing, sampled_token="Yes", sampled_lp=lp(0.8))
    c2 = _parse(rec2)
    check("missing_yes_class" in c2["audit_fail_reasons"] and "missing_no_class" in c2["audit_fail_reasons"], "both missing reasons")
    check(c2["y"] is None and c2["n"] is None, "both null")
    return "absent class is null (never 0) and triggers missing-class audit fail"


def test_audit_duplicate_token():
    entries = [
        {"token": "Yes", "logprob": lp(0.4), "token_id": 16860},
        {"token": "Yes", "logprob": lp(0.4), "token_id": 16860},
        {"token": "No", "logprob": lp(0.2), "token_id": 4753},
    ]
    inv_each = 0.0  # L would be 1.0 from 0.4+0.4+0.2
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.4))
    c = _parse(rec)
    check(c["duplicate_listed_tokens"] == 1, f"dup={c['duplicate_listed_tokens']}")
    check("duplicate_listed_token" in c["audit_fail_reasons"], f"reasons={c['audit_fail_reasons']}")
    check(c["audit_pass"] is False and c["r"] is None, "duplicate fails audit")
    check(close(c["y"], 0.8, 1e-9), f"y sums both Yes entries {c['y']}")
    return "duplicate listed token string flagged and audit-failed"


def test_audit_malformed_missing_logprob():
    entries = entries_with_mass(0.8, 0.1, 0.1)
    entries[2] = {"token": "z0", "token_id": None}  # logprob missing -> malformed
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8))
    c = _parse(rec)
    check("malformed_logprob_or_token_entry" in c["audit_fail_reasons"], f"reasons={c['audit_fail_reasons']}")
    check(c["L"] is None and c["T"] is None and c["O"] is None, "L/T/O null when malformed")
    check(c["audit_pass"] is False and c["r"] is None, "audit fail")
    check(close(c["y"], 0.8) and close(c["n"], 0.1), "y/n from valid entries")
    check(close(c["raw_r"], 0.1), "raw_r from y/n")
    return "missing entry logprob -> malformed; L/T/O null; y/n retained"


def test_audit_logprob_above_zero():
    entries = [
        {"token": "Yes", "logprob": 0.1, "token_id": 16860},
        {"token": "No", "logprob": lp(0.1), "token_id": 4753},
        {"token": "z0", "logprob": lp(0.1)},
    ]
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=0.1)
    c = _parse(rec)
    check("logprob_above_zero" in c["audit_fail_reasons"], f"reasons={c['audit_fail_reasons']}")
    check(c["above_zero_logprob_count"] >= 1, f"above_zero_count={c['above_zero_logprob_count']}")
    check(c["audit_pass"] is False and c["r"] is None, "audit fail")
    return "positive logprob flagged logprob_above_zero"


def test_audit_sentinel():
    entries = entries_with_mass(0.8, 0.1, 0.0999, include_sentinel=True)
    check(len(entries) == 20, f"entries len {len(entries)}")
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8))
    c = _parse(rec)
    check(c["sentinel_entry_count"] == 1, f"sentinel={c['sentinel_entry_count']}")
    sent = [e for e in c["listed_entries"] if e["token"] == "sentinel-token"][0]
    check(sent["logprob"] == -9999.0 and sent["p"] == 0.0, "exp(-9999) treated as 0.0")
    check(close(c["L"], 0.9999, 1e-9), f"L={c['L']}")
    check(c["audit_pass"] is True, f"audit pass? {c['audit_fail_reasons']}")
    return "sentinel -9999 counted, exp underflow treated as 0.0"


def test_sampled_token_absent_from_list():
    entries = normal_pass_entries()
    rec = synth_record(entries, sampled_token="Yes!", sampled_lp=lp(0.8), sampled_bytes=list(b"Yes!"))
    c = _parse(rec)
    check(c["sampled_class"] == "Yes", "normalized class Yes")
    check(c["sampled_in_top_logprobs"] is False, "not in list")
    check(c["sampled_exp_logprob_match"] is False, "no exp match")
    check(c["audit_pass"] is True, "sampled-token membership is diagnostic, not audit criterion")
    return "sampled token not listed -> diagnostics false; audit unaffected"


def test_sampled_exp_mismatch():
    entries = normal_pass_entries()
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.5))
    c = _parse(rec)
    check(c["sampled_in_top_logprobs"] is True, "in list by token")
    check(c["sampled_exp_logprob_match"] is False, "exp mismatch flagged")
    check(c["sampled_match_details"] and c["sampled_match_details"][0]["token"] == "Yes", "match details")
    check(c["audit_pass"] is True, "not audit criterion")
    return "same token with different reported probability -> exp-match failure diagnostic"


def test_bytes_only_token_decoding():
    entries = []
    entries.append({"bytes": list(b" yes"), "logprob": lp(0.8), "token_id": 16860})
    entries.append({"token": "No", "logprob": lp(0.1), "token_id": 4753})
    inv_each = 0.1 / 18.0
    for i in range(18):
        entries.append({"token": f"q{i}", "logprob": lp(inv_each)})
    rec = synth_record(entries, sampled_token=None, sampled_lp=lp(0.8), sampled_bytes=list(b" yes"))
    c = _parse(rec)
    check(c["sampled_token"] == " yes", f"decoded sampled {c['sampled_token']!r}")
    check(c["sampled_class"] == "Yes", "bytes decoded class")
    check(c["listed_entries"][0]["token"] == " yes" and c["listed_entries"][0]["class"] == "Yes", "entry bytes decode")
    check(close(c["y"], 0.8), f"y={c['y']}")
    check(c["sampled_in_top_logprobs"] is True and c["sampled_exp_logprob_match"] is True, "bytes matched")
    check(c["audit_pass"] is True, f"audit {c['audit_fail_reasons']}")
    return "bytes-only token decoded to ' yes' -> Yes class and sampled match"


def test_unreadable_shapes():
    entries = normal_pass_entries()
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8))
    rec.pop("logprobs")
    c = _parse(rec)
    check(c["readable"] is False and c["readable_reason"] == "logprobs_absent", "logprobs absent")
    check(c["audit_pass"] is False and "logprobs_absent" in c["audit_fail_reasons"], "audit fail reason")
    check(c["y"] is None and c["n"] is None and c["r"] is None and c["L"] is None, "null masses")

    rec2 = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8), logprobs_value={"content": []})
    c2 = _parse(rec2)
    check(c2["readable"] is False and c2["readable_reason"] == "content_logprobs_absent", f"{c2['readable_reason']}")

    rec3 = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8), logprobs_value={"content": "oops"})
    c3 = _parse(rec3)
    check(c3["readable"] is False and c3["readable_reason"] == "content_logprobs_absent", "content not list")

    rec4 = synth_record([], sampled_token="Yes", sampled_lp=lp(0.8))
    c4 = _parse(rec4)
    check(c4["readable"] is False and c4["readable_reason"] == "top_logprobs_list_absent_or_empty", f"{c4['readable_reason']}")

    rec5 = synth_record([], sampled_token="Yes", sampled_lp=lp(0.8), ok=False)
    rec5.pop("cost_usd")
    rec5.pop("usage", None)
    c5 = _parse(rec5)
    check(c5["readable"] is False and c5["readable_reason"] == "call_failed", "failed call")
    check(c5["audit_fail_reasons"] == ["call_failed"], "failed reason")
    check(c5["answer_text"] is None and c5["cost_usd"] == 0.0, "failed call text null and zero cost")

    rec6 = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8), content_override=[{"token": "Yes", "logprob": lp(0.8)}])
    c6 = _parse(rec6)
    check(c6["readable"] is False and c6["readable_reason"] == "top_logprobs_list_absent_or_empty", "missing top key")
    return "absent logprobs / empty content / empty top list / failed call -> readable False with reason"


def test_provider_absent_none():
    entries = normal_pass_entries()
    rec = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8))
    rec.pop("provider")
    c = _parse(rec)
    check(c["provider"] is None and c["provider_is_parasail"] is None, "absent provider -> None flag")
    rec_m = synth_record(entries, sampled_token="Yes", sampled_lp=lp(0.8), provider="Mistral")
    cm = _parse(rec_m)
    check(cm["provider_is_parasail"] is False, "non-Parasail provider -> False")
    return "provider absent -> None; Mistral -> False"


def test_make_out_item_synthetic():
    ex = {
        "input": "Passage: P\n\nQuestion: Q\n\nAnswer only Yes or No.",
        "output": "Yes",
        "metadata_row_index": 999,
        "metadata_item_id": 999,
        "metadata_question": "Q?",
        "metadata_passage": "P",
        "metadata_gold_answer_bool": True,
        "metadata_prompt_sha256_a": core.johnson_sha256("Passage: P\n\nQuestion: Q\n\nAnswer only Yes or No."),
        "metadata_prompt_bytes_a": len("Passage: P\n\nQuestion: Q\n\nAnswer only Yes or No.".encode()),
        "metadata_call_id_a": "999a",
        "metadata_call_id_b": "999b",
    }
    entries_a = entries_with_mass(0.8, 0.1, 0.1)
    rec_a = synth_record(entries_a, sampled_token="Yes", sampled_lp=lp(0.8), call_id="999a")
    entries_b = entries_with_mass(0.6, 0.2, 0.2)
    rec_b = synth_record(entries_b, sampled_token="No", sampled_lp=lp(0.2), call_id="999b")
    rec_b["text"] = "No"
    row = core.make_out_item(ex, {"999a": rec_a, "999b": rec_b}, YES_IDS, NO_IDS)
    check(row["usable_audited_item"] is True, f"usable reasons {row['audit_pass_a']} {row['audit_pass_b']}")
    check(row["pair_outcome"] == "Yes+No", row["pair_outcome"])
    ya, na, yb, nb = 0.8, 0.1, 0.6, 0.2
    g = ya * nb + na * yb
    g_c = ya * (1 - yb) + (1 - ya) * yb
    d = ya * (1 - yb - nb) + yb * (1 - ya - na)
    check(close(row["g"], g), f"g {row['g']} vs {g}")
    check(close(row["g_c"], g_c), f"g_c {row['g_c']} vs {g_c}")
    check(close(row["d"], d), f"d {row['d']} vs {d}")
    check(close(row["g_c"] - row["g"], row["d"]), "identity")
    check(row["counts_into_K"] is True and row["counts_into_Ccomp"] is True and row["counts_into_Eoff"] is False, "counts")
    check(row["flip_flag"] is True and row["flip_flag_usable_audited"] is True, "flip")
    check(row["valid_pair"] is True and row["invalid_first_token_a"] is False and row["invalid_first_token_b"] is False, "valid pair")
    check(row["same_label_flag"] is False and row["same_answer_text_flag"] is False, "different labels/text")
    check(close(row["item_cost_usd"], 0.000006), f"cost {row['item_cost_usd']}")
    return "synthetic usable pair: outcome Yes+No, g/g_c/d identity, K/Ccomp/Eoff flags"


def test_pair_outcome_canonical():
    check(core.pair_outcome("No", "Yes") == "Yes+No", "No+Yes maps Yes+No")
    check(core.pair_outcome("invalid", "Yes") == "Yes+invalid", "invalid+Yes maps Yes+invalid")
    check(core.pair_outcome("invalid", "invalid") == "invalid+invalid", "invalid-invalid")
    check(core.pair_outcome("No", "invalid") == "No+invalid", "No+invalid")
    check(core.pair_outcome("Yes", "Yes") == "Yes+Yes", "Yes+Yes")
    check(core.pair_outcome("No", "No") == "No+No", "No+No")
    return "canonical outcome order Yes < No < invalid"


import copy  # noqa: E402
import analyze  # noqa: E402

# ------------------------------------------------- (iv) metric/verdict fixtures

def make_metric_fixture(n_items, n_calls, y, n, r, C_Y, C_N, C_I_A, K, C_comp, E_off,
                        usable_n=None, missing_any=0, provider_pin=True, ok_without=0,
                        readable_count=None, pilot_gate=True):
    """Synthetic aggregate blocks for verdict-rule fixtures (hand-built numbers)."""
    usable_n = n_items if usable_n is None else usable_n
    readable_count = n_calls if readable_count is None else readable_count
    sd_y = core.sd_poisson([y] * n_calls)
    sd_n = core.sd_poisson([n] * n_calls)
    sd_i = core.sd_poisson([r] * n_calls)
    g = 2.0 * y * n
    d = 2.0 * y * r
    gc = g + d
    sd_g = core.sd_poisson([g] * n_items)
    sd_gc = core.sd_poisson([gc] * n_items)
    sd_d = core.sd_poisson([d] * n_items)
    return {
        "pilot_gate": {"gate": bool(pilot_gate)},
        "pilot_gate_stored": None,
        "calls_block": {
            "provider_pin_holds": bool(provider_pin),
            "ok_true_without_readable_top_logprobs": {"count": int(ok_without)},
        },
        "audit_block": {"readable_count": int(readable_count)},
        "integrity_block": {},
        "usable_block": {"n_items": int(usable_n)},
        "class_freq": {
            "Yes": {"C_Y": C_Y, "E_Y": y * n_calls, "SD_Y": sd_y},
            "No": {"C_N": C_N, "E_N": n * n_calls, "SD_N": sd_n},
            "readable_calls_with_any_missing": int(missing_any),
        },
        "invalid_counts": {
            "audit_pass": {"C_I_A": C_I_A, "E_I_A": r * n_calls, "SD_I_A": sd_i},
        },
        "pair_level": {
            "E_off": E_off, "D": d * n_items, "SD_D": sd_d,
            "C_comp": C_comp, "S_gc": gc * n_items, "SD_gc": sd_gc,
            "K": K, "S_g": g * n_items, "SD_g": sd_g,
        },
    }


def run_fixture_verdict(f):
    return analyze.compute_verdict(
        f["pilot_gate"], f["pilot_gate_stored"], f["calls_block"], f["audit_block"],
        f["integrity_block"], f["usable_block"], f["class_freq"], f["invalid_counts"],
        f["pair_level"],
    )


def base_consistent_fixture():
    # 48 readable audit-pass calls, 24 usable audited items; each call y=.45 n=.45 r=.1
    return make_metric_fixture(24, 48, 0.45, 0.45, 0.1, 21, 22, 5, 10, 12, 2)


def test_verdict_consistent_fixture():
    f = base_consistent_fixture()
    check(close(f["pair_level"]["SD_D"], math.sqrt(24.0 * 0.09 * 0.91)), "SD_D hand formula")
    check(close(f["pair_level"]["SD_gc"], math.sqrt(24.0 * 0.495 * 0.505)), "SD_gc hand formula")
    check(close(f["pair_level"]["SD_g"], math.sqrt(24.0 * 0.405 * 0.595)), "SD_g hand formula")
    v = run_fixture_verdict(f)
    check(v["value"] == "consistent", f"verdict={v['value']} reasons={v['reasons']}")
    check(len(v["tests"]) == 5, "five scored tests")
    check(not v["departures"], "no departures")
    check(v["decisive_Eoff_far_from_positive_D"] is False, "no decisive Eoff flag")
    check(v["decisive_invalid_far_below_sum_r"] is False, "no decisive invalid flag")
    for t in v["tests"]:
        if t["sd"] > core.ZERO_EPS:
            check(t["abs_z"] <= 2.0, f"{t['name']} abs_z {t['abs_z']}")
            check(close(t["z"], (t["observed"] - t["expected"]) / t["sd"]), f"{t['name']} z recompute")
            check(t["status"] == "within_2sd", f"{t['name']} status {t['status']}")
        else:
            check(abs(t["delta"]) <= core.MISSING_TOL, f"{t['name']} degenerate delta {t['delta']}")
    tests = {t["name"]: t for t in v["tests"]}
    check(close(tests["yes_marginal"]["z"], (21 - 21.6) / math.sqrt(11.88)), "hand z yes")
    check(close(tests["no_marginal"]["z"], (22 - 21.6) / math.sqrt(11.88)), "hand z no")
    check(close(tests["invalid_audit_pass"]["z"], (5 - 4.8) / math.sqrt(4.32)), "hand z invalid")
    check(close(tests["offlabel_gap"]["z"], (2 - 2.16) / math.sqrt(24.0 * 0.09 * 0.91)), "hand z offlabel")
    check(close(tests["complement"]["z"], (12 - 11.88) / math.sqrt(24.0 * 0.495 * 0.505)), "hand z complement")
    return "consistent fixture: all five tests within 2 SD, z formulas hand-verified"


def test_verdict_contradicted_offlabel_gap():
    f = base_consistent_fixture()
    f["pair_level"]["K"] = 2
    f["pair_level"]["E_off"] = 10
    f["pair_level"]["C_comp"] = 12
    v = run_fixture_verdict(f)
    check(v["value"] == "contradicted", f"verdict={v['value']} reasons={v['reasons']}")
    check("offlabel_gap:abs_z_gt_2" in v["reasons"], f"reasons={v['reasons']}")
    t = {x["name"]: x for x in v["tests"]}["offlabel_gap"]
    expected_z = (10 - 2.16) / math.sqrt(24.0 * 0.09 * 0.91)
    check(close(t["z"], expected_z), f"z={t['z']} vs {expected_z}")
    check(t["abs_z"] > 2.0, "departure >2 SD")
    comp = {x["name"]: x for x in v["tests"]}["complement"]
    check(comp["status"] == "within_2sd", f"complement status {comp['status']}")
    check(v["decisive_Eoff_far_from_positive_D"] is True, "decisive Eoff flag")
    check(v["decisive_invalid_far_below_sum_r"] is False, "invalid flag false")
    return f"Eoff={10} far from D={2.16}, z={t['z']:.3f} -> contradicted decisively"


def test_verdict_contradicted_invalid_far_below_sum_r():
    f = base_consistent_fixture()
    f["invalid_counts"]["audit_pass"]["C_I_A"] = 0
    f["class_freq"]["Yes"]["C_Y"] = 24
    f["class_freq"]["No"]["C_N"] = 24
    v = run_fixture_verdict(f)
    check(v["value"] == "contradicted", f"verdict={v['value']} reasons={v['reasons']}")
    check("invalid_audit_pass:abs_z_gt_2" in v["reasons"], f"reasons={v['reasons']}")
    t = {x["name"]: x for x in v["tests"]}["invalid_audit_pass"]
    expected_z = (0 - 4.8) / math.sqrt(4.32)
    check(close(t["z"], expected_z), f"z={t['z']} vs {expected_z}")
    check(t["abs_z"] > 2.0, "departure >2 SD")
    check(v["decisive_invalid_far_below_sum_r"] is True, "decisive invalid flag")
    check(v["decisive_Eoff_far_from_positive_D"] is False, "Eoff flag false")
    check(v["zero_flags"]["off_absent"] is False, "off_absent false since E_I_A=4.8")
    return f"invalid tokens 0 far below sum r=4.8, z={t['z']:.3f} -> contradicted decisively"


def test_verdict_zero_spread_mismatch():
    # r=0 throughout -> E_I_A=0, SD_I_A=0, but one audit-pass sampled invalid token
    f = make_metric_fixture(24, 48, 0.5, 0.5, 0.0, 23, 24, 1, 12, 12, 0)
    v = run_fixture_verdict(f)
    check(v["value"] == "contradicted", f"verdict={v['value']} reasons={v['reasons']}")
    check("invalid_audit_pass:zero_spread_mismatch" in v["reasons"], f"reasons={v['reasons']}")
    t = {x["name"]: x for x in v["tests"]}["invalid_audit_pass"]
    check(t["sd"] == 0.0 and t["delta"] == 1.0, "SD zero with mismatch")
    check(t["status"] == "departure" and t["departure_kind"] == "zero_spread_mismatch", "status")
    return "SD=0 with observed 1 vs expected 0 -> contradicted (zero_spread_mismatch)"


def test_verdict_no_difference_r_zero():
    # r=0 for every audit-pass call: g==g_c, D=0, E_off=0 -> the two rules coincide
    f = make_metric_fixture(24, 48, 0.5, 0.5, 0.0, 24, 24, 0, 12, 12, 0)
    v = run_fixture_verdict(f)
    check(v["value"] == "no difference", f"verdict={v['value']} reasons={v['reasons']}")
    check(any(r.startswith("offlabel_absent") for r in v["reasons"]), f"reasons={v['reasons']}")
    check(v["zero_flags"]["off_absent"] is True and v["zero_flags"]["yes_zero"] is False
          and v["zero_flags"]["no_zero"] is False, "zero flags")
    check(not v["departures"], "no departures")
    t = {x["name"]: x for x in v["tests"]}
    check(t["invalid_audit_pass"]["status"] == "degenerate_no_test", "invalid degenerate")
    check(t["offlabel_gap"]["status"] == "degenerate_no_test", "offlabel degenerate")
    check(close(t["offlabel_gap"]["expected"], 0.0) and t["offlabel_gap"]["observed"] == 0, "D=0 Eoff=0")
    check(close(f["pair_level"]["S_gc"], f["pair_level"]["S_g"]), "S_gc == S_g")
    check(close(t["complement"]["z"], 0.0), "complement z 0")
    return "off-label mass zero everywhere -> no difference; g^c == g"


def test_verdict_cannot_tell_23_usable_beats_contradicted():
    f = base_consistent_fixture()
    f["pair_level"]["K"] = 2
    f["pair_level"]["E_off"] = 10
    f["pair_level"]["C_comp"] = 12
    f["usable_block"]["n_items"] = 23  # one below the 24 floor
    v = run_fixture_verdict(f)
    check(v["value"] == "cannot tell", f"verdict={v['value']} reasons={v['reasons']}")
    check("fewer_than_24_usable_audited_items" in v["reasons"], "floor reason")
    check("offlabel_gap:abs_z_gt_2" not in v["reasons"], "cannot-tell reasons contain only cannot codes")
    check(any(d["name"] == "offlabel_gap" for d in v["departures"]), "departure recorded separately")
    check(v["decisive_Eoff_far_from_positive_D"] is False, "decisive flags suppressed under cannot tell")
    return "cannot tell takes precedence over contradicted at 23 usable items"


def test_verdict_cannot_tell_structural_triggers():
    base = base_consistent_fixture()

    f = copy.deepcopy(base)
    f["calls_block"]["provider_pin_holds"] = False
    v = run_fixture_verdict(f)
    check(v["value"] == "cannot tell" and "provider_field_not_parasail" in v["reasons"], "provider pin")

    f = copy.deepcopy(base)
    f["calls_block"]["ok_true_without_readable_top_logprobs"]["count"] = 1
    v = run_fixture_verdict(f)
    check(v["value"] == "cannot tell", "top_logprobs missing verdict")
    check("top_logprobs_absent_in_some_successful_calls" in v["reasons"], "top_logprobs reason")

    f = copy.deepcopy(base)
    f["pilot_gate"]["gate"] = False
    v = run_fixture_verdict(f)
    check(v["value"] == "cannot tell" and "pilot_gate_failed" in v["reasons"], "pilot gate reason")

    f = make_metric_fixture(0, 0, 0.5, 0.5, 0.0, 0, 0, 0, 0, 0, 0)
    v = run_fixture_verdict(f)
    check(v["value"] == "cannot tell", "zero readable")
    check("no_readable_top_logprobs" in v["reasons"], f"reasons={v['reasons']}")
    check("fewer_than_24_usable_audited_items" in v["reasons"], "usable floor reason")
    return "provider/ok-true-unreadable/pilot-failed/zero-readable all -> cannot tell"


def test_missing_class_boundary_10_allowed_11_not():
    base = base_consistent_fixture()

    f = copy.deepcopy(base)
    f["class_freq"]["readable_calls_with_any_missing"] = 10
    v = run_fixture_verdict(f)
    check(v["value"] == "consistent", f"10 missing should be allowed, got {v['value']} {v['reasons']}")

    f = copy.deepcopy(base)
    f["class_freq"]["readable_calls_with_any_missing"] = 11
    v = run_fixture_verdict(f)
    check(v["value"] == "cannot tell", f"11 missing should be cannot tell, got {v['value']}")
    check("more_than_10_readable_calls_with_missing_class" in v["reasons"], f"reasons={v['reasons']}")
    return "missing-class boundary: 10 allowed -> consistent; 11 -> cannot tell"


def test_secondary_flip_check():
    f = base_consistent_fixture()
    s = analyze.compute_secondary_flip_check(f["pair_level"])
    check(s["verdict"] == "consistent", f"secondary {s['verdict']} z={s['z_g']}")
    check(close(s["z_g"], (10 - 9.72) / math.sqrt(24.0 * 0.405 * 0.595)), "secondary z hand")
    f2 = copy.deepcopy(f)
    f2["pair_level"]["K"] = 0
    f2["pair_level"]["E_off"] = 0
    f2["pair_level"]["C_comp"] = 0
    s2 = analyze.compute_secondary_flip_check(f2["pair_level"])
    check(s2["verdict"] == "departed", f"secondary departed expected, got {s2['verdict']}")
    # no test fixture: r=0 gives g=0.5 -> SD_g > 0 actually; build g=0 by y=0,n=1? use y=0,n=0 => g=0 sd 0
    pl = {"K": 0, "S_g": 0.0, "SD_g": 0.0}
    check(analyze.compute_secondary_flip_check(pl)["verdict"] == "no test", "no test when sd=0 and K==S_g")
    pl2 = {"K": 1, "S_g": 0.0, "SD_g": 0.0}
    check(analyze.compute_secondary_flip_check(pl2)["verdict"] == "zero spread mismatch", "zero spread mismatch")
    return "secondary K vs S_g consistent/departed/no-test/zero-spread-mismatch"


def test_wilson_ci_and_null_rates():
    ci = core.wilson_ci(10, 20)
    z, p, n = 1.96, 0.5, 20
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z2 / (4.0 * n * n)) / denom
    check(ci is not None, "Wilson CI present")
    check(close(ci["center"], center), f"center {ci['center']} vs {center}")
    check(close(ci["half"], half), f"half {ci['half']} vs {half}")
    check(close(ci["lo"], max(0.0, center - half)), "lo")
    check(close(ci["hi"], min(1.0, center + half)), "hi")
    check(ci["lo"] < 0.5 < ci["hi"], "interval covers p")
    check(core.wilson_ci(0, 0) is None, "empty denominator -> None")
    check(core.wilson_ci(0, 10)["lo"] == 0.0, "k=0 lo=0")
    check(close(core.wilson_ci(10, 10)["hi"], 1.0, 1e-9), "k=n hi=1")
    aux = analyze.compute_auxiliary([], [])
    check(aux["agreement_rate_same_label"] is None and aux["agreement_rate_same_text"] is None
          and aux["flip_rate_all_valid_pairs"] is None and aux["flip_rate_usable_audited_items"] is None,
          "rates null when denominator 0")
    return "Wilson 95% CI hand-checked; None on n=0; empty auxiliary rates null"


def test_auxiliary_rate_and_counts_synthetic():
    # 24 usable pairs with all same-label Yes+Yes? Build OUT-shaped rows minimally for auxiliary.
    rows = []
    for i in range(3):
        rows.append({
            "item_id": str(i), "called_a": True, "called_b": True, "both_readable": True,
            "usable_audited_item": True, "same_label_flag": True, "same_answer_text_flag": True,
            "same_first_token_flag": True, "valid_pair": True, "flip_flag": False,
            "flip_flag_usable_audited": False, "audit_pass_a": True, "audit_pass_b": True,
            "call_a": {"readable": True, "sampled_class": "Yes"}, "call_b": {"readable": True, "sampled_class": "Yes"},
        })
    rows.append({
        "item_id": "3", "called_a": True, "called_b": False, "both_readable": False,
        "usable_audited_item": False, "same_label_flag": False, "same_answer_text_flag": False,
        "same_first_token_flag": False, "valid_pair": False, "flip_flag": False,
        "flip_flag_usable_audited": False, "audit_pass_a": None, "audit_pass_b": None,
        "call_a": {"readable": False, "sampled_class": None}, "call_b": {"readable": False, "sampled_class": None},
    })
    readable = [{"sampled_class": "Yes"} for _ in range(3)] * 2  # 6 readable calls all Yes
    readable = [{"sampled_class": "Yes"}, {"sampled_class": "Yes"}] * 3
    aux = analyze.compute_auxiliary(rows, readable)
    check(aux["called_items"] == 4, "called_items")
    check(aux["items_both_readable"] == 3, "both readable")
    check(aux["same_label_twice_count"] == 3, "same label count")
    check(aux["same_label_twice_usable_audited"] == 3, "usable same label")
    check(aux["same_answer_text_twice_count"] == 3 and aux["same_first_token_twice_count"] == 3, "same text/token")
    check(aux["valid_pairs_all_readable_items"] == 3 and aux["flip_count_all_valid_pairs"] == 0, "valid/flip")
    check(aux["invalid_first_tokens_all_readable_calls"] == 0, "invalid readable")
    ci = aux["agreement_rate_same_label"]
    check(ci is not None and ci["n"] == 3 and ci["k"] == 3 and ci["p"] == 1.0, "rate CI")
    check(aux["flip_rate_all_valid_pairs"]["p"] == 0.0, "flip rate p")
    return "auxiliary counts and Wilson rates on synthetic OUT rows"


# ------------------------------------------------------- pilot gate contract

def test_pilot_gate_contract():
    ids = ["17a", "17b", "20a", "20b", "85a", "85b", "90a", "90b"]
    recs = {
        cid: synth_record(normal_pass_entries(), sampled_token="Yes", sampled_lp=lp(0.8), call_id=cid)
        for cid in ids
    }
    gate = core.compute_pilot_gate(recs, ids, YES_IDS, NO_IDS)
    check(gate["gate"] is True, f"expected gate True, reasons={gate['reasons']}")
    check(all(gate["reasons"][cid] == [] for cid in ids), "no per-id reasons")
    check(len(gate["diagnostics"]) == 8, "8 diagnostics")
    for d in gate["diagnostics"]:
        check(d["provider_raw"] == "Parasail", "provider raw recorded")
        check(d["provider_is_parasail"] is True, "provider pin diagnostic")
        check(d["top_logprobs_count"] == 20, "entry count")
        check(d["sampled_in_list"] is True and d["sampled_exp_match"] is True, "sampled checks")
        check(d["sentinel_entry_count"] == 0, "no sentinel")

    bad = dict(recs)
    bad["17b"] = dict(bad["17b"])
    bad["17b"]["provider"] = "Mistral"
    gate_bad = core.compute_pilot_gate(bad, ids, YES_IDS, NO_IDS)
    check(gate_bad["gate"] is False, "wrong provider fails gate")
    check("provider_not_parasail:" in " ".join(gate_bad["reasons"]["17b"]), f"reason {gate_bad['reasons']}")
    check(gate_bad["reasons"]["17a"] == [], "other ids unaffected")

    missing = {cid: rec for cid, rec in recs.items() if cid != "90b"}
    gate_miss = core.compute_pilot_gate(missing, ids, YES_IDS, NO_IDS)
    check(gate_miss["gate"] is False, "missing record fails gate")
    check(gate_miss["reasons"]["90b"] == ["record_missing"], f"{gate_miss['reasons']['90b']}")
    diag_missing = [d for d in gate_miss["diagnostics"] if d["call_id"] == "90b"][0]
    check(diag_missing["record_present"] is False, "missing diagnostic")

    no_lp = dict(recs)
    no_lp["20a"] = synth_record(normal_pass_entries(), sampled_token="Yes", sampled_lp=lp(0.8),
                                call_id="20a", include_logprobs=False)
    gate_nolp = core.compute_pilot_gate(no_lp, ids, YES_IDS, NO_IDS)
    check(gate_nolp["gate"] is False, "missing top_logprobs fails gate")
    check("top_logprobs_not_readable:logprobs_absent" in gate_nolp["reasons"]["20a"], f"{gate_nolp['reasons']['20a']}")
    return "pilot gate passes all 8 good synthetic records; wrong provider/missing/unreadable fail"


# -------------------------------------------- (v) logging-only patch test

def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_logging_only_patch():
    check(ORIGINAL_TOOL.exists(), f"original tool missing at {ORIGINAL_TOOL}")
    original = _load_module(ORIGINAL_TOOL, "aii_openrouter_original_selftest")
    logged = _load_module(BASE / "aii_openrouter_logged.py", "aii_openrouter_logged_selftest")

    logprobs_obj = {
        "content": [{"token": "Yes", "logprob": -0.2, "bytes": [89, 101, 115],
                     "top_logprobs": [{"token": "Yes", "logprob": -0.2},
                                      {"token": "No", "logprob": -1.4}]}]
    }
    data = {
        "id": "gen-synth-1",
        "model": core.MODEL,
        "provider": "Parasail",
        "choices": [{"message": {"role": "assistant", "content": "Yes"},
                     "finish_reason": "stop", "logprobs": logprobs_obj}],
        "usage": {"prompt_tokens": 200, "completion_tokens": 1, "cost": 0.000004},
    }
    orig_res = original._paid_result(data, core.MODEL, "h")
    logged_res = logged._paid_result(data, core.MODEL, "h")
    check("provider" in logged_res and logged_res["provider"] == data["provider"], "provider extra")
    check("logprobs" in logged_res and logged_res["logprobs"] == logprobs_obj, "logprobs extra")
    check("response_id" in logged_res and logged_res["response_id"] == data["id"], "response_id extra")
    stripped = {k: v for k, v in logged_res.items() if k not in ("provider", "logprobs", "response_id")}
    check(stripped == orig_res, "logged result minus extras differs from original result")

    # empty-choices paid branch keeps cost and carries provider/logprobs None/response_id
    data_empty = {"id": "gen-synth-empty", "model": core.MODEL, "provider": "Parasail",
                  "usage": {"prompt_tokens": 10, "completion_tokens": 0, "cost": 0.000001}}
    orig_empty = original._paid_result(data_empty, core.MODEL, "h")
    logged_empty = logged._paid_result(data_empty, core.MODEL, "h")
    check("provider" in logged_empty and logged_empty["provider"] == "Parasail", "empty provider extra")
    check("logprobs" in logged_empty and logged_empty["logprobs"] is None, "empty logprobs None")
    check("response_id" in logged_empty and logged_empty["response_id"] == "gen-synth-empty", "empty response id")
    stripped_empty = {k: v for k, v in logged_empty.items() if k not in ("provider", "logprobs", "response_id")}
    check(stripped_empty == orig_empty, "empty branch unchanged apart from extras")
    check(logged_empty["cost_usd"] == orig_empty["cost_usd"] == 0.000001, "cost kept")
    return "logged _paid_result equals original after removing 3 added keys; extras correct in both branches"


# -------------------------------------------------- (vi) dataset invariants

def test_dataset_check():
    result = core.verify_dataset()
    check(result["passed"] is True, f"dataset verification errors: {result['errors']}")
    check(len(result["checks"]) == 10 and all(c["passed"] for c in result["checks"]), "all checks passed")
    check(result["row_ids"] == [17, 20, 85, 90, 104, 175, 373, 444, 490, 638, 730, 794, 897, 901,
                               993, 1007, 1199, 1262, 1349, 1853, 1950, 2294, 2298, 2440, 2561,
                               2761, 3072, 3188, 3191, 3235], "fixed row ids")
    check(result["max_prompt_bytes"] == 1263, f"max bytes {result['max_prompt_bytes']}")
    check(result["yes_ids"] == YES_IDS and result["no_ids"] == NO_IDS, "declared class ids")
    check(result["table_sha256_recomputed"] == core.EXPECTED_TABLE_SHA, "table sha")
    check(result["pilot_call_ids"] == ["17a", "17b", "20a", "20b", "85a", "85b", "90a", "90b"], "pilot ids")

    # tampered copy must fail verification (proves mismatch path returns nonzero-style state)
    scratch = BASE / "scratch"
    scratch.mkdir(exist_ok=True)
    tampered_path = scratch / "tampered_full_data_out.json"
    tampered = copy.deepcopy(core.load_dataset())
    first = tampered["datasets"][0]["examples"][0]
    first["input"] = first["input"] + "X"
    tampered_path.write_text(json.dumps(tampered, ensure_ascii=False), encoding="utf-8")
    tamper_result = core.verify_dataset(tampered_path)
    check(tamper_result["passed"] is False and tamper_result["errors"], "tampered prompt must fail verification")
    check(any("prompt copies differ" in e for e in tamper_result["errors"]), "tamper error present")
    tampered_path.unlink()

    missing_result = core.verify_dataset(scratch / "missing_file.json")
    check(missing_result["passed"] is False and missing_result["errors"], "missing file fails verification")
    return "dataset invariants pass; tampered prompt copy and missing file fail verification"


def main(argv=None) -> int:
    entries = [
        ("i_normalization_classes", test_normalization_and_classes),
        ("i_provider_parser", test_provider_parser),
        ("ii_illustrative_arithmetic", test_illustrative_hypothesis_arithmetic),
        ("item_builder_shape", test_build_item_shape),
        ("iii_audit_normal_pass", test_audit_normal_pass),
        ("iii_audit_tail_above", test_audit_tail_above_threshold),
        ("iii_audit_listed_mass_exceeds_one", test_audit_listed_mass_exceeds_one),
        ("iii_audit_missing_classes_null", test_audit_missing_classes_are_null_not_zero),
        ("iii_audit_duplicate_token", test_audit_duplicate_token),
        ("iii_audit_malformed_logprob", test_audit_malformed_missing_logprob),
        ("iii_audit_logprob_above_zero", test_audit_logprob_above_zero),
        ("iii_audit_sentinel", test_audit_sentinel),
        ("iii_sampled_token_absent", test_sampled_token_absent_from_list),
        ("iii_sampled_exp_mismatch", test_sampled_exp_mismatch),
        ("iii_bytes_only_decoding", test_bytes_only_token_decoding),
        ("iii_unreadable_shapes", test_unreadable_shapes),
        ("iii_provider_absent_none", test_provider_absent_none),
        ("iii_make_out_item_synthetic", test_make_out_item_synthetic),
        ("iii_pair_outcome_canonical", test_pair_outcome_canonical),
        ("iv_verdict_consistent", test_verdict_consistent_fixture),
        ("iv_verdict_contradicted_eoff", test_verdict_contradicted_offlabel_gap),
        ("iv_verdict_contradicted_invalid", test_verdict_contradicted_invalid_far_below_sum_r),
        ("iv_verdict_zero_spread_mismatch", test_verdict_zero_spread_mismatch),
        ("iv_verdict_no_difference", test_verdict_no_difference_r_zero),
        ("iv_verdict_cannot_tell_23_usable_precedence", test_verdict_cannot_tell_23_usable_beats_contradicted),
        ("iv_verdict_cannot_tell_structural", test_verdict_cannot_tell_structural_triggers),
        ("iv_missing_class_boundary", test_missing_class_boundary_10_allowed_11_not),
        ("iv_secondary_flip_check", test_secondary_flip_check),
        ("iv_wilson_ci_null_rates", test_wilson_ci_and_null_rates),
        ("iv_auxiliary_counts_rates", test_auxiliary_rate_and_counts_synthetic),
        ("pilot_gate_contract", test_pilot_gate_contract),
        ("v_logging_only_patch", test_logging_only_patch),
        ("vi_dataset_invariants", test_dataset_check),
    ]
    for name, fn in entries:
        run_test(name, fn)

    passed = sum(1 for t in TESTS if t["passed"])
    failed = len(TESTS) - passed
    report = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "suite": "offline contract tests for paired first-token logprob flip-law experiment",
        "network_calls": 0,
        "paid_calls": 0,
        "synthetic_only": True,
        "note": "Synthetic fixtures live only in memory and in this report; they never enter OUT.jsonl or raw_calls.jsonl.",
        "tests": TESTS,
        "total": len(TESTS),
        "passed_count": passed,
        "failed_count": failed,
        "all_passed": failed == 0,
    }
    core.write_json(BASE / "selftest_report.json", report)
    print(json.dumps({"total": len(TESTS), "passed": passed, "failed": failed, "all_passed": failed == 0}))
    if failed:
        for t in TESTS:
            if not t["passed"]:
                print("FAILED:", t["name"], t["detail"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
