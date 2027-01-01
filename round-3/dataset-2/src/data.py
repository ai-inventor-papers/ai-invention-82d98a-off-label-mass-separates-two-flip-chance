#!/usr/bin/env python3
"""Single-dataset entrypoint for the BoolQ prompt and token-class package.

This script makes the one delivered dataset group available as
full_data_out.json. All paths are anchored on this file's folder. Pinned
inputs are looked up under scratch/hf/hub; when the download manifest or a
cached file is missing, they are downloaded with the pinned revision and
SHA-256 checks into scratch/hf. The build reads the verified files, recomputes
the 30-row selection and 60 call examples, checks the pinned constants, and
writes experiment_items.jsonl, variant_classes.json and full_data_out.json.

No model weights, torch, GPU, paid call, account key or output response file
is used. Run from the folder holding this file:
  .venv/bin/python -I data.py
  # or: uv run --offline --no-sync data.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CODE = ROOT / "code"
if str(CODE) not in sys.path:
    sys.path.insert(0, str(CODE))


def _downloads_present() -> bool:
    """True only when the download manifest names every cached file under scratch/hf."""
    manifest_path = ROOT / "scratch" / "download_manifest.json"
    if not manifest_path.is_file():
        return False
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except ValueError:
        return False
    downloads = manifest.get("downloads")
    if not isinstance(downloads, list) or not downloads or not manifest.get("all_pass"):
        return False
    for rec in downloads:
        rel = rec.get("local_path_relative")
        if not isinstance(rel, str) or not (ROOT / rel).is_file():
            return False
    return True


def _ensure_inputs() -> int:
    os.environ.setdefault("HF_HOME", str(ROOT / "scratch" / "hf"))
    os.environ.setdefault("HF_HUB_CACHE", str(ROOT / "scratch" / "hf" / "hub"))
    if _downloads_present():
        return 0
    script = CODE / "download_pinned.py"
    proc = subprocess.run([sys.executable, "-I", str(script)], cwd=str(ROOT))
    return proc.returncode


def main() -> int:
    rc = _ensure_inputs()
    if rc != 0:
        print("data.py: pinned input download failed; no outputs written", file=sys.stderr)
        return 1
    import build_dataset  # noqa: E402

    return build_dataset.main(["--root", str(ROOT)])


if __name__ == "__main__":
    raise SystemExit(main())
