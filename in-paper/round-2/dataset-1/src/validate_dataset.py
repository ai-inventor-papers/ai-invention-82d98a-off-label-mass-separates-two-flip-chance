#!/usr/bin/env python3
"""validate_dataset.py

Validate the pinned BoolQ dataset artifact (full/mini/preview JSON) and write
validation_report.json (and failure_report.json on any failure). Internal
checks always run; optional live rechecks run when their resources exist and
are skipped with warnings otherwise. No model calls, no writes outside workspace.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from loguru import logger

import artifact_common as ac

BASE_DIR = Path(__file__).resolve().parent
FORBIDDEN_DERIVED_KEYS = ["K", "g", "g^c", "g_c", "D", "flip", "flips", "cost", "cost_usd"]
FORBIDDEN_KEY_SET = set(FORBIDDEN_DERIVED_KEYS)
EXAMPLE_KEYS = [
    "input", "output", "metadata_fold", "metadata_item_id", "metadata_row_index",
    "metadata_question", "metadata_passage", "metadata_gold_answer_bool",
    "metadata_gold_label", "metadata_stratum", "metadata_selection_rank",
    "metadata_selection_hash", "metadata_call_id_a", "metadata_call_id_b",
    "metadata_prompt_a", "metadata_prompt_b", "metadata_prompt_sha256_a",
    "metadata_prompt_sha256_b", "metadata_prompt_bytes_a", "metadata_prompt_bytes_b",
    "metadata_prompts_byte_identical",
]
REQUIRED_VARIANT_KEYS = [
    "rule_text", "rule_implementation", "tokenizer", "enumeration", "counts",
    "members", "table_sha256", "table_sha256_definition",
]
EXPECTED_RULE_CODES = [
    "s = decoded.strip()", "s = s.rstrip('.,!?;:')", "s = s.strip()", "s = s.lower()",
]
CANONICAL_IDS = {
    " Yes": 13830, "Yes": 16860, "yes": 13059, "YES": 51935,
    " No": 3501, "No": 4753, "no": 2649, "NO": 16071,
}
LIVE_QMAX = 100
PREVIEW_N = 3
PREVIEW_MAX = 203
MEMBERS_N = sum(ac.EXPECTED_CLASS_COUNTS.values())
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
DECIMAL_RE = re.compile(r"^(0|[1-9][0-9]*)$")
DECODED_FORM_RE = re.compile(r"^ ?(yes|Yes|YES|no|No|NO)$")

CHECKS: list[dict] = []
WARNINGS: list[str] = []
FAILURE_DETAILS: list[dict] = []
LIVE_CHECKS_RAN: list[str] = []


def clean(text: object) -> str:
    s = ac.sanitize_text(text, BASE_DIR)
    return s.replace("/work/", "<abs>/") if "/work/" in s else s


def clip(value: object, limit: int = 70) -> str:
    s = value if isinstance(value, str) else repr(value)
    if len(s) > limit:
        s = s[: limit - 3] + "..."
    return clean(s)


def rel(path: Path) -> str:
    try:
        return ac.relative_posix_lexical(path, BASE_DIR)
    except Exception:
        return path.name


def resolve(arg: str) -> Path:
    path = Path(arg)
    return path if path.is_absolute() else BASE_DIR / path


def d(obj: object) -> dict:
    return obj if isinstance(obj, dict) else {}


def l(obj: object) -> list:
    return obj if isinstance(obj, list) else []


def grouped_examples(obj: object) -> list:
    """Collect examples from the exp_sel_data_out datasets groups safely."""
    if not isinstance(obj, dict):
        return []
    out: list = []
    datasets = obj.get("datasets")
    if isinstance(datasets, list):
        for group in datasets:
            if isinstance(group, dict) and isinstance(group.get("examples"), list):
                out.extend(group["examples"])
    return out


def nested_variant_classes(obj: object) -> dict:
    """Return metadata.variant_classes for the exp_sel_data_out-shaped output."""
    if not isinstance(obj, dict):
        return {}
    meta = obj.get("metadata")
    if not isinstance(meta, dict):
        return {}
    vc = meta.get("variant_classes")
    return vc if isinstance(vc, dict) else {}


def is_int(v: object) -> bool:
    return type(v) is int


def is_bool(v: object) -> bool:
    return type(v) is bool


def nonempty(v: object) -> bool:
    return isinstance(v, str) and bool(v.strip())


def hex64(v: object) -> bool:
    return isinstance(v, str) and HEX64_RE.fullmatch(v) is not None


def decimal_id(v: object) -> bool:
    return isinstance(v, str) and DECIMAL_RE.fullmatch(v) is not None


def decimal_sorted(ids: list) -> bool:
    return all(decimal_id(x) for x in ids) and [int(x) for x in ids] == sorted(int(x) for x in ids)


def strict_eq(a: object, b: object) -> bool:
    """JSON-like equality distinguishing bool from int and dict/list from scalars."""
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(strict_eq(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(strict_eq(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def subset_diff(actual: object, want: dict, prefix: str = "") -> list[str]:
    """Paths of wanted fields absent/mismatched in actual (extra actual keys ignored)."""
    if not isinstance(actual, dict):
        return [prefix or "<root>"]
    out: list[str] = []
    for key, wvalue in want.items():
        path = f"{prefix}.{key}" if prefix else key
        if key not in actual:
            out.append(path)
            continue
        if isinstance(wvalue, dict):
            out.extend(subset_diff(actual[key], wvalue, path))
        elif not strict_eq(actual[key], wvalue):
            out.append(path)
    return out


def viol_detail(viol: list) -> str | None:
    if not viol:
        return None
    return clean("violations: " + json.dumps(viol[:3], ensure_ascii=False)[:500])


def record(name: str, expected: object, observed: object, ok: bool | None = None,
           detail: str | None = None) -> None:
    if ok is None:
        ok = strict_eq(expected, observed)
    ok = bool(ok)
    CHECKS.append({"name": name, "expected": expected, "observed": observed, "pass": ok})
    if ok:
        logger.info("PASS {}", name)
    else:
        detail = clean(detail or "expected/observed mismatch")
        FAILURE_DETAILS.append({"check": name, "detail": detail})
        logger.info("FAIL {} | {}", name, detail)


def finish(name: str, expected: object, viol: list, extra: dict | None = None) -> None:
    observed = {"violation_count": len(viol), "violations": viol[:8]}
    if extra:
        observed.update(extra)
    record(name, expected, observed, ok=not viol, detail=viol_detail(viol))


def warn(message: str) -> None:
    text = clean(message)
    WARNINGS.append(text)
    logger.warning("{}", text)


def load_json_file(path: Path) -> tuple[object, str]:
    text = path.read_text(encoding="utf-8")
    return json.loads(text), text


def max_string_len(obj: object) -> int:
    stack, best = [obj], 0
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            best = max(best, len(item))
        elif isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return best


def run_internal_checks(full: object, mini: object, preview: object,
                        raw_texts: dict[str, str]) -> None:
    obj = full if isinstance(full, dict) else {}
    meta, vc = d(obj.get("metadata")), nested_variant_classes(obj)
    rows, sel = grouped_examples(obj), d(meta.get("selection"))
    datasets = l(obj.get("datasets"))
    group = datasets[0] if len(datasets) == 1 and isinstance(datasets[0], dict) else {}

    # 1 top_level_shape (exp_sel_data_out grouped structure)
    viol = []
    if not isinstance(full, dict):
        viol.append("full_not_dict")
    if sorted(obj.keys()) != sorted(["metadata", "datasets"]):
        viol.append("top_key_set")
    if not isinstance(obj.get("metadata"), dict):
        viol.append("metadata_type")
    if not isinstance(obj.get("datasets"), list):
        viol.append("datasets_type")
    if len(datasets) != 1:
        viol.append("datasets_count")
    if len(datasets) == 1:
        group_ok = isinstance(group, dict)
        if not group_ok:
            viol.append("dataset_group_type")
        else:
            if sorted(group.keys()) != sorted(["dataset", "examples"]):
                viol.append("dataset_group_key_set")
            if group.get("dataset") != ac.OUTPUT_DATASET_NAME:
                viol.append("dataset_group_name")
            if not isinstance(group.get("examples"), list):
                viol.append("dataset_examples_type")
            elif len(group.get("examples")) != ac.N_ITEMS:
                viol.append("dataset_examples_len")
    if not isinstance(meta.get("variant_classes"), dict):
        viol.append("metadata_variant_classes_type")
    if type(meta.get("fold_k")) is not int or meta.get("fold_k") != ac.FOLD_K:
        viol.append("metadata_fold_k")
    finish("top_level_shape", {
        "top_keys": sorted(["metadata", "datasets"]),
        "metadata": "dict",
        "datasets": [{"dataset": ac.OUTPUT_DATASET_NAME, "examples": ac.N_ITEMS}],
        "metadata.variant_classes": "dict",
        "metadata.fold_k": ac.FOLD_K,
    }, viol)

    # 2 metadata_identity
    identity = {
        "artifact_id": ac.ARTIFACT_ID, "artifact_type": ac.ARTIFACT_TYPE,
        "build_status": ac.BUILD_STATUS_OK,
        "validation": {"report_file": "validation_report.json"},
    }
    finish("metadata_identity", identity, subset_diff(meta, identity))

    # 3 examples_count
    viol = [] if len(rows) == ac.N_ITEMS else ["examples_count"]
    finish("examples_count", {"examples_count": ac.N_ITEMS}, viol,
           extra={"examples_count_observed": len(rows)})

    # 4 example_schema
    viol = []
    if len(rows) != ac.N_ITEMS:
        viol.append("rows_count")
    str_fields = ["input", "metadata_item_id", "metadata_call_id_a", "metadata_call_id_b",
                  "metadata_prompt_a", "metadata_prompt_b"]
    int_fields = ["metadata_row_index", "metadata_selection_rank",
                  "metadata_prompt_bytes_a", "metadata_prompt_bytes_b"]
    hex_fields = ["metadata_selection_hash", "metadata_prompt_sha256_a", "metadata_prompt_sha256_b"]
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            viol.append(f"row {i}: not_an_object")
            continue
        if list(row.keys()) != EXAMPLE_KEYS:
            viol.append(f"row {i}: key_set_or_order")
        for field in str_fields:
            if not isinstance(row.get(field), str):
                viol.append(f"row {i}: {field}_not_str")
        output = row.get("output")
        if not isinstance(output, str) or output not in ("Yes", "No"):
            viol.append(f"row {i}: output_invalid")
        fold = row.get("metadata_fold")
        if not is_int(fold) or fold != ac.METADATA_FOLD:
            viol.append(f"row {i}: metadata_fold")
        for field in int_fields:
            if not is_int(row.get(field)):
                viol.append(f"row {i}: {field}_not_int")
        for field in ("metadata_question", "metadata_passage"):
            if not nonempty(row.get(field)):
                viol.append(f"row {i}: {field}_not_nonempty_str")
        if not is_bool(row.get("metadata_gold_answer_bool")):
            viol.append(f"row {i}: gold_answer_bool_not_bool")
        for field in ("metadata_gold_label", "metadata_stratum"):
            value = row.get(field)
            if not isinstance(value, str) or value not in ("Yes", "No"):
                viol.append(f"row {i}: {field}_invalid")
        for field in hex_fields:
            if not hex64(row.get(field)):
                viol.append(f"row {i}: {field}_not_hex64")
        if row.get("metadata_prompts_byte_identical") is not True:
            viol.append(f"row {i}: prompts_byte_identical_not_True")
    finish("example_schema", {
        "rows": ac.N_ITEMS, "key_order": EXAMPLE_KEYS,
        "rules": ("21 exact keys in order; input/output str; output in {Yes,No}; metadata_fold int 0; "
                  "item_id str; row_index/rank/bytes int; question/passage nonempty str; "
                  "gold_answer_bool actual bool; gold_label/stratum in {Yes,No}; "
                  "selection_hash and prompt sha256 hex64; call ids/prompts str; prompts_byte_identical True"),
    }, viol, extra={"rows_checked": len(rows)})

    # 5 strata_and_gold
    viol = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            viol.append(f"row {i}: not_an_object")
            continue
        output, label, stratum = (row.get("output"), row.get("metadata_gold_label"),
                                  row.get("metadata_stratum"))
        gold_bool = row.get("metadata_gold_answer_bool")
        if not (output == label == stratum):
            viol.append(f"row {i}: output_label_stratum_mismatch")
        if (output == "Yes") != (is_bool(gold_bool) and gold_bool is True):
            viol.append(f"row {i}: output_vs_gold_answer_bool")
    count_yes = sum(1 for r in rows if isinstance(r, dict) and r.get("output") == "Yes")
    count_no = sum(1 for r in rows if isinstance(r, dict) and r.get("output") == "No")
    count_true = sum(1 for r in rows if isinstance(r, dict) and r.get("metadata_gold_answer_bool") is True)
    count_false = sum(1 for r in rows if isinstance(r, dict) and r.get("metadata_gold_answer_bool") is False)
    if len(rows) != ac.N_ITEMS:
        viol.append("rows_count")
    for key, value in (("output_Yes", count_yes), ("output_No", count_no),
                       ("gold_answer_bool_True", count_true), ("gold_answer_bool_False", count_false)):
        if value != ac.PER_STRATUM:
            viol.append(f"{key}={value}")
    finish("strata_and_gold", {
        "output_Yes": ac.PER_STRATUM, "output_No": ac.PER_STRATUM,
        "gold_answer_bool_True": ac.PER_STRATUM, "gold_answer_bool_False": ac.PER_STRATUM,
        "rule": "output == metadata_gold_label == metadata_stratum; output=='Yes' iff gold_answer_bool is True",
    }, viol, extra={"output_Yes_observed": count_yes, "output_No_observed": count_no,
                    "gold_answer_bool_True_observed": count_true,
                    "gold_answer_bool_False_observed": count_false})

    # 6 unique_ids_and_order
    ids = [r.get("metadata_item_id") if isinstance(r, dict) else None for r in rows]
    row_index = [r.get("metadata_row_index") if isinstance(r, dict) else None for r in rows]
    sel_ids = l(sel.get("item_ids"))
    sel_decimal = isinstance(sel.get("item_ids"), list) and all(decimal_id(x) for x in sel_ids)
    indices_int = all(is_int(x) for x in row_index)
    viol = []
    if len(rows) != ac.N_ITEMS:
        viol.append("rows_count")
    if len(set(ids)) != ac.N_ITEMS:
        viol.append("unique_item_ids")
    if len(set(row_index)) != ac.N_ITEMS:
        viol.append("unique_row_index")
    if not (indices_int and all(0 <= x <= ac.ROWS_TOTAL - 1 for x in row_index)):
        viol.append("row_index_range_0_to_3269")
    if len(ids) != len(row_index) or not all(isinstance(a, str) and is_int(b) and a == str(b)
                                             for a, b in zip(ids, row_index)):
        viol.append("item_id_equals_str_row_index")
    if set(ids) != set(sel_ids):
        viol.append("item_ids_set_equals_selection_item_ids")
    if not (sel_decimal and [int(x) for x in sel_ids] == sorted(int(x) for x in sel_ids)):
        viol.append("selection_item_ids_sorted_numeric")
    if not (indices_int and all(a < b for a, b in zip(row_index, row_index[1:]))):
        viol.append("row_index_strictly_increasing")
    finish("unique_ids_and_order", {
        "rows": ac.N_ITEMS, "unique_item_ids": ac.N_ITEMS, "unique_row_index": ac.N_ITEMS,
        "row_index_range": [0, ac.ROWS_TOTAL - 1],
        "item_id_equals_str_row_index": True,
        "item_ids_set_equals_selection_item_ids": True,
        "selection_item_ids_sorted_numeric": True,
        "row_index_strictly_increasing": True,
    }, viol)

    # 7 selection_metadata
    strata = d(sel.get("selection_strata"))
    yes_ids, no_ids = l(strata.get("Yes")), l(strata.get("No"))
    all_strata_ids = yes_ids + no_ids
    item_ids_decimal = isinstance(sel.get("item_ids"), list) and all(decimal_id(x) for x in sel_ids)
    want7 = {
        "seed": ac.SEED, "n": ac.N_ITEMS, "gold_yes": ac.PER_STRATUM, "gold_no": ac.PER_STRATUM,
        "fold_k": ac.FOLD_K, "fold_flag": 0, "hash_ties": 0, "hash_tie_details": [],
        "rule_text": ac.SELECTION_RULE_TEXT,
    }
    viol = subset_diff(sel, want7)
    if not nonempty(sel.get("hash_formula")):
        viol.append("hash_formula")
    if not nonempty(sel.get("fold_rule")):
        viol.append("fold_rule")
    if not isinstance(sel.get("item_ids"), list):
        viol.append("item_ids_list")
    if not item_ids_decimal:
        viol.append("item_ids_decimal_no_leading_zeros")
    if not (item_ids_decimal and [int(x) for x in sel_ids] == sorted(int(x) for x in sel_ids)):
        viol.append("item_ids_sorted_numeric")
    if not (isinstance(sel.get("selection_strata"), dict) and set(strata) == {"Yes", "No"}):
        viol.append("selection_strata_keys")
    if len(yes_ids) != ac.PER_STRATUM or len(no_ids) != ac.PER_STRATUM:
        viol.append("selection_strata_sizes")
    if not decimal_sorted(yes_ids) or not decimal_sorted(no_ids):
        viol.append("selection_strata_sorted_numeric")
    if set(all_strata_ids) != set(sel_ids):
        viol.append("strata_union_equals_item_ids_set")
    all_union_dec = all(decimal_id(x) for x in all_strata_ids)
    if not (all_union_dec and item_ids_decimal
            and sorted(int(x) for x in all_strata_ids) == [int(x) for x in sel_ids]):
        viol.append("sorted_strata_union_equals_item_ids")
    finish("selection_metadata", {
        "fields": want7,
        "hash_formula_nonempty": True, "fold_rule_nonempty": True,
        "item_ids": "list of decimal strings, no leading zeros, numeric ascending",
        "selection_strata": {"Yes": ac.PER_STRATUM, "No": ac.PER_STRATUM},
        "strata_sorted_numeric": True, "union_equals_item_ids": True,
    }, viol, extra={"selection_strata_sizes_observed": {"Yes": len(yes_ids), "No": len(no_ids)}})

    # 8 source_metadata
    src = d(meta.get("source"))
    want8 = {
        "repo": ac.DATASET_REPO, "config": ac.DATASET_CONFIG, "split": ac.DATASET_SPLIT,
        "revision": ac.DATASET_REVISION, "license": ac.EXPECTED_LICENSE,
        "license_url": ac.LICENSE_URL, "license_text": ac.LICENSE_TEXT,
        "paper_url": ac.PAPER_URL, "source_repository_url": ac.SOURCE_REPOSITORY_URL,
        "rows_total": ac.ROWS_TOTAL, "gold_yes": ac.GOLD_YES, "gold_no": ac.GOLD_NO,
        "passage_max_chars": ac.PASSAGE_MAX_CHARS, "passage_min_chars": ac.PASSAGE_MIN_CHARS,
        "fields": ac.DATASET_FIELDS,
        "full_pool_fingerprint_sha256": ac.EXPECTED_FULL_POOL_FINGERPRINT_SHA256,
        "row_order": ac.ROW_ORDER_TEXT,
        "dataset_parquet_file": {
            "revision": ac.DATASET_REVISION, "path_in_repo": ac.PARQUET_PATH,
            "sha256": ac.PARQUET_SHA256, "size_bytes": ac.PARQUET_SIZE_BYTES,
        },
        "dataset_card": {
            "revision": ac.DATASET_REVISION, "path_in_repo": ac.DATASET_CARD_PATH,
            "sha256": ac.DATASET_CARD_SHA256, "size_bytes": ac.DATASET_CARD_SIZE_BYTES,
            "local_copy": ac.DATASET_CARD_LOCAL_COPY,
        },
    }
    # The skill-download pool JSON is optional for a pinned-parquet-only build.
    # Require its exact metadata record when present; allow None when absent.
    skill_d_record = src.get("skill_download_file")
    if skill_d_record is not None:
        want8["skill_download_file"] = {
            "path": ac.DEFAULT_POOL_FILE_REL_PATH,
            "sha256": ac.EXPECTED_SKILL_DOWNLOAD_SHA256,
            "size_bytes": ac.EXPECTED_SKILL_DOWNLOAD_SIZE_BYTES,
            "row_count": ac.ROWS_TOTAL,
        }
    viol = subset_diff(src, want8)
    if not strict_eq(src.get("field_types"), ac.DATASET_FIELD_TYPES):
        viol.append("field_types")
    if not nonempty(src.get("revision_status")):
        viol.append("revision_status")
    if not nonempty(src.get("retrieval_method")):
        viol.append("retrieval_method")
    steps = src.get("retrieval_steps")
    if not isinstance(steps, list) or not steps:
        viol.append("retrieval_steps")
    license_source = src.get("license_source")
    if not (isinstance(license_source, str) and ac.DATASET_CARD_SHA256 in license_source):
        viol.append("license_source_card_sha256")
    citation = src.get("citation")
    citation_stripped = citation.strip() if isinstance(citation, str) else None
    if citation_stripped != ac.EXPECTED_CITATION_BLOCK.strip():
        viol.append("citation")
    citation_short = src.get("citation_short")
    if not (isinstance(citation_short, str) and all(t in citation_short for t in ("Clark", "2019", "NAACL"))):
        viol.append("citation_short")
    qmax = src.get("question_max_chars")
    if not (is_int(qmax) and qmax > 0):
        viol.append("question_max_chars_positive_int")
    fp_rule = src.get("full_pool_fingerprint_rule")
    fp_text = fp_rule.lower() if isinstance(fp_rule, str) else ""
    if not all(t in fp_text for t in ("sha-256", "join", "json")):
        viol.append("full_pool_fingerprint_rule")
    if not is_bool(src.get("hub_api_verified")):
        viol.append("hub_api_verified_bool")
    if not isinstance(src.get("retrieval_warnings"), list):
        viol.append("retrieval_warnings_list")
    skill_d = d(src.get("skill_download_file"))
    finish("source_metadata", {
        "fields": want8, "field_types": ac.DATASET_FIELD_TYPES,
        "derived": ("revision_status/retrieval_method nonempty str; retrieval_steps nonempty list; "
                    "license_source mentions card sha256; citation == expected block stripped; "
                    "citation_short contains Clark/2019/NAACL; question_max_chars int > 0; "
                    "full_pool_fingerprint_rule mentions SHA-256/join/json; hub_api_verified bool; "
                    "retrieval_warnings list"),
    }, viol, extra={
        "skill_download_file_sha256_observed": skill_d.get("sha256"),
        "skill_download_file_size_bytes_observed": skill_d.get("size_bytes"),
        "skill_download_file_row_count_observed": skill_d.get("row_count"),
        "hub_api_verified_observed": src.get("hub_api_verified"),
    })

    # 9 prompt_metadata
    pr = d(meta.get("prompt"))
    want9 = {
        "template": ac.PROMPT_TEMPLATE, "message_role": ac.PROMPT_MESSAGE_ROLE,
        "messages_per_call": ac.PROMPT_MESSAGES_PER_CALL,
        "no_system_message": ac.PROMPT_NO_SYSTEM_MESSAGE,
        "message_shape": ac.PROMPT_MESSAGE_SHAPE,
        "sha256_encoding": ac.PROMPT_SHA256_ENCODING,
        "max_prompt_bytes": ac.EXPECTED_PROMPT_MAX_BYTES,
    }
    viol = subset_diff(pr, want9)
    pattern = pr.get("call_id_pattern")
    pattern_text = pattern if isinstance(pattern, str) else ""
    if "<row>a" not in pattern_text or "<row>b" not in pattern_text:
        viol.append("call_id_pattern")
    byte_values = [r.get("metadata_prompt_bytes_a") if isinstance(r, dict) else None for r in rows]
    computed_max = max(byte_values) if byte_values and all(is_int(x) for x in byte_values) else None
    if computed_max != ac.EXPECTED_PROMPT_MAX_BYTES:
        viol.append("computed_max_prompt_bytes")
    finish("prompt_metadata", {
        "fields": want9,
        "call_id_pattern_contains": ["<row>a", "<row>b"],
        "max_prompt_bytes_computed_from_rows": ac.EXPECTED_PROMPT_MAX_BYTES,
    }, viol, extra={"max_prompt_bytes_computed_observed": computed_max})

    # 10 protocol_reference
    prot = d(meta.get("protocol_reference"))
    rest = prot.get("restatement_verbatim")
    rest_stripped = rest.strip() if isinstance(rest, str) else None
    viol = []
    if not strict_eq(prot.get("reference_values"), ac.PROTOCOL_REFERENCE_VALUES):
        viol.append("reference_values")
    if rest_stripped != ac.PROTOCOL_STEP8_TEXT.strip():
        viol.append("restatement_verbatim")
    if not nonempty(prot.get("note")):
        viol.append("note")
    finish("protocol_reference", {
        "reference_values": ac.PROTOCOL_REFERENCE_VALUES,
        "restatement_verbatim_equals_step8_stripped": True,
        "restatement_stripped_len": len(ac.PROTOCOL_STEP8_TEXT.strip()),
        "note_nonempty": True,
    }, viol, extra={"restatement_stripped_len_observed":
                    len(rest_stripped) if rest_stripped is not None else None})

    # 11 row_prompt_identity
    viol = []
    suffix_ok = no_trailing_ok = True
    suffix_phrase = ac.PROMPT_ANSWER_ONLY_SUFFIX.strip()
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            viol.append(f"row {i}: not_an_object")
            continue
        question, passage = row.get("metadata_question"), row.get("metadata_passage")
        if not nonempty(question) or not nonempty(passage):
            viol.append(f"row {i}: question_or_passage_not_nonempty_str")
            continue
        prompt = ac.build_prompt(passage, question)
        raw = prompt.encode("utf-8")
        nbytes, digest = len(raw), ac.sha256_bytes(raw)
        if not prompt.endswith(suffix_phrase):
            suffix_ok = False
        if prompt.endswith("\n"):
            no_trailing_ok = False
        ri = row.get("metadata_row_index")
        checks = [
            (row.get("input") == prompt, "input"),
            (row.get("metadata_prompt_a") == prompt, "metadata_prompt_a"),
            (row.get("metadata_prompt_b") == prompt, "metadata_prompt_b"),
            (row.get("metadata_prompt_bytes_a") == nbytes, "metadata_prompt_bytes_a"),
            (row.get("metadata_prompt_bytes_b") == nbytes, "metadata_prompt_bytes_b"),
            (row.get("metadata_prompt_sha256_a") == digest, "metadata_prompt_sha256_a"),
            (row.get("metadata_prompt_sha256_b") == digest, "metadata_prompt_sha256_b"),
            (row.get("metadata_prompts_byte_identical") is True, "metadata_prompts_byte_identical"),
            (row.get("metadata_call_id_a") == f"{ri}a", "metadata_call_id_a"),
            (row.get("metadata_call_id_b") == f"{ri}b", "metadata_call_id_b"),
        ]
        for ok_part, label in checks:
            if not ok_part:
                viol.append(f"row {i}: {label}")
    if len(rows) != ac.N_ITEMS:
        viol.append("rows_count")
    finish("row_prompt_identity", {
        "rows": ac.N_ITEMS,
        "rule": ("input == metadata_prompt_a == metadata_prompt_b == ac.build_prompt(metadata_passage, "
                 "metadata_question); UTF-8 bytes and sha256 consistent; prompts_byte_identical True; "
                 "call ids '<row>a'/'<row>b'; expected ends with 'Answer only Yes or No.'; no trailing newline"),
    }, viol, extra={"rows_checked": len(rows), "suffix_ok": suffix_ok,
                    "no_trailing_newline_ok": no_trailing_ok})

    # 12 selection_hashes_and_ranks
    viol = []
    hash_ok = fold_ok = mod_ok = stratum_ok = True
    valid_rows = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            hash_ok = fold_ok = mod_ok = stratum_ok = False
            continue
        ri = row.get("metadata_row_index")
        if not is_int(ri):
            hash_ok = fold_ok = mod_ok = stratum_ok = False
            continue
        h = ac.selection_hash(ac.SEED, ri)
        if row.get("metadata_selection_hash") != h:
            hash_ok = False
            viol.append(f"row {i}: selection_hash")
        fold = row.get("metadata_fold")
        if not is_int(fold) or fold != ac.METADATA_FOLD:
            fold_ok = False
            viol.append(f"row {i}: metadata_fold")
        if int(h, 16) % 1 != 0:
            mod_ok = False
            viol.append(f"row {i}: hash_mod_1")
        if row.get("metadata_stratum") != row.get("metadata_gold_label"):
            stratum_ok = False
            viol.append(f"row {i}: stratum_vs_gold_label")
        valid_rows.append(row)
    if len(valid_rows) != len(rows) or len(rows) != ac.N_ITEMS:
        viol.append("rows_count_or_invalid")
    rank_sets_ok = {"Yes": True, "No": True}
    rank_order_ok = {"Yes": True, "No": True}
    for st in ("Yes", "No"):
        sub = [r for r in valid_rows if r.get("metadata_stratum") == st]
        ranks = [r.get("metadata_selection_rank") for r in sub]
        int_ranks = [x for x in ranks if is_int(x)]
        set_ok = len(int_ranks) == len(ranks) and len(sub) == ac.PER_STRATUM and \
                 sorted(int_ranks) == list(range(ac.PER_STRATUM))
        ordered = sorted(sub, key=lambda rr: (ac.selection_hash(ac.SEED, rr["metadata_row_index"]),
                                              rr["metadata_row_index"])) if sub else []
        order_ok = len(sub) == ac.PER_STRATUM and \
                   [rr.get("metadata_selection_rank") for rr in ordered] == list(range(ac.PER_STRATUM))
        rank_sets_ok[st] = set_ok
        rank_order_ok[st] = order_ok
        if not set_ok:
            viol.append(f"{st}: ranks_not_0_to_14_unique")
        if not order_ok:
            viol.append(f"{st}: rank_order_not_hash_sorted")
    if not hash_ok:
        viol.append("selection_hash_matches_recomputed")
    if not fold_ok:
        viol.append("fold_zero_all")
    if not mod_ok:
        viol.append("hash_mod_1_zero_all")
    if not stratum_ok:
        viol.append("stratum_equals_gold_label_all")
    finish("selection_hashes_and_ranks", {
        "rows": ac.N_ITEMS,
        "hash": "metadata_selection_hash == ac.selection_hash(ac.SEED, metadata_row_index)",
        "fold": f"metadata_fold == {ac.METADATA_FOLD}; int(h,16) % 1 == 0",
        "stratum": "metadata_stratum == metadata_gold_label",
        "ranks": "0..14 unique per stratum",
        "rank_order": "within stratum, sorted by (selection_hash, row_index) gives ranks 0..14",
    }, viol, extra={"rank_sets_ok": rank_sets_ok, "rank_order_ok": rank_order_ok,
                    "rows_checked": len(rows)})

    # 13 no_derived_keys
    found: list[str] = []
    nodes = 0
    stack = [("$", obj)]
    while stack:
        path, value = stack.pop()
        if isinstance(value, dict):
            nodes += 1
            for key, child in value.items():
                if key in FORBIDDEN_KEY_SET:
                    found.append(path + "." + key)
                stack.append((path + "." + key, child))
        elif isinstance(value, list):
            for idx, child in enumerate(value):
                stack.append((path + f"[{idx}]", child))
    found.sort()
    viol = [f"found forbidden key: {p}" for p in found[:10]] + (["too many"] if len(found) > 10 else [])
    finish("no_derived_keys", {
        "forbidden_keys": sorted(FORBIDDEN_DERIVED_KEYS), "found_key_paths": [],
    }, viol, extra={"found_key_paths": found[:20], "dict_nodes_scanned": nodes})

    # 14 no_absolute_paths (artifact texts)
    viol = []
    for name, text in raw_texts.items():
        hits = []
        if "/work/" in text:
            hits.append("server-root-prefix")
        if str(BASE_DIR) in text:
            hits.append("workspace-base-dir")
        if hits:
            viol.append({"file": name, "hits": hits})
    finish("no_absolute_paths", {
        "checked_files": ["full_data_out.json", "mini_data_out.json", "preview_data_out.json"],
        "forbidden": "server-root path prefix or absolute workspace base directory",
    }, viol, extra={"checked_files": sorted(raw_texts)})

    # 15 variant_classes_structure
    rule_impl = d(vc.get("rule_implementation"))
    steps_list = l(rule_impl.get("steps"))
    codes = [d(s).get("code") for s in steps_list]
    missing = [k for k in REQUIRED_VARIANT_KEYS if k not in vc]
    viol = [f"missing required variant_classes key: {k}" for k in missing]
    if not strict_eq(vc.get("rule_text"), ac.CLASS_RULE_TEXT):
        viol.append("rule_text")
    if codes != EXPECTED_RULE_CODES:
        viol.append("rule_implementation.steps.code")
    if not steps_list or not all(nonempty(d(s).get("description")) for s in steps_list):
        viol.append("rule_implementation.steps.description")
    if not nonempty(rule_impl.get("classification")):
        viol.append("rule_implementation.classification")
    finish("variant_classes_structure", {
        "required_keys": REQUIRED_VARIANT_KEYS, "rule_text": ac.CLASS_RULE_TEXT,
        "rule_steps_codes": EXPECTED_RULE_CODES,
        "step_descriptions_nonempty": True, "classification_nonempty": True,
    }, viol)

    # 16 variant_tokenizer_provenance
    tk = d(vc.get("tokenizer"))
    loader = tk.get("loader")
    loader_text = loader if isinstance(loader, str) else ""
    pv = d(tk.get("package_versions"))
    pv_required = ["transformers", "tokenizers", "mistral_common",
                   "huggingface_hub", "datasets", "pyarrow"]
    files_list = tk.get("files")
    files = l(files_list)
    expected_files = {
        s["filename"]: {"size_bytes": s["expected_size_bytes"],
                        "sha256": s["expected_sha256"],
                        "used_by_loader": s["used_by_loader"]}
        for s in ac.TOKENIZER_FILE_SPECS
    }
    observed_files = {}
    for entry in files:
        fd = d(entry)
        observed_files[fd.get("filename")] = {
            "size_bytes": fd.get("size_bytes"), "sha256": fd.get("sha256"),
            "used_by_loader": fd.get("used_by_loader"),
        }
    used_true_count = sum(1 for f in files if isinstance(f, dict)
                          and f.get("used_by_loader") is True)
    cmp_base = d(tk.get("base_repo_comparison"))
    tekken_cmp = d(cmp_base.get("tekken_json"))
    tokj_cmp = d(cmp_base.get("tokenizer_json"))
    cfg_cmp = d(cmp_base.get("tokenizer_config_json"))
    decision = cmp_base.get("decision")
    direct_want = {
        "repo_id": ac.TOKENIZER_REPO, "revision": ac.TOKENIZER_REVISION,
        "tokenizer_class": ac.EXPECTED_TOKENIZER_CLASS, "backend": ac.EXPECTED_BACKEND,
        "backend_tokenizer_class": ac.EXPECTED_BACKEND_TOKENIZER_CLASS,
        "backend_tokenizer_version": ac.EXPECTED_BACKEND_TOKENIZER_VERSION,
        "tekkenizer_class": ac.EXPECTED_TEKKENIZER_CLASS,
        "tekkenizer_version": ac.EXPECTED_TEKKENIZER_VERSION,
        "vocab_size": ac.EXPECTED_VOCAB_SIZE,
        "base_repo_comparison": {
            "repo_id": ac.BASE_REPO, "revision": ac.BASE_REVISION,
            "tekken_json": {"identical_to_instruct": True},
            "tokenizer_json": {"identical_to_instruct": True},
            "tokenizer_config_json": {
                "identical_to_instruct": False,
                "base_sha256": ac.BASE_TOKENIZER_CONFIG_SHA256,
                "instruct_sha256": ac.INSTRUCT_TOKENIZER_CONFIG_SHA256,
            },
        },
    }
    viol = subset_diff(tk, direct_want)
    if "AutoTokenizer" not in loader_text:
        viol.append("loader_AutoTokenizer")
    if "from_pretrained" not in loader_text:
        viol.append("loader_from_pretrained")
    if not all(nonempty(pv.get(name)) for name in pv_required):
        viol.append("package_versions")
    if not isinstance(files_list, list) or len(files) != len(ac.TOKENIZER_FILE_SPECS):
        viol.append("files_count")
    if not strict_eq(observed_files, expected_files):
        viol.append("files")
    if used_true_count != 1:
        viol.append("used_by_loader_true_count")
    if not (nonempty(decision) and "Instruct" in decision):
        viol.append("decision")
    finish("variant_tokenizer_provenance", {
        "fields": direct_want,
        "loader_contains": ["AutoTokenizer", "from_pretrained"],
        "package_versions_keys": {n: "nonempty str" for n in pv_required},
        "files": expected_files, "used_by_loader_true_count": 1,
        "decision": "nonempty string mentioning Instruct",
    }, viol, extra={"files_observed": observed_files, "used_by_loader_true_count_observed": used_true_count})

    # 17 variant_enumeration
    enum = d(vc.get("enumeration"))
    cross = d(enum.get("tokenizer_json_crosscheck"))
    want17 = {
        "ids_enumerated": ac.EXPECTED_IDS_ENUMERATED, "tokenizer_len": ac.EXPECTED_TOKENIZER_LEN,
        "vocab_size": ac.EXPECTED_VOCAB_SIZE, "id_min": ac.EXPECTED_ID_MIN,
        "id_max": ac.EXPECTED_ID_MAX, "id_range_contiguous": True,
        "get_vocab_entries": ac.EXPECTED_GET_VOCAB_ENTRIES,
        "special_ids_count": ac.EXPECTED_SPECIAL_IDS_COUNT,
        "special_ids_min": ac.EXPECTED_SPECIAL_IDS_MIN,
        "special_ids_max": ac.EXPECTED_SPECIAL_IDS_MAX,
        "decode_error_ids": [], "decode_error_details": [],
        "decode_call": ac.DECODE_CALL_TEXT, "ids_source": ac.IDS_SOURCE_TEXT,
        "tokenizer_json_crosscheck": {
            "vocab_size": ac.EXPECTED_TOKENIZER_JSON_VOCAB_SIZE,
            "ids_enumerated": ac.EXPECTED_IDS_ENUMERATED,
            "decode_error_ids": [],
            "counts": ac.EXPECTED_CLASS_COUNTS,
            "class_token_ids_match_primary": True,
        },
    }
    viol = subset_diff(enum, want17)
    if not strict_eq(cross.get("counts"), ac.EXPECTED_CLASS_COUNTS):
        viol.append("crosscheck_counts_exact_keys")
    finish("variant_enumeration", {"fields": want17}, viol)

    # 18 canonical_probe
    members = l(vc.get("members"))
    class_ids = {"Yes": set(), "No": set()}
    for member in members:
        if isinstance(member, dict) and member.get("class") in class_ids \
                and is_int(member.get("token_id")):
            class_ids[member["class"]].add(member["token_id"])
    cp = d(enum.get("canonical_probe"))
    probe_rows = l(cp.get("probes"))
    expected_probes = [
        {"probe": probe, "token_ids": [CANONICAL_IDS[probe]], "decoded": [probe],
         "class": "Yes" if probe.strip().lower() == "yes" else "No",
         "found": True, "member_token_id": CANONICAL_IDS[probe]}
        for probe in ac.CANONICAL_PROBES
    ]
    viol = subset_diff(cp, {
        "method": ac.CANONICAL_PROBE_METHOD_TEXT, "probes": expected_probes,
        "missing": [], "all_canonical_probes_found": True,
    })
    for i, item in enumerate(probe_rows):
        if not isinstance(item, dict):
            viol.append(f"probe {i}: not_an_object")
            continue
        mid, cls = item.get("member_token_id"), item.get("class")
        if cls in class_ids and is_int(mid) and mid not in class_ids[cls]:
            viol.append(f"probe {i}: member_token_id_not_in_class_members")
        elif cls not in class_ids or not is_int(mid):
            viol.append(f"probe {i}: member_token_id_or_class_invalid")
    finish("canonical_probe", {
        "method": ac.CANONICAL_PROBE_METHOD_TEXT,
        "probe_count": len(ac.CANONICAL_PROBES),
        "probes": expected_probes,
        "missing": [], "all_canonical_probes_found": True,
        "member_token_id_in_class_member_set": True,
    }, viol, extra={"probe_count_observed": len(probe_rows)})

    # 19 variant_counts_and_members
    counts_actual = vc.get("counts")
    viol = []
    token_ids: list = []
    decoded_forms_ok = True
    for i, member in enumerate(members):
        if not isinstance(member, dict):
            viol.append(f"member {i}: not_an_object")
            continue
        token_id, decoded = member.get("token_id"), member.get("decoded")
        normalized, cls = member.get("normalized"), member.get("class")
        if not is_int(token_id) or not 0 <= token_id <= ac.EXPECTED_ID_MAX:
            viol.append(f"member {i}: token_id_invalid")
        if not isinstance(decoded, str):
            viol.append(f"member {i}: decoded_not_str")
            decoded_forms_ok = False
        elif DECODED_FORM_RE.fullmatch(decoded) is None:
            viol.append(f"member {i}: decoded_not_allowed_case_form")
            decoded_forms_ok = False
        if not isinstance(normalized, str) or normalized not in ("yes", "no"):
            viol.append(f"member {i}: normalized_invalid")
        if not isinstance(cls, str) or cls not in ("Yes", "No"):
            viol.append(f"member {i}: class_invalid")
        if isinstance(decoded, str):
            if normalized != ac.normalize_token(decoded):
                viol.append(f"member {i}: normalized != normalize_token(decoded)")
            if cls != ac.classify_token(decoded):
                viol.append(f"member {i}: class != classify_token(decoded)")
        token_ids.append(token_id)
    all_ints = all(is_int(x) for x in token_ids)
    unique_ok = all_ints and len(set(token_ids)) == len(members)
    yes_ids, no_ids = set(), set()
    for member in members:
        if isinstance(member, dict) and is_int(member.get("token_id")) and member.get("class") in ("Yes", "No"):
            (yes_ids if member["class"] == "Yes" else no_ids).add(member["token_id"])
    disjoint_ok = all_ints and not (yes_ids & no_ids)
    sort_keys = [
        (0 if isinstance(m, dict) and m.get("class") == "Yes" else 1,
         m.get("token_id") if isinstance(m, dict) and is_int(m.get("token_id")) else -1)
        for m in members
    ]
    sorted_ok = sort_keys == sorted(sort_keys)
    class_counts = {
        "Yes": sum(1 for m in members if isinstance(m, dict) and m.get("class") == "Yes"),
        "No": sum(1 for m in members if isinstance(m, dict) and m.get("class") == "No"),
    }
    try:
        table_recomputed = ac.table_sha256(counts_actual, members)
    except Exception:
        table_recomputed = None
    stored_table = vc.get("table_sha256")
    if not strict_eq(counts_actual, ac.EXPECTED_CLASS_COUNTS):
        viol.append("counts")
    if len(members) != MEMBERS_N:
        viol.append("members_len")
    if class_counts != ac.EXPECTED_CLASS_COUNTS:
        viol.append("member_class_counts")
    if not decoded_forms_ok:
        viol.append("decoded_forms")
    if not unique_ok:
        viol.append("token_ids_unique")
    if not disjoint_ok:
        viol.append("classes_disjoint")
    if not sorted_ok:
        viol.append("members_sorted_class_then_token_id")
    if table_recomputed != ac.EXPECTED_TABLE_SHA256:
        viol.append("table_sha256_recomputed")
    if stored_table != ac.EXPECTED_TABLE_SHA256:
        viol.append("table_sha256_stored")
    if table_recomputed is None or table_recomputed != stored_table:
        viol.append("table_sha256_recomputed_equals_stored")
    if not strict_eq(vc.get("table_sha256_definition"), ac.TABLE_SHA256_DEFINITION):
        viol.append("table_sha256_definition")
    finish("variant_counts_and_members", {
        "counts": ac.EXPECTED_CLASS_COUNTS, "member_count": MEMBERS_N,
        "member_keys": ["token_id", "decoded", "normalized", "class"],
        "member_rules": ("token_id int 0..131071; decoded str allowed case form with optional leading "
                         "space; normalized in {yes,no} == ac.normalize_token(decoded); "
                         "class in {Yes,No} == ac.classify_token(decoded)"),
        "token_ids_unique": True, "classes_disjoint": True,
        "members_sorted": "class Yes before No then token_id ascending",
        "table_sha256": ac.EXPECTED_TABLE_SHA256,
        "table_sha256_definition": ac.TABLE_SHA256_DEFINITION,
    }, viol, extra={"member_class_counts_observed": class_counts,
                    "table_sha256_recomputed_observed": table_recomputed})

    # 20 mini_json
    mini_expected = ac.build_mini_payload(obj)
    mini_d = d(mini)
    mini_meta = d(mini_d.get("metadata"))
    mini_vc = d(mini_meta.get("variant_classes"))
    mini_examples = grouped_examples(mini)
    mini_datasets = l(mini_d.get("datasets"))
    viol = []
    if not strict_eq(mini, mini_expected):
        viol.append("mini_not_equal_full_with_first_3_examples_per_dataset")
    if len(mini_examples) != PREVIEW_N:
        viol.append("mini_len_examples")
    if not (isinstance(mini, dict) and "metadata" in mini and len(mini_datasets) == 1
            and isinstance(mini_datasets[0], dict) and "examples" in mini_datasets[0]):
        viol.append("mini_dataset_group_and_metadata_retained")
    if not isinstance(d(mini_d.get("metadata")).get("variant_classes"), dict):
        viol.append("mini_metadata_variant_classes_retained")
    if not strict_eq(mini_vc.get("counts"), ac.EXPECTED_CLASS_COUNTS):
        viol.append("mini_variant_counts")
    if not strict_eq(mini_vc.get("table_sha256"), ac.EXPECTED_TABLE_SHA256):
        viol.append("mini_variant_table_sha256")
    finish("mini_json", {
        "equals_full_with_first_3_examples_per_dataset": True, "len_examples": PREVIEW_N,
        "dataset_group_metadata_and_variant_classes_retained": True,
        "variant_counts": ac.EXPECTED_CLASS_COUNTS,
        "variant_table_sha256": ac.EXPECTED_TABLE_SHA256,
    }, viol, extra={"len_examples_observed": len(mini_examples)})

    # 21 preview_json
    preview_expected = ac.build_preview_payload(obj)
    preview_d = d(preview)
    preview_meta = d(preview_d.get("metadata"))
    preview_vc = d(preview_meta.get("variant_classes"))
    preview_examples = grouped_examples(preview)
    preview_datasets = l(preview_d.get("datasets"))
    viol = []
    if not strict_eq(preview, preview_expected):
        viol.append("preview_not_equal_truncate_preview_value_full_first3_per_dataset")
    if len(preview_examples) != PREVIEW_N:
        viol.append("preview_len_examples")
    if not (isinstance(preview, dict) and "metadata" in preview and len(preview_datasets) == 1
            and isinstance(preview_datasets[0], dict) and "examples" in preview_datasets[0]):
        viol.append("preview_dataset_group_and_metadata_retained")
    if not isinstance(preview_meta.get("variant_classes"), dict):
        viol.append("preview_metadata_variant_classes_retained")
    if not strict_eq(preview_vc.get("counts"), ac.EXPECTED_CLASS_COUNTS):
        viol.append("preview_variant_counts")
    if not strict_eq(preview_vc.get("table_sha256"), ac.EXPECTED_TABLE_SHA256):
        viol.append("preview_variant_table_sha256")
    any_truncated = any(
        isinstance(e, dict) and isinstance(e.get("input"), str)
        and len(e.get("input")) == PREVIEW_MAX and e.get("input").endswith("...")
        for e in preview_examples)
    if not any_truncated:
        viol.append("preview_no_example_input_truncated_len_203")
    max_len = max_string_len(preview)
    if max_len > PREVIEW_MAX:
        viol.append("preview_string_exceeds_203")
    finish("preview_json", {
        "equals_truncate_preview_value_of_first_3_per_dataset": True, "len_examples": PREVIEW_N,
        "dataset_group_metadata_and_variant_classes_retained": True,
        "variant_counts": ac.EXPECTED_CLASS_COUNTS,
        "variant_table_sha256": ac.EXPECTED_TABLE_SHA256,
        "at_least_one_example_input_truncated_len_203": True,
        "preview_strings_at_most_203_chars": True,
    }, viol, extra={"len_examples_observed": len(preview_examples),
                    "max_preview_string_length_observed": max_len})


# ---------------------------------------------------------------------------
# Optional live rechecks
# ---------------------------------------------------------------------------
def skip_live(name: str, reason: str, require_live: bool) -> None:
    warn(f"{name} skipped: {clean(reason)}")
    if require_live:
        record(name, {"resource_available": True}, {"resource_available": False},
               ok=False, detail=clean(reason)[:300])


def live_source_pool_check(pool_path: Path, rows: list, sel: dict,
                           require_live: bool) -> list | None:
    name = "live_source_pool_recheck"
    if not pool_path.exists():
        skip_live(name, f"pool file missing ({rel(pool_path)})", require_live)
        return None
    try:
        pool_obj, _ = load_json_file(pool_path)
    except Exception as exc:
        record(name, {"pool_file_loaded": True}, {"error": clip(str(exc), 300)},
               ok=False, detail=clean(str(exc))[:300])
        LIVE_CHECKS_RAN.append(name)
        return None

    viol: list = []
    pool = l(pool_obj)
    if not isinstance(pool_obj, list):
        viol.append("pool_not_list")
    if len(pool) != ac.ROWS_TOTAL:
        viol.append(f"pool_rows={len(pool)}")
    shape_bad = 0
    for i, row in enumerate(pool):
        if not isinstance(row, dict) or set(row) != set(ac.DATASET_FIELDS):
            shape_bad += 1
            if shape_bad <= 5:
                viol.append(f"pool row {i}: key set")
            continue
        if not nonempty(row.get("question")):
            viol.append(f"pool row {i}: question not nonempty str")
        if not nonempty(row.get("passage")):
            viol.append(f"pool row {i}: passage not nonempty str")
        if not is_bool(row.get("answer")):
            viol.append(f"pool row {i}: answer not bool")
    answer_yes = sum(1 for r in pool if isinstance(r, dict) and r.get("answer") is True)
    answer_no = sum(1 for r in pool if isinstance(r, dict) and r.get("answer") is False)
    if answer_yes != ac.GOLD_YES:
        viol.append(f"pool gold_yes={answer_yes}")
    if answer_no != ac.GOLD_NO:
        viol.append(f"pool gold_no={answer_no}")
    passage_lens = [len(r["passage"]) for r in pool
                    if isinstance(r, dict) and isinstance(r.get("passage"), str)]
    question_lens = [len(r["question"]) for r in pool
                     if isinstance(r, dict) and isinstance(r.get("question"), str)]
    passage_max = max(passage_lens) if len(passage_lens) == len(pool) and passage_lens else None
    question_max = max(question_lens) if len(question_lens) == len(pool) and question_lens else None
    if passage_max != ac.PASSAGE_MAX_CHARS:
        viol.append(f"pool passage_max_chars={passage_max}")
    if question_max != LIVE_QMAX:
        viol.append(f"pool question_max_chars={question_max}")
    pool_fp = None
    if shape_bad == 0 and len(pool) == ac.ROWS_TOTAL:
        try:
            pool_fp = ac.full_pool_fingerprint(pool)
        except Exception as exc:
            viol.append(f"pool fingerprint error: {clip(str(exc), 120)}")
    if pool_fp != ac.EXPECTED_FULL_POOL_FINGERPRINT_SHA256:
        viol.append(f"pool fingerprint={pool_fp}")

    matched = 0
    for rrow in rows:
        if not isinstance(rrow, dict):
            viol.append("artifact row not object")
            continue
        ri = rrow.get("metadata_row_index")
        if not (is_int(ri) and 0 <= ri < len(pool)):
            viol.append(f"artifact row row_index {ri} outside pool")
            continue
        prow = pool[ri]
        if not isinstance(prow, dict):
            viol.append(f"pool row {ri} not object")
            continue
        fields_match = (prow.get("question") == rrow.get("metadata_question")
                        and prow.get("passage") == rrow.get("metadata_passage")
                        and strict_eq(prow.get("answer"), rrow.get("metadata_gold_answer_bool")))
        if fields_match:
            matched += 1
        else:
            viol.append(f"pool row {ri} fields differ from artifact row")
    if matched != ac.N_ITEMS:
        viol.append(f"artifact rows matching pool={matched}")

    yes_ids = [i for i, r in enumerate(pool) if isinstance(r, dict) and r.get("answer") is True]
    no_ids = [i for i, r in enumerate(pool) if isinstance(r, dict) and r.get("answer") is False]
    selected_yes = sorted(yes_ids, key=lambda i: (ac.selection_hash(ac.SEED, i), i))[:ac.PER_STRATUM]
    selected_no = sorted(no_ids, key=lambda i: (ac.selection_hash(ac.SEED, i), i))[:ac.PER_STRATUM]
    expected_ids = [str(i) for i in sorted(selected_yes + selected_no)]
    expected_ranks = {i: pos for pos, i in enumerate(selected_yes)}
    expected_ranks.update({i: pos for pos, i in enumerate(selected_no)})
    expected_strata = {"Yes": [str(i) for i in sorted(selected_yes)],
                       "No": [str(i) for i in sorted(selected_no)]}
    if l(sel.get("item_ids")) != expected_ids:
        viol.append("selection.item_ids differ from pool-derived selection")
    artifact_item_ids = [r.get("metadata_item_id") if isinstance(r, dict) else None for r in rows]
    if artifact_item_ids != expected_ids:
        viol.append("artifact row item_ids differ from pool-derived selection")
    if not strict_eq(sel.get("selection_strata"), expected_strata):
        viol.append("selection.selection_strata differ from pool-derived strata")
    for rrow in rows:
        if not isinstance(rrow, dict):
            continue
        ri = rrow.get("metadata_row_index")
        if not is_int(ri):
            viol.append("artifact row row_index not int")
            continue
        expected_stratum = "Yes" if ri in selected_yes else ("No" if ri in selected_no else None)
        expected_hash = ac.selection_hash(ac.SEED, ri)
        if rrow.get("metadata_stratum") != expected_stratum:
            viol.append(f"artifact row {ri}: stratum != pool-derived stratum")
        if expected_stratum is None or \
                rrow.get("metadata_gold_answer_bool") is not (expected_stratum == "Yes"):
            viol.append(f"artifact row {ri}: gold_answer_bool vs pool stratum")
        if rrow.get("metadata_selection_rank") != expected_ranks.get(ri):
            viol.append(f"artifact row {ri}: selection_rank != pool-derived rank")
        if rrow.get("metadata_selection_hash") != expected_hash:
            viol.append(f"artifact row {ri}: selection_hash != recomputed")

    finish(name, {
        "pool_rows": ac.ROWS_TOTAL, "pool_row_keys": sorted(ac.DATASET_FIELDS),
        "gold_yes": ac.GOLD_YES, "gold_no": ac.GOLD_NO,
        "passage_max_chars": ac.PASSAGE_MAX_CHARS, "question_max_chars": LIVE_QMAX,
        "full_pool_fingerprint_sha256": ac.EXPECTED_FULL_POOL_FINGERPRINT_SHA256,
        "artifact_rows_fields_match_pool": ac.N_ITEMS,
        "selection_rule": "yes/no strata sorted by (ac.selection_hash(ac.SEED,i), i) first 15 each; "
                          "ids, ranks, hashes, strata exactly equal artifact rows",
    }, viol, extra={
        "pool_rows_observed": len(pool), "gold_yes_observed": answer_yes,
        "gold_no_observed": answer_no, "passage_max_chars_observed": passage_max,
        "question_max_chars_observed": question_max,
        "full_pool_fingerprint_sha256_observed": pool_fp,
        "artifact_rows_fields_match_observed": matched,
    })
    LIVE_CHECKS_RAN.append(name)
    return pool if shape_bad == 0 else None


def live_parquet_check(hf_cache: Path, rows: list, meta: dict, pool_rows: list | None,
                       require_live: bool) -> None:
    name = "live_pinned_parquet_recheck"
    if not hf_cache.exists():
        skip_live(name, f"hf cache dir missing ({rel(hf_cache)})", require_live)
        return
    try:
        from huggingface_hub import hf_hub_download
    except Exception as exc:
        skip_live(name, f"huggingface_hub unavailable: {exc}", require_live)
        return
    kwargs = dict(repo_id=ac.DATASET_REPO, repo_type="dataset", filename=ac.PARQUET_PATH,
                  revision=ac.DATASET_REVISION, cache_dir=str(hf_cache))
    try:
        path = hf_hub_download(**kwargs)
    except Exception:
        try:
            path = hf_hub_download(local_files_only=True, **kwargs)
        except Exception as exc:
            skip_live(name, f"hf_hub_download unavailable/offline: {exc}", require_live)
            return
    try:
        import pyarrow.parquet as pq
    except Exception as exc:
        skip_live(name, f"pyarrow unavailable: {exc}", require_live)
        return

    viol: list = []
    par_hash = ac.sha256_file(path)
    par_size = Path(path).stat().st_size
    try:
        table = pq.read_table(path)
        columns = sorted(table.column_names)
        table_rows = table.to_pylist()
    except Exception as exc:
        record(name, {"sha256": ac.PARQUET_SHA256, "size_bytes": ac.PARQUET_SIZE_BYTES,
                      "rows": ac.ROWS_TOTAL}, {"error": clip(str(exc), 300)},
               ok=False, detail=clean(str(exc))[:300])
        LIVE_CHECKS_RAN.append(name)
        return
    par_fp = None
    if columns == sorted(ac.DATASET_FIELDS) and table_rows:
        try:
            par_fp = ac.full_pool_fingerprint(table_rows)
        except Exception as exc:
            viol.append(f"parquet fingerprint error: {clip(str(exc), 120)}")
    if par_hash != ac.PARQUET_SHA256:
        viol.append(f"parquet sha256={par_hash}")
    if par_size != ac.PARQUET_SIZE_BYTES:
        viol.append(f"parquet size_bytes={par_size}")
    if columns != sorted(ac.DATASET_FIELDS):
        viol.append(f"parquet columns={columns}")
    if len(table_rows) != ac.ROWS_TOTAL:
        viol.append(f"parquet rows={len(table_rows)}")
    if par_fp != ac.EXPECTED_FULL_POOL_FINGERPRINT_SHA256:
        viol.append(f"parquet fingerprint={par_fp}")
    src = d(meta.get("source"))
    if not strict_eq(src.get("full_pool_fingerprint_sha256"), par_fp):
        viol.append("parquet fingerprint != metadata.source.full_pool_fingerprint_sha256")

    matched = 0
    for rrow in rows:
        if not isinstance(rrow, dict):
            viol.append("artifact row not object")
            continue
        ri = rrow.get("metadata_row_index")
        if not (is_int(ri) and 0 <= ri < len(table_rows)):
            viol.append(f"artifact row row_index {ri} outside parquet rows")
            continue
        prow = d(table_rows[ri])
        fields_match = (prow.get("question") == rrow.get("metadata_question")
                        and prow.get("passage") == rrow.get("metadata_passage")
                        and strict_eq(prow.get("answer"), rrow.get("metadata_gold_answer_bool")))
        if fields_match:
            matched += 1
        else:
            viol.append(f"parquet row {ri} fields differ from artifact row")
    if matched != ac.N_ITEMS:
        viol.append(f"artifact rows matching parquet={matched}")

    pool_match = None
    if pool_rows is not None:
        pool_match = pool_rows == table_rows
        if not pool_match:
            viol.append("parquet rows differ from pool-file rows")
    finish(name, {
        "sha256": ac.PARQUET_SHA256, "size_bytes": ac.PARQUET_SIZE_BYTES,
        "columns": sorted(ac.DATASET_FIELDS), "rows": ac.ROWS_TOTAL,
        "full_pool_fingerprint_sha256": ac.EXPECTED_FULL_POOL_FINGERPRINT_SHA256,
        "matches_source_metadata_and_artifact_rows": True,
        "matches_pool_file_rows": True if pool_rows is not None else "pool unavailable",
    }, viol, extra={
        "sha256_observed": par_hash, "size_bytes_observed": par_size,
        "rows_observed": len(table_rows), "columns_observed": columns,
        "full_pool_fingerprint_sha256_observed": par_fp,
        "artifact_rows_fields_match_observed": matched,
        "matches_pool_file_rows_observed": pool_match,
    })
    LIVE_CHECKS_RAN.append(name)


def live_tokenizer_check(hf_cache: Path, artifact_members: list, stored_table_sha,
                         require_live: bool) -> None:
    name = "live_tokenizer_reexamination"
    if not hf_cache.exists():
        skip_live(name, f"hf cache dir missing ({rel(hf_cache)})", require_live)
        return
    try:
        from transformers import AutoTokenizer
    except Exception as exc:
        skip_live(name, f"transformers unavailable: {exc}", require_live)
        return
    try:
        tokenizer = AutoTokenizer.from_pretrained(
            ac.TOKENIZER_REPO, revision=ac.TOKENIZER_REVISION, use_fast=True,
            trust_remote_code=False, cache_dir=str(hf_cache))
    except Exception as exc:
        skip_live(name, f"tokenizer load unavailable (cache/network): {exc}", require_live)
        return

    try:
        vocab_size = getattr(tokenizer, "vocab_size", None)
        tokenizer_len = len(tokenizer)
        special_ids = list(tokenizer.all_special_ids)
        ids_union = sorted(set(tokenizer.get_vocab().values()) | set(range(tokenizer_len))
                           | set(special_ids))
        decode_error_ids: list = []
        live_members: list = []
        for token_id in ids_union:
            try:
                decoded = tokenizer.decode([token_id], skip_special_tokens=False,
                                          clean_up_tokenization_spaces=False)
            except Exception:
                decode_error_ids.append(token_id)
                continue
            cls = ac.classify_token(decoded)
            if cls is not None:
                live_members.append({"token_id": token_id, "decoded": decoded,
                                     "normalized": ac.normalize_token(decoded), "class": cls})
        live_sorted = sorted(live_members,
                             key=lambda m: (0 if m["class"] == "Yes" else 1, m["token_id"]))
        live_tuples = [(m["token_id"], m["decoded"], m["normalized"], m["class"]) for m in live_sorted]
        artifact_tuples = [(m.get("token_id"), m.get("decoded"), m.get("normalized"), m.get("class"))
                           for m in artifact_members if isinstance(m, dict)]
        members_equal = live_tuples == artifact_tuples and len(artifact_tuples) == len(artifact_members)
        counts = {"Yes": sum(1 for m in live_sorted if m["class"] == "Yes"),
                  "No": sum(1 for m in live_sorted if m["class"] == "No")}
        table_recomputed = ac.table_sha256(counts, live_sorted)
        live_class_ids = {"Yes": {m["token_id"] for m in live_sorted if m["class"] == "Yes"},
                          "No": {m["token_id"] for m in live_sorted if m["class"] == "No"}}
        probe_ids: dict = {}
        probes_ok = True
        for probe in ac.CANONICAL_PROBES:
            try:
                encoded_ids = list(tokenizer.encode(probe, add_special_tokens=False))
            except Exception:
                probe_ids[probe] = None
                probes_ok = False
                continue
            probe_ids[probe] = encoded_ids
            expected_class = "Yes" if probe.strip().lower() == "yes" else "No"
            if len(encoded_ids) != 1 or encoded_ids[0] != CANONICAL_IDS[probe]:
                probes_ok = False
                continue
            try:
                single_decoded = tokenizer.decode([encoded_ids[0]], skip_special_tokens=False,
                                                  clean_up_tokenization_spaces=False)
            except Exception:
                single_decoded = None
            if single_decoded != probe or encoded_ids[0] not in live_class_ids[expected_class]:
                probes_ok = False
    except Exception as exc:
        record(name, {"vocab_size": ac.EXPECTED_VOCAB_SIZE, "ids_enumerated": ac.EXPECTED_IDS_ENUMERATED},
               {"error": clip(str(exc), 300)}, ok=False, detail=clean(str(exc))[:300])
        LIVE_CHECKS_RAN.append(name)
        return

    viol: list = []
    if vocab_size != ac.EXPECTED_VOCAB_SIZE:
        viol.append(f"vocab_size={vocab_size}")
    if tokenizer_len != ac.EXPECTED_TOKENIZER_LEN:
        viol.append(f"tokenizer_len={tokenizer_len}")
    if len(special_ids) != ac.EXPECTED_SPECIAL_IDS_COUNT:
        viol.append(f"special_ids_count={len(special_ids)}")
    if ids_union != list(range(ac.EXPECTED_ID_MIN, ac.EXPECTED_ID_MAX + 1)):
        viol.append(f"ids_union len={len(ids_union)} or range mismatch")
    if decode_error_ids:
        viol.append(f"decode_error_ids={decode_error_ids[:20]}")
    if not members_equal:
        viol.append("live members differ from artifact members")
    if len(live_sorted) != MEMBERS_N:
        viol.append(f"live member_count={len(live_sorted)}")
    if counts != ac.EXPECTED_CLASS_COUNTS:
        viol.append(f"live counts={counts}")
    if table_recomputed != ac.EXPECTED_TABLE_SHA256:
        viol.append(f"recomputed table_sha256={table_recomputed}")
    if table_recomputed != stored_table_sha:
        viol.append("recomputed table_sha256 != stored artifact table_sha256")
    expected_probe_ids = {p: [CANONICAL_IDS[p]] for p in ac.CANONICAL_PROBES}
    if probe_ids != expected_probe_ids:
        viol.append(f"live canonical probe ids={probe_ids}")
    if not probes_ok:
        viol.append("live canonical probe decoded/membership check failed")

    finish(name, {
        "vocab_size": ac.EXPECTED_VOCAB_SIZE, "tokenizer_len": ac.EXPECTED_TOKENIZER_LEN,
        "special_ids_count": ac.EXPECTED_SPECIAL_IDS_COUNT,
        "ids_enumerated": ac.EXPECTED_IDS_ENUMERATED,
        "ids_union_equals_0_to_131071": True, "decode_error_ids": [],
        "members_equal_artifact": True, "member_count": MEMBERS_N,
        "counts": ac.EXPECTED_CLASS_COUNTS, "table_sha256": ac.EXPECTED_TABLE_SHA256,
        "table_sha256_equals_stored": True,
        "canonical_probe_ids": expected_probe_ids,
        "canonical_probes_decoded_and_membership_ok": True,
    }, viol, extra={
        "vocab_size_observed": vocab_size, "tokenizer_len_observed": tokenizer_len,
        "special_ids_count_observed": len(special_ids),
        "ids_enumerated_observed": len(ids_union),
        "decode_error_ids_sample": decode_error_ids[:20],
        "members_equal_artifact_observed": members_equal,
        "member_count_observed": len(live_sorted), "counts_observed": counts,
        "table_sha256_recomputed_observed": table_recomputed,
        "canonical_probe_ids_observed": probe_ids,
        "canonical_probes_ok_observed": probes_ok,
    })
    LIVE_CHECKS_RAN.append(name)


def live_card_check(require_live: bool) -> None:
    name = "live_provenance_card_hash"
    card_path = BASE_DIR / "provenance/boolq_card_at_revision.md"
    if not card_path.exists():
        skip_live(name, f"card copy missing ({rel(card_path)})", require_live)
        return
    card_sha = ac.sha256_file(card_path)
    card_size = card_path.stat().st_size
    viol = []
    if card_sha != ac.DATASET_CARD_SHA256:
        viol.append(f"card sha256={card_sha}")
    if card_size != ac.DATASET_CARD_SIZE_BYTES:
        viol.append(f"card size_bytes={card_size}")
    finish(name, {"sha256": ac.DATASET_CARD_SHA256, "size_bytes": ac.DATASET_CARD_SIZE_BYTES},
           viol, extra={"sha256_observed": card_sha, "size_bytes_observed": card_size})
    LIVE_CHECKS_RAN.append(name)


def setup_logging() -> Path:
    log_dir = BASE_DIR / "scratch/logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "validate.log"
    logger.remove()
    logger.add(sys.stdout, level="INFO", format="{message}")
    logger.add(str(log_path), level="INFO", format="{message}", mode="w", encoding="utf-8")
    return log_path


def json_sanitize(value: object) -> object:
    """Copy JSON-like report data, removing absolute path literals from strings."""
    if isinstance(value, str):
        return clean(value)
    if isinstance(value, dict):
        return {k: json_sanitize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_sanitize(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return [json_sanitize(v) for v in sorted(value)]
    return value


def build_report(full: object, mini: object, preview: object, outputs: dict,
                 status: str, pass_flag: bool, checks: list, warnings: list,
                 failures: list) -> dict:
    obj = d(full)
    rows = grouped_examples(obj)
    meta = d(obj.get("metadata"))
    vc = nested_variant_classes(obj)
    source = d(meta.get("source"))
    tokenizer = d(vc.get("tokenizer"))

    strata = {"Yes": 0, "No": 0}
    for row in rows:
        if isinstance(row, dict) and row.get("metadata_stratum") in strata:
            strata[row["metadata_stratum"]] += 1

    prompt_bytes = []
    for row in rows:
        if isinstance(row, dict) and is_int(row.get("metadata_prompt_bytes_a")):
            prompt_bytes.append(row["metadata_prompt_bytes_a"])
    prompt_meta = d(meta.get("prompt"))
    max_prompt_bytes = max(prompt_bytes) if prompt_bytes else prompt_meta.get("max_prompt_bytes")

    variant_counts = vc.get("counts") if isinstance(vc.get("counts"), dict) else {}
    summary = {
        "examples": len(rows),
        "strata": strata,
        "max_prompt_bytes": max_prompt_bytes,
        "variant_counts": variant_counts,
        "table_sha256": vc.get("table_sha256"),
        "full_pool_fingerprint_sha256": source.get("full_pool_fingerprint_sha256"),
        "tokenizer_revision": tokenizer.get("revision"),
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if isinstance(c, dict) and c.get("pass") is True),
    }
    return {
        "artifact_id": ac.ARTIFACT_ID,
        "artifact_type": ac.ARTIFACT_TYPE,
        "validation_status": status,
        "generated_at_utc": ac.iso_utc_now(),
        "validator": {"script": "validate_dataset.py"},
        "overall_pass": bool(pass_flag),
        "checks": checks,
        "warnings": warnings,
        "failure_details": failures,
        "outputs": outputs,
        "summary": summary,
    }


def report_absolute_hits(report_text: str, base_dir: Path) -> list:
    hits = []
    if "/work/" in report_text:
        hits.append("server-root-prefix")
    if str(base_dir) in report_text:
        hits.append("workspace-base-dir")
    return hits


def write_json(path: Path, obj: object) -> str:
    text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Validate dataset_iter2_dir2_1 artifacts")
    parser.add_argument("--full", default="full_data_out.json")
    parser.add_argument("--mini", default="mini_data_out.json")
    parser.add_argument("--preview", default="preview_data_out.json")
    parser.add_argument("--report", default="validation_report.json")
    parser.add_argument("--pool-file", default=ac.DEFAULT_POOL_FILE_REL_PATH)
    parser.add_argument("--hf-cache-dir", default="scratch/hf/hub")
    parser.add_argument("--require-live", action="store_true", default=False)
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    setup_logging()
    full_path = resolve(args.full)
    mini_path = resolve(args.mini)
    preview_path = resolve(args.preview)
    report_path = resolve(args.report)
    pool_path = resolve(args.pool_file)
    hf_cache = resolve(args.hf_cache_dir)

    try:
        report_rel = ac.relative_posix_lexical(report_path, BASE_DIR)
    except ValueError as exc:
        logger.error("{}", "validation report path must stay inside workspace: " + ac.sanitize_text(str(exc), BASE_DIR))
        return 2

    try:
        full, full_text = load_json_file(full_path)
    except Exception as exc:
        full, full_text = None, ""
        logger.error("cannot read full artifact {}: {}", rel(full_path), clean(str(exc)))
    try:
        mini, mini_text = load_json_file(mini_path)
    except Exception as exc:
        mini, mini_text = None, ""
        logger.error("cannot read mini artifact {}: {}", rel(mini_path), clean(str(exc)))
    try:
        preview, preview_text = load_json_file(preview_path)
    except Exception as exc:
        preview, preview_text = None, ""
        logger.error("cannot read preview artifact {}: {}", rel(preview_path), clean(str(exc)))

    raw_texts = {rel(full_path): full_text, rel(mini_path): mini_text,
                 rel(preview_path): preview_text}
    # Keep default report labels stable even when custom input paths are passed.
    raw_texts_for_check = {}
    for label, path_obj, text in (
        ("full_data_out.json", full_path, full_text),
        ("mini_data_out.json", mini_path, mini_text),
        ("preview_data_out.json", preview_path, preview_text),
    ):
        raw_texts_for_check[label] = text
    # run_internal_checks' no_absolute_paths check expects default labels; pass
    # the lexical input names so custom paths remain relative and safe.
    raw_texts = raw_texts_for_check

    run_internal_checks(full, mini, preview, raw_texts)

    obj = d(full)
    rows = grouped_examples(obj)
    meta = d(obj.get("metadata"))
    sel = d(meta.get("selection"))
    vc = nested_variant_classes(obj)
    members = l(vc.get("members"))
    stored_table_sha = vc.get("table_sha256")

    live_checks = {
        "live_source_pool_recheck", "live_pinned_parquet_recheck",
        "live_tokenizer_reexamination", "live_provenance_card_hash",
    }
    pool_rows = live_source_pool_check(pool_path, rows, sel, args.require_live)
    live_parquet_check(hf_cache, rows, meta, pool_rows, args.require_live)
    live_tokenizer_check(hf_cache, members, stored_table_sha, args.require_live)
    live_card_check(args.require_live)

    if args.require_live:
        for name in sorted(live_checks):
            if name not in LIVE_CHECKS_RAN:
                # Missing resources under --require-live are already recorded by
                # skip_live; this guard protects against an unexpected skip path.
                if not any(c.get("name") == name for c in CHECKS):
                    record(name, {"resource_available": True},
                           {"resource_available": False}, ok=False,
                           detail="live resource unavailable under --require-live")

    outputs = {}
    for label, p in (("full_data_out.json", full_path),
                     ("mini_data_out.json", mini_path),
                     ("preview_data_out.json", preview_path)):
        try:
            outputs[label] = {"sha256": ac.sha256_file(p), "size_bytes": p.stat().st_size}
        except Exception as exc:
            outputs[label] = {"sha256": None, "size_bytes": None}

    pass_flag = bool(CHECKS) and all(isinstance(c, dict) and c.get("pass") is True for c in CHECKS)
    status = "ok" if pass_flag else "failed"

    prelim = build_report(full, mini, preview, outputs, status, pass_flag,
                          CHECKS, WARNINGS, FAILURE_DETAILS)
    prelim = json_sanitize(prelim)
    prelim_text = json.dumps(prelim, ensure_ascii=False, indent=2) + "\n"
    hits = report_absolute_hits(prelim_text, BASE_DIR)
    viol = [{"hit": h} for h in hits]
    finish(
        "report_no_absolute_paths",
        {"report_text": "no server-root path prefix or absolute workspace base directory literal",
         "hit_categories": []},
        viol,
        extra={"report_bytes_scanned": len(prelim_text.encode("utf-8"))},
    )

    pass_flag = bool(CHECKS) and all(isinstance(c, dict) and c.get("pass") is True for c in CHECKS)
    status = "ok" if pass_flag else "failed"
    report = build_report(full, mini, preview, outputs, status, pass_flag,
                          CHECKS, WARNINGS, FAILURE_DETAILS)
    report = json_sanitize(report)
    report_text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    write_json(report_path, report)

    if not pass_flag:
        failed = [c["name"] for c in CHECKS if not (isinstance(c, dict) and c.get("pass") is True)]
        failure = {
            "artifact_id": ac.ARTIFACT_ID,
            "artifact_type": ac.ARTIFACT_TYPE,
            "build_status": ac.BUILD_STATUS_FAILED,
            "stage": "validation",
            "error": clean("validation failed: " + ", ".join(failed))[:400],
            "failed_checks": failed,
            "generated_at_utc": ac.iso_utc_now(),
        }
        failure = json_sanitize(failure)
        write_json(BASE_DIR / "failure_report.json", failure)
        logger.info("validation FAILED: {}/{} checks passed; failed: {}; report={}",
                    sum(1 for c in CHECKS if c.get("pass") is True), len(CHECKS),
                    ", ".join(failed), report_rel)
        return 1

    stale = BASE_DIR / "failure_report.json"
    if stale.exists():
        stale.unlink()

    loaded = json.loads(report_text)
    if not strict_eq(loaded, report):
        raise RuntimeError("validation report JSON round-trip mismatch")
    logger.info("validation PASS: {}/{} checks passed; warnings={}; live_checks_ran={}; report={}",
                sum(1 for c in CHECKS if c.get("pass") is True), len(CHECKS),
                len(WARNINGS), len(LIVE_CHECKS_RAN), report_rel)
    logger.info("report sha256={} size_bytes={}",
                ac.sha256_file(report_path), report_path.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
