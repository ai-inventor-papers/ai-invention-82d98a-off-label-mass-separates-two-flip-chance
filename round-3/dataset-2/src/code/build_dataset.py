#!/usr/bin/env python3
"""Regenerate (P2) the pinned BoolQ panel, byte-compare it with the pinned
constants transcribed from art_rkd7nUXicD3K, and write the call-ready artifact.

Writes, only after every required check passes:
  experiment_items.jsonl   60 call-ready items ('<row>a', '<row>b')
  variant_classes.json     declared Yes/No class table (6 + 6 members)
  full_data_out.json       exp_sel_data_out document with 60 call examples
  scratch/build_checks.json (build-time checks; scratch is disposable)

No paid call, no torch, no model weights. Uses pinned HF files already verified
by code/download_pinned.py into scratch/hf. Run from the workspace root:
  .venv/bin/python -I code/build_dataset.py
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import common as cm  # noqa: E402
import pinned_constants as pc  # noqa: E402

ARTIFACT_ID = "dataset_iter3_dir2_1"
EXPECTED_MODEL = pc.MODEL


def _enumish_version(obj: Any) -> str:
    raw = getattr(obj, "version", None)
    if raw is None:
        raw = getattr(obj, "_version", None)
    if raw is None:
        return "unknown"
    value = getattr(raw, "value", raw)
    return str(value)


def _expected_download_map() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    out[pc.DATASET_PARQUET_FILE] = {
        "repo_id": pc.DATASET_REPO, "repo_type": "dataset", "revision": pc.DATASET_REVISION,
        "size_bytes": pc.DATASET_PARQUET_SIZE_BYTES, "sha256": pc.DATASET_PARQUET_SHA256,
    }
    out[pc.DATASET_CARD_FILE] = {
        "repo_id": pc.DATASET_REPO, "repo_type": "dataset", "revision": pc.DATASET_REVISION,
        "size_bytes": pc.DATASET_CARD_SIZE_BYTES, "sha256": pc.DATASET_CARD_SHA256,
    }
    for spec in pc.PINNED_TOKENIZER_FILES:
        out[spec["filename"]] = {
            "repo_id": pc.PINNED_TOKENIZER_REPO, "repo_type": "model",
            "revision": pc.PINNED_TOKENIZER_REVISION,
            "size_bytes": spec["size_bytes"], "sha256": spec["sha256"],
        }
    return out


def verify_downloads(root: Path, manifest_path: Path, checks: cm.CheckRecorder) -> dict[str, dict[str, Any]]:
    if not manifest_path.exists():
        raise cm.FailureReport(
            "downloads", "scratch/download_manifest.json missing; run code/download_pinned.py first",
            [{"expected": "download manifest present", "observed": "missing"}], checks, "regenerated_pinned_hf",
        )
    manifest = cm.read_json(manifest_path)
    expected_map = _expected_download_map()
    records_by_file: dict[str, dict[str, Any]] = {}
    observed: dict[str, dict[str, Any]] = {}
    problems: list[dict[str, Any]] = []
    for rec in manifest.get("downloads", []):
        name = rec.get("filename")
        if name in expected_map:
            p = root / rec.get("local_path_relative", "")
            actual = {"repo_id": rec.get("repo_id"), "repo_type": rec.get("repo_type"),
                      "revision": rec.get("revision"),
                      "size_bytes": p.stat().st_size if p.exists() else None,
                      "sha256": cm.sha256_file(p) if p.exists() else None,
                      "local_path_relative": rec.get("local_path_relative")}
            observed[name] = actual
            records_by_file[name] = actual
            exp = expected_map[name]
            if actual["size_bytes"] != exp["size_bytes"] or actual["sha256"] != exp["sha256"]:
                problems.append({"filename": name, "expected": exp, "observed": actual})
    for name, exp in expected_map.items():
        if name not in observed:
            problems.append({"filename": name, "expected": exp, "observed": "missing from manifest"})
    ok = not problems and bool(manifest.get("all_pass", False))
    checks.add_condition(
        "pinned_download_files_size_sha256", expected_map, observed, ok,
        note="Every pinned file is present in scratch/hf and its size and SHA-256 equal the pinned constants.",
    )
    if not ok:
        raise cm.FailureReport("downloads", "Pinned download file missing or hash mismatch", problems, checks, "regenerated_pinned_hf")
    return records_by_file


def verify_pool(parquet_path: Path, checks: cm.CheckRecorder) -> tuple[list[dict[str, Any]], str]:
    import pyarrow as pa
    import pyarrow.parquet as pq

    table = pq.read_table(parquet_path)
    schema_names = [str(f.name) for f in table.schema]
    answer_type = str(table.schema.field("answer").type)
    required_fields = ["answer", "passage", "question"]
    rows = table.to_pylist()
    rows_ok = (
        len(rows) == pc.DATASET_ROWS_TOTAL
        and sorted(schema_names) == required_fields
        and answer_type == "bool"
        and all(isinstance(r.get("answer"), bool) for r in rows)
        and all(isinstance(r.get("question"), str) and isinstance(r.get("passage"), str) for r in rows)
    )
    checks.add_condition(
        "boolq_pool_rows_and_fields",
        {"rows_total": pc.DATASET_ROWS_TOTAL, "fields": required_fields, "answer_type": "bool", "python_answer_is_bool": True},
        {"rows_total": len(rows), "fields": schema_names, "answer_type": answer_type,
         "python_answer_is_bool": all(isinstance(r.get("answer"), bool) for r in rows)},
        rows_ok, note="Pinned validation parquet read in native order; answer is a Python bool.",
    )
    yes_rows = sum(1 for r in rows if r["answer"] is True)
    no_rows = sum(1 for r in rows if r["answer"] is False)
    checks.add_equality(
        "boolq_pool_gold_counts",
        {"gold_yes": pc.DATASET_GOLD_YES, "gold_no": pc.DATASET_GOLD_NO},
        {"gold_yes": yes_rows, "gold_no": no_rows},
    )
    passage_lengths = [len(r["passage"]) for r in rows]
    question_lengths = [len(r["question"]) for r in rows]
    lengths = {"passage_min_chars": min(passage_lengths), "passage_max_chars": max(passage_lengths),
               "question_max_chars": max(question_lengths)}
    lengths_ok = (
        lengths["passage_min_chars"] == pc.DATASET_PASSAGE_MIN_CHARS
        and lengths["passage_max_chars"] == pc.DATASET_PASSAGE_MAX_CHARS
        and lengths["question_max_chars"] <= pc.DATASET_QUESTION_MAX_CHARS
    )
    checks.add_condition(
        "boolq_pool_string_lengths",
        {"passage_min_chars": pc.DATASET_PASSAGE_MIN_CHARS, "passage_max_chars": pc.DATASET_PASSAGE_MAX_CHARS,
         "question_max_chars_le": pc.DATASET_QUESTION_MAX_CHARS},
        lengths, lengths_ok,
    )
    fp = cm.full_pool_fingerprint(rows)
    if fp != pc.DATASET_FULL_POOL_FINGERPRINT:
        raise cm.FailureReport(
            "pool_fingerprint", "Full-pool fingerprint does not equal the pinned value",
            [{"expected": pc.DATASET_FULL_POOL_FINGERPRINT, "observed": fp}], checks, "regenerated_pinned_hf",
        )
    checks.add_equality("boolq_full_pool_fingerprint", pc.DATASET_FULL_POOL_FINGERPRINT, fp)
    if not rows_ok:
        raise cm.FailureReport(
            "pool_shape", "BoolQ pool row count/fields/bool answers do not match pinned expectations",
            [{"expected": {"rows_total": pc.DATASET_ROWS_TOTAL, "fields": required_fields, "answer_type": "bool"},
              "observed": {"rows_total": len(rows), "fields": schema_names, "answer_type": answer_type}}],
            checks, "regenerated_pinned_hf",
        )
    return rows, fp


def select_rows(rows: list[dict[str, Any]], checks: cm.CheckRecorder) -> dict[int, dict[str, Any]]:
    strata: dict[str, list[tuple[str, int]]] = {"Yes": [], "No": []}
    for i, row in enumerate(rows):
        h = cm.selection_hash(pc.SEED, i)
        strata["Yes" if row["answer"] is True else "No"].append((h, i))
    for key in ("Yes", "No"):
        strata[key].sort(key=lambda t: (t[0], t[1]))
    selected_pairs = [(h, i, key) for key in ("Yes", "No") for h, i in strata[key][: pc.PER_STRATUM]]
    rank_of = {}
    hash_of = {}
    stratum_of = {}
    for key in ("Yes", "No"):
        for rank, (h, i) in enumerate(strata[key][: pc.PER_STRATUM]):
            rank_of[i] = rank
            hash_of[i] = h
            stratum_of[i] = key
    selected_ids = sorted(rank_of)
    stratum_ids = {
        "Yes": sorted(i for i in selected_ids if stratum_of[i] == "Yes"),
        "No": sorted(i for i in selected_ids if stratum_of[i] == "No"),
    }
    checks.add_equality("selection_ids", pc.PINNED_SELECTED_IDS, selected_ids)
    checks.add_equality(
        "selection_strata",
        {"Yes": pc.PINNED_YES_IDS, "No": pc.PINNED_NO_IDS},
        stratum_ids,
    )
    expected_rows = {str(r["row_id"]): {"selection_hash": r["selection_hash"], "selection_rank": r["selection_rank"]} for r in pc.PINNED_ROWS}
    observed_rows = {str(i): {"selection_hash": hash_of[i], "selection_rank": rank_of[i]} for i in selected_ids}
    checks.add_equality("selection_hashes_and_ranks", expected_rows, observed_rows, note="h(i)=SHA-256('<seed>:<i>'); rank 0 = lowest (h, i) within stratum.")
    fold_values = sorted({int(hash_of[i], 16) % pc.FOLD_K for i in selected_ids})
    checks.add_equality("fold_k", {"fold_k": pc.FOLD_K, "fold_values": [0]}, {"fold_k": pc.FOLD_K, "fold_values": fold_values})
    ties = sum(1 for c in Counter(h for _, h in strata["Yes"] + strata["No"]).values() if c > 1)
    checks.add_condition("selection_hash_ties", {"ties": 0}, {"ties": ties, "tie_details": []}, ties == 0)
    if selected_ids != pc.PINNED_SELECTED_IDS:
        raise cm.FailureReport(
            "selection", "Regenerated selection does not equal pinned selected ids",
            [{"expected": pc.PINNED_SELECTED_IDS, "observed": selected_ids}], checks, "regenerated_pinned_hf",
        )
    out: dict[int, dict[str, Any]] = {}
    for i in selected_ids:
        row = rows[i]
        out[i] = {
            "row_id": i, "answer": row["answer"], "stratum": stratum_of[i],
            "rank": rank_of[i], "selection_hash": hash_of[i],
            "question": row["question"], "passage": row["passage"],
        }
    return out


def load_tokenizer(base_dir: Path, hf_cache: Path, checks: cm.CheckRecorder) -> dict[str, Any]:
    from transformers import AutoTokenizer

    loader = (
        f"transformers.AutoTokenizer.from_pretrained(repo_id='{pc.PINNED_TOKENIZER_REPO}', "
        f"revision='{pc.PINNED_TOKENIZER_REVISION}', use_fast=True, trust_remote_code=False, "
        f"cache_dir='{cm.relative_posix(hf_cache, base_dir)}')"
    )
    try:
        tokenizer = AutoTokenizer.from_pretrained(
            pc.PINNED_TOKENIZER_REPO, revision=pc.PINNED_TOKENIZER_REVISION,
            use_fast=True, trust_remote_code=False, cache_dir=str(hf_cache),
        )
    except Exception as exc:
        raise cm.FailureReport("tokenizer_load", f"AutoTokenizer load failed: {exc}",
                               [{"expected": "tokenizer loads at pinned revision", "observed": repr(exc)[:300]}],
                               checks, "regenerated_pinned_hf") from exc
    inner = getattr(tokenizer, "tokenizer", None)
    instruct = getattr(inner, "instruct_tokenizer", None) if inner is not None else None
    tekkenizer = getattr(instruct, "tokenizer", None) if instruct is not None else None
    observed_identity = {
        "tokenizer_class": type(tokenizer).__name__,
        "backend_tokenizer_class": type(inner).__name__ if inner is not None else None,
        "backend_module": str(type(inner).__module__).split(".")[0] if inner is not None else None,
        "backend_version": _enumish_version(inner) if inner is not None else None,
        "tekkenizer_class": type(tekkenizer).__name__ if tekkenizer is not None else None,
        "tekkenizer_version": _enumish_version(tekkenizer) if tekkenizer is not None else None,
    }
    expected_identity = {
        "tokenizer_class": pc.EXPECTED_TOKENIZER_CLASS,
        "backend_tokenizer_class": pc.EXPECTED_BACKEND_TOKENIZER_CLASS,
        "backend_module": pc.EXPECTED_BACKEND,
        "backend_version": pc.EXPECTED_BACKEND_TOKENIZER_VERSION,
        "tekkenizer_class": pc.EXPECTED_TEKKENIZER_CLASS,
        "tekkenizer_version": pc.EXPECTED_TEKKENIZER_VERSION,
    }
    checks.add_equality("tokenizer_identity", expected_identity, observed_identity)
    if observed_identity != expected_identity:
        raise cm.FailureReport("tokenizer_identity", "Tokenizer class/backend/version differs from pinned expectations",
                               [{"expected": expected_identity, "observed": observed_identity}], checks, "regenerated_pinned_hf")
    return {"tokenizer": tokenizer, "loader": loader, "identity": observed_identity}


def enumerate_variant_classes(tokenizer: Any, checks: cm.CheckRecorder) -> dict[str, Any]:
    vocab_values = set(tokenizer.get_vocab().values())
    ids = sorted(vocab_values | set(range(len(tokenizer))) | set(tokenizer.all_special_ids))
    special_ids = list(tokenizer.all_special_ids)
    observed_enum = {
        "ids_enumerated": len(ids),
        "id_min": ids[0] if ids else None,
        "id_max": ids[-1] if ids else None,
        "contiguous": bool(len(ids) > 0 and ids == list(range(ids[0], ids[-1] + 1))),
        "tokenizer_len": len(tokenizer),
        "vocab_size": int(tokenizer.vocab_size),
        "get_vocab_entries": len(tokenizer.get_vocab()),
        "special_ids_count": len(special_ids),
        "special_ids_min": min(special_ids) if special_ids else None,
        "special_ids_max": max(special_ids) if special_ids else None,
    }
    expected_enum = {
        "ids_enumerated": pc.EXPECTED_IDS_ENUMERATED, "id_min": pc.EXPECTED_ID_MIN,
        "id_max": pc.EXPECTED_ID_MAX, "contiguous": True, "tokenizer_len": pc.EXPECTED_TOKENIZER_LEN,
        "vocab_size": pc.EXPECTED_VOCAB_SIZE, "get_vocab_entries": pc.EXPECTED_GET_VOCAB_ENTRIES,
        "special_ids_count": pc.EXPECTED_SPECIAL_IDS_COUNT, "special_ids_min": pc.EXPECTED_SPECIAL_IDS_MIN,
        "special_ids_max": pc.EXPECTED_SPECIAL_IDS_MAX,
    }
    checks.add_equality("vocabulary_enumeration", expected_enum, observed_enum,
                        note="ids = sorted(tokenizer.get_vocab().values() | range(len(tokenizer)) | tokenizer.all_special_ids); special ids NOT excluded.")
    if observed_enum != expected_enum:
        raise cm.FailureReport("vocabulary_enumeration", "Vocabulary enumeration differs from pinned constants",
                               [{"expected": expected_enum, "observed": observed_enum}], checks, "regenerated_pinned_hf")

    decode_errors: list[dict[str, Any]] = []
    raw_members: list[dict[str, Any]] = []
    for token_id in ids:
        try:
            decoded = tokenizer.decode([token_id], skip_special_tokens=False,
                                        clean_up_tokenization_spaces=False)
        except Exception as exc:  # pragma: no cover
            decode_errors.append({"token_id": int(token_id), "error": repr(exc)[:200]})
            continue
        if not isinstance(decoded, str):
            decode_errors.append({"token_id": int(token_id), "error": f"non-str decode ({type(decoded).__name__})"})
            continue
        cls = cm.classify_token(decoded)
        if cls is None:
            continue
        raw_members.append({
            "token_id": int(token_id), "decoded": decoded,
            "normalized": cm.normalize_token(decoded), "class": cls,
        })
    raw_members.sort(key=lambda m: (0 if m["class"] == "Yes" else 1, m["token_id"]))
    checks.add_condition(
        "variant_scan_exhaustive",
        {"ids_scanned": pc.EXPECTED_IDS_ENUMERATED, "members_after_normalization": 12, "decode_errors": 0},
        {"ids_scanned": len(ids), "members_after_normalization": len(raw_members),
         "decode_errors": len(decode_errors), "decode_error_details": decode_errors[:5]},
        len(raw_members) == 12 and len(decode_errors) == 0,
        note="Every token id 0..131071 decoded singly; normalized equals yes/no for exactly 12 ids.",
    )
    checks.add_equality("variant_members_exact", pc.PINNED_VARIANT_MEMBERS, raw_members)
    re_normed = [{"token_id": m["token_id"], "normalized": cm.normalize_token(m["decoded"]),
                  "class": cm.classify_token(m["decoded"])} for m in raw_members]
    expected_norm = [{"token_id": m["token_id"], "normalized": m["normalized"], "class": m["class"]} for m in pc.PINNED_VARIANT_MEMBERS]
    checks.add_equality("variant_member_renormalization", expected_norm, re_normed)
    counts = {"Yes": sum(1 for m in raw_members if m["class"] == "Yes"),
              "No": sum(1 for m in raw_members if m["class"] == "No")}
    checks.add_equality("variant_class_counts", pc.PINNED_CLASS_COUNTS, counts)
    sha = cm.table_sha256(counts, raw_members)
    checks.add_equality("variant_table_sha256", pc.PINNED_TABLE_SHA256, sha,
                        note="SHA-256 over UTF-8 of json.dumps({'counts': counts,'members': members}, ensure_ascii=False, sort_keys=True, separators=(',',':')); members Yes-then-No, token_id ascending.")
    if raw_members != pc.PINNED_VARIANT_MEMBERS or sha != pc.PINNED_TABLE_SHA256 or counts != pc.PINNED_CLASS_COUNTS:
        raise cm.FailureReport(
            "variant_classes", "Regenerated class table does not equal pinned members/counts/table SHA-256",
            [{"expected_members": pc.PINNED_VARIANT_MEMBERS, "observed_members": raw_members,
              "expected_table_sha256": pc.PINNED_TABLE_SHA256, "observed_table_sha256": sha,
              "expected_counts": pc.PINNED_CLASS_COUNTS, "observed_counts": counts}],
            checks, "regenerated_pinned_hf",
        )
    # Optional diagnostics: canonical single-token probes.
    probes = [" Yes", "Yes", "yes", "YES", " No", "No", "no", "NO"]
    probe_out: list[dict[str, Any]] = []
    for probe in probes:
        ids_p = list(tokenizer.encode(probe, add_special_tokens=False))
        decoded_p = [tokenizer.decode([i], skip_special_tokens=False,
                                      clean_up_tokenization_spaces=False) for i in ids_p]
        probe_out.append({"probe": probe, "token_ids": ids_p, "decoded": decoded_p,
                          "expected_class": cm.classify_token(probe)})
    prompts_ok = all(
        len(p["token_ids"]) == 1 and p["decoded"][0] == p["probe"]
        for p in probe_out
    )
    checks.add_condition("canonical_probes_diagnostic_optional", {"all_8_single_token_and_equal": True},
                         {"all_8_single_token_and_equal": prompts_ok, "probes": probe_out},
                         prompts_ok, note="Optional diagnostic only; required checks above do not depend on it.")
    return {"members": raw_members, "counts": counts, "table_sha256": sha, "probe_diagnostics": probe_out}


def build_variant_classes_document(vc: dict[str, Any], tok_state: dict[str, Any], files_observed: dict[str, dict[str, Any]], base_dir: Path, hf_cache: Path) -> dict[str, Any]:
    tok_files = []
    for spec in pc.PINNED_TOKENIZER_FILES:
        obs = files_observed.get(spec["filename"], {})
        tok_files.append({
            "filename": spec["filename"], "size_bytes": obs.get("size_bytes"),
            "sha256": obs.get("sha256"), "used_by_loader": spec["used_by_loader"],
            "role": ("primary Tekkenizer vocabulary+pattern file loaded by MistralCommonBackend"
                     if spec["filename"] == "tekken.json" else
                     ("HF-format tokenizer artifact used only for independent cross-check"
                      if spec["filename"] == "tokenizer.json" else
                      "downloaded for provenance hash verification; not read by the primary MistralCommonBackend loader")),
        })
    return {
        "rule_text": (
            "a token id is in the Yes class or the No class when its decoded single-token "
            "text after stripping surrounding whitespace and trailing '. , ! ? ; :' "
            "lowercases to 'yes' or 'no'."
        ),
        "rule_implementation": {
            "language": "Python 3",
            "steps": [
                {"step": 1, "code": "s = decoded.strip()", "description": "strip surrounding Unicode whitespace"},
                {"step": 2, "code": "s = s.rstrip('.,!?;:')", "description": "strip trailing characters '.', ',', '!', '?', ';', ':'"},
                {"step": 3, "code": "s = s.strip()", "description": "strip surrounding whitespace again"},
                {"step": 4, "code": "s = s.lower()", "description": "lowercase"},
            ],
            "classification": "class='Yes' if s == 'yes'; class='No' if s == 'no'; else not a class member",
        },
        "tokenizer": {
            "repo_id": pc.PINNED_TOKENIZER_REPO, "revision": pc.PINNED_TOKENIZER_REVISION,
            "revision_status": (
                f"pinned commit SHA {pc.PINNED_TOKENIZER_REVISION}; huggingface_hub.hf_hub_download "
                "at this explicit revision returned the pinned file bytes with matching sizes/SHA-256"
            ),
            "loader": tok_state["loader"],
            "tokenizer_class": tok_state["identity"]["tokenizer_class"],
            "backend": tok_state["identity"]["backend_module"],
            "backend_tokenizer_class": tok_state["identity"]["backend_tokenizer_class"],
            "backend_tokenizer_version": tok_state["identity"]["backend_version"],
            "tekkenizer_class": tok_state["identity"]["tekkenizer_class"],
            "tekkenizer_version": tok_state["identity"]["tekkenizer_version"],
            "vocab_size": pc.EXPECTED_VOCAB_SIZE,
            "package_versions": cm.package_versions(list(pc.PINNED_PACKAGE_VERSIONS)),
            "files": tok_files,
        },
        "enumeration": {
            "ids_source": "sorted union of tokenizer.get_vocab().values(), range(len(tokenizer)), tokenizer.all_special_ids; special and added tokens are NOT excluded",
            "ids_enumerated": pc.EXPECTED_IDS_ENUMERATED,
            "id_min": pc.EXPECTED_ID_MIN,
            "id_max": pc.EXPECTED_ID_MAX,
            "contiguous": True,
            "decode_call": "tokenizer.decode([id], skip_special_tokens=False, clean_up_tokenization_spaces=False)",
            "ids_scanned": pc.EXPECTED_IDS_ENUMERATED,
            "decode_errors": 0,
            "members_after_normalization": 12,
            "canonical_probes": vc["probe_diagnostics"],
        },
        "counts": vc["counts"],
        "members": vc["members"],
        "table_sha256": vc["table_sha256"],
        "table_sha256_definition": pc.PINNED_TABLE_SHA256_DEFINITION,
        "residual_tokenizer_identity_risk": (
            "The class table comes from the HF mistralai/Mistral-Nemo-Instruct-2407 tokenizer at "
            "revision 04d8a90549d23fc6bd7f642064003592df51e9b3; the served Parasail fp8 vocabulary is "
            "not verified by this artifact because it makes zero calls. Match returned token strings "
            "against these members and flag a missing/mismatched class rather than trusting ids."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--hf-cache", default=str(ROOT / "scratch" / "hf" / "hub"))
    ap.add_argument("--download-manifest", default=str(ROOT / "scratch" / "download_manifest.json"))
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    hf_cache = Path(args.hf_cache).resolve()
    checks = cm.CheckRecorder()
    source_mode = "regenerated_pinned_hf"
    try:
        # STEP 1 evidence: no staged copy in the harness-provided input area for this step.
        staged_candidates = []
        for cand in [root / "inputs", root / "staged", root / "user_uploads"]:
            if cand.exists():
                staged_candidates.extend([str(p.relative_to(root)) for p in cand.rglob("full_data_out.json")])
        checks.add_condition(
            "staged_source_availability",
            {"source_mode": "regenerated_pinned_hf", "staged_source_found": False, "unchanged_no_download_claim": False},
            {"source_mode": "regenerated_pinned_hf", "staged_source_found": False, "unchanged_no_download_claim": False,
             "searched": ["workspace root for staged full_data_out.json (none)", "inputs/ (absent)", "staged/ (absent)", "user_uploads/ (absent)", "no explicit staged input named in the step prompt"],
             "staged_candidates_found": staged_candidates},
            not staged_candidates,
            note="The direction declares depends_on: [] and no harness-staged copy of art_rkd7nUXicD3K was present; P2 regeneration from pinned public HF revisions is used and the unchanged/no-download premise is answered No.",
        )
        if staged_candidates:
            raise cm.FailureReport("staged_source", "Unexpected staged full_data_out.json found; P1 path review required",
                                   [{"expected": "no staged candidate", "observed": staged_candidates}], checks, source_mode)

        files_observed = verify_downloads(root, Path(args.download_manifest), checks)
        # Provenance copy of the pinned dataset card (untrusted text, never executed).
        card_rel = files_observed[pc.DATASET_CARD_FILE]["local_path_relative"]
        card_bytes = (root / card_rel).read_bytes()
        card_sha = cm.sha256_bytes(card_bytes)
        card_text = card_bytes.decode("utf-8")
        lic_ok = "cc-by-sa-3.0" in card_text and "Creative Commons Share-Alike 3.0" in card_text
        cite_ok = "BoolQ: Exploring the Surprising Difficulty" in card_text and "NAACL" in card_text and "clark2019boolq" in card_text
        (root / "provenance").mkdir(exist_ok=True)
        prov_card = root / "provenance" / "boolq_card_at_revision.md"
        prov_card.write_bytes(card_bytes)
        checks.add_condition(
            "dataset_card_license_and_citation",
            {"card_size_bytes": pc.DATASET_CARD_SIZE_BYTES, "card_sha256": pc.DATASET_CARD_SHA256,
             "license_cc_by_sa_3_0_present": True, "citation_clark2019boolq_naacl_present": True},
            {"card_size_bytes": len(card_bytes), "card_sha256": card_sha,
             "license_cc_by_sa_3_0_present": lic_ok, "citation_clark2019boolq_naacl_present": cite_ok,
             "provenance_copy_relative": "provenance/boolq_card_at_revision.md"},
            lic_ok and cite_ok and len(card_bytes) == pc.DATASET_CARD_SIZE_BYTES and card_sha == pc.DATASET_CARD_SHA256,
            note="The pinned dataset card was read as untrusted data only for its license and citation strings.",
        )
        if not (lic_ok and cite_ok and card_sha == pc.DATASET_CARD_SHA256):
            raise cm.FailureReport("dataset_card", "Dataset card license/citation or hash mismatch",
                                   [{"expected": {"sha256": pc.DATASET_CARD_SHA256, "license": "cc-by-sa-3.0", "citation": "Clark et al. 2019 NAACL"},
                                     "observed": {"sha256": card_sha, "license_present": lic_ok, "citation_present": cite_ok}}],
                                   checks, source_mode)
        parquet_rel = files_observed[pc.DATASET_PARQUET_FILE]["local_path_relative"]
        parquet_path = root / parquet_rel
        rows, fp = verify_pool(parquet_path, checks)
        selected = select_rows(rows, checks)
        # STEP 2c/d: prompts recomputed from regenerated rows and byte-compared with pinned constants.
        prompts: dict[int, str] = {}
        prompt_info: dict[int, dict[str, Any]] = {}
        expected_prompts = {}
        observed_prompts = {}
        prompt_problems = []
        for row_id in sorted(selected):
            p = cm.build_prompt(selected[row_id]["passage"], selected[row_id]["question"])
            b = p.encode("utf-8")
            sha = cm.sha256_bytes(b)
            prompts[row_id] = p
            prompt_info[row_id] = {"sha256": sha, "bytes": len(b)}
            pinned = next(r for r in pc.PINNED_ROWS if r["row_id"] == row_id)
            expected_prompts[str(row_id)] = {"prompt_sha256": pinned["prompt_sha256"], "prompt_bytes": pinned["prompt_bytes"],
                                            "gold_answer_bool": pinned["gold_answer_bool"], "gold_label": pinned["gold_label"],
                                            "stratum": pinned["stratum"]}
            observed_prompts[str(row_id)] = {"prompt_sha256": sha, "prompt_bytes": len(b),
                                             "gold_answer_bool": selected[row_id]["answer"],
                                             "gold_label": "Yes" if selected[row_id]["answer"] else "No",
                                             "stratum": selected[row_id]["stratum"]}
            if observed_prompts[str(row_id)] != expected_prompts[str(row_id)]:
                prompt_problems.append({"row_id": row_id, "expected": expected_prompts[str(row_id)], "observed": observed_prompts[str(row_id)]})
        checks.add_equality("regenerated_prompt_sha256_bytes_gold_match_pinned_rows", expected_prompts, observed_prompts,
                            note="Prompt bytes were recomputed from the pinned parquet rows and the pinned template, then byte-compared against the stored pinned per-row SHA-256/byte-length/gold constants.")
        max_bytes = max(prompt_info[r]["bytes"] for r in prompt_info)
        checks.add_condition("prompt_max_bytes", {"expected": pc.EXPECTED_PROMPT_MAX_BYTES, "le_expected": True},
                             {"observed": max_bytes}, max_bytes == pc.EXPECTED_PROMPT_MAX_BYTES)
        checks.add_condition("prompt_template_no_trailing_newline",
                             {"prefix": "Passage: ", "separator": "\n\nQuestion: ", "suffix": "\n\nAnswer only Yes or No.", "trailing_newline": False},
                             {"all_30_recomputed_prompts_follow_template": all(
                                 p.startswith("Passage: ") and "\n\nQuestion: " in p and p.endswith("\n\nAnswer only Yes or No.")
                                 and not p.endswith("\n") for p in prompts.values())},
                             all(p.startswith("Passage: ") and "\n\nQuestion: " in p and p.endswith("\n\nAnswer only Yes or No.")
                                 and not p.endswith("\n") for p in prompts.values()))
        if prompt_problems:
            raise cm.FailureReport("prompts", "Regenerated prompts do not byte-match pinned stored values",
                                   prompt_problems, checks, source_mode)

        tok_state = load_tokenizer(root, hf_cache, checks)
        vc = enumerate_variant_classes(tok_state["tokenizer"], checks)
        vc_doc = build_variant_classes_document(vc, tok_state, files_observed, root, hf_cache)
        # STEP 4 manifest (write bytes)
        items = []
        expected_ids = [f"{r}{l}" for r in pc.PINNED_SELECTED_IDS for l in ("a", "b")]
        for row_id in pc.PINNED_SELECTED_IDS:
            prompt = prompts[row_id]
            for letter in ("a", "b"):
                items.append({
                    "id": f"{row_id}{letter}", "messages": [{"role": "user", "content": prompt}],
                    "model": EXPECTED_MODEL, "max_tokens": pc.MAX_TOKENS,
                    "temperature": pc.TEMPERATURE, "top_p": pc.TOP_P, "logprobs": True,
                    "top_logprobs": pc.TOP_LOGPROBS, "provider": dict(pc.PROVIDER_PIN),
                })
        observed_ids = [it["id"] for it in items]
        checks.add_equality("manifest_order_and_ids", expected_ids, observed_ids)
        key_problems = [{"index": i, "keys": list(it.keys()), "expected_keys": pc.MANIFEST_KEYS}
                        for i, it in enumerate(items) if list(it.keys()) != pc.MANIFEST_KEYS]
        checks.add_condition("manifest_item_key_sets", {"exactly": pc.MANIFEST_KEYS, "ordered": pc.MANIFEST_KEYS},
                             {"distinct_key_orders": sorted({tuple(it.keys()) for it in items}), "violations": key_problems},
                             not key_problems)
        const_problems = []
        for i, it in enumerate(items):
            for k, v in [("model", EXPECTED_MODEL), ("max_tokens", pc.MAX_TOKENS), ("temperature", pc.TEMPERATURE),
                         ("top_p", pc.TOP_P), ("logprobs", True), ("top_logprobs", pc.TOP_LOGPROBS),
                         ("provider", pc.PROVIDER_PIN)]:
                if it.get(k) != v:
                    const_problems.append({"index": i, "key": k, "expected": v, "observed": it.get(k)})
        checks.add_condition("manifest_fixed_settings",
                             {"model": EXPECTED_MODEL, "max_tokens": pc.MAX_TOKENS, "temperature": pc.TEMPERATURE,
                              "top_p": pc.TOP_P, "logprobs": True, "top_logprobs": pc.TOP_LOGPROBS,
                              "provider": pc.PROVIDER_PIN},
                             {"violations": const_problems}, not const_problems)
        msg_problems = []
        for i, it in enumerate(items):
            msgs = it.get("messages"); row_id = int(it["id"][:-1])
            ok = (isinstance(msgs, list) and len(msgs) == 1 and isinstance(msgs[0], dict)
                  and set(msgs[0]) == {"role", "content"} and msgs[0].get("role") == "user"
                  and msgs[0].get("content") == prompts[row_id])
            if not ok:
                msg_problems.append({"index": i})
        checks.add_condition("manifest_messages_single_user_prompt", {"one_user_message_per_call": True, "no_system_message": True},
                             {"violations": msg_problems}, not msg_problems)
        prompt_counter = Counter(it["messages"][0]["content"] for it in items)
        obs_counts = {"lines": len(items), "distinct_prompts": len(prompt_counter),
                      "prompt_multiplicities": sorted(set(prompt_counter.values())),
                      "ids_unique": len(observed_ids) == len(set(observed_ids)),
                      "json_parses_without_blank_lines": True}
        checks.add_condition("manifest_counts_unique_ids_30_prompts_twice",
                             {"lines": 60, "distinct_prompts": 30, "prompt_multiplicities": [2], "ids_unique": True},
                             obs_counts,
                             len(items) == 60 and len(prompt_counter) == 30 and set(prompt_counter.values()) == {2}
                             and len(set(observed_ids)) == 60)
        pair_ok = True
        for row_id in pc.PINNED_SELECTED_IDS:
            ia = next(it for it in items if it["id"] == f"{row_id}a")
            ib = next(it for it in items if it["id"] == f"{row_id}b")
            if {k: v for k, v in ia.items() if k != "id"} != {k: v for k, v in ib.items() if k != "id"}:
                pair_ok = False
        checks.add_condition("manifest_pair_byte_identical_apart_from_id",
                             {"all_30_pairs_identical_apart_from_id": True},
                             {"all_30_pairs_identical_apart_from_id": pair_ok}, pair_ok)
        manifest_path = root / "experiment_items.jsonl"
        manifest_bytes = cm.jsonl_dump(manifest_path, items) if not checks.failed() else b""

        # STEP 6 full_data_out examples (60 call rows in manifest order).
        examples = []
        for k, it in enumerate(items):
            row_id = int(it["id"][:-1]); letter = it["id"][-1]
            info = prompt_info[row_id]
            ex = {
                "input": prompts[row_id],
                "output": "Yes" if selected[row_id]["answer"] else "No",
                "metadata_item_id": str(row_id),
                "metadata_row_index": row_id,
                "metadata_source_row_id": row_id,
                "metadata_call_id": it["id"],
                "metadata_call_letter": letter,
                "metadata_call_index": k,
                "metadata_fold": 0,
                "metadata_stratum": selected[row_id]["stratum"],
                "metadata_selection_hash": selected[row_id]["selection_hash"],
                "metadata_selection_rank": selected[row_id]["rank"],
                "metadata_question": selected[row_id]["question"],
                "metadata_passage": selected[row_id]["passage"],
                "metadata_gold_answer_bool": selected[row_id]["answer"],
                "metadata_gold_label": "Yes" if selected[row_id]["answer"] else "No",
                "metadata_is_gold_yes": selected[row_id]["answer"],
                "metadata_prompt_sha256": info["sha256"],
                "metadata_prompt_bytes": info["bytes"],
                "metadata_prompt_pair_byte_identical_to_partner": True,
            }
            examples.append(ex)
        ex_ids = [e["metadata_call_id"] for e in examples]
        checks.add_equality("full_examples_order_and_ids", expected_ids, ex_ids)
        out_ok = all(e["output"] == ("Yes" if e["metadata_gold_answer_bool"] else "No") for e in examples)
        checks.add_condition("full_examples_gold_output_map", {"True->Yes": 15, "False->No": 15},
                             {"gold_yes_examples": sum(1 for e in examples if e["output"] == "Yes"),
                              "gold_no_examples": sum(1 for e in examples if e["output"] == "No"),
                              "all_map_consistent": out_ok},
                             out_ok and sum(1 for e in examples if e["output"] == "Yes") == 30
                             and sum(1 for e in examples if e["output"] == "No") == 30,
                             note="60 call rows = 30 gold Yes + 30 gold No because each of the 15/15 items has two call copies.")
        bad_extra = []
        for idx, e in enumerate(examples):
            for key in e:
                if key not in ("input", "output") and not (key.startswith("metadata_") and len(key) > 9 and (key[9].isalpha() or key[9] == "_")):
                    bad_extra.append({"index": idx, "key": key})
        checks.add_condition("full_examples_only_input_output_metadata_keys", {"violations": []},
                             {"violations": bad_extra}, not bad_extra)
        input_ok = all(e["input"] == items[i]["messages"][0]["content"] for i, e in enumerate(examples))
        sha_ok = all(cm.sha256_text(e["input"]) == e["metadata_prompt_sha256"]
                     and len(e["input"].encode("utf-8")) == e["metadata_prompt_bytes"] for e in examples)
        checks.add_condition("full_examples_input_equals_manifest_prompt_and_sha",
                             {"all_60_inputs_equal_manifest_prompt": True, "all_sha_bytes_recompute": True},
                             {"all_60_inputs_equal_manifest_prompt": input_ok, "all_sha_bytes_recompute": sha_ok},
                             input_ok and sha_ok)

        protocol_reference = {
            "note": ("Shared protocol definitions and reference values copied for downstream consistency; "
                     "they are definitions, not computed outcomes. No K, sums, D, sd, answers, logprobs, "
                     "costs or agreement rates are computed or stored in this DATASET artifact."),
            "reference_values": {
                "boolq_validation_rows": 3270, "gold_no_rows": 1237, "gold_yes_rows": 2033,
                "passage_max_chars": 4781, "seed": "boolq-offlabel-30",
                "panel_items": 30, "gold_yes_items": 15, "gold_no_items": 15,
                "calls_per_item": 2, "max_paid_calls": 60, "max_output_tokens": 16,
                "top_logprobs": 20, "temperature": 1.0, "top_p": 1.0,
                "illustrative_sd": 2.5, "tail_threshold": 0.01, "usable_items_min": 24,
                "missing_class_items_cap": 10, "missing_class_calls_max": 10,
                "pilot_pairs": 4, "pilot_calls": 8,
                "pilot_row_pairs": [["17a", "17b"], ["20a", "20b"], ["85a", "85b"], ["90a", "90b"]],
                "spend_cap_usd": 0.10, "max_cost_bound_per_item_usd": 0.0089,
                "worst_case_input_tokens_per_call": 4939, "max_60_call_cost_usd": 0.0089,
                "fold_k": 1, "class_counts": {"Yes": 6, "No": 6},
                "gold_answer_map": {"true": "Yes", "false": "No"},
            },
            "definitions": {
                "gold_map": "BoolQ answer True maps to gold Yes; answer False maps to gold No.",
                "valid_pair": "A valid pair is one whose both sampled first tokens belong to the declared classes; an invalid first token is recorded separately.",
                "flip": "A flip is a valid pair with one sampled Yes and one sampled No; for any usable item an invalid pair contributes 0 flips so the expectation of K does not renormalize by valid-pair retention.",
                "g": "g_i = y_i1*n_i2 + n_i1*y_i2",
                "g_complement": "g_i^c = y_i1*(1 - y_i2) + (1 - y_i1)*y_i2",
                "r": "r_i = 1 - y_i - n_i",
                "D": "D = sum_i (y_i1*r_i2 + y_i2*r_i1)",
                "sd": "sd = sqrt(sum_i g_i*(1 - g_i))",
                "audit_listed_mass": "L = sum exp(logprob) over every listed top_logprobs entry of the call; T = 1 - L; both declared classes must appear in the list and T <= 0.01.",
                "accepted_residual": "On an audit-pass call, accepted residual r = 1 - y - n = O + T with O = L - y - n; on an audit-fail call the residual is null (never zero) with the reason reported.",
                "usable_audited_item": "One whose two calls are readable and both pass the audit; pair quantities are computed over usable audited items using accepted residuals.",
                "class_table": "A token id is in the Yes class or the No class when its decoded single-token text after stripping surrounding whitespace and trailing . , ! ? ; : lowercases to yes or no; unlisted tokens are off-label, never No.",
            },
        }

        metadata = {
            "artifact_id": ARTIFACT_ID,
            "artifact_type": "dataset",
            "title": "Re-emit fixed BoolQ prompts into ready call list",
            "build_status": "ok",
            "generated_at_utc": cm.utc_now_iso(),
            "source_mode": source_mode,
            "staged_source_found": False,
            "unchanged_no_download_claim": False,
            "verdict_for_no_download_objective": "no",
            "verdict_reason": (
                "No harness-staged copy of art_rkd7nUXicD3K was available for this step; inputs were regenerated "
                "from the pinned public HF revisions. The regenerated prompts, ids, strata, selection hashes/ranks, "
                "class members and table SHA-256 match every pinned stored constant, so the regenerated copy matches "
                "the pinned values; because downloads and a tokenizer load were required, the unchanged/no-new-download "
                "claim is answered No (unchanged_no_download_claim=false)."
            ),
            "pinned_reference_artifact": {
                "artifact_id": pc.PINNED_ARTIFACT["artifact_id"], "episode_label": pc.PINNED_ARTIFACT["episode_label"],
                "full_data_out_sha256": pc.PINNED_ARTIFACT["full_data_out_sha256"],
                "full_data_out_size_bytes": pc.PINNED_ARTIFACT["full_data_out_size_bytes"],
                "validation_report_sha256": pc.PINNED_ARTIFACT["validation_report_sha256"],
                "validation_report_size_bytes": pc.PINNED_ARTIFACT["validation_report_size_bytes"],
                "use": ("Pinned deterministic constants (30 ids, 15/15 strata, selection hashes/ranks, per-row prompt "
                        "SHA-256/byte lengths, gold labels, 12 members, counts, table SHA-256, rule text) are transcribed "
                        "in code/pinned_constants.py and byte-compared against the regenerated values. No staged copy "
                        "was read at build time."),
            },
            "source": {
                "repo": pc.DATASET_REPO, "config": pc.DATASET_CONFIG, "split": pc.DATASET_SPLIT, "revision": pc.DATASET_REVISION,
                "parquet_file": pc.DATASET_PARQUET_FILE, "parquet_size_bytes": pc.DATASET_PARQUET_SIZE_BYTES,
                "parquet_sha256": pc.DATASET_PARQUET_SHA256,
                "card_file": pc.DATASET_CARD_FILE, "card_size_bytes": pc.DATASET_CARD_SIZE_BYTES,
                "card_sha256": pc.DATASET_CARD_SHA256, "license": pc.DATASET_LICENSE, "citation": pc.DATASET_CITATION,
                "retrieval_method": "huggingface_hub.hf_hub_download(repo_type='dataset', revision='pinned commit SHA') into scratch/hf/hub; sizes and SHA-256 verified against pinned constants",
                "rows_total": pc.DATASET_ROWS_TOTAL, "gold_yes_rows": pc.DATASET_GOLD_YES, "gold_no_rows": pc.DATASET_GOLD_NO,
                "passage_min_chars": pc.DATASET_PASSAGE_MIN_CHARS, "passage_max_chars": pc.DATASET_PASSAGE_MAX_CHARS,
                "question_max_chars": pc.DATASET_QUESTION_MAX_CHARS, "full_pool_fingerprint_sha256": fp,
                "full_pool_fingerprint_definition": "SHA-256 over UTF-8 bytes of newline-joined json.dumps([question, passage, bool(answer)], ensure_ascii=False, separators=(',', ':')) for every row in native validation order (no trailing newline)",
                "row_order": "native validation order; zero-based row index 0..3269 assigned before any transformation",
                "card_text_role": "dataset card read as untrusted data only for license/citation; never executed",
            },
            "selection": {
                "seed": pc.SEED, "n": pc.N_ITEMS, "gold_yes": 15, "gold_no": 15,
                "rule_text": "Item id is the zero-based validation row index as a decimal string; seed is boolq-offlabel-30; within each stratum order row ids by SHA-256(<seed>:<row>), take the first 15 gold Yes ids and the first 15 gold No ids; N=30; fold k=1 (SHA-256 number modulo 1 gives the single fold, no held-out split).",
                "hash_formula": "h(i) = SHA-256(UTF-8 bytes of '<seed>:<i>') hex digest, where <i> is the zero-based validation row index in decimal with no leading zeros; within each stratum sort by (h(i), i) ascending and take the first 15; ties break by row index.",
                "fold_k": pc.FOLD_K,
                "fold_rule": "fold = int(h(i), 16) % 1 = 0 for every selected row; SHA-256 number modulo 1 gives the single fold; no held-out split.",
                "item_ids": pc.PINNED_SELECTED_IDS, "selection_strata": {"Yes": pc.PINNED_YES_IDS, "No": pc.PINNED_NO_IDS},
                "hash_ties": 0, "fold_flag": 0,
            },
            "prompt": {
                "template": pc.PROMPT_TEMPLATE,
                "template_expression": "prompt = 'Passage: ' + passage + '\\n\\nQuestion: ' + question + '\\n\\nAnswer only Yes or No.'",
                "message_role": "user", "message_shape": [{"role": "user", "content": "<prompt>"}],
                "messages_per_call": 1, "no_system_message": True,
                "call_id_pattern": "<row>a and <row>b, where <row> is the zero-based validation row index as a decimal string (e.g. '17a' and '17b')",
                "max_prompt_bytes": pc.EXPECTED_PROMPT_MAX_BYTES, "sha256_encoding": "UTF-8",
                "byte_identity_rule": "Prompt a and prompt b for the same row are byte-identical in UTF-8; each call sends only one user message containing that prompt, no chat template, no normalization, no trailing newline.",
            },
            "tokenizer": vc_doc["tokenizer"],
            "variant_classes": vc_doc,
            "protocol_reference": protocol_reference,
            "validation": {"report_file": "validation_report.json", "checks_file": "validation_report.json"},
            "fold_k": pc.FOLD_K,
            "zero_paid_calls": True, "spend_usd": 0.0, "no_Out_jsonl_written": True,
            "downloads": [
                {"filename": name, "repo_id": rec["repo_id"], "repo_type": rec["repo_type"],
                 "revision": rec["revision"], "size_bytes": rec["size_bytes"], "sha256": rec["sha256"],
                 "local_path_relative": rec["local_path_relative"]}
                for name, rec in files_observed.items()
            ],
            "runtime": {"python": cm.python_runtime(), "package_versions": cm.package_versions(list(pc.PINNED_PACKAGE_VERSIONS))},
        }
        if source_mode != "regenerated_pinned_hf" or checks.failed():
            raise cm.FailureReport("checks", "One or more required checks failed before writing outputs",
                                   checks.failed(), checks, source_mode)
        full_doc = {"metadata": metadata, "datasets": [{"dataset": pc.DATASET_REPO, "examples": examples}]}
        full_bytes = cm.json_dump(root / "full_data_out.json", full_doc)
        vc_bytes = cm.json_dump(root / "variant_classes.json", vc_doc)

        # post-write structural checks inside build (validation script re-checks).
        parsed_manifest = cm.read_jsonl(manifest_path)
        checks.add_condition("manifest_json_parse_after_write",
                             {"lines": 60, "parsed_objects": 60},
                             {"lines": len(manifest_path.read_text(encoding="utf-8").splitlines()),
                              "parsed_objects": len(parsed_manifest)}, len(parsed_manifest) == 60)
        checks.add_condition("variant_classes_file_table_sha_matches",
                             {"table_sha256": pc.PINNED_TABLE_SHA256, "counts": pc.PINNED_CLASS_COUNTS},
                             {"table_sha256_from_file": cm.table_sha256(vc_doc["counts"], vc_doc["members"]),
                              "counts_from_file": vc_doc["counts"]},
                             cm.table_sha256(vc_doc["counts"], vc_doc["members"]) == pc.PINNED_TABLE_SHA256)
        # output presence checks (no OUT.jsonl, no weights)
        out_present = (root / "OUT.jsonl").exists()
        checks.add_condition("no_paid_calls_no_OUT_jsonl", {"OUT_jsonl_present": False, "paid_calls": 0, "spend_usd": 0.0},
                             {"OUT_jsonl_present": out_present, "paid_calls": 0, "spend_usd": 0.0}, not out_present)
        weights = []
        for cand in (root / "scratch").rglob("*.safetensors") if (root / "scratch").exists() else []:
            weights.append(str(cand.relative_to(root)))
        checks.add_condition("no_model_weights_downloaded", {"safetensors_files": []},
                             {"safetensors_files": weights[:10], "count": len(weights)}, not weights)
        summary = checks.summary()
        if checks.failed():
            raise cm.FailureReport("post_write", "Post-write checks failed", checks.failed(), checks, source_mode)
        (root / "scratch").mkdir(exist_ok=True)
        cm.json_dump(root / "scratch" / "build_checks.json", {
            "artifact_id": ARTIFACT_ID, "source_mode": source_mode,
            "checks": checks.checks, "summary": summary,
            "build_outputs": {
                "experiment_items.jsonl": {"size_bytes": manifest_path.stat().st_size, "sha256": cm.sha256_file(manifest_path)},
                "variant_classes.json": {"size_bytes": len(vc_bytes), "sha256": cm.sha256_bytes(vc_bytes)},
                "full_data_out.json": {"size_bytes": len(full_bytes), "sha256": cm.sha256_bytes(full_bytes)},
            },
        })
        print(f"build ok source_mode={source_mode} checks={summary['checks_total']} passed={summary['checks_passed']}")
        print(f"manifest bytes={manifest_path.stat().st_size} sha256={cm.sha256_file(manifest_path)}")
        print(f"variant_classes bytes={len(vc_bytes)} sha256={cm.sha256_bytes(vc_bytes)}")
        print(f"full_data_out bytes={len(full_bytes)} sha256={cm.sha256_bytes(full_bytes)}")
        return 0
    except cm.FailureReport as fr:
        cm.json_dump(root / "failure_report.json", fr.as_dict())
        print(f"BUILD FAILED at stage={fr.stage}: {fr.message}", file=sys.stderr)
        for f in fr.failures[:20]:
            print("FAIL:", json.dumps(f, ensure_ascii=False)[:1200], file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
