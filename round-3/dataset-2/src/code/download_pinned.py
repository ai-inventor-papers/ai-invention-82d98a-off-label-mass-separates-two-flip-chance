#!/usr/bin/env python3
"""Download the pinned google/boolq validation parquet + card and the pinned
Mistral-Nemo-Instruct-2407 tokenizer text files into scratch/hf, verifying
exact byte size and SHA-256 against pinned constants.

No model weights are fetched; no network call is made outside huggingface.co.
Run from the workspace root with: .venv/bin/python -I code/download_pinned.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SCRATCH = BASE_DIR / "scratch"
HF_CACHE = SCRATCH / "hf" / "hub"

DATASET_REPO = "google/boolq"
DATASET_REV = "35b264d03638db9f4ce671b711558bf7ff0f80d5"
TOK_REPO = "mistralai/Mistral-Nemo-Instruct-2407"
TOK_REV = "04d8a90549d23fc6bd7f642064003592df51e9b3"

FILES = [
    # (repo_id, repo_type, revision, filename, expected_size, expected_sha256, role)
    (DATASET_REPO, "dataset", DATASET_REV, "data/validation-00000-of-00001.parquet",
     1257630, "52355d11524b4b874a9b9dcc278feb10f672d52c4f4eff9872e695ede59820f8",
     "BoolQ validation split parquet"),
    (DATASET_REPO, "dataset", DATASET_REV, "README.md",
     6570, "07447668f46c7c1e62e24b650ea2a73f1ab34f2b3759b1587c7b7a81b4bf1cf4",
     "BoolQ dataset card at pinned revision"),
    (TOK_REPO, "model", TOK_REV, "tekken.json",
     14801223, "eccd1665d2e477697c33cb7f0daa6f6dfefc57a0a6bceb66d4be52952f827516",
     "Mistral-Nemo-Instruct tekken vocabulary loaded by MistralCommonBackend"),
    (TOK_REPO, "model", TOK_REV, "tokenizer.json",
     9264445, "e11c71726323d33da7b8d6f6f269f1988931c0a52b7122bcdd8c05042974e0db",
     "HF-format tokenizer artifact (cross-check only)"),
    (TOK_REPO, "model", TOK_REV, "tokenizer_config.json",
     181297, "67f3aeef765b7d78012a081dba98efd4900cd2bac24eac182296841c7e2aef2a",
     "tokenizer config provenance"),
    (TOK_REPO, "model", TOK_REV, "special_tokens_map.json",
     414, "6fa06efa2785e450051989a6f8fb4416b10149ded485ddd3f127a40734f5cfd0",
     "special tokens map provenance"),
    (TOK_REPO, "model", TOK_REV, "vocab.json",
     2472536, "8572e8853a6b2f2d830de4afa15d43c49257d367abf3c5fd2f6f7687bcd8f63d",
     "vocab provenance"),
    (TOK_REPO, "model", TOK_REV, "merges.txt",
     3127378, "4e4d41c64d2ed2e26713ae7af7c958b07df532a6f4498dffa9a2cf7f4c6c0aa6",
     "merges provenance"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(SCRATCH / "download_manifest.json"))
    args = ap.parse_args()
    from huggingface_hub import hf_hub_download

    records = []
    ok = True
    for repo_id, repo_type, revision, filename, exp_size, exp_sha, role in FILES:
        path = hf_hub_download(
            repo_id=repo_id,
            repo_type=repo_type,
            revision=revision,
            filename=filename,
            cache_dir=str(HF_CACHE),
        )
        p = Path(path)
        size = p.stat().st_size
        sha = sha256_file(p)
        passed = (size == exp_size and sha == exp_sha)
        ok = ok and passed
        rec = {
            "repo_id": repo_id,
            "repo_type": repo_type,
            "revision": revision,
            "filename": filename,
            "local_path_relative": p.resolve().relative_to(BASE_DIR.resolve()).as_posix(),
            "size_bytes": size,
            "sha256": sha,
            "expected_size_bytes": exp_size,
            "expected_sha256": exp_sha,
            "role": role,
            "pass": passed,
        }
        records.append(rec)
        print(f"[{'PASS' if passed else 'FAIL'}] {repo_id}@{revision} {filename} "
              f"size={size} sha256={sha}")
    out = {"downloads": records, "all_pass": ok}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out} all_pass={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
