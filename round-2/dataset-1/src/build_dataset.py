#!/usr/bin/env python3
"""build_dataset.py

Builds the pinned BoolQ validation dataset artifact for
artifact_id "dataset_iter2_dir2_1":

  * full_data_out.json  (exp_sel_data_out shape: top-level metadata + one dataset
    group named google/boolq holding the 30 examples; metadata carries the
    tokenizer-derived variant class table and fold_k)
  * provenance/boolq_card_at_revision.md (byte-exact pinned HF dataset card copy)

No model / OpenRouter calls, no .safetensors downloads, no network cost.
All hard checks are performed in memory before full_data_out.json is written;
on failure a failure_report.json is written and the process exits with code 1.

Run from anywhere; defaults are anchored to this script's directory (workspace root).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from loguru import logger

import artifact_common as ac

BASE_DIR = Path(__file__).resolve().parent

# Default paths (absolute internally; every deliverable path is written relative).
DEFAULT_POOL_FILE = BASE_DIR / ac.DEFAULT_POOL_FILE_REL_PATH
DEFAULT_HF_CACHE_DIR = BASE_DIR / "scratch" / "hf" / "hub"
DEFAULT_OUT_DIR = BASE_DIR
DEFAULT_LOG_FILE = BASE_DIR / "scratch" / "logs" / "build.log"

OUT_FILE_NAME = "full_data_out.json"
FAILURE_FILE_NAME = "failure_report.json"
PROVENANCE_REL_PATH = ac.DATASET_CARD_LOCAL_COPY


class BuildError(Exception):
    """Expected / hard-checked build failure with a stage label and details."""

    def __init__(self, message: str, stage: str = "unknown", details: Any = None):
        super().__init__(message)
        self.message = str(message)
        self.stage = str(stage)
        self.details = details if details is not None else {}


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
def setup_logging(log_file: Path) -> None:
    """Loguru: stdout INFO sink + file sink (truncate log file)."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger.remove()
    logger.add(
        sys.stdout,
        level="INFO",
        colorize=False,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level:<8} | {message}",
    )
    logger.add(
        str(log_file),
        level="INFO",
        mode="w",
        encoding="utf-8",
        colorize=False,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level:<8} | {message}",
        enqueue=False,
    )


logger = logger.bind()


# ---------------------------------------------------------------------------
# Path / sanitization helpers
# ---------------------------------------------------------------------------
def ensure_inside_base(path: Path, base_dir: Path, what: str) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(base_dir.resolve())
    except ValueError as exc:
        raise BuildError(
            f"{what} must resolve inside the workspace directory",
            stage="paths",
            details={"resolved_path": str(resolved)},
        ) from exc
    return resolved


def sanitize_value(value: Any, base_dir: Path) -> Any:
    """Recursively replace absolute workspace paths in diagnostics."""
    if isinstance(value, str):
        s = value.replace(str(base_dir) + "/", "")
        s = s.replace(str(base_dir), ".")
        return s
    if isinstance(value, (list, tuple)):
        return [sanitize_value(item, base_dir) for item in value]
    if isinstance(value, dict):
        return {str(key): sanitize_value(item, base_dir) for key, item in value.items()}
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return sanitize_value(str(value), base_dir)


def _enumish_version(__object: Any) -> str:
    """Return a stable string for mistral_common tokenizer version enums."""
    raw = getattr(__object, "version", None)
    if raw is None:
        raw = getattr(__object, "_version", None)
    if raw is None:
        return "unknown"
    value = getattr(raw, "value", raw)
    return str(value)


# ---------------------------------------------------------------------------
# CLI arguments
# ---------------------------------------------------------------------------
def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build pinned BoolQ validation dataset artifact "
            f"({ac.ARTIFACT_ID}) without model calls."
        )
    )
    parser.add_argument(
        "--pool-file",
        default=str(DEFAULT_POOL_FILE),
        help=(
            "skill-download JSON for google/boolq default validation "
            f"(default: scratch/datasets/full_google_boolq_default_validation.json)"
        ),
    )
    parser.add_argument("--dataset-repo", default=ac.DATASET_REPO)
    parser.add_argument("--dataset-revision", default=ac.DATASET_REVISION)
    parser.add_argument("--dataset-config", default=ac.DATASET_CONFIG)
    parser.add_argument("--dataset-split", default=ac.DATASET_SPLIT)
    parser.add_argument("--tokenizer-repo", default=ac.TOKENIZER_REPO)
    parser.add_argument("--tokenizer-revision", default=ac.TOKENIZER_REVISION)
    parser.add_argument("--base-repo", default=ac.BASE_REPO)
    parser.add_argument("--base-revision", default=ac.BASE_REVISION)
    parser.add_argument(
        "--hf-cache-dir",
        default=str(DEFAULT_HF_CACHE_DIR),
        help="huggingface hub cache directory (default: scratch/hf/hub)",
    )
    parser.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT_DIR),
        help="output directory (default: workspace root)",
    )
    parser.add_argument("--seed", default=ac.SEED)
    parser.add_argument("--n", type=int, default=ac.N_ITEMS)
    parser.add_argument("--per-stratum", type=int, default=ac.PER_STRATUM)
    parser.add_argument(
        "--skip-hub-api-check",
        action="store_true",
        default=False,
        help="skip HfApi dataset_info/model_info verification calls",
    )
    return parser.parse_args(argv)


def assert_cli_matches_pinned(args: argparse.Namespace) -> None:
    """Refuse conflicting CLI overrides for pinned constants (explicit, never silent)."""
    checks = [
        ("dataset_repo", args.dataset_repo, ac.DATASET_REPO),
        ("dataset_revision", args.dataset_revision, ac.DATASET_REVISION),
        ("dataset_config", args.dataset_config, ac.DATASET_CONFIG),
        ("dataset_split", args.dataset_split, ac.DATASET_SPLIT),
        ("tokenizer_repo", args.tokenizer_repo, ac.TOKENIZER_REPO),
        ("tokenizer_revision", args.tokenizer_revision, ac.TOKENIZER_REVISION),
        ("base_repo", args.base_repo, ac.BASE_REPO),
        ("base_revision", args.base_revision, ac.BASE_REVISION),
        ("seed", args.seed, ac.SEED),
        ("n", args.n, ac.N_ITEMS),
        ("per_stratum", args.per_stratum, ac.PER_STRATUM),
    ]
    mismatches = {
        name: {"cli": str(value), "pinned": str(expected)}
        for name, value, expected in checks
        if str(value) != str(expected)
    }
    if mismatches:
        raise BuildError(
            "CLI argument conflicts with the verified pinned constant(s)",
            stage="cli_args",
            details={"mismatches": mismatches},
        )


