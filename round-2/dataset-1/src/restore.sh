#!/usr/bin/env bash
# Restore the non-published local environment and raw downloads, rebuild the
# full artifact, regenerate mini/preview variants, and validate.
set -euo pipefail
cd "$(dirname "$0")"

uv venv .venv --python=3.12
uv pip install --python .venv/bin/python -r requirements.txt

mkdir -p scratch/logs scratch/datasets scratch/hf/hub
export HF_HOME="$PWD/scratch/hf"
export HF_HUB_CACHE="$PWD/scratch/hf/hub"

# Recreate the optional skill-download pool JSON (used by source metadata and
# live_source_pool_recheck); it is byte-identical to the pinned parquet rows.
# The skill path is the permitted aii-skill script path form.
.venv/bin/python /ai-inventor/.claude/skills/aii-hf-datasets/scripts/aii_hf_download_datasets.py \
  google/boolq \
  --config default --split validation \
  --revision 35b264d03638db9f4ce671b711558bf7ff0f80d5 \
  --output-dir scratch/datasets

# Verifies the pinned parquet/card/tokenizer artifact hashes and downloads them
# into scratch/hf/hub; writes full_data_out.json and provenance/boolq_card_at_revision.md.
.venv/bin/python build_dataset.py

# Regenerate mini/preview exactly as the aii-json formatter does when that skill
# is available; this inline fallback uses the shared exp_sel_data_out helpers.
.venv/bin/python - <<'PY'
import json
from pathlib import Path
import artifact_common as ac

full = json.loads(Path("full_data_out.json").read_text(encoding="utf-8"))
mini = ac.build_mini_payload(full)
preview = ac.build_preview_payload(full)
Path("mini_data_out.json").write_text(
    json.dumps(mini, ensure_ascii=False, indent=2), encoding="utf-8"
)
Path("preview_data_out.json").write_text(
    json.dumps(preview, ensure_ascii=False, indent=2), encoding="utf-8"
)
PY

.venv/bin/python validate_dataset.py
