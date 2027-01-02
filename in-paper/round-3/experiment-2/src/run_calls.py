#!/usr/bin/env python3
"""Paid-call phases: pilot (first 4 pairs = 8 calls) and rest (remaining 26 pairs = 52 calls).

Resume-safe: any call id that already has a record in raw_calls.jsonl (ok or failed)
is never resent.  Uses the logging-only copy aii_openrouter_logged.py (complete_many).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import core  # noqa: E402
from aii_openrouter_logged import CallFailedError, CallRefusedError, complete_many  # noqa: E402

RAW_PATH = BASE / "raw_calls.jsonl"
PILOT_GATE_PATH = BASE / "pilot_gate.json"
LOGS_DIR = BASE / "logs"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_examples() -> list[dict]:
    data = core.load_dataset()
    return data["datasets"][0]["examples"]


def existing_ids(records: list[dict]) -> set[str]:
    return {r.get("id") for r in records if isinstance(r.get("id"), str)}


def build_phase_items(examples: list[dict], phase: str, already: set[str]) -> list[dict]:
    rows = examples[: core.PILOT_ROWS] if phase == "pilot" else examples[core.PILOT_ROWS:]
    items = []
    for ex in rows:
        row = ex["metadata_row_index"]
        for cid in (ex["metadata_call_id_a"], ex["metadata_call_id_b"]):
            if cid in already:
                continue
            items.append(core.build_item(cid, ex["input"]))
    return items


def conservative_upper_bound(items: list[dict]) -> float:
    """Worst-case token-based cost: UTF-8 bytes as tokens (bytes >= tokens) plus output."""
    total = 0.0
    for item in items:
        prompt = item["messages"][0]["content"]
        prompt_bytes = len(prompt.encode("utf-8"))
        total += (prompt_bytes * core.PRICE_PROMPT_USD_PER_M + core.MAX_OUT * core.PRICE_COMP_USD_PER_M) / 1e6
    return total


def recorded_cost_totals(records: list[dict], yes_ids: list[int], no_ids: list[int]) -> tuple[float, float]:
    recorded = 0.0
    estimated = 0.0
    for rec in records:
        c = rec.get("cost_usd")
        if core._real_finite(c):
            recorded += float(c)
        usage = rec.get("usage") if isinstance(rec.get("usage"), dict) else {}
        pt = core._num_or_none(usage.get("prompt_tokens")) or 0.0
        ct = core._num_or_none(usage.get("completion_tokens")) or 0.0
        estimated += (pt * core.PRICE_PROMPT_USD_PER_M + ct * core.PRICE_COMP_USD_PER_M) / 1e6
    return recorded, estimated


def write_status(phase: str, status: dict) -> None:
    path = BASE / "phase_status_{}.json".format(phase)
    core.write_json(path, status)


def summarize(records: list[dict], planned_ids: list[str]) -> dict:
    by_id, dups = core.records_by_id(records)
    counts = core.outcome_counts(records, planned_ids)
    recorded, estimated = recorded_cost_totals(records, [], [])
    return {
        "records_in_raw_file": len(records),
        "unique_record_ids": len(by_id),
        "duplicate_record_ids": dups,
        "records_present_planned": counts["records_present"],
        "planned_count": counts["planned_count"],
        "ok_true_count": len(counts["ok_true_ids"]),
        "ok_false_count": len(counts["ok_false_ids"]),
        "missing_planned_ids": counts["missing_ids"],
        "unexpected_ids": counts["unexpected_ids"],
        "total_recorded_cost_usd": recorded,
        "total_estimated_cost_usd": estimated,
        "raw_file_info": None,
    }


def run_phase(phase: str, parallel: int) -> int:
    LOGS_DIR.mkdir(exist_ok=True)
    started = utc_now()
    t0 = time.time()

    verification = core.verify_dataset()
    if not verification.get("passed"):
        print("dataset verification failed:", verification.get("errors"))
        write_status(phase, {"phase": phase, "exit_code": 1, "error": "dataset_verification_failed",
                             "errors": verification.get("errors"), "started": started, "finished": utc_now()})
        return 1

    examples = load_examples()
    planned_ids = verification["planned_call_ids"]
    pilot_ids = verification["pilot_call_ids"]
    yes_ids = verification["yes_ids"]
    no_ids = verification["no_ids"]

    records, info = core.load_raw_records(RAW_PATH)
    if info["invalid_middle_lines"]:
        print("raw_calls.jsonl has invalid middle lines:", info["invalid_middle_lines"])
        write_status(phase, {"phase": phase, "exit_code": 1, "error": "raw_file_corrupt",
                             "raw_file_info": info, "started": started, "finished": utc_now()})
        return 1
    if info["torn_last_line_ignored"]:
        print("ignoring torn unterminated last line of raw_calls.jsonl (will be trimmed on resume by complete_many)")

    by_id, dups = core.records_by_id(records)
    unexpected = sorted([rid for rid in by_id if rid not in planned_ids])
    if unexpected:
        print("raw_calls.jsonl contains ids outside the 60 planned call ids:", unexpected)
        write_status(phase, {"phase": phase, "exit_code": 1, "error": "unexpected_record_ids",
                             "unexpected_ids": unexpected, "started": started, "finished": utc_now()})
        return 1
    if dups:
        print("raw_calls.jsonl contains duplicate ids:", sorted(set(dups)))
        write_status(phase, {"phase": phase, "exit_code": 1, "error": "duplicate_record_ids",
                             "duplicate_ids": sorted(set(dups)), "started": started, "finished": utc_now()})
        return 1

    if phase == "rest":
        gate = core.compute_pilot_gate(by_id, pilot_ids, yes_ids, no_ids)
        if not gate["gate"]:
            print("pilot gate has not passed; refusing to send the remaining 52 calls.")
            write_status(phase, {"phase": phase, "exit_code": 0, "skipped": "pilot_gate_not_passed",
                                 "pilot_gate": gate["gate"], "started": started, "finished": utc_now()})
            return 0

    already = existing_ids(records)
    items = build_phase_items(examples, phase, already)
    if len(already) + len(items) > 60:
        print("refusing: planned call cap 60 would be exceeded ({} existing + {} new)".format(len(already), len(items)))
        write_status(phase, {"phase": phase, "exit_code": 1, "error": "planned_call_cap_exceeded",
                             "started": started, "finished": utc_now()})
        return 1

    if not items:
        print("phase {}: nothing to send (all planned ids for this phase already have records).".format(phase))
        if phase == "pilot":
            gate = core.compute_pilot_gate(by_id, pilot_ids, yes_ids, no_ids)
            core.write_json(PILOT_GATE_PATH, {**gate, "computed_at": utc_now()})
        after = summarize(records, planned_ids)
        write_status(phase, {"phase": phase, "items_sent": [], "n_items_sent": 0, "exit_code": 0,
                             "nothing_to_send": True, "summary": after, "started": started,
                             "finished": utc_now(), "elapsed_s": round(time.time() - t0, 3)})
        print(json.dumps(after, ensure_ascii=False))
        return 0

    recorded_before, est_before = recorded_cost_totals(records, yes_ids, no_ids)
    worst = conservative_upper_bound(items)
    if recorded_before + est_before + worst >= core.COST_CAP_USD:
        msg = ("cost guard: recorded {:.6f} + estimated {:.6f} + worst-case {:.6f} would reach ${:.2f}; "
               "stopping before sending {} items").format(
                   recorded_before, est_before, worst, core.COST_CAP_USD, len(items))
        print(msg)
        write_status(phase, {"phase": phase, "exit_code": 3, "refused": True,
                             "refusal_kind": "local_cost_guard", "message": msg,
                             "items_not_sent": [i["id"] for i in items], "started": started,
                             "finished": utc_now()})
        return 3

    sent_ids = [i["id"] for i in items]
    print("phase {}: sending {} items at parallel {} (ids {} ... {})".format(
        phase, len(items), parallel, sent_ids[0], sent_ids[-1]))

    refusal_message = None
    refusal_kind = None
    rc = 0
    try:
        complete_many(items, RAW_PATH, model=core.MODEL, max_tokens=core.MAX_OUT, parallel=parallel)
    except CallRefusedError as exc:
        refusal_message = getattr(exc, "message", str(exc))
        refusal_kind = getattr(exc, "code", "refused")
        print("REFUSAL:", refusal_message)
        rc = 3
    except CallFailedError as exc:
        print("CALL FAILED:", getattr(exc, "message", str(exc)))
        rc = 1
    except (ValueError, OSError) as exc:
        print("ERROR:", exc)
        rc = 1

    records_after, info_after = core.load_raw_records(RAW_PATH)
    by_after, dups_after = core.records_by_id(records_after)
    counts_after = core.outcome_counts(records_after, planned_ids)
    summary_after = summarize(records_after, planned_ids)
    summary_after["raw_file_info"] = info_after

    if phase == "pilot":
        gate = core.compute_pilot_gate(by_after, pilot_ids, yes_ids, no_ids)
        gate_payload = {**gate, "computed_at": utc_now(),
                        "paid_records_for_pilot_ids": len([cid for cid in pilot_ids if cid in by_after]),
                        "raw_file_info": info_after}
        core.write_json(PILOT_GATE_PATH, gate_payload)
        print("pilot gate:", gate["gate"], "decision:", gate["decision"])
        if not gate["gate"]:
            failed = {cid: gate["reasons"][cid] for cid in pilot_ids if gate["reasons"].get(cid)}
            print("pilot gate failed for:", failed)

    status = {
        "phase": phase,
        "started": started,
        "finished": utc_now(),
        "elapsed_s": round(time.time() - t0, 3),
        "parallel": parallel,
        "items_sent_ids": sent_ids,
        "n_items_sent": len(items),
        "exit_code": rc,
        "refused": refusal_message is not None,
        "refusal_kind": refusal_kind,
        "refusal_message": refusal_message,
        "summary": summary_after,
        "planned_remaining_ids": counts_after["missing_ids"],
        "pilot_gate": core.compute_pilot_gate(by_after, pilot_ids, yes_ids, no_ids)["gate"] if phase == "pilot" else None,
        "cost_before_phase": {"recorded": recorded_before, "estimated": est_before,
                              "worst_case_for_sent_items": worst},
    }
    write_status(phase, status)
    print(json.dumps({k: status[k] for k in ("phase", "n_items_sent", "exit_code", "refused",
                                            "planned_remaining_ids", "pilot_gate")}, ensure_ascii=False))
    print(json.dumps(summary_after, ensure_ascii=False))
    return rc


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run the pilot or rest paid-call phase.")
    parser.add_argument("phase", choices=["pilot", "rest"])
    parser.add_argument("--parallel", type=int, default=None,
                        help="override default parallel (pilot 2, rest 4)")
    args = parser.parse_args(argv)
    default_parallel = 2 if args.phase == "pilot" else 4
    parallel = args.parallel if args.parallel is not None else default_parallel
    if not 1 <= parallel <= 8:
        print("parallel must be between 1 and 8 for this experiment")
        return 1
    return run_phase(args.phase, parallel)


if __name__ == "__main__":
    raise SystemExit(main())