# ---------------------------------------------------------------------------
# Failure report / output cleanup
# ---------------------------------------------------------------------------
def write_failure_report(
    out_dir: Path,
    base_dir: Path,
    stage: str,
    error: str,
    details: Any,
) -> Path:
    report = {
        "artifact_id": ac.ARTIFACT_ID,
        "artifact_type": ac.ARTIFACT_TYPE,
        "build_status": ac.BUILD_STATUS_FAILED,
        "stage": str(stage),
        "error": sanitize_value(str(error), base_dir),
        "details": sanitize_value(details, base_dir),
        "generated_at_utc": ac.iso_utc_now(),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / FAILURE_FILE_NAME
    path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return path


def remove_stale_outputs(out_dir: Path, remove_failure: bool = False) -> None:
    full_out = out_dir / OUT_FILE_NAME
    if full_out.exists():
        full_out.unlink()
    if remove_failure:
        failure = out_dir / FAILURE_FILE_NAME
        if failure.exists():
            failure.unlink()


# ---------------------------------------------------------------------------
# Source pool loading (pinned parquet + scratch skill-download JSON)
# ---------------------------------------------------------------------------
def canonicalize_rows(raw_rows: Any, source_label: str) -> tuple[list[dict[str, Any]], bool]:
    """Validate row dict keys/types in native order; convert int answers 0/1 to bool."""
    if not isinstance(raw_rows, list):
        raise BuildError(
            f"{source_label}: loaded rows must be a JSON list",
            stage="source_rows",
            details={"source": source_label, "type": type(raw_rows).__name__},
        )
    converted = False
    out: list[dict[str, Any]] = []
    required = {"question", "answer", "passage"}
    for idx, row in enumerate(raw_rows):
        if not isinstance(row, Mapping):
            raise BuildError(
                f"{source_label}: row {idx} is not a JSON object",
                stage="source_rows",
                details={"source": source_label, "row_index": idx, "type": type(row).__name__},
            )
        keys = set(row.keys())
        if keys != required:
            raise BuildError(
                f"{source_label}: row {idx} keys are not exactly question/answer/passage",
                stage="source_rows",
                details={
                    "source": source_label,
                    "row_index": idx,
                    "keys": sorted(str(k) for k in keys),
                    "missing": sorted(required - keys),
                    "extra": sorted(keys - required),
                },
            )
        question = row["question"]
        passage = row["passage"]
        answer = row["answer"]
        if not isinstance(question, str) or question == "":
            raise BuildError(
                f"{source_label}: row {idx} question must be a non-empty string",
                stage="source_rows",
                details={"source": source_label, "row_index": idx, "type": type(question).__name__},
            )
        if not isinstance(passage, str) or passage == "":
            raise BuildError(
                f"{source_label}: row {idx} passage must be a non-empty string",
                stage="source_rows",
                details={"source": source_label, "row_index": idx, "type": type(passage).__name__},
            )
        if isinstance(answer, bool):
            answer_bool = answer
        elif isinstance(answer, int) and answer in (0, 1):
            answer_bool = bool(answer)
            converted = True
        else:
            raise BuildError(
                f"{source_label}: row {idx} answer must be bool (or int 0/1 to convert)",
                stage="source_rows",
                details={
                    "source": source_label,
                    "row_index": idx,
                    "answer_repr": repr(answer)[:80],
                },
            )
        out.append({"question": question, "answer": answer_bool, "passage": passage})
    return out, converted


def sanitized_exception(exc: BaseException, base_dir: Path) -> str:
    return sanitize_value(f"{type(exc).__name__}: {exc}", base_dir)[:400]


def load_source_rows(
    args: argparse.Namespace,
    hf_cache_dir: Path,
    base_dir: Path,
) -> dict[str, Any]:
    """Stage 1: obtain pinned parquet rows + optional skill JSON cross-check + hard source checks."""
    from huggingface_hub import hf_hub_download  # lazy import after logging setup

    warnings: list[str] = []
    pinned_rows_canonical: list[dict[str, Any]] | None = None
    pinned_raw_rows: list[dict[str, Any]] | None = None
    pinned_path_str: str | None = None
    pinned_observed_size: int | None = None
    pinned_observed_sha: str | None = None
    pinned_converted = False
    pinned_failure: str | None = None
    pinned_record_error: Any = None

    try:
        parquet_local = hf_hub_download(
            repo_id=args.dataset_repo,
            repo_type="dataset",
            filename=ac.PARQUET_PATH,
            revision=args.dataset_revision,
            cache_dir=str(hf_cache_dir),
        )
        pinned_path_str = str(parquet_local)
        pinned_observed_size = os.path.getsize(pinned_local := Path(parquet_local))
        pinned_observed_sha = ac.sha256_file(pinned_local)
        logger.info(
            "Pinned parquet downloaded: path_in_repo={} revision={} size_bytes={} sha256={}",
            ac.PARQUET_PATH,
            args.dataset_revision,
            pinned_observed_size,
            pinned_observed_sha,
        )
        if pinned_observed_size != ac.PARQUET_SIZE_BYTES or pinned_observed_sha != ac.PARQUET_SHA256:
            raise BuildError(
                "Pinned parquet bytes do not match verified size/sha256 constants",
                stage="pinned_parquet_verify",
                details={
                    "path_in_repo": ac.PARQUET_PATH,
                    "revision": args.dataset_revision,
                    "expected_size_bytes": ac.PARQUET_SIZE_BYTES,
                    "observed_size_bytes": pinned_observed_size,
                    "expected_sha256": ac.PARQUET_SHA256,
                    "observed_sha256": pinned_observed_sha,
                },
            )
        import pyarrow.parquet as pq

        table = pq.read_table(pinned_local)
        pinned_raw_rows = table.to_pylist()
        logger.info(
            "Parquet read via pyarrow.parquet.read_table(...).to_pylist(): rows={}", len(pinned_raw_rows)
        )
        pinned_rows_canonical, pinned_converted = canonicalize_rows(pinned_raw_rows, "pinned_parquet")
    except BuildError:
        raise
    except Exception as exc:  # download/network failure => fallback to skill JSON
        pinned_failure = sanitized_exception(exc, base_dir)
        pinned_record_error = exc
        warnings.append(f"pinned_parquet_unavailable: {pinned_failure}")
        logger.warning(
            "Pinned parquet hf_hub_download unavailable; will fall back to skill-download JSON: {}",
            pinned_failure,
        )

    skill_path = Path(args.pool_file)
    skill_exists = skill_path.is_file()
    skill_info: dict[str, Any] | None = None
    skill_rows_canonical: list[dict[str, Any]] | None = None
    skill_converted = False
    skill_raw_rows: list[dict[str, Any]] | None = None

    if skill_exists:
        skill_exists_path = ensure_inside_base(skill_path, base_dir, "--pool-file")
        skill_rel = ac.relative_posix(skill_exists_path, base_dir)
        skill_sha = ac.sha256_file(skill_exists_path)
        skill_size = os.path.getsize(skill_exists_path)
        try:
            loaded = json.loads(skill_exists_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise BuildError(
                "Skill-download JSON cannot be parsed as UTF-8 JSON",
                stage="skill_download_load",
                details={"path": skill_rel, "error": sanitized_exception(exc, base_dir)},
            ) from exc
        skill_raw_rows = loaded if isinstance(loaded, list) else None
        skill_rows_canonical, skill_converted = canonicalize_rows(loaded, "skill_download")
        skill_info = {
            "path": skill_rel,
            "sha256": skill_sha,
            "size_bytes": skill_size,
            "row_count": len(loaded),
        }
        logger.info(
            "Skill-download JSON loaded: path={} sha256={} size_bytes={} row_count={}",
            skill_rel,
            skill_sha,
            skill_size,
            len(loaded),
        )
        if skill_sha != ac.EXPECTED_SKILL_DOWNLOAD_SHA256 or skill_size != ac.EXPECTED_SKILL_DOWNLOAD_SIZE_BYTES:
            warnings.append(
                "skill_download_file_differs_from_verified_constants: "
                f"observed sha256={skill_sha} size_bytes={skill_size}"
            )
            logger.warning(
                "Skill-download JSON differs from verified expected sha256/size: observed {} {}",
                skill_sha,
                skill_size,
            )
    else:
        logger.info("Skill-download JSON absent at {}; pinned parquet path only", args.pool_file)

    # Fallback rules: need at least one source; pinned mismatch already hard-failed.
    if pinned_rows_canonical is None and skill_rows_canonical is None:
        raise BuildError(
            "Neither pinned parquet nor skill-download JSON rows are available",
            stage="source_rows",
            details={
                "pool_file": ac.relative_posix(skill_path, base_dir) if skill_exists else str(args.pool_file),
                "pinned_parquet_unavailable_error": pinned_failure,
            },
        )

    # Cross-check skill JSON against pinned parquet if both are present.
    if pinned_rows_canonical is not None and skill_rows_canonical is not None:
        if len(pinned_rows_canonical) != len(skill_rows_canonical):
            raise BuildError(
                "Skill-download JSON row count differs from pinned parquet",
                stage="skill_download_crosscheck",
                details={
                    "pinned_rows": len(pinned_rows_canonical),
                    "skill_rows": len(skill_rows_canonical),
                },
            )
        mismatches: list[dict[str, Any]] = []
        for idx in range(len(pinned_rows_canonical)):
            p_row = pinned_rows_canonical[idx]
            s_row = skill_rows_canonical[idx]
            differing_fields = [
                name
                for name in ("question", "passage", "answer")
                if p_row[name] != s_row[name]
            ]
            if differing_fields:
                mismatches.append({"row_index": idx, "differing_fields": differing_fields})
                if len(mismatches) >= 5:
                    break
        if mismatches:
            raise BuildError(
                "Skill-download JSON rows differ from pinned parquet rows",
                stage="skill_download_crosscheck",
                details={"first_mismatches": mismatches},
            )
        pinned_fp = ac.full_pool_fingerprint(pinned_rows_canonical)
        skill_fp = ac.full_pool_fingerprint(skill_rows_canonical)
        if pinned_fp != skill_fp:
            raise BuildError(
                "Skill-download JSON fingerprint differs from pinned parquet fingerprint",
                stage="skill_download_crosscheck",
                details={"pinned_fingerprint": pinned_fp, "skill_fingerprint": skill_fp},
            )
        logger.info(
            "Skill-download JSON row-by-row cross-check against pinned parquet: identical "
            "(3270 rows; same question/passage strings and bool answers; fingerprints equal {}).",
            pinned_fp,
        )

    if pinned_rows_canonical is not None:
        rows = pinned_rows_canonical
        answer_converted = pinned_converted
        authoritative_source = "pinned_parquet"
        pinned_available = True
    else:
        rows = skill_rows_canonical
        answer_converted = skill_converted
        authoritative_source = "skill_download_json_fallback"
        pinned_available = False

    # ------------------------------------------------------------------
    # Hard source-pool checks (before selection)
    # ------------------------------------------------------------------
    stage = "source_pool_hard_checks"

    n_rows = len(rows)
    if n_rows != ac.ROWS_TOTAL:
        raise BuildError(
            "Source pool row count does not equal pinned rows_total",
            stage=stage,
            details={"expected": ac.ROWS_TOTAL, "observed": n_rows},
        )

    # keys/types already enforced by canonicalize_rows; re-assert every answer is bool.
    if any(not isinstance(r["answer"], bool) for r in rows):
        raise BuildError(
            "Source pool contains a non-boolean answer after canonicalization",
            stage=stage,
            details={"first_bad_row": next(i for i, r in enumerate(rows) if not isinstance(r["answer"], bool))},
        )
    if any(not isinstance(r["question"], str) or not r["question"] for r in rows):
        raise BuildError("Source pool contains empty/non-string question", stage=stage)
    if any(not isinstance(r["passage"], str) or not r["passage"] for r in rows):
        raise BuildError("Source pool contains empty/non-string passage", stage=stage)

    gold_yes_count = sum(1 for r in rows if r["answer"] is True)
    gold_no_count = sum(1 for r in rows if r["answer"] is False)
    if gold_yes_count != ac.GOLD_YES:
        raise BuildError(
            "Source pool gold Yes count mismatch",
            stage=stage,
            details={"expected": ac.GOLD_YES, "observed": gold_yes_count},
        )
    if gold_no_count != ac.GOLD_NO:
        raise BuildError(
            "Source pool gold No count mismatch",
            stage=stage,
            details={"expected": ac.GOLD_NO, "observed": gold_no_count},
        )
    if gold_yes_count + gold_no_count != n_rows:
        raise BuildError("Source pool answer values are not all bool", stage=stage)

    passage_lengths = [len(r["passage"]) for r in rows]
    question_lengths = [len(r["question"]) for r in rows]
    passage_max = max(passage_lengths)
    passage_min = min(passage_lengths)
    question_max = max(question_lengths)
    if passage_max != ac.PASSAGE_MAX_CHARS:
        raise BuildError(
            "Source pool passage max chars mismatch",
            stage=stage,
            details={"expected": ac.PASSAGE_MAX_CHARS, "observed": passage_max},
        )
    if passage_min != ac.PASSAGE_MIN_CHARS:
        logger.warning(
            "Source pool passage_min_chars observed {} differs from verified expected {} (optional check)",
            passage_min,
            ac.PASSAGE_MIN_CHARS,
        )

    fingerprint = ac.full_pool_fingerprint(rows)
    logger.info(
        "Source pool stats: rows_total={} gold_yes={} gold_no={} passage_max_chars={} "
        "passage_min_chars={} question_max_chars={} full_pool_fingerprint_sha256={}",
        n_rows,
        gold_yes_count,
        gold_no_count,
        passage_max,
        passage_min,
        question_max,
        fingerprint,
    )
    if fingerprint != ac.EXPECTED_FULL_POOL_FINGERPRINT_SHA256:
        raise BuildError(
            "Full-pool fingerprint does not match verified expected SHA-256",
            stage=stage,
            details={
                "expected": ac.EXPECTED_FULL_POOL_FINGERPRINT_SHA256,
                "observed": fingerprint,
            },
        )

    # row_index 0..3269 assigned in native validation order BEFORE any transformation;
    # rows list order is native validation order and is never re-ordered.

    if answer_converted:
        logger.warning("Source answer encoding converted from int 0/1 to bool")
    logger.info("Source answer encoding converted from int: {}", bool(answer_converted))

    state: dict[str, Any] = {
        "rows": rows,
        "row_count": n_rows,
        "gold_yes_count": gold_yes_count,
        "gold_no_count": gold_no_count,
        "passage_max_chars": passage_max,
        "passage_min_chars": passage_min,
        "question_max_chars": question_max,
        "full_pool_fingerprint_sha256": fingerprint,
        "answer_encoding_converted_from_int": bool(answer_converted),
        "authoritative_source": authoritative_source,
        "pinned_available": pinned_available,
        "pinned_path_abs": pinned_path_str,
        "pinned_observed_size_bytes": pinned_observed_size,
        "pinned_observed_sha256": pinned_observed_sha,
        "pinned_failure_error": pinned_failure,
        "skill_exists": skill_exists,
        "skill_info": skill_info,
        "skill_used": skill_rows_canonical is not None,
        "skill_crosschecked_against_pinned": (
            pinned_rows_canonical is not None and skill_rows_canonical is not None
        ),
        "skill_raw_rows_count": len(skill_raw_rows) if skill_raw_rows is not None else 0,
        "warnings": warnings,
    }
    return state


# ---------------------------------------------------------------------------
# Dataset card fetch, parse, and provenance copy
# ---------------------------------------------------------------------------
def fetch_dataset_card(
    args: argparse.Namespace,
    hf_cache_dir: Path,
    out_dir: Path,
    base_dir: Path,
) -> dict[str, Any]:
    """Download pinned README.md, verify bytes, parse license/citation, copy bytes."""
    from huggingface_hub import hf_hub_download

    try:
        card_local = hf_hub_download(
            repo_id=args.dataset_repo,
            repo_type="dataset",
            filename=ac.DATASET_CARD_PATH,
            revision=args.dataset_revision,
            cache_dir=str(hf_cache_dir),
        )
    except Exception as exc:
        raise BuildError(
            "Dataset card download failed",
            stage="dataset_card",
            details={
                "repo": args.dataset_repo,
                "revision": args.dataset_revision,
                "path_in_repo": ac.DATASET_CARD_PATH,
                "error": sanitized_exception(exc, base_dir),
            },
        ) from exc

    card_path = Path(card_local)
    card_size = os.path.getsize(card_path)
    card_sha = ac.sha256_file(card_path)
    logger.info(
        "Dataset card downloaded: path_in_repo={} revision={} size_bytes={} sha256={}",
        ac.DATASET_CARD_PATH,
        args.dataset_revision,
        card_size,
        card_sha,
    )
    if card_size != ac.DATASET_CARD_SIZE_BYTES or card_sha != ac.DATASET_CARD_SHA256:
        raise BuildError(
            "Dataset card bytes do not match verified size/sha256 constants",
            stage="dataset_card_verify",
            details={
                "path_in_repo": ac.DATASET_CARD_PATH,
                "revision": args.dataset_revision,
                "expected_size_bytes": ac.DATASET_CARD_SIZE_BYTES,
                "observed_size_bytes": card_size,
                "expected_sha256": ac.DATASET_CARD_SHA256,
                "observed_sha256": card_sha,
            },
        )

    try:
        card_bytes = card_path.read_bytes()
        card_text = card_bytes.decode("utf-8")
    except Exception as exc:
        raise BuildError(
            "Dataset card could not be read as UTF-8",
            stage="dataset_card_read",
            details={"error": sanitized_exception(exc, base_dir)},
        ) from exc

    try:
        parsed_license = ac.parse_card_license(card_text)
        license_statement, license_url = ac.parse_card_license_statement(card_text)
        citation = ac.parse_card_citation(card_text)
    except Exception as exc:
        raise BuildError(
            "Dataset card license/citation parsing failed",
            stage="dataset_card_parse",
            details={"error": sanitized_exception(exc, base_dir)},
        ) from exc

    if parsed_license != ac.EXPECTED_LICENSE:
        raise BuildError(
            "Dataset card YAML frontmatter license does not match expected cc-by-sa-3.0",
            stage="dataset_card_parse",
            details={"expected_license": ac.EXPECTED_LICENSE, "parsed_license": parsed_license},
        )
    if license_statement != ac.LICENSE_TEXT:
        raise BuildError(
            "Dataset card license statement text does not match verified exact sentence",
            stage="dataset_card_parse",
            details={
                "expected_license_text": ac.LICENSE_TEXT,
                "parsed_license_text": license_statement,
            },
        )
    if license_url != ac.LICENSE_URL:
        raise BuildError(
            "Dataset card license URL does not match verified expected URL",
            stage="dataset_card_parse",
            details={"expected_license_url": ac.LICENSE_URL, "parsed_license_url": license_url},
        )
    missing_required = [
        needle for needle in ac.CITATION_REQUIRED_SUBSTRINGS if needle not in citation
    ]
    if missing_required:
        raise BuildError(
            "Dataset card citation block is missing required substrings",
            stage="dataset_card_parse",
            details={"missing_required_substrings": missing_required, "citation": citation},
        )
    if citation != ac.EXPECTED_CITATION_BLOCK:
        raise BuildError(
            "Dataset card citation block does not match verified citation text",
            stage="dataset_card_parse",
            details={
                "expected_citation": ac.EXPECTED_CITATION_BLOCK,
                "parsed_citation": citation,
            },
        )

    logger.info(
        "Dataset card parsed: license={} license_url={} citation_has_clark2019boolq={} citation_has_NAACL={}",
        parsed_license,
        license_url,
        "clark2019boolq" in citation,
        "NAACL" in citation,
    )
    logger.info("Dataset card citation block: {!r}", citation)

    for needle, label in ((ac.PAPER_URL, "paper UR"), (ac.SOURCE_REPOSITORY_URL, "source repository URL")):
        if needle not in card_text:
            logger.warning("Dataset card does not contain expected {}: {}", label, needle)

    provenance_path = (out_dir / ac.DATASET_CARD_LOCAL_COPY).resolve()
    provenance_path.parent.mkdir(parents=True, exist_ok=True)
    provenance_path.write_bytes(card_bytes)
    copied_sha = ac.sha256_file(provenance_path)
    copied_size = os.path.getsize(provenance_path)
    if copied_sha != ac.DATASET_CARD_SHA256 or copied_size != ac.DATASET_CARD_SIZE_BYTES:
        raise BuildError(
            "Provenance copy bytes do not match verified card bytes",
            stage="dataset_card_copy",
            details={
                "expected_sha256": ac.DATASET_CARD_SHA256,
                "copied_sha256": copied_sha,
                "expected_size_bytes": ac.DATASET_CARD_SIZE_BYTES,
                "copied_size_bytes": copied_size,
            },
        )
    logger.info(
        "Provenance card copy written bytes-preserving: local_copy={} size_bytes={} sha256={}",
        ac.DATASET_CARD_LOCAL_COPY,
        copied_size,
        copied_sha,
    )

    return {
        "path_in_repo": ac.DATASET_CARD_PATH,
        "revision": args.dataset_revision,
        "sha256": card_sha,
        "size_bytes": card_size,
        "local_copy": ac.DATASET_CARD_LOCAL_COPY,
        "license": parsed_license,
        "license_url": license_url,
        "license_text": license_statement,
        "citation": citation,
        "card_text": card_text,
    }


# ---------------------------------------------------------------------------
# Optional Hub API verification
# ---------------------------------------------------------------------------
def _sibling_blob_map(info: Any) -> dict[str, dict[str, Any]]:
    """Map repo sibling filename -> blob metadata (works with files_metadata=True)."""
    result: dict[str, dict[str, Any]] = {}
    for sibling in getattr(info, "siblings", None) or []:
        filename = getattr(sibling, "rfilename", None)
        if not filename:
            continue
        lfs = getattr(sibling, "lfs", None)
        result[str(filename)] = {
            "blob_id": getattr(sibling, "blob_id", None),
            "size": getattr(sibling, "size", None),
            "lfs_sha256": getattr(lfs, "sha256", None) if lfs is not None else None,
        }
    return result


def hub_api_check(
    args: argparse.Namespace,
    skip: bool,
    base_dir: Path,
) -> dict[str, Any]:
    """Call HfApi.dataset_info/model_info for dataset + instruct + base; never hard-fail."""
    state: dict[str, Any] = {
        "verified": False,
        "skipped": bool(skip),
        "dataset_ok": False,
        "tokenizer_ok": False,
        "base_ok": False,
        "dataset_resolved_sha": None,
        "tokenizer_resolved_sha": None,
        "base_resolved_sha": None,
        "dataset_sha_matches_pinned": False,
        "tokenizer_sha_matches_pinned": False,
        "base_sha_matches_pinned": False,
        "instruct_blobs": {},
        "base_blobs": {},
        "errors": [],
        "warnings": [],
    }
    if skip:
        logger.info("Hub API check skipped (--skip-hub-api-check); hub_api_verified=false")
        state["warnings"].append("hub_api_check_skipped")
        return state

    try:
        from huggingface_hub import HfApi

        api = HfApi()
    except Exception as exc:
        msg = sanitized_exception(exc, base_dir)
        logger.warning("Hub API unavailable (HfApi import failed): {}", msg)
        state["errors"].append(msg)
        state["warnings"].append(f"hub_api_unavailable: {msg}")
        return state

    # dataset_info
    try:
        ds_info = api.dataset_info(
            repo_id=args.dataset_repo,
            revision=args.dataset_revision,
            files_metadata=True,
        )
        ds_sha = getattr(ds_info, "sha", None)
        state["dataset_ok"] = True
        state["dataset_resolved_sha"] = ds_sha
        state["dataset_sha_matches_pinned"] = (ds_sha == args.dataset_revision)
        logger.info(
            "HfApi.dataset_info({}, revision={}): resolved sha={} sha_matches_pinned={}",
            args.dataset_repo,
            args.dataset_revision,
            ds_sha,
            state["dataset_sha_matches_pinned"],
        )
    except Exception as exc:
        msg = sanitized_exception(exc, base_dir)
        logger.warning("HfApi.dataset_info failed: {}", msg)
        state["errors"].append(msg)
        state["warnings"].append(f"hub_api_dataset_info_failed: {msg}")

    # instruct model_info
    try:
        tok_info = api.model_info(
            args.tokenizer_repo,
            revision=args.tokenizer_revision,
            files_metadata=True,
        )
        tok_sha = getattr(tok_info, "sha", None)
        state["tokenizer_ok"] = True
        state["tokenizer_resolved_sha"] = tok_sha
        state["tokenizer_sha_matches_pinned"] = (tok_sha == args.tokenizer_revision)
        state["instruct_blobs"] = {
            key: _sibling_blob_map(tok_info).get(key, {})
            for key in ("tekken.json", "tokenizer.json", "tokenizer_config.json")
        }
        logger.info(
            "HfApi.model_info({}, revision={}): resolved sha={} sha_matches_pinned={}",
            args.tokenizer_repo,
            args.tokenizer_revision,
            tok_sha,
            state["tokenizer_sha_matches_pinned"],
        )
    except Exception as exc:
        msg = sanitized_exception(exc, base_dir)
        logger.warning("HfApi.model_info(Instruct) failed: {}", msg)
        state["errors"].append(msg)
        state["warnings"].append(f"hub_api_model_info_instruct_failed: {msg}")

    # base model_info
    try:
        base_info = api.model_info(
            args.base_repo,
            revision=args.base_revision,
            files_metadata=True,
        )
        base_sha = getattr(base_info, "sha", None)
        state["base_ok"] = True
        state["base_resolved_sha"] = base_sha
        state["base_sha_matches_pinned"] = (base_sha == args.base_revision)
        state["base_blobs"] = {
            key: _sibling_blob_map(base_info).get(key, {})
            for key in ("tekken.json", "tokenizer.json", "tokenizer_config.json")
        }
        logger.info(
            "HfApi.model_info({}, revision={}): resolved sha={} sha_matches_pinned={}",
            args.base_repo,
            args.base_revision,
            base_sha,
            state["base_sha_matches_pinned"],
        )
    except Exception as exc:
        msg = sanitized_exception(exc, base_dir)
        logger.warning("HfApi.model_info(Base) failed: {}", msg)
        state["errors"].append(msg)
        state["warnings"].append(f"hub_api_model_info_base_failed: {msg}")

    for label, matches in (
        ("dataset", state["dataset_sha_matches_pinned"]),
        ("instruct tokenizer", state["tokenizer_sha_matches_pinned"]),
        ("base tokenizer", state["base_sha_matches_pinned"]),
    ):
        if matches is False:
            state["warnings"].append(f"hub_api_sha_mismatch_{label.replace(' ', '_')}")

    state["verified"] = bool(
        state["dataset_ok"]
        and state["tokenizer_ok"]
        and state["base_ok"]
        and state["dataset_sha_matches_pinned"]
        and state["tokenizer_sha_matches_pinned"]
        and state["base_sha_matches_pinned"]
    )
    logger.info(
        "Hub API verification: hub_api_verified={} dataset_resolved_sha={} "
        "tokenizer_resolved_sha={} base_resolved_sha={}",
        state["verified"],
        state["dataset_resolved_sha"],
        state["tokenizer_resolved_sha"],
        state["base_resolved_sha"],
    )
    if not state["verified"]:
        logger.warning(
            "Hub API verification incomplete; continuing with pinned files verified by SHA-256 "
            "(warnings: {})",
            state["warnings"],
        )
    return state


# ---------------------------------------------------------------------------
# Tokenizer artifact downloads and Base repo comparison
# ---------------------------------------------------------------------------
def download_tokenizer_artifacts(
    args: argparse.Namespace,
    hf_cache_dir: Path,
    base_dir: Path,
    hub_state: Mapping[str, Any],
) -> dict[str, Any]:
    """Download the six Instruct tokenizer artifacts + Base files and verify hashes."""
    from huggingface_hub import hf_hub_download

    files_out: list[dict[str, Any]] = []
    paths: dict[str, Path] = {}
    warnings: list[str] = []

    for spec in ac.TOKENIZER_FILE_SPECS:
        filename = spec["filename"]
        try:
            local = hf_hub_download(
                repo_id=args.tokenizer_repo,
                revision=args.tokenizer_revision,
                filename=filename,
                cache_dir=str(hf_cache_dir),
            )
        except Exception as exc:
            raise BuildError(
                f"Tokenizer artifact download failed: {filename}",
                stage="tokenizer_download",
                details={"filename": filename, "error": sanitized_exception(exc, base_dir)},
            ) from exc
        path = Path(local)
        size = os.path.getsize(path)
        sha = ac.sha256_file(path)
        logger.info(
            "Tokenizer artifact downloaded: repo={} revision={} filename={} size_bytes={} sha256={}",
            args.tokenizer_repo,
            args.tokenizer_revision,
            filename,
            size,
            sha,
        )
        if size != spec["expected_size_bytes"] or sha != spec["expected_sha256"]:
            raise BuildError(
                f"Tokenizer artifact bytes do not match verified constants: {filename}",
                stage="tokenizer_download",
                details={
                    "filename": filename,
                    "expected_size_bytes": spec["expected_size_bytes"],
                    "observed_size_bytes": size,
                    "expected_sha256": spec["expected_sha256"],
                    "observed_sha256": sha,
                },
            )
        files_out.append(
            {
                "filename": filename,
                "size_bytes": size,
                "sha256": sha,
                "used_by_loader": bool(spec["used_by_loader"]),
                "role": spec["role"],
            }
        )
        paths[filename] = path

    # Base tokenizer_config.json verification
    try:
        base_cfg_local = hf_hub_download(
            repo_id=args.base_repo,
            revision=args.base_revision,
            filename="tokenizer_config.json",
            cache_dir=str(hf_cache_dir),
        )
    except Exception as exc:
        raise BuildError(
            "Base tokenizer_config.json download failed",
            stage="base_tokenizer_download",
            details={"repo": args.base_repo, "revision": args.base_revision, "error": sanitized_exception(exc, base_dir)},
        ) from exc
    base_cfg_path = Path(base_cfg_local)
    base_cfg_size = os.path.getsize(base_cfg_path)
    base_cfg_sha = ac.sha256_file(base_cfg_path)
    logger.info(
        "Base tokenizer_config.json downloaded: repo={} revision={} size_bytes={} sha256={}",
        args.base_repo,
        args.base_revision,
        base_cfg_size,
        base_cfg_sha,
    )
    if base_cfg_sha != ac.BASE_TOKENIZER_CONFIG_SHA256 or base_cfg_size != ac.BASE_TOKENIZER_CONFIG_SIZE_BYTES:
        raise BuildError(
            "Base tokenizer_config.json bytes do not match verified constants",
            stage="base_tokenizer_download",
            details={
                "expected_size_bytes": ac.BASE_TOKENIZER_CONFIG_SIZE_BYTES,
                "observed_size_bytes": base_cfg_size,
                "expected_sha256": ac.BASE_TOKENIZER_CONFIG_SHA256,
                "observed_sha256": base_cfg_sha,
            },
        )

    instruct_cfg_entry = next(
        item for item in files_out if item["filename"] == "tokenizer_config.json"
    )
    instruct_cfg_sha = instruct_cfg_entry["sha256"]
    instruct_cfg_size = instruct_cfg_entry["size_bytes"]
    if base_cfg_sha == instruct_cfg_sha:
        raise BuildError(
            "Base tokenizer_config.json unexpectedly equals Instruct tokenizer_config.json",
            stage="base_tokenizer_download",
            details={"base_sha256": base_cfg_sha, "instruct_sha256": instruct_cfg_sha},
        )

    # Base tekken.json / tokenizer.json byte-identity verification
    base_identity: dict[str, dict[str, Any]] = {}
    base_download_errors: dict[str, str] = {}
    instr_blobs = hub_state.get("instruct_blobs", {}) or {}
    base_blobs = hub_state.get("base_blobs", {}) or {}

    expected_by_file = {
        "tekken.json": {
            "sha256": next(s["expected_sha256"] for s in ac.TOKENIZER_FILE_SPECS if s["filename"] == "tekken.json"),
            "size_bytes": next(s["expected_size_bytes"] for s in ac.TOKENIZER_FILE_SPECS if s["filename"] == "tekken.json"),
            "blob_id": ac.EXPECTED_TREE_BLOB_INSTRUCT_TEKKEN,
        },
        "tokenizer.json": {
            "sha256": next(s["expected_sha256"] for s in ac.TOKENIZER_FILE_SPECS if s["filename"] == "tokenizer.json"),
            "size_bytes": next(s["expected_size_bytes"] for s in ac.TOKENIZER_FILE_SPECS if s["filename"] == "tokenizer.json"),
            "blob_id": ac.EXPECTED_TREE_BLOB_INSTRUCT_TOKENIZER,
        },
    }

    for filename, expected in expected_by_file.items():
        downloaded_sha: str | None = None
        downloaded_size: int | None = None
        downloaded_ok = False
        try:
            base_local = hf_hub_download(
                repo_id=args.base_repo,
                revision=args.base_revision,
                filename=filename,
                cache_dir=str(hf_cache_dir),
            )
            base_path = Path(base_local)
            downloaded_size = os.path.getsize(base_path)
            downloaded_sha = ac.sha256_file(base_path)
            logger.info(
                "Base tokenizer artifact downloaded: repo={} revision={} filename={} size_bytes={} sha256={}",
                args.base_repo,
                args.base_revision,
                filename,
                downloaded_size,
                downloaded_sha,
            )
            if downloaded_sha != expected["sha256"] or downloaded_size != expected["size_bytes"]:
                raise BuildError(
                    f"Base {filename} differs from Instruct bytes at pinned revisions",
                    stage="base_tokenizer_comparison",
                    details={
                        "filename": filename,
                        "expected_instruct_sha256": expected["sha256"],
                        "observed_base_sha256": downloaded_sha,
                        "expected_instruct_size_bytes": expected["size_bytes"],
                        "observed_base_size_bytes": downloaded_size,
                    },
                )
            downloaded_ok = True
        except BuildError:
            raise
        except Exception as exc:
            msg = sanitized_exception(exc, base_dir)
            base_download_errors[filename] = msg
            logger.warning("Base {} download unavailable: {}", filename, msg)
            warnings.append(f"base_{filename.replace('.', '_')}_download_unavailable: {msg}")

        hub_instruct_blob = instr_blobs.get(filename, {}).get("blob_id")
        hub_base_blob = base_blobs.get(filename, {}).get("blob_id")
        hub_blob_verified = (
            hub_instruct_blob == hub_base_blob == expected["blob_id"]
        )

        if downloaded_ok and hub_blob_verified:
            identical = True
            sha = downloaded_sha
            if filename == "tekken.json":
                evidence = (
                    f"Hub tree blob_id {expected['blob_id']} identical and lfs sha256 identical "
                    f"(sha256={sha}) at pinned revisions; downloaded Base tekken.json sha256={sha} "
                    f"equals Instruct sha256={sha}"
                )
            else:
                evidence = (
                    f"Hub tree blob_id {expected['blob_id']} identical at pinned revisions; "
                    f"downloaded Base tokenizer.json sha256={sha} equals Instruct sha256={sha}"
                )
        elif downloaded_ok and not hub_blob_verified:
            identical = True
            sha = downloaded_sha
            if filename == "tekken.json":
                evidence = (
                    f"Hub tree blob_id {expected['blob_id']} (pinned expected; Hub API tree blob id "
                    f"not re-verified at runtime); downloaded Base tekken.json sha256 {sha} equals "
                    f"Instruct sha256 {sha} and lfs sha256 identical"
                )
            else:
                evidence = (
                    f"Hub tree blob_id {expected['blob_id']} (pinned expected; Hub API tree blob id "
                    f"not re-verified at runtime); downloaded Base tokenizer.json sha256 {sha} equals "
                    f"Instruct sha256 {sha}"
                )
        elif hub_blob_verified:
            identical = True
            sha = expected["sha256"]
            if filename == "tekken.json":
                evidence = (
                    f"Hub tree blob_id {expected['blob_id']} identical for Base and Instruct lfs "
                    f"sha256 identical; Base tekken.json bytes not downloaded at runtime "
                    f"(downloaded bytes unavailable)"
                )
            else:
                evidence = (
                    f"Hub tree blob_id {expected['blob_id']} identical for Base and Instruct; "
                    f"Base tokenizer.json bytes not downloaded at runtime"
                )
        else:
            identical = True  # verified pinned constants state byte identity; runtime bytes unavailable
            sha = expected["sha256"]
            evidence = (
                f"Hub tree blob_id {expected['blob_id']} expected identical and lfs sha256 identical "
                f"at pinned revisions (runtime Hub API/download unavailable; pinned constants only)"
            )
            warnings.append(f"base_{filename.replace('.', '_')}_identity_runtime_unverified")

        base_identity[filename] = {
            "identical_to_instruct": bool(identical),
            "sha256": sha,
            "evidence": evidence,
        }

    base_repo_comparison = {
        "repo_id": args.base_repo,
        "revision": args.base_revision,
        "tekken_json": base_identity["tekken.json"],
        "tokenizer_json": base_identity["tokenizer.json"],
        "tokenizer_config_json": {
            "identical_to_instruct": bool(base_cfg_sha == instruct_cfg_sha),
            "base_sha256": base_cfg_sha,
            "instruct_sha256": instruct_cfg_sha,
            "base_size_bytes": base_cfg_size,
            "instruct_size_bytes": instruct_cfg_size,
        },
        "decision": ac.BASE_COMPARISON_DECISION,
    }
    logger.info(
        "Base tokenizer comparison: tekken.json identical_to_instruct={} tokenizer.json "
        "identical_to_instruct={} tokenizer_config.json identical_to_instruct={} "
        "(base sha={} vs instruct sha={})",
        base_repo_comparison["tekken_json"]["identical_to_instruct"],
        base_repo_comparison["tokenizer_json"]["identical_to_instruct"],
        base_repo_comparison["tokenizer_config_json"]["identical_to_instruct"],
        base_cfg_sha,
        instruct_cfg_sha,
    )

    return {
        "files": files_out,
        "paths": paths,
        "base_config_path": base_cfg_path,
        "base_config_sha256": base_cfg_sha,
        "base_config_size_bytes": base_cfg_size,
        "base_repo_comparison": base_repo_comparison,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Primary tokenizer loader inspection (transformers AutoTokenizer / mistral_common)
# ---------------------------------------------------------------------------
def package_versions() -> dict[str, str]:
    import importlib.metadata as metadata

    names = ["transformers", "tokenizers", "mistral_common", "huggingface_hub", "datasets", "pyarrow"]
    out: dict[str, str] = {}
    for name in names:
        try:
            out[name] = metadata.version(name)
        except Exception:
            out[name] = "unknown"
    return out


def inspect_primary_tokenizer(
    args: argparse.Namespace,
    hf_cache_dir: Path,
    base_dir: Path,
    tokenizer_paths: Mapping[str, Path],
) -> dict[str, Any]:
    """Load MistralCommonBackend via AutoTokenizer and verify inner Tekkenizer/vocab shape."""
    from transformers import AutoTokenizer  # lazy import after logging configured

    cache_rel = ac.relative_posix(hf_cache_dir, base_dir)
    loader_description = (
        f"transformers.AutoTokenizer.from_pretrained(repo_id='{args.tokenizer_repo}', "
        f"revision='{args.tokenizer_revision}', use_fast=True, trust_remote_code=False, "
        f"cache_dir='{cache_rel}')"
    )
    logger.info("Loading primary tokenizer via {}", loader_description)
    try:
        tokenizer = AutoTokenizer.from_pretrained(
            args.tokenizer_repo,
            revision=args.tokenizer_revision,
            use_fast=True,
            trust_remote_code=False,
            cache_dir=str(hf_cache_dir),
        )
    except Exception as exc:
        raise BuildError(
            "Primary tokenizer AutoTokenizer.from_pretrained failed",
            stage="tokenizer_loader",
            details={"loader": loader_description, "error": sanitized_exception(exc, base_dir)},
        ) from exc

    tokenizer_class = type(tokenizer).__name__
    if tokenizer_class != ac.EXPECTED_TOKENIZER_CLASS:
        raise BuildError(
            "Primary tokenizer class does not match verified MistralCommonBackend",
            stage="tokenizer_loader",
            details={"expected": ac.EXPECTED_TOKENIZER_CLASS, "observed": tokenizer_class},
        )

    inner = getattr(tokenizer, "tokenizer", None)
    if inner is None:
        raise BuildError(
            "Primary tokenizer has no inner mistral_common tokenizer object",
            stage="tokenizer_loader",
            details={"tokenizer_class": tokenizer_class},
        )
    backend_tokenizer_class = type(inner).__name__
    if backend_tokenizer_class != ac.EXPECTED_BACKEND_TOKENIZER_CLASS:
        raise BuildError(
            "Primary tokenizer inner class does not match MistralTokenizer",
            stage="tokenizer_loader",
            details={"expected": ac.EXPECTED_BACKEND_TOKENIZER_CLASS, "observed": backend_tokenizer_class},
        )
    backend = str(type(inner).__module__).split(".")[0]
    if backend != ac.EXPECTED_BACKEND:
        raise BuildError(
            "Primary tokenizer backend module is not mistral_common",
            stage="tokenizer_loader",
            details={"expected": ac.EXPECTED_BACKEND, "observed": backend},
        )
    backend_tokenizer_version = _enumish_version(inner)
    if backend_tokenizer_version != ac.EXPECTED_BACKEND_TOKENIZER_VERSION:
        raise BuildError(
            "Primary tokenizer backend version is not v3",
            stage="tokenizer_loader",
            details={"expected": ac.EXPECTED_BACKEND_TOKENIZER_VERSION, "observed": backend_tokenizer_version},
        )

    instruct_tokenizer = getattr(inner, "instruct_tokenizer", None)
    tekkenizer = getattr(instruct_tokenizer, "tokenizer", None) if instruct_tokenizer is not None else None
    if tekkenizer is None:
        raise BuildError(
            "Primary MistralTokenizer does not expose an inner tekkenizer",
            stage="tokenizer_loader",
            details={"backend_tokenizer_class": backend_tokenizer_class},
        )
    tekkenizer_class = type(tekkenizer).__name__
    if tekkenizer_class != ac.EXPECTED_TEKKENIZER_CLASS:
        raise BuildError(
            "Primary inner tekkenizer class does not match Tekkenizer",
            stage="tokenizer_loader",
            details={"expected": ac.EXPECTED_TEKKENIZER_CLASS, "observed": tekkenizer_class},
        )
    tekkenizer_version = _enumish_version(tekkenizer)
    if tekkenizer_version != ac.EXPECTED_TEKKENIZER_VERSION:
        raise BuildError(
            "Primary inner tekkenizer version is not v3",
            stage="tokenizer_loader",
            details={"expected": ac.EXPECTED_TEKKENIZER_VERSION, "observed": tekkenizer_version},
        )

    tekkenizer_file_path = getattr(tekkenizer, "_file_path", None) or getattr(tekkenizer, "file_path", None)
    if not tekkenizer_file_path:
        raise BuildError(
            "Inner Tekkenizer does not expose a file_path to the cached tekken.json",
            stage="tokenizer_loader",
            details={"tekkenizer_class": tekkenizer_class},
        )
    loader_tekken_path = Path(str(tekkenizer_file_path))
    downloaded_tekken_path = Path(tokenizer_paths["tekken.json"])
    try:
        loader_tekken_resolved = loader_tekken_path.resolve()
        downloaded_tekken_resolved = downloaded_tekken_path.resolve()
    except Exception as exc:
        raise BuildError(
            "Could not resolve Tekkenizer file_path against cached tekken.json",
            stage="tokenizer_loader",
            details={"error": sanitized_exception(exc, base_dir)},
        ) from exc
    if loader_tekken_resolved != downloaded_tekken_resolved:
        raise BuildError(
            "Inner Tekkenizer file_path is not the cached tekken.json artifact",
            stage="tokenizer_loader",
            details={
                "loader_tekken_file": ac.relative_posix(loader_tekken_path, base_dir),
                "downloaded_tekken_file": ac.relative_posix(downloaded_tekken_path, base_dir),
            },
        )
    tekkenizer_file_sha = ac.sha256_file(loader_tekken_resolved)
    logger.info(
        "Loaded tokenizer: tokenizer_class={} backend={} backend_tokenizer_class={} "
        "backend_tokenizer_version={} tekkenizer_class={} tekkenizer_version={} "
        "tekkenizer_file={} sha256={}",
        tokenizer_class,
        backend,
        backend_tokenizer_class,
        backend_tokenizer_version,
        tekkenizer_class,
        tekkenizer_version,
        ac.relative_posix(loader_tekken_resolved, base_dir),
        tekkenizer_file_sha,
    )

    tokenizer_len = len(tokenizer)
    vocab_size = int(tokenizer.vocab_size)
    vocab = tokenizer.get_vocab()
    get_vocab_entries = len(vocab)
    special_ids = list(tokenizer.all_special_ids)
    special_ids_count = len(special_ids)
    special_ids_min = min(special_ids) if special_ids else None
    special_ids_max = max(special_ids) if special_ids else None
    logger.info(
        "Primary tokenizer shape: len={} vocab_size={} get_vocab_entries={} all_special_ids "
        "count={} min={} max={}",
        tokenizer_len,
        vocab_size,
        get_vocab_entries,
        special_ids_count,
        special_ids_min,
        special_ids_max,
    )

    mismatches: dict[str, Any] = {}
    if tokenizer_len != ac.EXPECTED_TOKENIZER_LEN:
        mismatches["tokenizer_len"] = {"expected": ac.EXPECTED_TOKENIZER_LEN, "observed": tokenizer_len}
    if vocab_size != ac.EXPECTED_VOCAB_SIZE:
        mismatches["vocab_size"] = {"expected": ac.EXPECTED_VOCAB_SIZE, "observed": vocab_size}
    if get_vocab_entries != ac.EXPECTED_GET_VOCAB_ENTRIES:
        mismatches["get_vocab_entries"] = {
            "expected": ac.EXPECTED_GET_VOCAB_ENTRIES,
            "observed": get_vocab_entries,
        }
    if special_ids_count != ac.EXPECTED_SPECIAL_IDS_COUNT:
        mismatches["special_ids_count"] = {
            "expected": ac.EXPECTED_SPECIAL_IDS_COUNT,
            "observed": special_ids_count,
        }
    if special_ids_min != ac.EXPECTED_SPECIAL_IDS_MIN:
        mismatches["special_ids_min"] = {"expected": ac.EXPECTED_SPECIAL_IDS_MIN, "observed": special_ids_min}
    if special_ids_max != ac.EXPECTED_SPECIAL_IDS_MAX:
        mismatches["special_ids_max"] = {"expected": ac.EXPECTED_SPECIAL_IDS_MAX, "observed": special_ids_max}
    if mismatches:
        raise BuildError(
            "Primary tokenizer vocab shape does not match verified constants",
            stage="tokenizer_vocab_check",
            details={"mismatches": mismatches},
        )

    versions = package_versions()
    logger.info("Package versions used: {}", versions)

    return {
        "tokenizer": tokenizer,
        "inner": inner,
        "tekkenizer": tekkenizer,
        "tokenizer_class": tokenizer_class,
        "backend": backend,
        "backend_tokenizer_class": backend_tokenizer_class,
        "backend_tokenizer_version": backend_tokenizer_version,
        "tekkenizer_class": tekkenizer_class,
        "tekkenizer_version": tekkenizer_version,
        "loader_description": loader_description,
        "tekkenizer_file_sha256": tekkenizer_file_sha,
        "tokenizer_len": tokenizer_len,
        "vocab_size": vocab_size,
        "get_vocab_entries": get_vocab_entries,
        "special_ids_count": special_ids_count,
        "special_ids_min": special_ids_min,
        "special_ids_max": special_ids_max,
        "package_versions": versions,
    }


# ---------------------------------------------------------------------------
# Tokenizer-derived variant class table (Yes/No single-token classes)
# ---------------------------------------------------------------------------
def revision_status_text(
    api_label: str,
    revision: str,
    resolved_sha: str | None,
    hub_verified: bool,
    hub_state: Mapping[str, Any],
) -> str:
    if hub_verified:
        return (
            f"pinned commit SHA {revision}; {api_label} resolved sha {resolved_sha} equals "
            "pinned; hub_api_verified=true"
        )
    if hub_state.get("skipped"):
        reason = "hub_api_check_skipped (--skip-hub-api-check)"
    else:
        errors = hub_state.get("errors") or []
        reason = "; ".join(str(err) for err in errors) or "Hub API verification incomplete"
    resolved = resolved_sha if resolved_sha else "unavailable"
    return (
        f"pinned commit SHA {revision}; hub_api_verified=false ({reason}); "
        f"{api_label} resolved sha={resolved}"
    )


def build_variant_classes(
    args: argparse.Namespace,
    hf_cache_dir: Path,
    base_dir: Path,
    tokenizer_state: Mapping[str, Any],
    tokenizer_files_state: Mapping[str, Any],
    hub_state: Mapping[str, Any],
) -> dict[str, Any]:
    """Enumerate all token ids, decode, normalize, build Yes/No class table + cross-check."""
    tokenizer = tokenizer_state["tokenizer"]
    stage = "variant_classes_enumeration"

    vocab_values = set(tokenizer.get_vocab().values())
    ids = sorted(
        vocab_values
        | set(range(len(tokenizer)))
        | set(tokenizer.all_special_ids)
    )
    ids_enumerated = len(ids)
    id_min = ids[0] if ids else None
    id_max = ids[-1] if ids else None
    id_range_contiguous = bool(
        ids_enumerated > 0 and ids == list(range(id_min, id_max + 1))
    )
    tokenizer_len = len(tokenizer)
    vocab_size = int(tokenizer.vocab_size)
    get_vocab_entries = len(tokenizer.get_vocab())
    special_ids = list(tokenizer.all_special_ids)

    mismatches: dict[str, Any] = {}
    if ids_enumerated != ac.EXPECTED_IDS_ENUMERATED:
        mismatches["ids_enumerated"] = {
            "expected": ac.EXPECTED_IDS_ENUMERATED,
            "observed": ids_enumerated,
        }
    if id_min != ac.EXPECTED_ID_MIN:
        mismatches["id_min"] = {"expected": ac.EXPECTED_ID_MIN, "observed": id_min}
    if id_max != ac.EXPECTED_ID_MAX:
        mismatches["id_max"] = {"expected": ac.EXPECTED_ID_MAX, "observed": id_max}
    if not id_range_contiguous:
        mismatches["id_range_contiguous"] = {"expected": True, "observed": False}
    if ids_enumerated != tokenizer_len:
        mismatches["enumeration_count_vs_tokenizer_len"] = {
            "observed_ids": ids_enumerated,
            "tokenizer_len": tokenizer_len,
        }
    if mismatches:
        raise BuildError(
            "Tokenizer id enumeration does not match verified constants",
            stage=stage,
            details={"mismatches": mismatches},
        )
    logger.info(
        "Enumerated token ids: ids_enumerated={} id_min={} id_max={} contiguous={} "
        "(ids_source: get_vocab().values() union range(len(tokenizer)) union all_special_ids)",
        ids_enumerated,
        id_min,
        id_max,
        id_range_contiguous,
    )

    decode_error_ids: list[int] = []
    decode_error_details: list[dict[str, Any]] = []
    members: list[dict[str, Any]] = []

    for token_id in ids:
        try:
            decoded = tokenizer.decode(
                [token_id],
                skip_special_tokens=False,
                clean_up_tokenization_spaces=False,
            )
        except Exception as exc:  # pragma: no cover - verified 0 decode errors for this tokenizer
            decode_error_ids.append(int(token_id))
            decode_error_details.append(
                {
                    "token_id": int(token_id),
                    "error": sanitized_exception(exc, base_dir)[:300],
                }
            )
            continue
        if not isinstance(decoded, str):
            decode_error_ids.append(int(token_id))
            decode_error_details.append(
                {
                    "token_id": int(token_id),
                    "error": f"decode returned non-str value ({type(decoded).__name__})",
                }
            )
            continue
        normalized = ac.normalize_token(decoded)
        if normalized == "yes":
            class_name = "Yes"
        elif normalized == "no":
            class_name = "No"
        else:
            class_name = None
        if class_name is not None:
            members.append(
                {
                    "token_id": int(token_id),
                    "decoded": decoded,
                    "normalized": normalized,
                    "class": class_name,
                }
            )

    if len(decode_error_ids) > 1000:
        raise BuildError(
            "Massive tokenizer decode errors while enumerating ids",
            stage=stage,
            details={
                "decode_error_count": len(decode_error_ids),
                "first_error_ids": decode_error_ids[:20],
                "first_error_details": decode_error_details[:5],
            },
        )
    if decode_error_ids:
        logger.warning(
            "Non-massive tokenizer decode errors recorded: ids={} count={}",
            decode_error_ids[:50],
            len(decode_error_ids),
        )
    logger.info(
        "Decoded {} ids with zero-on-success decode; decode_error_count={} raw class members={}",
        len(ids),
        len(decode_error_ids),
        len(members),
    )

    # Hard class-table invariants: both classes non-empty, no id in both,
    # every member re-normalizes consistently, members sorted class Yes then No then id.
    yes_members = [m for m in members if m["class"] == "Yes"]
    no_members = [m for m in members if m["class"] == "No"]
    if not yes_members or not no_members:
        raise BuildError(
            "Variant class table has an empty class (both classes must be non-empty)",
            stage=stage,
            details={"yes_count": len(yes_members), "no_count": len(no_members)},
        )
    yes_token_ids = {m["token_id"] for m in yes_members}
    no_token_ids = {m["token_id"] for m in no_members}
    overlap = sorted(yes_token_ids & no_token_ids)
    if overlap:
        raise BuildError(
            "Token ids appear in both Yes and No variant classes",
            stage=stage,
            details={"overlap_token_ids": overlap},
        )
    if len(members) != len(yes_token_ids) + len(no_token_ids):
        raise BuildError("Duplicate token ids in variant class members", stage=stage)

    inconsistent: list[dict[str, Any]] = []
    for member in members:
        renorm = ac.normalize_token(member["decoded"])
        reclass = ac.classify_token(member["decoded"])
        if renorm != member["normalized"] or reclass != member["class"]:
            inconsistent.append(
                {
                    "token_id": member["token_id"],
                    "decoded": member["decoded"][:80],
                    "observed_normalized": renorm,
                    "declared_normalized": member["normalized"],
                    "observed_class": reclass,
                    "declared_class": member["class"],
                }
            )
    if inconsistent:
        raise BuildError(
            "Variant class member re-normalization is inconsistent",
            stage=stage,
            details={"inconsistent_members": inconsistent},
        )

    members = sorted(
        members, key=lambda item: (0 if item["class"] == "Yes" else 1, item["token_id"])
    )
    sort_keys_seen = [
        (0 if item["class"] == "Yes" else 1, item["token_id"]) for item in members
    ]
    if sort_keys_seen != sorted(sort_keys_seen):
        raise BuildError("Variant class members are not sorted", stage=stage)

    counts = {
        "Yes": len(yes_members),
        "No": len(no_members),
    }
    logger.info(
        "Variant class table counts before sorted output: Yes={} No={}; member ids Yes={} No={}",
        counts["Yes"],
        counts["No"],
        sorted(yes_token_ids),
        sorted(no_token_ids),
    )
    if counts != ac.EXPECTED_CLASS_COUNTS:
        raise BuildError(
            "Variant class counts do not match verified expected 6 Yes / 6 No",
            stage="variant_class_table",
            details={"expected": ac.EXPECTED_CLASS_COUNTS, "observed": counts},
        )

    table_sha = ac.table_sha256(counts, members)
    logger.info(
        "Variant class table: counts={} table_sha256={} expected_table_sha256={}",
        counts,
        table_sha,
        ac.EXPECTED_TABLE_SHA256,
    )
    if table_sha != ac.EXPECTED_TABLE_SHA256:
        raise BuildError(
            "Variant class table SHA-256 does not match verified expected hash",
            stage="variant_class_table",
            details={
                "expected_table_sha256": ac.EXPECTED_TABLE_SHA256,
                "observed_table_sha256": table_sha,
                "counts": counts,
                "member_token_ids": [m["token_id"] for m in members],
            },
        )

    # Canonical probes (all 8 verified single-token probes; missing => warning only)
    member_class_by_id = {m["token_id"]: m["class"] for m in members}
    probes_out: list[dict[str, Any]] = []
    missing_probes: list[str] = []
    for probe in ac.CANONICAL_PROBES:
        expected_class = ac.classify_token(probe)
        token_ids: list[int] = []
        decoded_list: list[str | None] = []
        encode_error: str | None = None
        try:
            encoded = tokenizer.encode(probe, add_special_tokens=False)
            if hasattr(encoded, "ids"):
                token_ids = [int(t) for t in encoded.ids]
            else:
                token_ids = [int(t) for t in list(encoded)]
        except Exception as exc:
            encode_error = sanitized_exception(exc, base_dir)
            logger.warning("Canonical probe encode failed for {!r}: {}", probe, encode_error)
        for tid in token_ids:
            try:
                decoded_single = tokenizer.decode(
                    [tid],
                    skip_special_tokens=False,
                    clean_up_tokenization_spaces=False,
                )
            except Exception as exc:
                decoded_single = None
                logger.warning(
                    "Canonical probe token id {} decode failed: {}", tid, sanitized_exception(exc, base_dir)
                )
            decoded_list.append(decoded_single)

        found = bool(
            len(token_ids) == 1
            and len(decoded_list) == 1
            and decoded_list[0] == probe
            and token_ids[0] in member_class_by_id
            and member_class_by_id[token_ids[0]] == expected_class
        )
        probe_obj = {
            "probe": probe,
            "token_ids": token_ids,
            "decoded": decoded_list,
            "class": expected_class,
            "found": found,
            "member_token_id": token_ids[0] if found else None,
        }
        probes_out.append(probe_obj)
        if not found:
            missing_probes.append(probe)
            logger.warning(
                "Canonical probe NOT found as single normalized-class token: probe={!r} token_ids={} decoded={!r} encode_error={}",
                probe,
                token_ids,
                decoded_list,
                encode_error,
            )
        else:
            logger.info(
                "Canonical probe found: probe={!r} member_token_id={} class={}",
                probe,
                token_ids[0],
                expected_class,
            )
    all_canonical_probes_found = len(missing_probes) == 0
    logger.info(
        "Canonical probes: found={} missing={} all_canonical_probes_found={}",
        len(probes_out) - len(missing_probes),
        len(missing_probes),
        all_canonical_probes_found,
    )

    # tokenizers.Tokenizer.from_file(tokenizer.json) independent cross-check
    tokenizer_json_path = Path(tokenizer_files_state["paths"]["tokenizer.json"])
    tokenizer_json_rel = ac.relative_posix_lexical(tokenizer_json_path, base_dir)
    crosschk_loader = f"tokenizers.Tokenizer.from_file({tokenizer_json_rel})"
    logger.info("Tokenizer.json cross-check loader: {}", crosschk_loader)
    try:
        from tokenizers import Tokenizer as TokenizersTokenizer

        cross_tokenizer = TokenizersTokenizer.from_file(str(tokenizer_json_path))
    except Exception as exc:
        raise BuildError(
            "tokenizer.json cross-check could not be loaded with tokenizers.Tokenizer.from_file",
            stage="tokenizer_json_crosscheck",
            details={"loader": crosschk_loader, "error": sanitized_exception(exc, base_dir)},
        ) from exc

    cross_vocab_size = int(cross_tokenizer.get_vocab_size())
    try:
        cross_vocab_map = cross_tokenizer.get_vocab(with_added_tokens=True)
    except TypeError:  # pragma: no cover - signature fallback
        cross_vocab_map = cross_tokenizer.get_vocab()
    cross_ids = sorted(set(int(v) for v in cross_vocab_map.values()) | set(range(cross_vocab_size)))
    cross_ids_enumerated = len(cross_ids)
    cross_decode_error_ids: list[int] = []
    cross_yes_ids: list[int] = []
    cross_no_ids: list[int] = []
    for tid in cross_ids:
        try:
            decoded = cross_tokenizer.decode([tid], skip_special_tokens=False)
        except Exception:
            cross_decode_error_ids.append(int(tid))
            continue
        if not isinstance(decoded, str):
            cross_decode_error_ids.append(int(tid))
            continue
        class_name = ac.classify_token(decoded)
        if class_name == "Yes":
            cross_yes_ids.append(int(tid))
        elif class_name == "No":
            cross_no_ids.append(int(tid))

    cross_yes_ids = sorted(set(cross_yes_ids))
    cross_no_ids = sorted(set(cross_no_ids))
    cross_counts = {"Yes": len(cross_yes_ids), "No": len(cross_no_ids)}
    primary_yes_ids = sorted(yes_token_ids)
    primary_no_ids = sorted(no_token_ids)
    cross_match_primary = (
        cross_yes_ids == primary_yes_ids and cross_no_ids == primary_no_ids
    )
    logger.info(
        "Tokenizer.json cross-check: vocab_size={} ids_enumerated={} decode_error_ids={} "
        "counts={} class_token_ids_match_primary={}",
        cross_vocab_size,
        cross_ids_enumerated,
        cross_decode_error_ids,
        cross_counts,
        cross_match_primary,
    )
    cross_mismatches: dict[str, Any] = {}
    if cross_vocab_size != ac.EXPECTED_TOKENIZER_JSON_VOCAB_SIZE:
        cross_mismatches["vocab_size"] = {
            "expected": ac.EXPECTED_TOKENIZER_JSON_VOCAB_SIZE,
            "observed": cross_vocab_size,
        }
    if cross_ids_enumerated != ac.EXPECTED_TOKENIZER_JSON_VOCAB_SIZE:
        cross_mismatches["ids_enumerated"] = {
            "expected": ac.EXPECTED_TOKENIZER_JSON_VOCAB_SIZE,
            "observed": cross_ids_enumerated,
        }
    if len(cross_decode_error_ids) > 1000:
        cross_mismatches["decode_error_count_massive"] = len(cross_decode_error_ids)
    if cross_counts != ac.EXPECTED_CLASS_COUNTS:
        cross_mismatches["counts"] = {
            "expected": ac.EXPECTED_CLASS_COUNTS,
            "observed": cross_counts,
        }
    if not cross_match_primary:
        cross_mismatches["class_token_ids_match_primary"] = {
            "expected": True,
            "observed": False,
            "primary_yes_ids": primary_yes_ids,
            "primary_no_ids": primary_no_ids,
            "cross_yes_ids": cross_yes_ids,
            "cross_no_ids": cross_no_ids,
        }
    if cross_mismatches:
        raise BuildError(
            "tokenizer.json independent class-table cross-check does not match primary",
            stage="tokenizer_json_crosscheck",
            details={"mismatches": cross_mismatches},
        )

    tokenizer_revision_status = revision_status_text(
        "HfApi.model_info",
        args.tokenizer_revision,
        hub_state.get("tokenizer_resolved_sha"),
        bool(hub_state.get("verified")),
        hub_state,
    )

    enumeration = {
        "ids_enumerated": int(ids_enumerated),
        "id_min": int(id_min) if id_min is not None else None,
        "id_max": int(id_max) if id_max is not None else None,
        "id_range_contiguous": bool(id_range_contiguous),
        "ids_source": ac.IDS_SOURCE_TEXT,
        "tokenizer_len": int(tokenizer_len),
        "vocab_size": int(vocab_size),
        "get_vocab_entries": int(get_vocab_entries),
        "special_ids_count": int(len(special_ids)),
        "special_ids_min": int(min(special_ids)) if special_ids else None,
        "special_ids_max": int(max(special_ids)) if special_ids else None,
        "decode_call": ac.DECODE_CALL_TEXT,
        "decode_error_ids": decode_error_ids,
        "decode_error_details": decode_error_details,
        "canonical_probe": {
            "method": ac.CANONICAL_PROBE_METHOD_TEXT,
            "probes": probes_out,
            "missing": missing_probes,
            "all_canonical_probes_found": bool(all_canonical_probes_found),
        },
        "tokenizer_json_crosscheck": {
            "loader": crosschk_loader,
            "vocab_size": int(cross_vocab_size),
            "ids_enumerated": int(cross_ids_enumerated),
            "decode_error_ids": cross_decode_error_ids,
            "counts": {"Yes": int(cross_counts["Yes"]), "No": int(cross_counts["No"])},
            "class_token_ids_match_primary": bool(cross_match_primary),
        },
    }

    tokenizer_meta = {
        "repo_id": args.tokenizer_repo,
        "revision": args.tokenizer_revision,
        "revision_status": tokenizer_revision_status,
        "loader": tokenizer_state["loader_description"],
        "tokenizer_class": tokenizer_state["tokenizer_class"],
        "backend": tokenizer_state["backend"],
        "backend_tokenizer_class": tokenizer_state["backend_tokenizer_class"],
        "backend_tokenizer_version": tokenizer_state["backend_tokenizer_version"],
        "tekkenizer_class": tokenizer_state["tekkenizer_class"],
        "tekkenizer_version": tokenizer_state["tekkenizer_version"],
        "vocab_size": int(tokenizer_state["vocab_size"]),
        "package_versions": dict(tokenizer_state["package_versions"]),
        "files": tokenizer_files_state["files"],
        "base_repo_comparison": tokenizer_files_state["base_repo_comparison"],
    }

    variant_classes = {
        "rule_text": ac.CLASS_RULE_TEXT,
        "rule_implementation": {
            "language": "Python 3",
            "steps": ac.RULE_IMPLEMENTATION_STEPS,
            "classification": ac.RULE_CLASSIFICATION_TEXT,
        },
        "tokenizer": tokenizer_meta,
        "enumeration": enumeration,
        "counts": {"Yes": int(counts["Yes"]), "No": int(counts["No"])},
        "members": members,
        "table_sha256": table_sha,
        "table_sha256_definition": ac.TABLE_SHA256_DEFINITION,
    }
    return variant_classes


# ---------------------------------------------------------------------------
# Deterministic selection (seed, per stratum SHA-256 ordering, fold k=1)
# ---------------------------------------------------------------------------
def deterministic_selection(
    rows: Sequence[Mapping[str, Any]],
    seed: str,
    n: int,
    per_stratum: int,
) -> dict[str, Any]:
    """Select n items: per_stratum Yes + per_stratum No by (h(i), i) ascending."""
    total_rows = len(rows)
    hashes = [ac.selection_hash(seed, i) for i in range(total_rows)]
    frequencies = Counter(hashes)
    duplicate_hashes = sorted(h for h, count in frequencies.items() if count > 1)
    hash_ties = int(sum(count - 1 for count in frequencies.values() if count > 1))
    hash_tie_details: list[dict[str, Any]] = []
    if duplicate_hashes:
        index_by_hash: dict[str, list[int]] = {}
        for idx, value in enumerate(hashes):
            index_by_hash.setdefault(value, []).append(idx)
        hash_tie_details = [
            {"hash": value, "row_indices": sorted(index_by_hash[value])}
            for value in duplicate_hashes
        ]
        logger.warning(
            "Selection hash ties detected across {} rows: hash_ties={} details={}",
            total_rows,
            hash_ties,
            hash_tie_details[:5],
        )
    else:
        logger.info(
            "Selection hash tie check across all {} rows: hash_ties=0 duplicates=0",
            total_rows,
        )

    yes_ids = [idx for idx, row in enumerate(rows) if row["answer"] is True]
    no_ids = [idx for idx, row in enumerate(rows) if row["answer"] is False]
    logger.info(
        "Selection strata candidate counts: gold_yes={} gold_no={} total={}",
        len(yes_ids),
        len(no_ids),
        len(rows),
    )
    if len(yes_ids) != ac.GOLD_YES or len(no_ids) != ac.GOLD_NO:
        raise BuildError(
            "Selection strata candidate counts do not match pinned gold Yes/No totals",
            stage="selection",
            details={"gold_yes_candidates": len(yes_ids), "gold_no_candidates": len(no_ids)},
        )
    if n != ac.N_ITEMS or per_stratum != ac.PER_STRATUM:
        raise BuildError(
            "Selection parameters do not match pinned n/per_stratum",
            stage="selection",
            details={"n": n, "per_stratum": per_stratum},
        )
    if n != 2 * per_stratum:
        raise BuildError(
            "Selection n must equal 2 * per_stratum (15 gold Yes + 15 gold No)",
            stage="selection",
            details={"n": n, "per_stratum": per_stratum},
        )

    selected: list[dict[str, Any]] = []
    for stratum, candidate_ids in (("Yes", yes_ids), ("No", no_ids)):
        ordered = sorted((hashes[idx], idx) for idx in candidate_ids)  # (h(i), i) ascending
        if len(ordered) < per_stratum:
            raise BuildError(
                f"Selection stratum '{stratum}' has fewer candidates than per_stratum",
                stage="selection",
                details={"stratum": stratum, "available": len(ordered), "required": per_stratum},
            )
        chosen = ordered[:per_stratum]
        logger.info(
            "Selection stratum {}: top {} ids (rank: id)={}",
            stratum,
            per_stratum,
            [(rank, idx) for rank, (_h, idx) in enumerate(chosen)],
        )
        for rank, (hash_value, idx) in enumerate(chosen):
            if hashes[idx] != hash_value:
                raise BuildError("Internal selection hash inconsistency", stage="selection")
            fold_value = int(hash_value, 16) % ac.FOLD_K
            if fold_value != 0:  # impossible for FOLD_K=1, but assert explicitly
                raise BuildError(
                    "Fold computation is nonzero for selected row",
                    stage="selection",
                    details={"row_index": idx, "fold_value": fold_value},
                )
            selected.append(
                {
                    "row_index": int(idx),
                    "stratum": stratum,
                    "rank": int(rank),
                    "hash": hash_value,
                    "fold": int(fold_value),
                }
            )

    # Hard selection checks
    if len(selected) != n:
        raise BuildError(
            "Selection did not produce n items",
            stage="selection",
            details={"expected": n, "observed": len(selected)},
        )
    selected_indices = [item["row_index"] for item in selected]
    if len(set(selected_indices)) != len(selected_indices):
        raise BuildError(
            "Selection produced duplicate row indices",
            stage="selection",
            details={"row_index_count": len(selected_indices), "unique_count": len(set(selected_indices))},
        )
    if len(set(selected_indices)) != n:
        raise BuildError("Selection unique id count != n", stage="selection")
    if any(idx < 0 or idx >= total_rows for idx in selected_indices):
        raise BuildError(
            "Selection contains an id outside the source pool",
            stage="selection",
            details={"bad_ids": [idx for idx in selected_indices if idx < 0 or idx >= total_rows]},
        )
    yes_selected = [item for item in selected if item["stratum"] == "Yes"]
    no_selected = [item for item in selected if item["stratum"] == "No"]
    if len(yes_selected) != per_stratum or len(no_selected) != per_stratum:
        raise BuildError(
            "Selection strata counts are not 15 Yes / 15 No",
            stage="selection",
            details={"yes": len(yes_selected), "no": len(no_selected)},
        )
    # Verify each selected item's stratum agrees with actual answer after selection.
    stratum_mismatch = [
        item["row_index"]
        for item in selected
        if (rows[item["row_index"]]["answer"] is True) != (item["stratum"] == "Yes")
    ]
    if stratum_mismatch:
        raise BuildError(
            "Selected item stratum disagrees with source answer",
            stage="selection",
            details={"mismatched_row_indices": stratum_mismatch},
        )

    # Final examples sorted by ascending numeric row_index (NOT selection order).
    selected_sorted = sorted(selected, key=lambda item: item["row_index"])
    sample_ids_sorted = [str(item["row_index"]) for item in selected_sorted]
    strata_ids = {
        "Yes": [str(idx) for idx in sorted(item["row_index"] for item in selected_sorted if item["stratum"] == "Yes")],
        "No": [str(idx) for idx in sorted(item["row_index"] for item in selected_sorted if item["stratum"] == "No")],
    }
    logger.info(
        "Selected item ids (sorted numeric ascending): {}",
        sample_ids_sorted,
    )
    logger.info(
        "Selection strata item ids: Yes={} No={}", strata_ids["Yes"], strata_ids["No"]
    )
    logger.info("Selection fold check: int(h(i),16) % {} = 0 for all {} selected rows", ac.FOLD_K, n)

    return {
        "selected_sorted": selected_sorted,
        "hashes": hashes,
        "hash_ties": hash_ties,
        "hash_tie_details": hash_tie_details,
        "item_ids": sample_ids_sorted,
        "selection_strata": strata_ids,
        "gold_yes_selected": len(yes_selected),
        "gold_no_selected": len(no_selected),
    }


# ---------------------------------------------------------------------------
# Prompt construction and example rows
# ---------------------------------------------------------------------------
def build_examples(
    rows: Sequence[Mapping[str, Any]],
    selected_sorted: Sequence[Mapping[str, Any]],
    seed: str,
    base_dir: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build 30 example rows in ascending numeric row_index order with exact key order."""
    examples: list[dict[str, Any]] = []
    max_prompt_bytes = 0
    stage = "prompts"

    for selection_entry in selected_sorted:
        row_index = int(selection_entry["row_index"])
        row = rows[row_index]
        question = row["question"]
        passage = row["passage"]
        answer_bool = bool(row["answer"])  # actual Python bool from source

        if str(row_index) != str(selection_entry["row_index"]):
            raise BuildError("Selection row index type mismatch", stage=stage)

        # prompt_a and prompt_b are built independently from the same exact expression.
        prompt_a = ac.build_prompt(passage, question)
        prompt_b = ac.build_prompt(passage, question)
        bytes_a = prompt_a.encode("utf-8")
        bytes_b = prompt_b.encode("utf-8")

        if bytes_a != bytes_b:
            raise BuildError(
                "prompt_a and prompt_b UTF-8 bytes are not identical",
                stage=stage,
                details={"row_index": row_index},
            )
        sha_a = ac.sha256_bytes(bytes_a)
        sha_b = ac.sha256_bytes(bytes_b)
        if sha_a != sha_b:
            raise BuildError(
                "prompt_a and prompt_b SHA-256 digests are not identical",
                stage=stage,
                details={"row_index": row_index},
            )
        bytes_len_a = len(bytes_a)
        bytes_len_b = len(bytes_b)
        if bytes_len_a != bytes_len_b:
            raise BuildError(
                "prompt_a and prompt_b UTF-8 byte lengths are not identical",
                stage=stage,
                details={"row_index": row_index},
            )

        # Message list per call is exactly one user message, no system message.
        messages_a = ac.user_message(prompt_a)
        messages_b = ac.user_message(prompt_b)
        if messages_a != [{"role": "user", "content": prompt_a}] or messages_b != [
            {"role": "user", "content": prompt_b}
        ]:
            raise BuildError("Message list shape is not exactly one user message", stage=stage)
        if len(messages_a) != ac.PROMPT_MESSAGES_PER_CALL or len(messages_b) != ac.PROMPT_MESSAGES_PER_CALL:
            raise BuildError("messages_per_call must be exactly 1", stage=stage)
        if any(msg.get("role") == "system" for msg in messages_a + messages_b):
            raise BuildError("A system message is present but must be absent", stage=stage)

        output_label = "Yes" if answer_bool else "No"
        stratum_label = "Yes" if answer_bool else "No"
        selection_hash = ac.selection_hash(seed, row_index)
        if selection_hash != selection_entry["hash"]:
            raise BuildError(
                "Recomputed selection hash differs from recorded selection hash",
                stage="selection",
                details={"row_index": row_index},
            )
        fold_value = int(selection_hash, 16) % ac.FOLD_K
        if fold_value != 0:
            raise BuildError(
                "Selected row fold is not 0",
                stage="selection",
                details={"row_index": row_index, "fold_value": fold_value},
            )

        example = {
            "input": prompt_a,
            "output": output_label,
            "metadata_fold": ac.METADATA_FOLD,
            "metadata_item_id": str(row_index),
            "metadata_row_index": int(row_index),
            "metadata_question": question,
            "metadata_passage": passage,
            "metadata_gold_answer_bool": answer_bool,
            "metadata_gold_label": output_label,
            "metadata_stratum": stratum_label,
            "metadata_selection_rank": int(selection_entry["rank"]),
            "metadata_selection_hash": selection_hash,
            "metadata_call_id_a": f"{row_index}a",
            "metadata_call_id_b": f"{row_index}b",
            "metadata_prompt_a": prompt_a,
            "metadata_prompt_b": prompt_b,
            "metadata_prompt_sha256_a": sha_a,
            "metadata_prompt_sha256_b": sha_b,
            "metadata_prompt_bytes_a": int(bytes_len_a),
            "metadata_prompt_bytes_b": int(bytes_len_b),
            "metadata_prompts_byte_identical": True,
        }
        examples.append(example)
        max_prompt_bytes = max(max_prompt_bytes, bytes_len_a)

    if len(examples) != ac.N_ITEMS:
        raise BuildError(
            "Example list does not contain n items",
            stage=stage,
            details={"expected": ac.N_ITEMS, "observed": len(examples)},
        )
    row_indices_in_order = [example["metadata_row_index"] for example in examples]
    if row_indices_in_order != sorted(row_indices_in_order):
        raise BuildError(
            "Examples are not sorted by ascending numeric row_index",
            stage=stage,
            details={"row_indices": row_indices_in_order},
        )

    logger.info(
        "Prompt construction: built prompt_a/prompt_b independently for {} items; "
        "all byte-identical={} max_prompt_bytes={} expected={}",
        len(examples),
        all(ex["metadata_prompts_byte_identical"] for ex in examples),
        max_prompt_bytes,
        ac.EXPECTED_PROMPT_MAX_BYTES,
    )
    if max_prompt_bytes != ac.EXPECTED_PROMPT_MAX_BYTES:
        raise BuildError(
            "max_prompt_bytes does not match verified expected value",
            stage=stage,
            details={"expected": ac.EXPECTED_PROMPT_MAX_BYTES, "observed": max_prompt_bytes},
        )

    prompt_meta = {
        "template": ac.PROMPT_TEMPLATE,
        "template_expression": ac.PROMPT_TEMPLATE_EXPRESSION,
        "message_role": ac.PROMPT_MESSAGE_ROLE,
        "message_shape": ac.PROMPT_MESSAGE_SHAPE,
        "messages_per_call": ac.PROMPT_MESSAGES_PER_CALL,
        "no_system_message": ac.PROMPT_NO_SYSTEM_MESSAGE,
        "call_id_pattern": ac.PROMPT_CALL_ID_PATTERN,
        "max_prompt_bytes": int(max_prompt_bytes),
        "sha256_encoding": ac.PROMPT_SHA256_ENCODING,
    }
    return examples, prompt_meta


# ---------------------------------------------------------------------------
# Metadata assembly helpers
# ---------------------------------------------------------------------------
def safe_rel_display(path_value: str | Path, base_dir: Path) -> str:
    """Produce a relative display path without ever leaking an absolute server path."""
    path = Path(path_value)
    try:
        return ac.relative_posix(path, base_dir)
    except ValueError:
        return path.name or "<external path omitted>"


def build_retrieval_method(args: argparse.Namespace, source_state: Mapping[str, Any]) -> str:
    pinned_part = (
        f"pinned huggingface_hub.hf_hub_download of {ac.PARQUET_PATH} from "
        f"{args.dataset_repo}@{args.dataset_revision} (repo_type=dataset)"
    )
    skill_part = None
    if source_state.get("skill_exists") and source_state.get("skill_info"):
        skill_part = f"skill-download JSON {source_state['skill_info']['path']}"
    if source_state["pinned_available"] and skill_part:
        return (
            f"{pinned_part} plus {skill_part} cross-checked row-by-row; "
            "pinned parquet rows authoritative"
        )
    if source_state["pinned_available"] and not skill_part:
        return f"{pinned_part}; pinned parquet rows authoritative"
    if not source_state["pinned_available"] and skill_part:
        return (
            f"{skill_part} fallback (pinned parquet unavailable: pinned_parquet_unavailable); "
            "skill-download rows authoritative after fingerprint verification"
        )
    # unreachable after load_source_rows hard checks; kept explicit for completeness
    return pinned_part


def build_retrieval_steps(
    args: argparse.Namespace,
    source_state: Mapping[str, Any],
    card_info: Mapping[str, Any],
    hub_state: Mapping[str, Any],
    token_files_state: Mapping[str, Any],
    tokenizer_state: Mapping[str, Any],
    variant_classes: Mapping[str, Any],
    selection_state: Mapping[str, Any],
    prompt_meta: Mapping[str, Any],
    hf_cache_rel: str,
    base_dir: Path,
) -> list[str]:
    steps: list[str] = []

    if source_state["pinned_available"]:
        steps.append(
            f"Downloaded pinned parquet '{ac.PARQUET_PATH}' from {args.dataset_repo}@"
            f"{args.dataset_revision} (repo_type=dataset, config={args.dataset_config}, "
            f"split={args.dataset_split}) via huggingface_hub.hf_hub_download("
            f"cache_dir='{hf_cache_rel}'); verified size_bytes="
            f"{source_state['pinned_observed_size_bytes']} and sha256="
            f"{source_state['pinned_observed_sha256']} against pinned constants "
            f"(expected size_bytes={ac.PARQUET_SIZE_BYTES}, sha256={ac.PARQUET_SHA256})."
        )
    else:
        steps.append(
            f"Pinned parquet '{ac.PARQUET_PATH}' from {args.dataset_repo}@"
            f"{args.dataset_revision} was unavailable ({source_state['pinned_failure_error']}); "
            "warning pinned_parquet_unavailable recorded; rows obtained from skill-download JSON fallback."
        )

    if source_state["skill_exists"] and source_state.get("skill_info"):
        skill = source_state["skill_info"]
        tail = (
            " and compared row-by-row with pinned parquet rows: all rows identical in "
            "question/passage strings and bool answer; full-pool fingerprints equal; "
            "pinned parquet rows remain authoritative."
            if source_state["skill_crosschecked_against_pinned"]
            else "; pinned parquet unavailable, so this skill-download JSON was the sole available row source."
        )
        steps.append(
            f"Loaded skill-download JSON '{skill['path']}' (sha256={skill['sha256']} "
            f"size_bytes={skill['size_bytes']} row_count={skill['row_count']})" + tail
        )
    else:
        steps.append(
            "Skill-download JSON was not present at '"
            f"{safe_rel_display(args.pool_file, base_dir)}'; rows came solely from pinned parquet."
        )

    if source_state["pinned_available"]:
        steps.append(
            "Read pinned parquet with pyarrow.parquet.read_table(path).to_pylist() in native order; "
            "assigned row_index 0..3269 before any transformation; row_order remains native validation order."
        )

    steps.append(
        f"Validated source pool hard checks: rows_total={source_state['row_count']} "
        f"gold_yes={source_state['gold_yes_count']} gold_no={source_state['gold_no_count']} "
        f"passage_max_chars={source_state['passage_max_chars']} "
        f"passage_min_chars={source_state['passage_min_chars']} "
        f"question_max_chars={source_state['question_max_chars']}; "
        f"full_pool_fingerprint_sha256={source_state['full_pool_fingerprint_sha256']} "
        f"equals expected {ac.EXPECTED_FULL_POOL_FINGERPRINT_SHA256}; "
        f"answer_encoding_converted_from_int={source_state['answer_encoding_converted_from_int']}."
    )

    steps.append(
        f"Downloaded dataset card '{ac.DATASET_CARD_PATH}' from {args.dataset_repo}@"
        f"{args.dataset_revision} (repo_type=dataset) via huggingface_hub.hf_hub_download("
        f"cache_dir='{hf_cache_rel}'); verified size_bytes={card_info['size_bytes']} "
        f"sha256={card_info['sha256']}; parsed YAML frontmatter license='{card_info['license']}', "
        "license statement and URL match verified values; citation block contains "
        "clark2019boolq and NAACL; copied card bytes to "
        f"'{ac.DATASET_CARD_LOCAL_COPY}'."
    )

    hub_verified = bool(hub_state.get("verified"))
    if hub_verified:
        steps.append(
            f"HfApi.dataset_info({args.dataset_repo}, revision={args.dataset_revision}) and "
            f"HfApi.model_info for {args.tokenizer_repo}@{args.tokenizer_revision} and "
            f"{args.base_repo}@{args.base_revision} succeeded; resolved pinned SHAs "
            f"dataset={hub_state.get('dataset_resolved_sha')} "
            f"instruct={hub_state.get('tokenizer_resolved_sha')} "
            f"base={hub_state.get('base_resolved_sha')}; hub_api_verified=true."
        )
    else:
        if hub_state.get("skipped"):
            reason = "hub_api_check_skipped"
        else:
            errors = hub_state.get("errors") or []
            reason = "; ".join(str(err) for err in errors) or "Hub API verification incomplete"
        steps.append(
            f"Hub API check incomplete ({reason}); hub_api_verified=false and warning recorded; "
            "pinned files verified by SHA-256 continued without hard failure."
        )

    steps.append(
        f"Downloaded tokenizer artifacts for {args.tokenizer_repo}@{args.tokenizer_revision} via "
        f"huggingface_hub.hf_hub_download(cache_dir='{hf_cache_rel}'): tekken.json, tokenizer.json, "
        "tokenizer_config.json, special_tokens_map.json, vocab.json, merges.txt; plus Base "
        f"tokenizer artifacts for {args.base_repo}@{args.base_revision}; every artifact size_bytes "
        "and sha256 verified against pinned constants (no .safetensors downloaded)."
    )

    base_cmp = token_files_state["base_repo_comparison"]
    steps.append(
        f"Base tokenizer comparison: tekken.json identical_to_instruct="
        f"{base_cmp['tekken_json']['identical_to_instruct']} sha256={base_cmp['tekken_json']['sha256']}; "
        f"tokenizer.json identical_to_instruct={base_cmp['tokenizer_json']['identical_to_instruct']} "
        f"sha256={base_cmp['tokenizer_json']['sha256']}; tokenizer_config.json "
        f"identical_to_instruct={base_cmp['tokenizer_config_json']['identical_to_instruct']} "
        f"base_sha256={base_cmp['tokenizer_config_json']['base_sha256']} "
        f"instruct_sha256={base_cmp['tokenizer_config_json']['instruct_sha256']}; decision: Instruct tokenizer selected."
    )

    steps.append(
        f"Loaded primary tokenizer via {tokenizer_state['loader_description']}: "
        f"tokenizer_class={tokenizer_state['tokenizer_class']} backend={tokenizer_state['backend']} "
        f"backend_tokenizer_class={tokenizer_state['backend_tokenizer_class']} "
        f"backend_tokenizer_version={tokenizer_state['backend_tokenizer_version']} "
        f"tekkenizer_class={tokenizer_state['tekkenizer_class']} "
        f"tekkenizer_version={tokenizer_state['tekkenizer_version']} using cached tekken.json "
        f"(sha256={tokenizer_state['tekkenizer_file_sha256']}); len={tokenizer_state['tokenizer_len']} "
        f"vocab_size={tokenizer_state['vocab_size']} get_vocab_entries={tokenizer_state['get_vocab_entries']} "
        f"all_special_ids count={tokenizer_state['special_ids_count']} min={tokenizer_state['special_ids_min']} "
        f"max={tokenizer_state['special_ids_max']}."
    )

    enumeration = variant_classes["enumeration"]
    counts = variant_classes["counts"]
    steps.append(
        f"Enumerated {enumeration['ids_enumerated']} token ids ({enumeration['id_min']}.."
        f"{enumeration['id_max']}, contiguous={enumeration['id_range_contiguous']}) and decoded each with "
        "tokenizer.decode([id], skip_special_tokens=False, clean_up_tokenization_spaces=False); "
        f"decode_error_ids={enumeration['decode_error_ids']}; class counts Yes={counts['Yes']} "
        f"No={counts['No']}; table_sha256={variant_classes['table_sha256']} equals expected; "
        f"canonical probes all found={enumeration['canonical_probe']['all_canonical_probes_found']}; "
        f"tokenizers.Tokenizer.from_file cross-check vocab_size="
        f"{enumeration['tokenizer_json_crosscheck']['vocab_size']} ids_enumerated="
        f"{enumeration['tokenizer_json_crosscheck']['ids_enumerated']} class_token_ids_match_primary="
        f"{enumeration['tokenizer_json_crosscheck']['class_token_ids_match_primary']}."
    )

    steps.append(
        f"Applied deterministic selection: seed='{args.seed}', n={args.n}, per_stratum={args.per_stratum}, "
        f"hash_ties={selection_state['hash_ties']}; selected item_ids={selection_state['item_ids']} sorted numeric ascending; "
        f"fold_k={ac.FOLD_K} (int(h(i),16) % 1 = 0); examples sorted by ascending numeric row_index; "
        f"prompt_a and prompt_b built independently (byte-identical); max_prompt_bytes={prompt_meta['max_prompt_bytes']}."
    )

    steps.append(
        "Assembled exp_sel_data_out-shaped output with top-level keys metadata and datasets (one dataset "
        "group named google/boolq with 30 examples); metadata carries variant_classes and fold_k. "
        "Wrote full_data_out.json "
        "(zero model calls, zero cost)."
    )
    return steps


def build_source_metadata(
    args: argparse.Namespace,
    source_state: Mapping[str, Any],
    card_info: Mapping[str, Any],
    hub_state: Mapping[str, Any],
    hf_cache_rel: str,
    base_dir: Path,
    retrieval_method: str,
    retrieval_steps: list[str],
    retrieval_warnings: list[str],
) -> dict[str, Any]:
    hub_verified = bool(hub_state.get("verified"))
    dataset_revision_status = revision_status_text(
        "HfApi.dataset_info",
        args.dataset_revision,
        hub_state.get("dataset_resolved_sha"),
        hub_verified,
        hub_state,
    )

    skill_info = source_state.get("skill_info")
    if skill_info is not None:
        if source_state["skill_crosschecked_against_pinned"]:
            skill_note = (
                "Skill-download JSON under scratch/ is a local copy of google/boolq default "
                "validation retrieved via the skill download path; it was used only as a second "
                "retrieval path and compared row-by-row with the pinned parquet rows (identical "
                "question/passage strings and bool answers; fingerprints equal). Pinned parquet "
                "rows remain authoritative; the file lives under scratch/ and is not part of the "
                "published artifact."
            )
        else:
            skill_note = (
                "Pinned parquet download was unavailable; rows were taken from the skill-download "
                "JSON under scratch/ after verifying the full-pool fingerprint against the pinned "
                "expected value; warning pinned_parquet_unavailable recorded. The file lives under "
                "scratch/ and is not part of the published artifact."
            )
    else:
        skill_note = (
            "Skill-download JSON was not available; rows came solely from the pinned parquet "
            "download path."
        )

    source = {
        "repo": args.dataset_repo,
        "config": args.dataset_config,
        "split": args.dataset_split,
        "revision": args.dataset_revision,
        "revision_status": dataset_revision_status,
        "retrieval_method": retrieval_method,
        "retrieval_steps": retrieval_steps,
        "license": card_info["license"],
        "license_url": card_info["license_url"],
        "license_text": card_info["license_text"],
        "license_source": ac.CARD_LICENSE_SOURCE_TEXT,
        "citation": card_info["citation"],
        "citation_short": ac.CITATION_SHORT,
        "paper_url": ac.PAPER_URL,
        "source_repository_url": ac.SOURCE_REPOSITORY_URL,
        "rows_total": int(source_state["row_count"]),
        "gold_yes": int(source_state["gold_yes_count"]),
        "gold_no": int(source_state["gold_no_count"]),
        "passage_max_chars": int(source_state["passage_max_chars"]),
        "passage_min_chars": int(source_state["passage_min_chars"]),
        "question_max_chars": int(source_state["question_max_chars"]),
        "fields": list(ac.DATASET_FIELDS),
        "field_types": dict(ac.DATASET_FIELD_TYPES),
        "full_pool_fingerprint_sha256": source_state["full_pool_fingerprint_sha256"],
        "full_pool_fingerprint_rule": ac.FULL_POOL_FINGERPRINT_RULE,
        "row_order": ac.ROW_ORDER_TEXT,
        "dataset_parquet_file": {
            "path_in_repo": ac.PARQUET_PATH,
            "revision": args.dataset_revision,
            "sha256": ac.PARQUET_SHA256,
            "size_bytes": int(ac.PARQUET_SIZE_BYTES),
        },
        "dataset_card": {
            "path_in_repo": ac.DATASET_CARD_PATH,
            "revision": args.dataset_revision,
            "sha256": ac.DATASET_CARD_SHA256,
            "size_bytes": int(ac.DATASET_CARD_SIZE_BYTES),
            "local_copy": ac.DATASET_CARD_LOCAL_COPY,
        },
        "skill_download_file": skill_info if skill_info is not None else None,
        "skill_download_note": skill_note,
        "hub_api_verified": hub_verified,
        "retrieval_warnings": list(retrieval_warnings),
    }
    if source_state.get("answer_encoding_converted_from_int"):
        source["source_answer_encoding_converted_from_int"] = True
        logger.warning("Recorded source_answer_encoding_converted_from_int=true in source metadata")
    return source


def build_selection_metadata(
    args: argparse.Namespace,
    selection_state: Mapping[str, Any],
) -> dict[str, Any]:
    selection = {
        "seed": args.seed,
        "n": int(args.n),
        "gold_yes": int(selection_state["gold_yes_selected"]),
        "gold_no": int(selection_state["gold_no_selected"]),
        "rule_text": ac.SELECTION_RULE_TEXT,
        "hash_formula": ac.HASH_FORMULA_TEXT,
        "fold_k": int(ac.FOLD_K),
        "fold_rule": ac.FOLD_RULE_TEXT,
        "item_ids": list(selection_state["item_ids"]),
        "selection_strata": {
            "Yes": list(selection_state["selection_strata"]["Yes"]),
            "No": list(selection_state["selection_strata"]["No"]),
        },
        "hash_ties": int(selection_state["hash_ties"]),
        "hash_tie_details": list(selection_state["hash_tie_details"]),
        "fold_flag": int(0),
    }
    return selection


def build_protocol_reference() -> dict[str, Any]:
    reference_values = {
        key: (list(value) if isinstance(value, list) else value)
        for key, value in ac.PROTOCOL_REFERENCE_VALUES.items()
    }
    return {
        "note": ac.PROTOCOL_REFERENCE_NOTE,
        "reference_values": reference_values,
        "restatement_verbatim": ac.PROTOCOL_STEP8_TEXT,
    }


def build_top_metadata(
    args: argparse.Namespace,
    source_state: Mapping[str, Any],
    card_info: Mapping[str, Any],
    hub_state: Mapping[str, Any],
    token_files_state: Mapping[str, Any],
    tokenizer_state: Mapping[str, Any],
    variant_classes: Mapping[str, Any],
    selection_state: Mapping[str, Any],
    prompt_meta: Mapping[str, Any],
    hf_cache_rel: str,
    base_dir: Path,
) -> dict[str, Any]:
    retrieval_warnings: list[str] = []
    for warning in source_state.get("warnings") or []:
        retrieval_warnings.append(str(warning))
    for warning in hub_state.get("warnings") or []:
        retrieval_warnings.append(str(warning))
    for warning in token_files_state.get("warnings") or []:
        if str(warning) not in retrieval_warnings:
            retrieval_warnings.append(str(warning))

    missing_probes = variant_classes["enumeration"]["canonical_probe"]["missing"]
    if missing_probes and not variant_classes["enumeration"]["canonical_probe"]["all_canonical_probes_found"]:
        retrieval_warnings.append(f"canonical_probe_missing: {missing_probes}")
    if selection_state["hash_ties"]:
        retrieval_warnings.append(f"selection_hash_ties: {selection_state['hash_ties']}")
    if selection_state["hash_tie_details"]:
        retrieval_warnings.append("selection_hash_ties_details_recorded_in_selection_hash_tie_details")

    retrieval_method = build_retrieval_method(args, source_state)
    retrieval_steps = build_retrieval_steps(
        args=args,
        source_state=source_state,
        card_info=card_info,
        hub_state=hub_state,
        token_files_state=token_files_state,
        tokenizer_state=tokenizer_state,
        variant_classes=variant_classes,
        selection_state=selection_state,
        prompt_meta=prompt_meta,
        hf_cache_rel=hf_cache_rel,
        base_dir=base_dir,
    )
    source_meta = build_source_metadata(
        args=args,
        source_state=source_state,
        card_info=card_info,
        hub_state=hub_state,
        hf_cache_rel=hf_cache_rel,
        base_dir=base_dir,
        retrieval_method=retrieval_method,
        retrieval_steps=retrieval_steps,
        retrieval_warnings=retrieval_warnings,
    )
    selection_meta = build_selection_metadata(args, selection_state)

    metadata = {
        "artifact_id": ac.ARTIFACT_ID,
        "artifact_type": ac.ARTIFACT_TYPE,
        "build_status": ac.BUILD_STATUS_OK,
        "generated_at_utc": ac.iso_utc_now(),
        "source": source_meta,
        "selection": selection_meta,
        "prompt": dict(prompt_meta),
        "protocol_reference": build_protocol_reference(),
        "validation": {
            "report_file": "validation_report.json",
            "hard_checks": "see validation_report.json",
        },
        "variant_classes": variant_classes,
        "fold_k": int(ac.FOLD_K),
    }
    return metadata


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def run_build(
    args: argparse.Namespace,
    base_dir: Path,
    out_dir: Path,
    hf_cache_dir: Path,
) -> dict[str, Any]:
    """Perform all stages in memory, write deliverables only after hard checks pass."""
    base_dir = base_dir.resolve()
    out_dir = ensure_inside_base(out_dir, base_dir, "--out-dir")
    hf_cache_dir = ensure_inside_base(hf_cache_dir, base_dir, "--hf-cache-dir")
    out_dir.mkdir(parents=True, exist_ok=True)
    hf_cache_dir.mkdir(parents=True, exist_ok=True)
    hf_cache_rel = ac.relative_posix(hf_cache_dir, base_dir)

    logger.info("Workspace base (relative root)={} out_dir_rel={}", base_dir.name, ac.relative_posix(out_dir, base_dir))
    logger.info("HF cache dir relative={}", hf_cache_rel)

    source_state = load_source_rows(args, hf_cache_dir, base_dir)

    card_info = fetch_dataset_card(args, hf_cache_dir, out_dir, base_dir)

    hub_state = hub_api_check(args, bool(args.skip_hub_api_check), base_dir)

    token_files_state = download_tokenizer_artifacts(
        args, hf_cache_dir, base_dir, hub_state
    )

    tokenizer_state = inspect_primary_tokenizer(
        args, hf_cache_dir, base_dir, token_files_state["paths"]
    )

    variant_classes = build_variant_classes(
        args, hf_cache_dir, base_dir, tokenizer_state, token_files_state, hub_state
    )

    selection_state = deterministic_selection(
        source_state["rows"], args.seed, args.n, args.per_stratum
    )

    examples, prompt_meta = build_examples(
        source_state["rows"], selection_state["selected_sorted"], args.seed, base_dir
    )

    metadata = build_top_metadata(
        args=args,
        source_state=source_state,
        card_info=card_info,
        hub_state=hub_state,
        token_files_state=token_files_state,
        tokenizer_state=tokenizer_state,
        variant_classes=variant_classes,
        selection_state=selection_state,
        prompt_meta=prompt_meta,
        hf_cache_rel=hf_cache_rel,
        base_dir=base_dir,
    )

    data = {
        "metadata": metadata,
        "datasets": [
            {
                "dataset": ac.OUTPUT_DATASET_NAME,
                "examples": examples,
            }
        ],
    }

    # Exact exp_sel_data_out top-level / dataset-group / row shape checks before writing
    if list(data.keys()) != ["metadata", "datasets"]:
        raise BuildError("Top-level output keys must be metadata and datasets", stage="assemble_output")
    if not isinstance(data["metadata"], dict):
        raise BuildError("Top-level metadata must be an object", stage="assemble_output")
    if data["metadata"].get("variant_classes") is not variant_classes or not isinstance(variant_classes, dict):
        raise BuildError("metadata.variant_classes missing or wrong type", stage="assemble_output")
    if data["metadata"].get("fold_k") != int(ac.FOLD_K) or type(data["metadata"].get("fold_k")) is not int:
        raise BuildError("metadata.fold_k missing or wrong type", stage="assemble_output")
    if not isinstance(data["datasets"], list) or len(data["datasets"]) != 1:
        raise BuildError("datasets must be a list containing exactly one dataset group", stage="assemble_output")
    group = data["datasets"][0]
    if not isinstance(group, dict) or list(group.keys()) != ["dataset", "examples"]:
        raise BuildError("Dataset group keys must be exactly dataset and examples", stage="assemble_output")
    if group.get("dataset") != ac.OUTPUT_DATASET_NAME:
        raise BuildError("Dataset group name mismatch", stage="assemble_output")
    rows = group.get("examples")
    if not isinstance(rows, list) or len(rows) != ac.N_ITEMS:
        raise BuildError("Output examples length is not 30", stage="assemble_output")
    expected_example_keys = [
        "input",
        "output",
        "metadata_fold",
        "metadata_item_id",
        "metadata_row_index",
        "metadata_question",
        "metadata_passage",
        "metadata_gold_answer_bool",
        "metadata_gold_label",
        "metadata_stratum",
        "metadata_selection_rank",
        "metadata_selection_hash",
        "metadata_call_id_a",
        "metadata_call_id_b",
        "metadata_prompt_a",
        "metadata_prompt_b",
        "metadata_prompt_sha256_a",
        "metadata_prompt_sha256_b",
        "metadata_prompt_bytes_a",
        "metadata_prompt_bytes_b",
        "metadata_prompts_byte_identical",
    ]
    for example in rows:
        if not isinstance(example, dict) or list(example.keys()) != expected_example_keys:
            raise BuildError(
                "Example row keys/order do not match the exp_sel_data_out example shape",
                stage="assemble_output",
                details={
                    "row_index": example.get("metadata_row_index") if isinstance(example, dict) else None,
                    "keys": list(example.keys()) if isinstance(example, dict) else None,
                },
            )
        if not isinstance(example.get("input"), str) or not isinstance(example.get("output"), str):
            raise BuildError("Example input/output must be strings", stage="assemble_output")
        if "metadata" in example or "dataset" in example or "split" in example or "context" in example:
            raise BuildError("Example row contains a forbidden nested/group-level key", stage="assemble_output")

    output_text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if str(base_dir) in output_text:
        raise BuildError(
            "Refusing to write full_data_out.json: absolute workspace path present in deliverable",
            stage="assemble_output",
        )

    out_path = out_dir / OUT_FILE_NAME
    out_path.write_text(output_text, encoding="utf-8")
    out_file_sha = ac.sha256_file(out_path)
    out_file_size = os.path.getsize(out_path)
    logger.info(
        "Wrote {}: size_bytes={} sha256={} encoding UTF-8 trailing newline; JSON dumps ensure_ascii=False indent=2",
        ac.relative_posix(out_path, base_dir),
        out_file_size,
        out_file_sha,
    )

    stale_failure = out_dir / FAILURE_FILE_NAME
    if stale_failure.exists():
        stale_failure.unlink()
        logger.info("Removed stale failure_report.json after successful build")

    warnings_final = list(metadata["source"]["retrieval_warnings"])
    summary = {
        "artifact_id": ac.ARTIFACT_ID,
        "output_file_rel": ac.relative_posix(out_path, base_dir),
        "output_file_sha256": out_file_sha,
        "output_file_size_bytes": out_file_size,
        "rows_total": source_state["row_count"],
        "gold_yes": source_state["gold_yes_count"],
        "gold_no": source_state["gold_no_count"],
        "full_pool_fingerprint_sha256": source_state["full_pool_fingerprint_sha256"],
        "question_max_chars": source_state["question_max_chars"],
        "passage_max_chars": source_state["passage_max_chars"],
        "passage_min_chars": source_state["passage_min_chars"],
        "item_ids": selection_state["item_ids"],
        "selection_strata": selection_state["selection_strata"],
        "hash_ties": selection_state["hash_ties"],
        "max_prompt_bytes": prompt_meta["max_prompt_bytes"],
        "variant_counts": variant_classes["counts"],
        "table_sha256": variant_classes["table_sha256"],
        "canonical_probe_member_ids": {
            p["probe"]: p["member_token_id"]
            for p in variant_classes["enumeration"]["canonical_probe"]["probes"]
        },
        "all_canonical_probes_found": variant_classes["enumeration"]["canonical_probe"]["all_canonical_probes_found"],
        "tokenizer_class": tokenizer_state["tokenizer_class"],
        "backend_tokenizer_class": tokenizer_state["backend_tokenizer_class"],
        "tokenizer_revision": args.tokenizer_revision,
        "tokenizer_files": token_files_state["files"],
        "hub_api_verified": bool(hub_state.get("verified")),
        "retrieval_warnings": warnings_final,
        "provenance_local_copy": ac.DATASET_CARD_LOCAL_COPY,
    }
    return summary


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(DEFAULT_LOG_FILE)
    logger.info("Starting build_dataset.py for artifact_id={} artifact_type=dataset", ac.ARTIFACT_ID)

    base_dir = BASE_DIR.resolve()
    out_dir = Path(args.out_dir).resolve()
    try:
        out_dir.relative_to(base_dir)
    except ValueError:
        logger.error("--out-dir resolves outside the workspace directory; refusing to write any output")
        return 1
    hf_cache_dir = Path(args.hf_cache_dir).resolve()

    try:
        assert_cli_matches_pinned(args)
        summary = run_build(args, base_dir, out_dir, hf_cache_dir)
        logger.info(
            "BUILD_SUCCESS artifact_id={} output_file={} file_sha256={} file_size_bytes={} "
            "rows_total={} gold_yes={} gold_no={} passage_max_chars={} passage_min_chars={} "
            "question_max_chars={} full_pool_fingerprint_sha256={} item_ids={} selection_strata={} "
            "max_prompt_bytes={} variant_counts={} table_sha256={} tokenizer_class={} "
            "tokenizer_revision={} hub_api_verified={} warnings={} provenance_copy={}",
            summary["artifact_id"],
            summary["output_file_rel"],
            summary["output_file_sha256"],
            summary["output_file_size_bytes"],
            summary["rows_total"],
            summary["gold_yes"],
            summary["gold_no"],
            summary["passage_max_chars"],
            summary["passage_min_chars"],
            summary["question_max_chars"],
            summary["full_pool_fingerprint_sha256"],
            summary["item_ids"],
            summary["selection_strata"],
            summary["max_prompt_bytes"],
            summary["variant_counts"],
            summary["table_sha256"],
            summary["tokenizer_class"],
            summary["tokenizer_revision"],
            summary["hub_api_verified"],
            summary["retrieval_warnings"],
            summary["provenance_local_copy"],
        )
        return 0
    except BuildError as exc:
        logger.error("BUILD_FAILED stage={} error={} details={}", exc.stage, exc.message, exc.details)
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            remove_stale_outputs(out_dir, remove_failure=True)
            report_path = write_failure_report(out_dir, base_dir, exc.stage, exc.message, exc.details)
            logger.info("Failure report written: {}", ac.relative_posix(report_path, base_dir))
        except Exception as write_exc:  # pragma: no cover
            logger.error("Could not write failure_report.json: {}", sanitize_value(write_exc, base_dir))
        return 1
    except Exception as exc:  # unexpected exception => failure_report.json + exit 1
        logger.opt(exception=True).error("BUILD_FAILED unexpected error: {}", sanitize_value(exc, base_dir))
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            remove_stale_outputs(out_dir, remove_failure=True)
            details = {
                "error_type": type(exc).__name__,
                "message": sanitized_exception(exc, base_dir),
            }
            report_path = write_failure_report(
                out_dir, base_dir, "unexpected", sanitized_exception(exc, base_dir), details
            )
            logger.info("Failure report written: {}", ac.relative_posix(report_path, base_dir))
        except Exception as write_exc:  # pragma: no cover
            logger.error("Could not write failure_report.json: {}", sanitize_value(write_exc, base_dir))
        return 1


if __name__ == "__main__":
    sys.exit(main())
