#!/usr/bin/env python3
"""Shared protocol constants, response parsing, listed-mass audit and helpers.

Python 3.12 standard library only.  This module holds the fixed protocol values
from the artifact plan: model mistralai/mistral-nemo pinned to Parasail fp8,
temperature 1.0, top_p 1.0, max_tokens 16, logprobs true, top_logprobs 20, and
the declared Yes/No token classes fixed by the staged dataset artifact.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def rel_display(path):
    """Relative POSIX path for published JSON/log strings (never an absolute server path)."""
    try:
        return Path(path).resolve().relative_to(BASE_DIR).as_posix()
    except ValueError:
        return Path(path).name

MODEL = "mistralai/mistral-nemo"
MAX_OUT = 16
TOPN = 20
T_THRESHOLD = 0.01
T_MIN = -1e-9
ZERO_EPS = 1e-12
WILSON_Z = 1.96
PRICE_PROMPT_USD_PER_M = 0.0300
PRICE_COMP_USD_PER_M = 0.0300
PARASAIL_PIN = {"only": ["parasail"], "order": ["parasail"], "allow_fallbacks": False}
EXTRA = {
    "temperature": 1.0,
    "top_p": 1.0,
    "logprobs": True,
    "top_logprobs": TOPN,
    "provider": PARASAIL_PIN,
}
EXPECTED_TABLE_SHA = "50b55c97cf96dda6c4d527b17f37bba9a9b54f6fd53579f0aa923c832664f645"
EXPECTED_YES_IDS = [13059, 13830, 14842, 16860, 51935, 57445]
EXPECTED_NO_IDS = [1836, 2649, 3501, 4753, 14089, 16071]
EXPECTED_MAX_PROMPT_BYTES = 1263
PILOT_ROWS = 4
MIN_USABLE_ITEMS = 24
MAX_MISSING_CLASS_CALLS = 10
Z_LIMIT = 2.0
NEAR_ZERO = 1e-6
MISSING_TOL = 1e-7
COST_CAP_USD = 0.10
CLASS_RANK = {"Yes": 0, "No": 1, "invalid": 2}


# ---------------------------------------------------------------- class rules

def norm(s: str) -> str:
    """Strip surrounding whitespace, trailing punctuation, then lowercase."""
    s = str(s).strip()
    s = s.rstrip(".,!?;:")
    s = s.strip()
    return s.lower()


def text_class(tok: str) -> str:
    n = norm(tok)
    if n == "yes":
        return "Yes"
    if n == "no":
        return "No"
    return "invalid"


def id_class(tid: int, yes_ids: list[int], no_ids: list[int]) -> str:
    if tid in yes_ids:
        return "Yes"
    if tid in no_ids:
        return "No"
    return "invalid"


def provider_is_parasail(p) -> bool:
    """Accept Parasail, parasail, Parasail fp8 style provider strings."""
    if not isinstance(p, str):
        return False
    s = p.strip().lower()
    if s == "parasail":
        return True
    if s.startswith("parasail") and len(s) > 8 and not s[8].isalpha():
        return True
    return False


# -------------------------------------------------------------- small helpers

def _real_finite(x) -> bool:
    if isinstance(x, bool):
        return False
    if not isinstance(x, (int, float)):
        return False
    return math.isfinite(float(x))


def _num_or_none(x):
    return float(x) if _real_finite(x) else None


def decode_bytes(value):
    """Decode an OpenAI-style bytes field (list of ints) or an already-string token."""
    if value is None:
        return None
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", "replace")
    if isinstance(value, (list, tuple)) and all(
        isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 255 for v in value
    ):
        return bytes(value).decode("utf-8", "replace")
    if isinstance(value, str):
        return value
    return None


def _bytes_key(value):
    if value is None:
        return None
    if isinstance(value, (list, tuple)) and all(
        isinstance(v, int) and not isinstance(v, bool) for v in value
    ):
        return ("ints", tuple(value))
    if isinstance(value, str):
        return ("str", value)
    return ("other", repr(value))


def _entry_token(e: dict):
    tok = e.get("token")
    if isinstance(tok, str):
        return tok
    return decode_bytes(e.get("bytes"))


def _prob_from_logprob(lp):
    """exp(lp); returns 0.0 on underflow, None for unusable values."""
    if lp is None or not _real_finite(lp):
        return None
    if lp <= -745.0:
        return 0.0
    if lp > 709.0:
        return None
    return math.exp(lp)


def _bernoulli_var_sum(ps) -> float:
    """sum p(1-p) with numeric guard; negative terms (p outside [0,1]) clamped to 0."""
    total = 0.0
    for p in ps:
        if p is None:
            continue
        term = p * (1.0 - p)
        if term > 0.0:
            total += term
    return total


def sd_poisson(ps) -> float:
    return math.sqrt(_bernoulli_var_sum(ps))


def wilson_ci(k: int, n: int, z: float = WILSON_Z) -> dict | None:
    """Wilson score 95% interval for a proportion; None when n == 0."""
    if n <= 0:
        return None
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    root = math.sqrt(max(0.0, p * (1.0 - p) / n + z2 / (4.0 * n * n)))
    half = z * root / denom
    lo = max(0.0, center - half)
    hi = min(1.0, center + half)
    return {"n": n, "k": k, "p": p, "z": z, "center": center, "half": half, "lo": lo, "hi": hi}


def johnson_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ------------------------------------------------------------ response reading

def readable_top_logprobs(rec: dict):
    """Return (readable, first_content_entry, reason)."""
    if rec.get("ok") is not True:
        return False, None, "call_failed"
    lp = rec.get("logprobs")
    if not isinstance(lp, dict):
        return False, None, "logprobs_absent"
    content = lp.get("content")
    if not isinstance(content, list) or not content or not isinstance(content[0], dict):
        return False, None, "content_logprobs_absent"
    entries = content[0].get("top_logprobs")
    if not isinstance(entries, list) or not entries:
        return False, None, "top_logprobs_list_absent_or_empty"
    return True, content[0], None


def not_called_call(call_id: str) -> dict:
    """Placeholder for a call that was never made: numeric/derived fields null."""
    return {
        "call_id": call_id,
        "called": False,
        "ok": None,
        "answer_text": None,
        "finish_reason": None,
        "provider": None,
        "provider_is_parasail": None,
        "response_id": None,
        "cost_usd": None,
        "usage_prompt_tokens": None,
        "usage_completion_tokens": None,
        "cost_estimate_usd": None,
        "readable": False,
        "readable_reason": "not_called",
        "top_logprobs_count": None,
        "first_entry_is_sampled": None,
        "sampled_token": None,
        "sampled_logprob": None,
        "sampled_class": None,
        "sampled_in_top_logprobs": None,
        "sampled_exp_logprob_match": None,
        "sampled_reported_probability": None,
        "sampled_match_details": [],
        "sentinel_entry_count": None,
        "above_zero_logprob_count": None,
        "duplicate_listed_tokens": None,
        "duplicate_exact_entries": None,
        "tokenizer_identity_mismatches": [],
        "listed_entries": [],
        "L": None,
        "T": None,
        "y": None,
        "n": None,
        "O": None,
        "raw_r": None,
        "r": None,
        "audit_pass": None,
        "audit_fail_reasons": None,
    }


def parse_call(rec: dict, yes_ids: list[int], no_ids: list[int]) -> dict:
    """Parse one raw response record into per-call masses, audit flags and checks."""
    call_id = rec.get("id")
    ok = rec.get("ok") if isinstance(rec.get("ok"), bool) else None
    answer_text = rec.get("text") if isinstance(rec.get("text"), str) else None
    finish_reason = rec.get("finish_reason")
    raw_provider = rec.get("provider")
    if raw_provider is None or raw_provider == "":
        provider_pin = None
    else:
        provider_pin = provider_is_parasail(raw_provider)
    response_id = rec.get("response_id")

    usage = rec.get("usage") if isinstance(rec.get("usage"), dict) else {}
    pt = _num_or_none(usage.get("prompt_tokens"))
    ct = _num_or_none(usage.get("completion_tokens"))
    pt_num = pt if pt is not None else 0.0
    ct_num = ct if ct is not None else 0.0
    raw_cost = rec.get("cost_usd")
    cost_usd = float(raw_cost) if _real_finite(raw_cost) else 0.0
    cost_estimate = (pt_num * PRICE_PROMPT_USD_PER_M + ct_num * PRICE_COMP_USD_PER_M) / 1e6

    readable, first, reason = readable_top_logprobs(rec)

    out = {
        "call_id": call_id,
        "called": True,
        "ok": ok,
        "answer_text": answer_text,
        "finish_reason": finish_reason,
        "provider": raw_provider,
        "provider_is_parasail": provider_pin,
        "response_id": response_id,
        "cost_usd": cost_usd,
        "usage_prompt_tokens": pt_num,
        "usage_completion_tokens": ct_num,
        "cost_estimate_usd": cost_estimate,
        "readable": readable,
        "readable_reason": reason,
        "top_logprobs_count": None,
        "first_entry_is_sampled": None,
        "sampled_token": None,
        "sampled_logprob": None,
        "sampled_class": None,
        "sampled_in_top_logprobs": None,
        "sampled_exp_logprob_match": None,
        "sampled_reported_probability": None,
        "sampled_match_details": [],
        "sentinel_entry_count": None,
        "above_zero_logprob_count": None,
        "duplicate_listed_tokens": None,
        "duplicate_exact_entries": None,
        "tokenizer_identity_mismatches": [],
        "listed_entries": [],
        "L": None,
        "T": None,
        "y": None,
        "n": None,
        "O": None,
        "raw_r": None,
        "r": None,
        "audit_pass": False,
        "audit_fail_reasons": ["call_failed"] if ok is not True else [reason],
    }

    if not readable:
        return out

    entries = first["top_logprobs"]
    sampled_token = _entry_token(first)
    sampled_logprob = _num_or_none(first.get("logprob"))
    sampled_class = text_class(sampled_token) if isinstance(sampled_token, str) else None
    sampled_p = _prob_from_logprob(sampled_logprob)
    first_bytes_key = _bytes_key(first.get("bytes"))

    listed_entries = []
    malformed = False
    above_zero = False  # at least one logprob > 1e-12
    above_zero_count = 0
    sentinel_count = 0
    tokens_available = []
    pairs_seen = []
    mismatch_details = []
    L_sum = 0.0
    y_sum = 0.0
    n_sum = 0.0
    present_yes = False
    present_no = False

    matches = []
    first_entry_is_sampled = False

    for index, e in enumerate(entries):
        is_dict = isinstance(e, dict)
        tok = _entry_token(e) if is_dict else None
        lp = _num_or_none(e.get("logprob")) if is_dict else None
        tid_raw = e.get("token_id") if is_dict else None
        tid = tid_raw if isinstance(tid_raw, int) and not isinstance(tid_raw, bool) else None
        bkey = _bytes_key(e.get("bytes")) if is_dict else None

        if lp is not None:
            if lp > 1e-12:
                above_zero = True
                above_zero_count += 1
            if lp <= -9999.0:
                sentinel_count += 1

        if tok is not None:
            tokens_available.append(tok)
            pairs_seen.append((tok, lp))

        entry_ok = (tok is not None) and (lp is not None) and (lp <= 709.0)
        if not entry_ok:
            malformed = True
            listed_entries.append({
                "token": tok,
                "logprob": lp,
                "p": None,
                "class": None,
                "token_id": tid,
                "malformed": True,
            })
            continue

        p = _prob_from_logprob(lp)
        cls = text_class(tok)
        if tid is not None:
            tid_cls = id_class(tid, yes_ids, no_ids)
            if tid_cls != cls:
                mismatch_details.append({
                    "token_id": tid,
                    "token": tok,
                    "text_class": cls,
                    "id_class": tid_cls,
                })
        listed_entries.append({
            "token": tok,
            "logprob": lp,
            "p": p,
            "class": cls,
            "token_id": tid,
            "malformed": False,
        })
        L_sum += p
        if cls == "Yes":
            y_sum += p
            present_yes = True
        elif cls == "No":
            n_sum += p
            present_no = True

        matched = (sampled_token is not None and tok == sampled_token) or (
            bkey is not None and first_bytes_key is not None and bkey == first_bytes_key
        )
        if matched:
            matches.append({"entry_index": index, "token": tok, "logprob": lp, "p": p})
            if index == 0:
                first_entry_is_sampled = True

    # duplicates among listed tokens (token strings present)
    duplicate_tokens = len(tokens_available) - len(set(tokens_available))
    duplicate_exact = len(pairs_seen) - len(set(pairs_seen))

    L = None if malformed else L_sum
    y = y_sum if present_yes else None
    n = n_sum if present_no else None
    T = (1.0 - L) if L is not None else None
    O = (L - y - n) if (L is not None and y is not None and n is not None) else None
    raw_r = (1.0 - y - n) if (y is not None and n is not None) else None

    fail_reasons = []
    if malformed:
        fail_reasons.append("malformed_logprob_or_token_entry")
    if above_zero:
        fail_reasons.append("logprob_above_zero")
    if duplicate_tokens > 0:
        fail_reasons.append("duplicate_listed_token")
    if not present_yes:
        fail_reasons.append("missing_yes_class")
    if not present_no:
        fail_reasons.append("missing_no_class")
    if T is not None and T > T_THRESHOLD + 1e-12:
        fail_reasons.append("tail_above_0.01")
    if T is not None and T < T_MIN:
        fail_reasons.append("listed_mass_exceeds_one")
    audit_pass = len(fail_reasons) == 0
    r = max(0.0, raw_r) if (audit_pass and raw_r is not None) else None

    sampled_in_list = bool(matches)
    sampled_exp_match = False
    if sampled_p is not None and matches:
        for m in matches:
            p_entry = m["p"]
            tol = 1e-9 + 1e-6 * max(p_entry, sampled_p)
            if abs(p_entry - sampled_p) <= tol:
                sampled_exp_match = True
                break

    out.update({
        "top_logprobs_count": len(entries),
        "first_entry_is_sampled": first_entry_is_sampled,
        "sampled_token": sampled_token,
        "sampled_logprob": sampled_logprob,
        "sampled_class": sampled_class,
        "sampled_in_top_logprobs": sampled_in_list,
        "sampled_exp_logprob_match": sampled_exp_match,
        "sampled_reported_probability": sampled_p,
        "sampled_match_details": matches,
        "sentinel_entry_count": sentinel_count,
        "above_zero_logprob_count": above_zero_count,
        "duplicate_listed_tokens": duplicate_tokens,
        "duplicate_exact_entries": duplicate_exact,
        "tokenizer_identity_mismatches": mismatch_details,
        "listed_entries": listed_entries,
        "L": L,
        "T": T,
        "y": y,
        "n": n,
        "O": O,
        "raw_r": raw_r,
        "r": r,
        "audit_pass": audit_pass,
        "audit_fail_reasons": fail_reasons,
    })
    return out


# ------------------------------------------------------------ item assembly

def pair_outcome(class_a: str, class_b: str) -> str:
    ordered = sorted([class_a, class_b], key=lambda c: (CLASS_RANK.get(c, 9), c))
    return ordered[0] + "+" + ordered[1]


def make_out_item(example: dict, rec_by_id: dict, yes_ids: list[int], no_ids: list[int]) -> dict:
    """Assemble one OUT.jsonl row from a staged dataset example and its records."""
    row_index = int(example["metadata_row_index"])
    item_id = str(example.get("metadata_item_id", row_index))
    prompt = example["input"]
    call_a_id = str(example["metadata_call_id_a"])
    call_b_id = str(example["metadata_call_id_b"])

    rec_a = rec_by_id.get(call_a_id)
    rec_b = rec_by_id.get(call_b_id)
    call_a = parse_call(rec_a, yes_ids, no_ids) if rec_a is not None else not_called_call(call_a_id)
    call_b = parse_call(rec_b, yes_ids, no_ids) if rec_b is not None else not_called_call(call_b_id)

    called_a = bool(call_a["called"])
    called_b = bool(call_b["called"])
    readable_a = bool(call_a["readable"])
    readable_b = bool(call_b["readable"])
    both_readable = readable_a and readable_b
    audit_a = call_a["audit_pass"] is True
    audit_b = call_b["audit_pass"] is True
    usable = both_readable and audit_a and audit_b

    sc_a = call_a["sampled_class"]
    sc_b = call_b["sampled_class"]
    valid_pair = both_readable and sc_a in ("Yes", "No") and sc_b in ("Yes", "No")

    if not called_a or not readable_a:
        invalid_a = None
    else:
        invalid_a = sc_a == "invalid"
    if not called_b or not readable_b:
        invalid_b = None
    else:
        invalid_b = sc_b == "invalid"

    flip_flag = valid_pair and sc_a != sc_b
    flip_flag_usable = usable and flip_flag
    outcome = pair_outcome(sc_a, sc_b) if usable else None

    g = g_c = d = None
    if usable and call_a["y"] is not None and call_a["n"] is not None and call_b["y"] is not None and call_b["n"] is not None:
        ya, na, yb, nb = call_a["y"], call_a["n"], call_b["y"], call_b["n"]
        ra, rb = call_a["r"], call_b["r"]
        g = ya * nb + na * yb
        g_c = ya * (1.0 - yb) + (1.0 - ya) * yb
        d_raw = ya * rb + yb * ra
        if d_raw < 0.0 and d_raw >= -1e-12:
            d_raw = 0.0
        d = d_raw
        # algebraic identity g_c - g == d must hold from the same masses
        if abs((g_c - g) - d_raw) > 1e-8:
            raise ValueError(
                "pair identity failed for item {}: g_c-g={} d={}".format(item_id, g_c - g, d_raw)
            )

    counts_K = bool(usable and outcome == "Yes+No")
    counts_Ccomp = bool(usable and ((sc_a == "Yes") != (sc_b == "Yes")) and "Yes" in (sc_a, sc_b))
    counts_Eoff = bool(usable and ((sc_a == "Yes") and sc_b == "invalid") or ((sc_b == "Yes") and sc_a == "invalid"))

    same_label_flag = bool(both_readable and sc_a == sc_b and sc_a in ("Yes", "No") and sc_b in ("Yes", "No"))
    same_first_token = bool(
        both_readable
        and call_a["sampled_token"] is not None
        and call_b["sampled_token"] is not None
        and call_a["sampled_token"] == call_b["sampled_token"]
    )
    same_answer_text = bool(both_readable and call_a["answer_text"] == call_b["answer_text"])

    made_a = call_a["cost_usd"] if called_a else None
    made_b = call_b["cost_usd"] if called_b else None
    costs = [c for c in (made_a, made_b) if c is not None]
    ests = [call_a["cost_estimate_usd"] if called_a else None,
            call_b["cost_estimate_usd"] if called_b else None]
    ests = [e for e in ests if e is not None]
    item_cost = sum(costs) if costs else None
    item_cost_est = sum(ests) if ests else None

    uncalled_any = (not called_a) or (not called_b)

    return {
        "item_id": item_id,
        "row_index": row_index,
        "question": example["metadata_question"],
        "passage": example["metadata_passage"],
        "gold_label": example["output"],
        "gold_answer_bool": example["metadata_gold_answer_bool"],
        "prompt": prompt,
        "prompt_sha256": example["metadata_prompt_sha256_a"],
        "prompt_bytes": example["metadata_prompt_bytes_a"],
        "called_a": called_a,
        "called_b": called_b,
        "call_a": call_a,
        "call_b": call_b,
        "answer_text_a": call_a["answer_text"] if called_a else None,
        "answer_text_b": call_b["answer_text"] if called_b else None,
        "sampled_token_a": call_a["sampled_token"] if called_a else None,
        "sampled_token_b": call_b["sampled_token"] if called_b else None,
        "sampled_class_a": call_a["sampled_class"] if called_a else None,
        "sampled_class_b": call_b["sampled_class"] if called_b else None,
        "item_cost_usd": item_cost,
        "item_cost_estimate_usd": item_cost_est,
        "usable_audited_item": bool(usable),
        "both_readable": bool(both_readable),
        "valid_pair": bool(valid_pair),
        "invalid_first_token_a": invalid_a,
        "invalid_first_token_b": invalid_b,
        "flip_flag": bool(flip_flag),
        "flip_flag_usable_audited": bool(flip_flag_usable),
        "pair_outcome": outcome,
        "g": g,
        "g_c": g_c,
        "d": d,
        "counts_into_K": counts_K,
        "counts_into_Ccomp": counts_Ccomp,
        "counts_into_Eoff": counts_Eoff,
        "same_label_flag": same_label_flag,
        "same_first_token_flag": same_first_token,
        "same_answer_text_flag": same_answer_text,
        "audit_pass_a": call_a["audit_pass"] if called_a else None,
        "audit_pass_b": call_b["audit_pass"] if called_b else None,
        "audit_fail_reasons_a": call_a["audit_fail_reasons"] if called_a else None,
        "audit_fail_reasons_b": call_b["audit_fail_reasons"] if called_b else None,
        "provider_a": call_a["provider"] if called_a else None,
        "provider_b": call_b["provider"] if called_b else None,
        "note": (
            "Null fields in an uncalled slot mean the call was not made; no answer is invented or simulated."
            if uncalled_any else None
        ),
    }


def build_item(call_id: str, prompt: str) -> dict:
    """Request item exactly as specified: no penalty/top_k/min_p/seed/stop/tools keys."""
    return {
        "id": call_id,
        "model": MODEL,
        "max_tokens": MAX_OUT,
        "messages": [{"role": "user", "content": prompt}],
        **EXTRA,
    }


# ---------------------------------------------------------- raw record loading

def load_raw_records(path: Path):
    """Read raw_calls.jsonl. Returns (records, info). A torn unterminated last line is ignored."""
    info = {
        "path": rel_display(path),
        "exists": path.exists(),
        "torn_last_line_ignored": False,
        "invalid_middle_lines": [],
        "non_dict_lines": [],
        "n_lines": 0,
    }
    if not path.exists():
        return [], info
    raw = path.read_bytes()
    lines = raw.splitlines(keepends=True)
    info["n_lines"] = len(lines)
    records = []
    for idx, line in enumerate(lines, 1):
        if not line.strip():
            continue
        if not line.endswith(b"\n"):
            # unterminated last line: ignore (complete_many trims torn lines on resume)
            info["torn_last_line_ignored"] = True
            continue
        try:
            obj = json.loads(line.decode("utf-8", errors="strict"))
        except (ValueError, UnicodeDecodeError) as exc:
            if idx == len(lines):
                info["torn_last_line_ignored"] = True
                continue
            info["invalid_middle_lines"].append({"line": idx, "error": str(exc)})
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("id"), str):
            info["non_dict_lines"].append({"line": idx})
            continue
        records.append(obj)
    return records, info


def records_by_id(records: list[dict]):
    """Map id -> record (first occurrence kept) plus duplicate/unexpected bookkeeping."""
    by_id = {}
    duplicates = []
    for rec in records:
        rid = rec.get("id")
        if rid in by_id:
            duplicates.append(rid)
        else:
            by_id[rid] = rec
    return by_id, duplicates


def outcome_counts(records, planned_ids: list[str]):
    """Counts of planned ids present/ok/failed; accepts a record list or an id->record mapping."""
    if isinstance(records, dict):
        by = dict(records)
        list_records = list(by.values())
    else:
        list_records = list(records)
        by = {}
        for rec in list_records:
            rid = rec.get("id")
            if rid not in by:
                by[rid] = rec
    planned = set(planned_ids)
    present = [i for i in planned_ids if i in by]
    missing = [i for i in planned_ids if i not in by]
    extra = [rec.get("id") for rec in list_records if rec.get("id") not in planned]
    ok_ids = [i for i in present if by[i].get("ok") is True]
    fail_ids = [i for i in present if by[i].get("ok") is not True]
    return {
        "records_present": len(present),
        "planned_count": len(planned_ids),
        "ok_true_ids": ok_ids,
        "ok_false_ids": fail_ids,
        "missing_ids": missing,
        "unexpected_ids": extra,
    }


def write_json(path: Path, payload) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


# ------------------------------------------------------------ dataset invariants

def load_dataset(path: Path | None = None) -> dict:
    p = Path(path) if path is not None else (BASE_DIR / "full_data_out.json")
    return json.loads(p.read_text(encoding="utf-8"))


def verify_dataset(path: Path | None = None) -> dict:
    """Verify the staged full_data_out.json invariants (STEP 1); no downloads, no tokenizer."""
    result = {
        "passed": False,
        "errors": [],
        "checks": [],
        "file": rel_display(path if path is not None else (BASE_DIR / "full_data_out.json")),
    }
    try:
        data = load_dataset(path)
    except FileNotFoundError as exc:
        result["errors"].append("full_data_out.json not found: " + rel_display(path if path is not None else (BASE_DIR / "full_data_out.json")))
        return result
    except (ValueError, OSError) as exc:
        result["errors"].append("cannot read full_data_out.json: " + (getattr(exc, "strerror", None) or type(exc).__name__))
        return result

    datasets = data.get("datasets")
    metadata = data.get("metadata")
    if not isinstance(datasets, list) or len(datasets) < 1 or not isinstance(datasets[0], dict):
        result["errors"].append("datasets must be a non-empty list")
        return result
    group = datasets[0]
    examples = group.get("examples")
    if not isinstance(examples, list):
        result["errors"].append("examples must be a list")
        return result

    def add(name, value, expected, ok):
        result["checks"].append({"name": name, "value": value, "expected": expected, "passed": bool(ok)})

    ok_ds = group.get("dataset") == "google/boolq"
    add("dataset_name", group.get("dataset"), "google/boolq", ok_ds)
    if not ok_ds:
        result["errors"].append("dataset[0].dataset is not google/boolq")
    ok_n = len(examples) == 30
    add("n_examples", len(examples), 30, ok_n)
    if not ok_n:
        result["errors"].append("expected 30 examples, found {}".format(len(examples)))

    outputs = [e.get("output") for e in examples]
    n_yes = sum(1 for o in outputs if o == "Yes")
    n_no = sum(1 for o in outputs if o == "No")
    ok_strat = (n_yes == 15 and n_no == 15 and n_yes + n_no == len(examples))
    add("gold_strata_counts", {"Yes": n_yes, "No": n_no}, {"Yes": 15, "No": 15}, ok_strat)
    if not ok_strat:
        result["errors"].append("expected 15 gold Yes and 15 gold No, found {} Yes {} No".format(n_yes, n_no))

    rows = []
    max_bytes = 0
    all_prompt_ok = True
    all_ids_ok = True
    for i, e in enumerate(examples):
        row = e.get("metadata_row_index")
        if not isinstance(row, int) or isinstance(row, bool):
            result["errors"].append("example {} has non-integer metadata_row_index".format(i))
            all_ids_ok = False
            continue
        rows.append(row)
        item_id = e.get("metadata_item_id")
        # The staged artifact stores metadata_item_id as an integer; the plan phrase
        # metadata_item_id == str(row) is met by comparing the canonical decimal strings.
        if str(item_id) != str(row):
            result["errors"].append("example {} item id {} != row {}".format(i, item_id, row))
            all_ids_ok = False
        if e.get("metadata_call_id_a") != "{}a".format(row) or e.get("metadata_call_id_b") != "{}b".format(row):
            result["errors"].append("example {} call ids do not match row {}a/{}b".format(i, row, row))
            all_ids_ok = False
        prompt = e.get("input")
        pa = e.get("metadata_prompt_a")
        pb = e.get("metadata_prompt_b")
        if not isinstance(prompt, str) or prompt != pa or prompt != pb:
            result["errors"].append("example {} prompt copies differ".format(i))
            all_prompt_ok = False
            continue
        raw = prompt.encode("utf-8")
        sha = hashlib.sha256(raw).hexdigest()
        if sha != e.get("metadata_prompt_sha256_a") or sha != e.get("metadata_prompt_sha256_b"):
            result["errors"].append("example {} prompt sha mismatch".format(i))
            all_prompt_ok = False
        if len(raw) != e.get("metadata_prompt_bytes_a") or len(raw) != e.get("metadata_prompt_bytes_b"):
            result["errors"].append("example {} prompt byte length mismatch".format(i))
            all_prompt_ok = False
        if e.get("metadata_prompts_byte_identical") is not True:
            result["errors"].append("example {} metadata_prompts_byte_identical not True".format(i))
            all_prompt_ok = False
        max_bytes = max(max_bytes, len(raw))

    add("metadata_item_id_and_call_ids", rows, "metadata_item_id==str(row_index); call ids '<row>a','<row>b'", all_ids_ok)
    add("prompt_byte_identity_all_rows", all_prompt_ok, True, all_prompt_ok)
    add("row_indices_ascending", rows == sorted(rows), True, rows == sorted(rows))
    if rows != sorted(rows):
        result["errors"].append("examples are not in ascending row index order")
    ok_max = max_bytes <= EXPECTED_MAX_PROMPT_BYTES
    add("max_prompt_bytes", max_bytes, "<= {}".format(EXPECTED_MAX_PROMPT_BYTES), ok_max)
    if not ok_max:
        result["errors"].append("max prompt bytes {} exceeds {}".format(max_bytes, EXPECTED_MAX_PROMPT_BYTES))

    vc = metadata.get("variant_classes") if isinstance(metadata, dict) else None
    if not isinstance(vc, dict):
        result["errors"].append("metadata.variant_classes missing")
        return result
    members = vc.get("members")
    if not isinstance(members, list) or len(members) != 12:
        result["errors"].append("variant_classes.members must list 12 members")
        return result
    yes_ids = sorted(m["token_id"] for m in members if m.get("class") == "Yes")
    no_ids = sorted(m["token_id"] for m in members if m.get("class") == "No")
    ok_yes = yes_ids == EXPECTED_YES_IDS
    ok_no = no_ids == EXPECTED_NO_IDS
    add("yes_class_ids", yes_ids, EXPECTED_YES_IDS, ok_yes)
    add("no_class_ids", no_ids, EXPECTED_NO_IDS, ok_no)
    if not ok_yes or not ok_no:
        result["errors"].append("declared Yes/No class ids differ from the expected 6+6 table")

    members_sorted = sorted(members, key=lambda m: (0 if m.get("class") == "Yes" else 1, m["token_id"]))
    payload = {"counts": {"Yes": 6, "No": 6}, "members": members_sorted}
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    expected_sha = vc.get("table_sha256")
    ok_hash = digest == expected_sha == EXPECTED_TABLE_SHA
    add("class_table_sha256", digest, EXPECTED_TABLE_SHA, ok_hash)
    if not ok_hash:
        result["errors"].append(
            "recomputed table sha {} does not match stored {} / expected {}".format(
                digest, expected_sha, EXPECTED_TABLE_SHA))

    result["row_ids"] = rows
    result["call_ids_a"] = ["{}a".format(r) for r in rows]
    result["call_ids_b"] = ["{}b".format(r) for r in rows]
    result["planned_call_ids"] = [cid for r in rows for cid in ("{}a".format(r), "{}b".format(r))]
    result["pilot_rows"] = rows[:PILOT_ROWS]
    result["pilot_call_ids"] = [cid for r in rows[:PILOT_ROWS] for cid in ("{}a".format(r), "{}b".format(r))]
    result["yes_ids"] = yes_ids
    result["no_ids"] = no_ids
    result["max_prompt_bytes"] = max_bytes
    result["table_sha256_recomputed"] = digest
    result["table_sha256_expected"] = EXPECTED_TABLE_SHA
    result["passed"] = len(result["errors"]) == 0 and all(c["passed"] for c in result["checks"])
    return result


def sample_fingerprint(item_ids: list[str]) -> str:
    """SHA-256 of the frozen sample item ids, natural numeric order, joined by newlines."""
    ordered = sorted(item_ids, key=lambda s: (int(s) if str(s).isdigit() else 10**18, str(s)))
    return hashlib.sha256("\n".join(ordered).encode("utf-8")).hexdigest()


def sample_fingerprint_lexicographic(item_ids: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(str(s) for s in item_ids)).encode("utf-8")).hexdigest()


# ------------------------------------------------------------ pilot gate

def compute_pilot_gate(records_by_id: dict, pilot_ids: list[str], yes_ids: list[int], no_ids: list[int]) -> dict:
    """Gate: every one of the 8 pilot call ids exists, ok True, readable top_logprobs, Parasail provider."""
    gate = True
    reasons = {}
    diagnostics = []
    for cid in pilot_ids:
        rec = records_by_id.get(cid)
        fail = []
        if rec is None:
            fail.append("record_missing")
            diagnostics.append({
                "call_id": cid,
                "record_present": False,
                "ok": None,
                "provider_raw": None,
                "top_logprobs_count": None,
                "sampled_token": None,
                "sampled_in_list": None,
                "sampled_exp_match": None,
                "sentinel_entry_count": None,
                "first_entry_is_sampled": None,
                "cost_usd": None,
                "usage_prompt_tokens": None,
                "usage_completion_tokens": None,
                "text_length": None,
                "finish_reason": None,
                "answer_text": None,
            })
            reasons[cid] = fail
            gate = False
            continue
        ok = rec.get("ok")
        if ok is not True:
            fail.append("call_not_ok")
        readable, first, rsn = readable_top_logprobs(rec)
        if not readable:
            fail.append("top_logprobs_not_readable:" + str(rsn))
        raw_provider = rec.get("provider")
        if raw_provider is None or raw_provider == "":
            pin = None
        else:
            pin = provider_is_parasail(raw_provider)
        if pin is not True:
            fail.append("provider_not_parasail:" + repr(raw_provider))
        parsed = parse_call(rec, yes_ids, no_ids)
        entries = first.get("top_logprobs") if readable and isinstance(first, dict) else None
        diagnostics.append({
            "call_id": cid,
            "record_present": True,
            "ok": ok,
            "provider_raw": raw_provider,
            "provider_is_parasail": pin,
            "top_logprobs_count": len(entries) if isinstance(entries, list) else None,
            "sampled_token": parsed["sampled_token"],
            "sampled_class": parsed["sampled_class"],
            "sampled_in_list": parsed["sampled_in_top_logprobs"],
            "sampled_exp_match": parsed["sampled_exp_logprob_match"],
            "sentinel_entry_count": parsed["sentinel_entry_count"],
            "first_entry_is_sampled": parsed["first_entry_is_sampled"],
            "cost_usd": parsed["cost_usd"],
            "usage_prompt_tokens": parsed["usage_prompt_tokens"],
            "usage_completion_tokens": parsed["usage_completion_tokens"],
            "text_length": len(rec.get("text") or "") if isinstance(rec.get("text"), str) else None,
            "finish_reason": rec.get("finish_reason"),
            "answer_text": rec.get("text"),
        })
        reasons[cid] = fail
        if fail:
            gate = False
    return {
        "gate": bool(gate),
        "pilot_ids": list(pilot_ids),
        "pilot_rows": [cid[:-1] for cid in pilot_ids],
        "reasons": reasons,
        "diagnostics": diagnostics,
        "decision": "proceed_to_main_batch" if gate else "stop_after_pilot_analyze_only",
        "paid_calls_made_in_pilot_records": len([cid for cid in pilot_ids if cid in records_by_id]),
    }