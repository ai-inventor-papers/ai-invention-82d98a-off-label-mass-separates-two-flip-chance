## Reproduction instructions for dataset_iter2_dir2_1

These instructions describe the exact steps that produced the recorded outputs, so that a reader starting from a clone of the public repository can rebuild the same artifact. The recorded environment was Debian GNU/Linux 12 (bookworm), CPU-only, with no GPU. The same commands work on Ubuntu with Python 3.12 and the uv package manager installed.

### 1. Obtain the artifact folder

Clone the public repository and change into the artifact folder that contains `build_dataset.py`, `data.py`, `requirements.txt`, and the other shipped files. All paths below are relative to that folder.

```bash
cd <path-to-artifact-folder>
```

### 2. System prerequisites and Python environment

The recorded run used Python 3.12.14 in a virtual environment created with uv 0.6.14. No extra system packages were installed during the recorded run beyond the base Debian 12 image (which included git, curl, and CA certificates). On Ubuntu, ensure that Python 3.12 and uv are available.

Create the virtual environment and install the 59 pinned packages listed in `requirements.txt` (the same pins appear in `pyproject.toml`, which declares the project as dataset_iter2_dir2_1 version 1.0.0, requires-python >=3.12). Key package versions are transformers 5.27.1, tokenizers 0.23.3, mistral-common 1.13.1, huggingface_hub 2.9.0, datasets 5.2.0, pyarrow 27.0.0, numpy 2.3.5, pandas 3.1.2, loguru 0.8.0, python-dotenv 1.2.5, pyyaml 6.0.5, and httpx 0.29.0.

```bash
uv venv .venv --python=3.12
uv pip install --python .venv/bin/python -r requirements.txt
```

### 3. Environment variables and downloads

The build fetches public data from huggingface.co. Set the HuggingFace cache directories so that downloads land in a local scratch folder. An `HF_TOKEN` environment variable is accepted but not required for these public repositories. No OpenRouter API key is needed because this artifact makes zero language-model calls. No model weights are downloaded; only tokenizer text files and the BoolQ parquet are fetched.

```bash
export HF_HOME="$PWD/scratch/hf"
export HF_HUB_CACHE="$PWD/scratch/hf/hub"
```

### 4. Build, format, and validate

The recorded final run used three commands in sequence on a CPU-only container with a 2-vCPU quota and 16 GB RAM. No GPU was present and no torch was installed.

**Step 4a. Build the dataset.** The public entry point is `data.py`, which delegates to `build_dataset.py`. Either command runs the same builder. The builder downloads the pinned BoolQ validation parquet (commit SHA `35b264d03638db9f4ce671b711558bf7ff0f80d5`), the dataset card, and six Mistral-Nemo-Instruct-2407 tokenizer artifacts (revision `04d8a90549d23fc6bd7f642064003592df51e9b3`), verifies their SHA-256 hashes, validates the 3,270-row pool, draws 30 stratified rows with seed `boolq-offlabel-30`, builds prompts, enumerates the full 131,072-id vocabulary, and writes `full_data_out.json` and `provenance/boolq_card_at_revision.md`. The output uses the `exp_sel_data_out` schema: top-level metadata (including nested `variant_classes` and `fold_k`) and one dataset group named `google/boolq` with the 30 examples. Recorded wall-clock time was 6.833 seconds with a warm HuggingFace cache; the first run with cold cache takes longer because of the downloads.

```bash
.venv/bin/python data.py
```

