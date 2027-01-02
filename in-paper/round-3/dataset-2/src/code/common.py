"""Small shared helpers for the re-emission dataset artifact.

Pure helpers (hash, normalization, selection hash, canonical table payload,
full-pool fingerprint, prompt builder) plus a check recorder. Imported by
build_dataset.py and validate_artifact.py. No network, no model call, no torch.
"""
from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: str | Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def normalize_token(decoded: str) -> str:
    """Exact four-step normalization declared by the protocol.

    s = decoded.strip(); s = s.rstrip('.,!?;:'); s = s.strip(); s = s.lower()
    """
    s = decoded.strip()
    s = s.rstrip(".,!?;:")
    s = s.strip()
    return s.lower()


def classify_token(decoded: str) -> str | None:
    s = normalize_token(decoded)
    if s == "yes":
        return "Yes"
    if s == "no":
        return "No"
    return None


def selection_hash(seed: str, row_index: int) -> str:
    """SHA-256 over UTF-8 bytes of '<seed>:<row_index>' (decimal, no leading zeros)."""
    return hashlib.sha256(f"{seed}:{int(row_index)}".encode("utf-8")).hexdigest()


def full_pool_fingerprint(rows: Sequence[Mapping[str, Any]]) -> str:
    """SHA-256 over UTF-8 bytes of newline-joined canonical JSON arrays.

    For every row in native order: json.dumps([question, passage, bool(answer)],
    ensure_ascii=False, separators=(',', ':')), joined with '\\n' (no trailing
    newline).
    """
    parts = [
        json.dumps(
            [row["question"], row["passage"], bool(row["answer"])],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        for row in rows
    ]
    return sha256_text("\n".join(parts))


def build_prompt(passage: str, question: str) -> str:
    """Template with real newlines and no trailing newline."""
    return (
        "Passage: "
        + passage
        + "\n\nQuestion: "
        + question
        + "\n\nAnswer only Yes or No."
    )


def canonical_table_payload(
    counts: Mapping[str, Any], members: Sequence[Mapping[str, Any]]
) -> str:
    payload = {"counts": dict(counts), "members": list(members)}
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def table_sha256(counts: Mapping[str, Any], members: Sequence[Mapping[str, Any]]) -> str:
    return sha256_text(canonical_table_payload(counts, members))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def json_dump(path: Path, obj: Any, *, indent: int | None = 2) -> bytes:
    if indent is None:
        text = json.dumps(obj, ensure_ascii=False, sort_keys=False, separators=(",", ":"))
    else:
        text = json.dumps(obj, ensure_ascii=False, sort_keys=False, indent=indent)
    data = (text + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data


def jsonl_dump(path: Path, objects: Iterable[dict[str, Any]]) -> bytes:
    """One compact UTF-8 JSON object per line, final newline, no blank lines."""
    lines = [
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        for obj in objects
    ]
    data = ("\n".join(lines) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_jsonl(path: str | Path) -> list[Any]:
    text = Path(path).read_text(encoding="utf-8")
    out: list[Any] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        out.append(json.loads(line))
    return out


def package_versions(names: Sequence[str]) -> dict[str, str]:
    import importlib.metadata as md

    out: dict[str, str] = {}
    for name in names:
        try:
            out[name] = md.version(name)
        except Exception:
            out[name] = "unknown"
    return out


def python_runtime() -> dict[str, Any]:
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "executable_basename": Path(sys.executable).name,
    }


class CheckRecorder:
    """Collect checks that print expected, observed and pass."""

    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def add(self, name: str, expected: Any, observed: Any, *, pass_: bool, note: str | None = None) -> bool:
        rec: dict[str, Any] = {
            "name": name,
            "expected": expected,
            "observed": observed,
            "pass": bool(pass_),
        }
        if note:
            rec["note"] = note
        self.checks.append(rec)
        return bool(pass_)

    def add_equality(self, name: str, expected: Any, observed: Any, *, note: str | None = None) -> bool:
        return self.add(name, expected, observed, pass_=(expected == observed), note=note)

    def add_condition(self, name: str, expected: Any, observed: Any, condition: bool, *, note: str | None = None) -> bool:
        return self.add(name, expected, observed, pass_=condition, note=note)

    def failed(self) -> list[dict[str, Any]]:
        return [c for c in self.checks if not c["pass"]]

    def summary(self) -> dict[str, Any]:
        return {
            "checks_total": len(self.checks),
            "checks_passed": sum(1 for c in self.checks if c["pass"]),
            "checks_failed": sum(1 for c in self.checks if not c["pass"]),
            "all_pass": all(c["pass"] for c in self.checks),
        }


class FailureReport(Exception):
    """Hard build failure carrying expected-vs-observed records."""

    def __init__(self, stage: str, message: str, failures: list[dict[str, Any]], checks: CheckRecorder, source_mode: str):
        super().__init__(message)
        self.stage = stage
        self.message = message
        self.failures = failures
        self.checks = checks
        self.source_mode = source_mode

    def as_dict(self) -> dict[str, Any]:
        return {
            "artifact_id": "dataset_iter3_dir2_1",
            "artifact_type": "dataset",
            "build_status": "failed",
            "source_mode": self.source_mode,
            "staged_source_found": False,
            "unchanged_no_download_claim": False,
            "failure_stage": self.stage,
            "failure_message": self.message,
            "expected_vs_observed": self.failures,
            "checks_total": len(self.checks.checks),
            "checks_passed": sum(1 for c in self.checks.checks if c["pass"]),
            "checks_failed": len(self.failures),
            "all_checks": self.checks.checks,
            "note": (
                "Hard failure: no fabricated manifest, full data or class table is written. "
                "Do not patch data to fit constants; inspect the named expected/observed values."
            ),
        }


def relative_posix(path: Path, root: Path) -> str:
    return Path(path).resolve().relative_to(root.resolve()).as_posix()
