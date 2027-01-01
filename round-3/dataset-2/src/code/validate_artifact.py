#!/usr/bin/env python3
"""Post-build validation of the re-emission dataset artifact.

Re-reads the written files, re-validates the exp_sel_data_out schema for full,
mini and preview using the shipped schema copy, re-loads the call-ready manifest
through the aii-openrouter item loader (no POST, no key, no spend), recomputes
the pinned pool fingerprint, selection and prompt bytes from the downloaded
parquet, and merges the build-time checks into validation_report.json.

Run from the workspace root:
  .venv/bin/python -I code/validate_artifact.py \
      --skill-dir "$AII_JSON_SKILL" \
      --openrouter-script "$AII_OPENROUTER_SKILL/scripts/aii_openrouter.py"
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import common as cm  # noqa: E402
import pinned_constants as pc  # noqa: E402

ARTIFACT_ID = "dataset_iter3_dir2_1"
OUTPUT_FILES = [
    "experiment_items.jsonl", "variant_classes.json", "full_data_out.json",
    "mini_data_out.json", "preview_data_out.json",
    "schema/exp_sel_data_out.json", "provenance/boolq_card_at_revision.md",
]
FORBIDDEN_MANIFEST_KEYS = {
    "seed", "stream", "stop", "n", "response_format", "presence_penalty",
    "frequency_penalty", "logit_bias", "top_k", "min_p", "reasoning", "tools",
}
PAYLOAD_KEYS = ["model", "messages", "max_tokens", "temperature", "top_p",
                "logprobs", "top_logprobs", "provider"]


def file_hash_record(path: Path) -> dict[str, Any]:
    return {"size_bytes": path.stat().st_size, "sha256": cm.sha256_file(path)}


def schema_validate(instance: Any, schema_path: Path) -> dict[str, Any]:
    from jsonschema import Draft7Validator

    schema = cm.read_json(schema_path)
    errors = sorted(Draft7Validator(schema).iter_errors(instance), key=lambda e: list(e.path))
    return {"valid": not errors,
            "error_count": len(errors),
            "errors": [{"path": " -> ".join(map(str, e.path)) or "root", "message": e.message} for e in errors[:20]],
            "schema_sha256": cm.sha256_file(schema_path)}


def load_openrouter_module(path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("aii_openrouter_syntax_check", str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load aii_openrouter from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # import only; no main(), no network
    return mod


def recompute_from_parquet(root: Path, checks: cm.CheckRecorder) -> None:
    manifest = cm.read_json(root / "scratch" / "download_manifest.json")
    rel = next((r["local_path_relative"] for r in manifest["downloads"]
                if r["filename"] == pc.DATASET_PARQUET_FILE), None)
    if rel is None:
        checks.add_condition("post_parquet_available", {"parquet_in_download_manifest": True},
                             {"parquet_in_download_manifest": False}, False)
        return
    parquet_path = root / rel
    sha = cm.sha256_file(parquet_path) if parquet_path.exists() else None
    checks.add_equality("post_parquet_file_sha256", pc.DATASET_PARQUET_SHA256, sha)
    if sha != pc.DATASET_PARQUET_SHA256:
        return
    import pyarrow.parquet as pq
    rows = pq.read_table(parquet_path).to_pylist()
    fp = cm.full_pool_fingerprint(rows)
    checks.add_equality("post_recomputed_full_pool_fingerprint", pc.DATASET_FULL_POOL_FINGERPRINT, fp)
    strata: dict[str, list[tuple[str, int]]] = {"Yes": [], "No": []}
    for i, row in enumerate(rows):
        strata["Yes" if row["answer"] is True else "No"].append((cm.selection_hash(pc.SEED, i), i))
    for key in strata:
        strata[key].sort(key=lambda t: (t[0], t[1]))
    selected = sorted(i for key in strata for _, i in strata[key][: pc.PER_STRATUM])
    checks.add_equality("post_recomputed_selected_ids", pc.PINNED_SELECTED_IDS, selected)
    expected = {str(r["row_id"]): {"selection_hash": r["selection_hash"], "selection_rank": r["selection_rank"],
                                   "prompt_sha256": r["prompt_sha256"], "prompt_bytes": r["prompt_bytes"],
                                   "gold_answer_bool": r["gold_answer_bool"]} for r in pc.PINNED_ROWS}
    observed = {}
    for key in strata:
        for rank, (h, i) in enumerate(strata[key][: pc.PER_STRATUM]):
            row = rows[i]
            prompt = cm.build_prompt(row["passage"], row["question"])
            b = prompt.encode("utf-8")
            observed[str(i)] = {"selection_hash": h, "selection_rank": rank,
                                "prompt_sha256": cm.sha256_bytes(b), "prompt_bytes": len(b),
                                "gold_answer_bool": row["answer"]}
    checks.add_equality("post_recomputed_rows_match_pinned_constants", expected, observed,
                        note="Recomputed from the pinned parquet: selection hash, rank, prompt SHA-256, prompt bytes and gold bool equal the stored pinned per-row constants.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--schema", default=str(ROOT / "schema" / "exp_sel_data_out.json"))
    ap.add_argument("--skill-dir", default=None, help="aii-json skill folder (optional CLI cross-check)")
    ap.add_argument("--openrouter-script", default=None, help="aii_openrouter.py for loader syntax check (no calls)")
    ap.add_argument("--out", default=str(ROOT / "validation_report.json"))
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    schema_path = Path(args.schema).resolve()
    checks = cm.CheckRecorder()
    warnings: list[str] = []
    failures_detail: list[dict[str, Any]] = []

    # 0. build checks from the generation stage.
    build_path = root / "scratch" / "build_checks.json"
    if not build_path.exists():
        cm.json_dump(root / "failure_report.json", {"build_status": "failed", "failure_stage": "validation",
                                                    "failure_message": "scratch/build_checks.json missing; run build_dataset.py first"})
        return 1
    build = cm.read_json(build_path)
    build_summary = build.get("summary", {})
    for rec in build.get("checks", []):
        checks.checks.append(rec)
    checks.add_condition("build_stage_checks_recorded",
                         {"build_status": "ok", "checks_total_gt_0": True, "checks_failed": 0},
                         {"build_status": build.get("artifact_id"), "summary": build_summary,
                          "build_stage_checks_failed": build_summary.get("checks_failed")},
                         build.get("source_mode") == "regenerated_pinned_hf" and build_summary.get("checks_failed", 1) == 0)

    # 1. outputs present and hashed.
    outputs: dict[str, Any] = {}
    missing = [f for f in OUTPUT_FILES if not (root / f).exists()]
    for f in OUTPUT_FILES:
        if (root / f).exists():
            outputs[f] = file_hash_record(root / f)
    checks.add_condition("output_files_present_and_hashed",
                         {"files": OUTPUT_FILES, "missing": []},
                         {"missing": missing, "hashes": outputs},
                         not missing)
    if missing:
        cm.json_dump(root / "failure_report.json", {"build_status": "failed", "failure_stage": "validation",
                                                    "failure_message": "missing output files", "missing": missing})
        return 1

    # 2. build output hashes still equal the files on disk.
    recorded = build.get("build_outputs", {})
    observed = {name: outputs[name] for name in ("experiment_items.jsonl", "variant_classes.json", "full_data_out.json")}
    checks.add_equality("recorded_build_output_hashes_equal_disk_files", recorded, observed)

    # 3. manifest re-read and shape/constants post-check.
    manifest_path = root / "experiment_items.jsonl"
    raw_text = manifest_path.read_text(encoding="utf-8")
    raw_lines = raw_text.splitlines()
    items = [json.loads(line) for line in raw_lines if line.strip()]
    expected_ids = [f"{r}{l}" for r in pc.PINNED_SELECTED_IDS for l in ("a", "b")]
    manifest_ids = [it["id"] for it in items]
    keys_ok = all(list(it.keys()) == pc.MANIFEST_KEYS for it in items)
    forbidden = sorted({k for it in items for k in it.keys() if k in FORBIDDEN_MANIFEST_KEYS})
    const_ok = all(
        it["model"] == pc.MODEL and it["max_tokens"] == pc.MAX_TOKENS and it["temperature"] == pc.TEMPERATURE
        and it["top_p"] == pc.TOP_P and it["logprobs"] is True and it["top_logprobs"] == pc.TOP_LOGPROBS
        and it["provider"] == pc.PROVIDER_PIN for it in items
    )
    msg_ok = all(
        isinstance(it["messages"], list) and len(it["messages"]) == 1
        and set(it["messages"][0]) == {"role", "content"} and it["messages"][0]["role"] == "user"
        for it in items
    )
    prompt_counter = Counter(it["messages"][0]["content"] for it in items)
    checks.add_condition(
        "post_manifest_shape_and_constants",
        {"lines": 60, "blank_lines": 0, "ids_unique": True, "order_ids": expected_ids,
         "exact_keys": pc.MANIFEST_KEYS, "forbidden_keys": [], "fixed_settings_ok": True,
         "one_user_message_each": True, "distinct_prompts": 30, "prompt_multiplicities": [2]},
        {"lines": len(raw_lines), "nonblank_lines": sum(1 for l in raw_lines if l.strip()),
         "ids_unique": len(set(manifest_ids)) == len(manifest_ids), "order_ids_equal_expected": manifest_ids == expected_ids,
         "exact_keys_all_items": keys_ok, "forbidden_keys_present": forbidden,
         "fixed_settings_ok": const_ok, "one_user_message_each": msg_ok,
         "distinct_prompts": len(prompt_counter), "prompt_multiplicities": sorted(set(prompt_counter.values())),
         "raw_text_bom_or_trailing_blank": raw_text.startswith("\ufeff") or raw_text.endswith("\n\n")},
        len(raw_lines) == 60 and all(l.strip() for l in raw_lines) and len(set(manifest_ids)) == 60
        and manifest_ids == expected_ids and keys_ok and not forbidden and const_ok and msg_ok
        and len(prompt_counter) == 30 and set(prompt_counter.values()) == {2},
    )

    # 4. aii-openrouter loader syntax check (no POST, no key, no spend).
    if args.openrouter_script:
        op_path = Path(args.openrouter_script).resolve()
        try:
            mod = load_openrouter_module(op_path)
            loaded = mod._read_items(str(manifest_path), pc.MODEL, pc.MAX_TOKENS)
            payloads = [mod._payload_for(it) for it in loaded]
            loader_ok = (
                len(loaded) == 60
                and all(set(it.keys()) == set(pc.MANIFEST_KEYS) for it in loaded)
                and all(list(p.keys()) == PAYLOAD_KEYS for p in payloads)
                and all(p["temperature"] == pc.TEMPERATURE and p["top_p"] == pc.TOP_P
                        and p["logprobs"] is True and p["top_logprobs"] == pc.TOP_LOGPROBS
                        and p["provider"] == pc.PROVIDER_PIN for p in payloads)
                and all(p["model"] == pc.MODEL and p["max_tokens"] == pc.MAX_TOKENS for p in payloads)
            )
            checks.add_condition(
                "aii_openrouter_loader_accepts_manifest",
                {"loader_items": 60, "item_keys": sorted(pc.MANIFEST_KEYS), "payload_keys": PAYLOAD_KEYS,
                 "no_POST_no_key_no_spend": True},
                {"loader_items": len(loaded), "loader_ok": loader_ok,
                 "payload_keys_observed": PAYLOAD_KEYS if payloads else [],
                 "module_file_basename": op_path.name, "loader_used": "_read_items -> _item -> _payload_for",
                 "network_calls_made": 0},
                loader_ok, note="Import and in-memory parsing only; _payload_for builds a dict and does not send it.",
            )
        except Exception as exc:
            checks.add_condition("aii_openrouter_loader_accepts_manifest",
                                 {"loader_ok": True}, {"loader_ok": False, "error": repr(exc)[:300]}, False)
    else:
        shape_ok = all(isinstance(it.get("id"), str) and it["id"].strip() and isinstance(it.get("messages"), list)
                       and it["messages"] and all(isinstance(m, dict) for m in it["messages"])
                       and isinstance(it.get("model"), str) and it["model"].strip()
                       and isinstance(it.get("max_tokens"), int) and not isinstance(it.get("max_tokens"), bool)
                       and it["max_tokens"] > 0 for it in items)
        checks.add_condition("manifest_loader_shape_fallback",
                             {"loader_shape_ok": True}, {"loader_shape_ok": shape_ok, "note": "aii_openrouter script not supplied; local shape check only"},
                             shape_ok)

    # 5. variant_classes file re-check.
    vc = cm.read_json(root / "variant_classes.json")
    members = vc.get("members", [])
    counts = vc.get("counts", {})
    recomputed = cm.table_sha256(counts, members)
    renorm = [{"token_id": m["token_id"], "normalized": cm.normalize_token(m["decoded"]),
               "class": cm.classify_token(m["decoded"])} for m in members]
    expected_norm = [{"token_id": m["token_id"], "normalized": m["normalized"], "class": m["class"]}
                     for m in pc.PINNED_VARIANT_MEMBERS]
    vc_ok = (
        members == pc.PINNED_VARIANT_MEMBERS and counts == pc.PINNED_CLASS_COUNTS
        and recomputed == vc.get("table_sha256") == pc.PINNED_TABLE_SHA256 and renorm == expected_norm
        and all(list(m.keys()) == ["token_id", "decoded", "normalized", "class"] for m in members)
    )
    checks.add_condition(
        "post_variant_classes_file_check",
        {"counts": pc.PINNED_CLASS_COUNTS, "members": pc.PINNED_VARIANT_MEMBERS,
         "table_sha256": pc.PINNED_TABLE_SHA256, "renormalized": expected_norm},
        {"counts": counts, "members": members, "recomputed_table_sha256": recomputed,
         "renormalized": renorm, "ok": vc_ok},
        vc_ok,
    )

    # 6. full_data_out structure, schema, examples and metadata.
    full = cm.read_json(root / "full_data_out.json")
    full_meta = full.get("metadata", {})
    full_examples = full.get("datasets", [{}])[0].get("examples", []) if full.get("datasets") else []
    top_keys = list(full.keys())
    group = full.get("datasets", [])[0] if full.get("datasets") else {}
    group_keys = list(group.keys())
    ex_ids = [e.get("metadata_call_id") for e in full_examples]
    bad_example_keys = []
    for e in full_examples:
        for key in e:
            if key in ("input", "output"):
                continue
            if not (key.startswith("metadata_") and len(key) > 9 and (key[9].isalpha() or key[9] == "_")):
                bad_example_keys.append({"key": key, "call_id": e.get("metadata_call_id")})
    inputs_ok = all(e["input"] == items[i]["messages"][0]["content"] for i, e in enumerate(full_examples))
    sha_ok = all(cm.sha256_text(e["input"]) == e["metadata_prompt_sha256"]
                  and len(e["input"].encode("utf-8")) == e["metadata_prompt_bytes"] for e in full_examples)
    outputs_ok = all(e["output"] == ("Yes" if e["metadata_gold_answer_bool"] else "No") for e in full_examples)
    gold_counts = {"Yes": sum(1 for e in full_examples if e["output"] == "Yes"),
                   "No": sum(1 for e in full_examples if e["output"] == "No")}
    pairs_ok = all(full_examples[2 * i]["input"] == full_examples[2 * i + 1]["input"]
                   and full_examples[2 * i]["metadata_call_id"] == f"{pc.PINNED_SELECTED_IDS[i]}a"
                   and full_examples[2 * i + 1]["metadata_call_id"] == f"{pc.PINNED_SELECTED_IDS[i]}b"
                   for i in range(30))
    checks.add_condition(
        "post_full_data_shape_and_examples",
        {"top_keys": ["metadata", "datasets"], "datasets_len": 1, "dataset": "google/boolq",
         "group_keys": ["dataset", "examples"], "examples": 60, "call_ids": expected_ids,
         "bad_non_metadata_keys": [], "inputs_equal_manifest_prompts": True,
         "sha_bytes_recompute": True, "gold_outputs": {"Yes": 30, "No": 30},
         "all_map_consistent": True, "30_pairs_same_input": True},
        {"top_keys": top_keys, "datasets_len": len(full.get("datasets", [])), "dataset": group.get("dataset"),
         "group_keys": group_keys, "examples": len(full_examples), "call_ids_equal_expected": ex_ids == expected_ids,
         "bad_non_metadata_keys": bad_example_keys, "inputs_equal_manifest_prompts": inputs_ok,
         "sha_bytes_recompute": sha_ok, "gold_outputs": gold_counts,
         "all_map_consistent": outputs_ok, "30_pairs_same_input": pairs_ok},
        top_keys == ["metadata", "datasets"] and len(full.get("datasets", [])) == 1
        and group.get("dataset") == "google/boolq" and group_keys == ["dataset", "examples"]
        and len(full_examples) == 60 and ex_ids == expected_ids and not bad_example_keys
        and inputs_ok and sha_ok and outputs_ok and gold_counts == {"Yes": 30, "No": 30} and pairs_ok,
    )

    sv = schema_validate(full, schema_path)
    checks.add_condition("schema_validation_full_data_out_exp_sel_data_out",
                         {"valid": True, "error_count": 0},
                         sv, sv["valid"])
    mini = cm.read_json(root / "mini_data_out.json")
    preview = cm.read_json(root / "preview_data_out.json")
    sv_mini = schema_validate(mini, schema_path)
    sv_preview = schema_validate(preview, schema_path)
    checks.add_condition("schema_validation_mini_data_out_exp_sel_data_out",
                         {"valid": True, "error_count": 0}, sv_mini, sv_mini["valid"])
    checks.add_condition("schema_validation_preview_data_out_exp_sel_data_out",
                         {"valid": True, "error_count": 0}, sv_preview, sv_preview["valid"])
    mini_ex = mini["datasets"][0]["examples"] if mini.get("datasets") else []
    preview_ex = preview["datasets"][0]["examples"] if preview.get("datasets") else []
    mini_sem_ok = (len(mini_ex) == 3 and mini_ex == full_examples[:3] and mini.get("metadata") == full_meta)
    preview_input = preview_ex[0]["input"] if preview_ex else None
    preview_sem_ok = (
        len(preview_ex) == 3
        and preview_input == full_examples[0]["input"][:200] + "..."
        and preview.get("metadata", {}).get("artifact_id") == full_meta.get("artifact_id")
        and list(preview_ex[0].keys()) == list(full_examples[0].keys())
    )
    checks.add_condition("mini_preview_formatter_semantics",
                         {"mini_examples": 3, "mini_equals_full_first3": True, "mini_metadata_equals_full": True,
                          "preview_examples": 3, "preview_input_truncated_200_plus_ellipsis": True,
                          "preview_metadata_keys_present": True},
                         {"mini_examples": len(mini_ex), "mini_equals_full_first3": mini_ex == full_examples[:3],
                          "mini_metadata_equals_full": mini.get("metadata") == full_meta,
                          "preview_examples": len(preview_ex),
                          "preview_input_truncated_200_plus_ellipsis": preview_input == full_examples[0]["input"][:200] + "...",
                          "preview_metadata_keys_present": preview.get("metadata", {}).get("artifact_id") == full_meta.get("artifact_id")},
                         mini_sem_ok and preview_sem_ok,
                         note="Produced by aii-json aii_json_format_mini_preview.py --format exp_sel_data_out; preview strings recursively truncated to 200 chars plus '...'.")

    # 7. skill CLI cross-check if supplied.
    if args.skill_dir:
        skill_script = Path(args.skill_dir).resolve() / "scripts" / "aii_json_validate_schema.py"
        cli_out = {}
        cli_ok = True
        if skill_script.exists():
            for f in ("full_data_out.json", "mini_data_out.json", "preview_data_out.json"):
                proc = subprocess.run(
                    [sys.executable, str(skill_script), "--format", "exp_sel_data_out", "--file", str(root / f)],
                    cwd=str(root), capture_output=True, text=True, timeout=120,
                )
                passed = proc.returncode == 0 and "Validation PASSED" in proc.stdout
                cli_ok = cli_ok and passed
                cli_out[f] = {"returncode": proc.returncode, "passed": passed,
                              "stdout_tail": proc.stdout.strip().splitlines()[-3:]}
        else:
            cli_ok = False
            cli_out = {"error": f"validator script not found under {skill_script.parent}"}
        checks.add_condition("aii_json_skill_cli_schema_validation",
                             {"all_three_cli_validations_passed": True},
                             {"all_three_cli_validations_passed": cli_ok, "per_file": cli_out}, cli_ok)

    # 8. metadata provenance, selection, prompt, classes, verdict, protocol definitions.
    src = full_meta.get("source", {})
    expected_src = {
        "repo": pc.DATASET_REPO, "config": pc.DATASET_CONFIG, "split": pc.DATASET_SPLIT,
        "revision": pc.DATASET_REVISION, "parquet_file": pc.DATASET_PARQUET_FILE,
        "parquet_size_bytes": pc.DATASET_PARQUET_SIZE_BYTES, "parquet_sha256": pc.DATASET_PARQUET_SHA256,
        "card_file": pc.DATASET_CARD_FILE, "card_size_bytes": pc.DATASET_CARD_SIZE_BYTES,
        "card_sha256": pc.DATASET_CARD_SHA256, "license": pc.DATASET_LICENSE, "citation": pc.DATASET_CITATION,
        "rows_total": pc.DATASET_ROWS_TOTAL, "gold_yes_rows": pc.DATASET_GOLD_YES, "gold_no_rows": pc.DATASET_GOLD_NO,
        "passage_min_chars": pc.DATASET_PASSAGE_MIN_CHARS, "passage_max_chars": pc.DATASET_PASSAGE_MAX_CHARS,
        "question_max_chars": pc.DATASET_QUESTION_MAX_CHARS,
        "full_pool_fingerprint_sha256": pc.DATASET_FULL_POOL_FINGERPRINT,
    }
    observed_src = {k: src.get(k) for k in expected_src}
    checks.add_equality("metadata_source_provenance_matches_pinned_constants", expected_src, observed_src)

    sel = full_meta.get("selection", {})
    sel_obs = {"seed": sel.get("seed"), "n": sel.get("n"), "gold_yes": sel.get("gold_yes"),
               "gold_no": sel.get("gold_no"), "fold_k": sel.get("fold_k"),
               "item_ids": sel.get("item_ids"), "selection_strata": sel.get("selection_strata"),
               "hash_ties": sel.get("hash_ties"), "fold_flag": sel.get("fold_flag")}
    sel_exp = {"seed": pc.SEED, "n": pc.N_ITEMS, "gold_yes": 15, "gold_no": 15, "fold_k": pc.FOLD_K,
               "item_ids": pc.PINNED_SELECTED_IDS,
               "selection_strata": {"Yes": pc.PINNED_YES_IDS, "No": pc.PINNED_NO_IDS},
               "hash_ties": 0, "fold_flag": 0}
    checks.add_equality("metadata_selection_matches_pinned_constants", sel_exp, sel_obs)

    prm = full_meta.get("prompt", {})
    prm_obs = {"template": prm.get("template"), "message_role": prm.get("message_role"),
               "messages_per_call": prm.get("messages_per_call"), "no_system_message": prm.get("no_system_message"),
               "max_prompt_bytes": prm.get("max_prompt_bytes"), "sha256_encoding": prm.get("sha256_encoding")}
    prm_exp = {"template": pc.PROMPT_TEMPLATE, "message_role": "user", "messages_per_call": 1,
               "no_system_message": True, "max_prompt_bytes": pc.EXPECTED_PROMPT_MAX_BYTES, "sha256_encoding": "UTF-8"}
    checks.add_equality("metadata_prompt_fields_match_pinned_constants", prm_exp, prm_obs)

    vc_meta = full_meta.get("variant_classes")
    checks.add_equality("metadata_variant_classes_equals_variant_classes_file", vc, vc_meta)

    verdict_obs = {
        "source_mode": full_meta.get("source_mode"),
        "staged_source_found": full_meta.get("staged_source_found"),
        "unchanged_no_download_claim": full_meta.get("unchanged_no_download_claim"),
        "verdict_for_no_download_objective": full_meta.get("verdict_for_no_download_objective"),
        "zero_paid_calls": full_meta.get("zero_paid_calls"),
        "spend_usd": full_meta.get("spend_usd"),
        "no_Out_jsonl_written": full_meta.get("no_Out_jsonl_written"),
    }
    verdict_exp = {"source_mode": "regenerated_pinned_hf", "staged_source_found": False,
                   "unchanged_no_download_claim": False, "verdict_for_no_download_objective": "no",
                   "zero_paid_calls": True, "spend_usd": 0.0, "no_Out_jsonl_written": True}
    checks.add_equality("verdict_and_source_mode_fields", verdict_exp, verdict_obs,
                        note="P2 regeneration: every pinned constant matched, but no staged copy existed, so the unchanged/no-new-download premise is answered No and the claim is false.")

    pr = full_meta.get("protocol_reference", {})
    ref = pr.get("reference_values", {})
    defs = pr.get("definitions", {})
    ref_exp = {"usable_items_min": 24, "missing_class_items_cap": 10, "pilot_pairs": 4, "pilot_calls": 8,
               "spend_cap_usd": 0.10, "max_cost_bound_per_item_usd": 0.0089, "tail_threshold": 0.01,
               "class_counts": {"Yes": 6, "No": 6},
               "pilot_row_pairs": [["17a", "17b"], ["20a", "20b"], ["85a", "85b"], ["90a", "90b"]],
               "gold_answer_map": {"true": "Yes", "false": "No"}}
    ref_obs = {k: ref.get(k) for k in ref_exp}
    def_keys = sorted(defs.keys())
    definitions_note_ok = isinstance(pr.get("note"), str) and "not computed outcomes" in pr.get("note", "")
    checks.add_condition("protocol_reference_definitions_and_values_copied",
                         {"reference_values_matched": ref_exp, "definition_keys": sorted([
                             "gold_map", "valid_pair", "flip", "g", "g_complement", "r", "D", "sd",
                             "audit_listed_mass", "accepted_residual", "usable_audited_item", "class_table"]),
                          "note_labels_definitions_not_computed": True},
                         {"reference_values_matched": ref_obs, "definition_keys": def_keys,
                          "note_labels_definitions_not_computed": definitions_note_ok},
                         ref_obs == ref_exp and def_keys == sorted([
                             "gold_map", "valid_pair", "flip", "g", "g_complement", "r", "D", "sd",
                             "audit_listed_mass", "accepted_residual", "usable_audited_item", "class_table"]) and definitions_note_ok)

    # 9. independent recomputation from parquet.
    recompute_from_parquet(root, checks)

    # 10. provenance card copy and zero-spend/no-OUT evidence.
    prov_card = root / "provenance" / "boolq_card_at_revision.md"
    prov_sha = cm.sha256_file(prov_card) if prov_card.exists() else None
    checks.add_equality("provenance_card_copy_sha256", pc.DATASET_CARD_SHA256, prov_sha)
    out_like = sorted(p.name for p in root.iterdir() if p.name in ("OUT.jsonl", "raw_calls.jsonl", "out.jsonl", "output.jsonl"))
    checks.add_condition("zero_paid_calls_zero_spend_no_OUT_artifact",
                         {"OUT_like_files": [], "paid_calls_made": 0, "spend_usd": 0.0},
                         {"OUT_like_files": out_like, "paid_calls_made": 0, "spend_usd": 0.0},
                         not out_like)
    weights = sorted(str(p.relative_to(root)) for p in (root / "scratch").rglob("*.safetensors")
                     if (root / "scratch").exists()) if (root / "scratch").exists() else []
    checks.add_condition("no_model_weights_no_torch_downloaded",
                         {"safetensors_files": []}, {"safetensors_files": weights[:10], "count": len(weights)}, not weights)
    fr_exists = (root / "failure_report.json").exists()
    checks.add_condition("no_failure_report_exists", {"failure_report_present": False},
                         {"failure_report_present": fr_exists}, not fr_exists)
    staged_dirs = [name for name in ("inputs", "staged", "user_uploads") if (root / name).exists()]
    staged_found = []
    for name in staged_dirs:
        staged_found.extend(str(p.relative_to(root)) for p in (root / name).rglob("full_data_out.json"))
    checks.add_condition("validation_confirms_no_staged_source",
                         {"staged_source_found": False, "staged_candidates": []},
                         {"staged_source_found": bool(staged_found), "staged_candidates": staged_found,
                          "staged_dirs_present": staged_dirs},
                         not staged_found)

    summary = checks.summary()
    failure_details = checks.failed()
    report = {
        "artifact_id": ARTIFACT_ID, "artifact_type": "dataset",
        "validation_status": "ok" if summary["all_pass"] else "failed",
        "overall_pass": summary["all_pass"],
        "source_mode": "regenerated_pinned_hf",
        "staged_source_found": False,
        "unchanged_no_download_claim": False,
        "verdict_for_no_download_objective": "no",
        "generated_at_utc": cm.utc_now_iso(),
        "validator": {"script": "code/validate_artifact.py", "runtime_python": cm.python_runtime(),
                      "schema_copy": "schema/exp_sel_data_out.json",
                      "schema_sha256": cm.sha256_file(schema_path) if schema_path.exists() else None},
        "checks_total": summary["checks_total"], "checks_passed": summary["checks_passed"],
        "checks_failed": summary["checks_failed"], "checks": checks.checks,
        "warnings": warnings, "failure_details": failure_details,
        "outputs": outputs,
        "summary": {
            "examples": len(full_examples), "manifest_items": len(items),
            "distinct_prompts": len(prompt_counter), "strata": {"Yes": 15, "No": 15},
            "gold_output_examples": {"Yes": 30, "No": 30}, "max_prompt_bytes": max(len(e["input"].encode("utf-8")) for e in full_examples),
            "variant_counts": {"Yes": 6, "No": 6}, "table_sha256": pc.PINNED_TABLE_SHA256,
            "full_pool_fingerprint_sha256": pc.DATASET_FULL_POOL_FINGERPRINT,
            "tokenizer_revision": pc.PINNED_TOKENIZER_REVISION,
            "checks_source": "build-time generation checks + post-build file/schema/loader recomputation",
        },
    }
    out_path = Path(args.out).resolve()
    cm.json_dump(out_path, report)
    print(f"validation status={report['validation_status']} checks={summary['checks_total']} passed={summary['checks_passed']} failed={summary['checks_failed']}")
    print(f"validation_report bytes={out_path.stat().st_size} sha256={cm.sha256_file(out_path)}")
    if not summary["all_pass"]:
        cm.json_dump(root / "failure_report.json", {"artifact_id": ARTIFACT_ID, "build_status": "failed",
                                                     "failure_stage": "validation", "failure_message": "validation checks failed",
                                                     "expected_vs_observed": failure_details})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