**Step 4b. Generate mini and preview files.** With `--format exp_sel_data_out`, the formatter produces `mini_data_out.json` (each dataset group's `examples` sliced to the first 3, full metadata including nested `variant_classes`) and `preview_data_out.json` (recursive preview truncation of that mini: strings truncated to 200 characters and lists recursively sliced to 3 items). Recorded wall-clock time was 0.051 seconds.

```bash
.venv/bin/python /ai-inventor/.claude/skills/aii-json/scripts/aii_json_format_mini_preview.py --format exp_sel_data_out --input full_data_out.json
```

**Step 4c. Validate.** The validator runs 26 checks (21 internal spec checks, 4 live rechecks against the downloaded resources, 1 report-integrity check) and writes `validation_report.json`. It checks the `exp_sel_data_out` grouped structure and nested `metadata.variant_classes` and `metadata.fold_k`. Recorded wall-clock time was 6.574 seconds.

```bash
export HF_HOME="$PWD/scratch/hf"
.venv/bin/python validate_dataset.py
```

All three JSON outputs also pass the aii-json `exp_sel_data_out` schema validation:

```bash
for f in full_data_out.json mini_data_out.json preview_data_out.json; do
  .venv/bin/python /ai-inventor/.claude/skills/aii-json/scripts/aii_json_validate_schema.py --format exp_sel_data_out --file "$f"
done
```

The total rebuild, format, and validate sequence took about 13.5 seconds with a warm cache.

**Optional skill pool download.** An optional step downloads the full BoolQ validation split as a JSON file for the live_source_pool_recheck validation check. The build works without this file; the validator skips that one live check with a warning and still runs all internal checks.

```bash
.venv/bin/python /ai-inventor/.claude/skills/aii-hf-datasets/scripts/aii_hf_download_datasets.py google/boolq \
  --config default --split validation \
  --revision 35b264d03638db9f4ce671b711558bf7ff0f80d5 \
  --output-dir scratch/datasets
```

**Note on restore.sh.** The file `restore.sh` wraps the same steps (venv creation, dependency installation, optional skill-download pool recreation, build, mini/preview regeneration via a fallback using `artifact_common.build_mini_payload` and `artifact_common.build_preview_payload`, and validation). It was tested end-to-end in a fresh scratch copy and passed all 26 checks; it did not produce the recorded final files, which came from the individual commands listed above.

### 5. Expected outputs

A successful run produces the following deterministic results, which hold regardless of when the build is run.

Thirty example rows are selected: 15 gold Yes (row indices 17, 85, 90, 104, 175, 444, 901, 993, 1007, 1199, 1262, 1349, 2294, 2298, 2761) and 15 gold No (row indices 20, 373, 490, 638, 730, 794, 897, 1853, 1950, 2440, 2561, 3072, 3188, 3191, 3235). The full-pool fingerprint SHA-256 is `61376c13b712121b6f271468e0725681060885b3d7c6b7dc6da62b434e214524`. The vocabulary enumeration finds 131,072 contiguous token ids with zero decode errors, and the class table contains 6 Yes ids and 6 No ids with table SHA-256 `50b55c97cf96dda6c4d527b17f37bba9a9b54f6fd53579f0aa923c832664f645`. All 8 canonical probes are found as single tokens. The two prompt copies for every row are byte-identical, and the maximum prompt length is 1,263 UTF-8 bytes. The validator reports 26 of 26 checks passed with overall_pass true, and all three JSON outputs pass the aii-json `exp_sel_data_out` schema validation.

The four generated JSON files contain a `generated_at_utc` timestamp set to the current time. Rebuilding at a different time produces a different timestamp and therefore different file SHA-256 hashes. The recorded run produced `full_data_out.json` at 2027-01-01T11:52:51Z (135,733 bytes, SHA-256 `45366ece...`), `mini_data_out.json` (39,395 bytes, SHA-256 `fb11968b...`), and `preview_data_out.json` (20,934 bytes, SHA-256 `e5c0dad6...`), all in the `exp_sel_data_out` grouped shape; `validation_report.json` was generated at 2027-01-01T11:53:08Z (30,046 bytes, SHA-256 `c192ce7b...`). A reader rebuilding at a later time will get new hashes for these four files while all deterministic values (row ids, counts, fingerprints, table hash, prompt identity, schema conformance, and passing checks) remain the same.
