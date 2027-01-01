# Reproducing the dataset artifact

This document records the environment, commands, and expected outputs for reproducing the dataset artifact from scratch. The artifact holds 30 BoolQ validation questions emitted as 60 call-ready request items and a 12-member Yes/No token class table. It made zero language-model calls and zero spend.

## Obtaining the workspace

The workspace is published as one folder of a public GitHub repository. Clone that repository with its published URL using git, then change into the artifact folder that holds `data.py` and `pyproject.toml`. All paths in the commands below are relative to that folder unless stated otherwise.

## Recorded environment

The build ran on Debian GNU/Linux 12 (bookworm), CPU-only, with 2 vCPUs, 16 GB RAM, and 100 GB disk. No GPU, no VRAM, no torch, and no model weights were present. Python 3.12.14 and uv 0.6.14 were installed. On Ubuntu, use an equivalent Python 3.12 environment and uv 0.6.14. No extra operating-system packages were installed in the recorded run. Network access to huggingface.co was required, but no OpenRouter API key was used and zero paid calls were made.

`pyproject.toml` exists in the artifact folder. It declares the project name, version, the Python 3.12 requirement, and all 59 exact pinned dependencies obtained from `uv pip freeze --python .venv/bin/python`, matching the requirements file. The requirements file `requirements.txt` records the same 59 exact pins and the frozen environment had 59 pinned lines. The requirements file is 1,055 bytes with SHA-256 `be52eba3d634a3f76ee7b79effe3562bb62713bfe3d906d600d9cec854f5a3b2`. Key pinned versions are transformers 5.27.1, tokenizers 0.23.3, mistral-common 1.13.1, huggingface_hub 2.9.0, datasets 5.2.0, pyarrow 27.0.0, numpy 2.3.5, jsonschema 4.26.0, pandas 3.1.2, loguru 0.8.0, pyyaml 6.0.5, and httpx 0.29.0. The disposable environment is about 534 MB and is never published.

## Setup

The skill commands below use full installed skill paths under `/ai-inventor/.claude/skills`. This is the permitted exception because the repository publishes those skill scripts under tools and rewrites that path. Every other path in commands stays relative, including the project, code, schema, requirements, provenance, and output paths. All caches stay under `scratch/` so no writes leave the workspace.

### 1. Create the environment

```bash
export UV_CACHE_DIR="$PWD/scratch/uv_cache"
export PIP_CACHE_DIR="$PWD/scratch/pip_cache"
mkdir -p scratch/hf/hub scratch/logs scratch/uv_cache scratch/pip_cache
uv venv .venv --python=3.12
uv pip install --python .venv/bin/python -r requirements.txt
```

### 2. Download pinned files

```bash
export HF_HOME="$PWD/scratch/hf"
export HF_HUB_CACHE="$PWD/scratch/hf/hub"
.venv/bin/python -I code/download_pinned.py
```

The download script fetches eight pinned files at exact revisions with the HuggingFace download helper. It verifies every size and SHA-256, prints PASS for all eight, and writes its manifest in `scratch/`. Downloads go only to `scratch/` and are never published.

BoolQ revision `35b264d03638db9f4ce671b711558bf7ff0f80d5` supplies two files. The validation parquet is 1,257,630 bytes with SHA-256 `52355d11524b4b874a9b9dcc278feb10f672d52c4f4eff9872e695ede59820f8`. The dataset card is 6,570 bytes with SHA-256 `07447668f46c7c1e62e24b650ea2a73f1ab34f2b3759b1587c7b7a81b4bf1cf4`.

Mistral-Nemo-Instruct-2407 revision `04d8a90549d23fc6bd7f642064003592df51e9b3` supplies six tokenizer files. tekken.json is 14,801,223 bytes with SHA-256 `eccd1665d2e477697c33cb7f0daa6f6dfefc57a0a6bceb66d4be52952f827516`. tokenizer.json is 9,264,445 bytes with SHA-256 `e11c71726323d33da7b8d6f6f269f1988931c0a52b7122bcdd8c05042974e0db`. tokenizer_config.json is 181,297 bytes with SHA-256 `67f3aeef765b7d78012a081dba98efd4900cd2bac24eac182296841c7e2aef2a`. special_tokens_map.json is 414 bytes with SHA-256 `6fa06efa2785e450051989a6f8fb4416b10149ded485ddd3f127a40734f5cfd0`. vocab.json is 2,472,536 bytes with SHA-256 `8572e8853a6b2f2d830de4afa15d43c49257d367abf3c5fd2f6f7687bcd8f63d`. merges.txt is 3,127,378 bytes with SHA-256 `4e4d41c64d2ed2e26713ae7af7c958b07df532a6f4498dffa9a2cf7f4c6c0aa6`. No model weights are fetched.

### 3. Build the dataset

```bash
uv run --offline --no-sync data.py
```

`data.py` is the single-dataset entrypoint anchored on its own file location. It looks under `scratch/hf` for the pinned inputs, downloads them if the manifest or cache is absent, runs the verified build, and writes the 60-item manifest, class table, full dataset output, and build checks in `scratch/`. The final warm-cache run took about 5 seconds.

This is a regeneration run because no harness-staged copy of the earlier finished pinned dataset artifact existed in the step input area. The build script reads verified downloads and checks the BoolQ pool. That pool has 3,270 rows, 2,033 gold Yes, 1,237 gold No, passage lengths 38 to 4,781 characters, and questions at most 100 characters. The script recomputes the full-pool fingerprint `61376c13b712121b6f271468e0725681060885b3d7c6b7dc6da62b434e214524`.

It then applies selection seed `boolq-offlabel-30` and verifies selected ids, ranks, hashes, and prompt bytes. It loads the pinned tokenizer, enumerates 131,072 ids with zero decode errors, and recomputes the 12 class members. The table SHA is `50b55c97cf96dda6c4d527b17f37bba9a9b54f6fd53579f0aa923c832664f645`. Every deterministic value is byte-compared to pinned constants in `code/pinned_constants.py`.

The script writes the call-ready manifest, class table, full dataset output, and build checks in `scratch/`. It records regeneration mode with no staged source, no unchanged-no-download claim, and verdict no. Failure writes `failure_report.json` and exits nonzero without fabricated outputs. The recorded build timestamp is 2027-01-01T13:43:24Z. No torch or weights are used.

### 4. Generate mini and preview

```bash
python3 /ai-inventor/.claude/skills/aii-json/scripts/aii_json_format_mini_preview.py \
--format exp_sel_data_out --input full_data_out.json
```

The formatter rewrites or keeps `full_data_out.json` and writes `mini_data_out.json` and `preview_data_out.json`. The mini file keeps the first 3 examples with full metadata. The preview truncates strings to 200 characters plus three dots and lists to the first 3 items.

### 5. Validate schema

```bash
for f in full_data_out.json mini_data_out.json preview_data_out.json; do
python3 /ai-inventor/.claude/skills/aii-json/scripts/aii_json_validate_schema.py \
  --format exp_sel_data_out --file "$f"
done
```

All three files print PASSED. The grouped dataset schema has top-level metadata plus one group of 60 examples with input and output strings and flat metadata keys only.

### 6. Run the post-build validator

```bash
.venv/bin/python -I code/validate_artifact.py \
--skill-dir /ai-inventor/.claude/skills/aii-json \
--openrouter-script /ai-inventor/.claude/skills/aii-openrouter/scripts/aii_openrouter.py
```

The validator re-reads all outputs and runs the local schema copy on all three output files. That schema copy is `schema/exp_sel_data_out.json` (1,564 bytes, SHA-256 `9050e879cd3d98ad62d4f4ae05599c29708805f1f02fe1cdee750fcdf0b31685`). It imports the openrouter item loader locally with no network or key for the 60 manifest items. It independently recomputes the pool fingerprint, selection, and prompts from the downloaded parquet. It merges 37 build-time checks with 27 post-build checks and writes `validation_report.json`. The final validation took about 2 seconds and exited 0 with 64 of 64 checks passed, zero failed, zero warnings, and overall pass true. It never sends a POST request. On failure it writes the failure report JSON. No OpenRouter key is needed because no API call is made.

## Output recap

A reader gets 30 BoolQ validation rows in 15 gold Yes and 15 gold No strata, 60 call-ready items with two identical prompts per row, and 12 token class members (6 Yes, 6 No). Maximum prompt length is 1,263 bytes. The vocabulary has 131,072 token ids enumerated with zero decode errors. The manifest holds 60 items and 30 distinct prompts. All 64 checks passed.

The selection seed is `boolq-offlabel-30`. The source dataset is `google/boolq` and the target model is `mistralai/mistral-nemo` served via Parasail. No model outcome is computed or reported in this artifact.

## Expected deterministic results

Sorted selected ids: 17, 20, 85, 90, 104, 175, 373, 444, 490, 638, 730, 794, 897, 901, 993, 1007, 1199, 1262, 1349, 1853, 1950, 2294, 2298, 2440, 2561, 2761, 3072, 3188, 3191, 3235. The selection has 15 gold Yes and 15 gold No. Maximum prompt length is 1,263 bytes. The vocabulary has 131,072 contiguous token ids with zero decode errors. The class table has 6 Yes and 6 No members. Table SHA-256 is `50b55c97cf96dda6c4d527b17f37bba9a9b54f6fd53579f0aa923c832664f645`. Pool fingerprint is `61376c13b712121b6f271468e0725681060885b3d7c6b7dc6da62b434e214524`. The manifest holds 60 items and 30 distinct prompts. All 64 of 64 checks pass.

## Output file checksums

| File | Bytes | SHA-256 |
|---|---|---|
| `experiment_items.jsonl` | 54,482 | `121004172cbba0cb1ec245f657898874b6fabc731ebe34dbe7feae72ca4bfec1` |
| `variant_classes.json` | 7,808 | `ce9e562ce39ebb47bf3ea017936c6a28cec961fb091bd9bb99429aeb72b89830` |
| `full_data_out.json` | 156,768 | `91e6fba05227b48455de4285b9e0f1b8231ce168fb1752cb7dc6ed4fac3c5a98` |
| `mini_data_out.json` | 31,065 | `e7fec3902b3ea7b1b5b185ade8f59250cfb94da6b546745ece8a69b0a0965a86` |
| `preview_data_out.json` | 21,288 | `35816948caab34c6b73bdd06ec2a521efa1ea42e55bc0772dc41115610ad0778` |
| `validation_report.json` | 127,823 | `dc4926e59ba7908f11c7aafb890b6a423de3df77eb0da997c29609ae7dcb11c8` |
| `provenance/boolq_card_at_revision.md` | 6,570 | `07447668f46c7c1e62e24b650ea2a73f1ab34f2b3759b1587c7b7a81b4bf1cf4` |
| `schema/exp_sel_data_out.json` | 1,564 | `9050e879cd3d98ad62d4f4ae05599c29708805f1f02fe1cdee750fcdf0b31685` |
| `requirements.txt` | 1,055 | `be52eba3d634a3f76ee7b79effe3562bb62713bfe3d906d600d9cec854f5a3b2` |

Code file checksums:

| File | Bytes | SHA-256 |
|---|---|---|
| `data.py` | 2,450 | `e60c98dd1a304a9a8cca355092484bb8e2c56ab30b3da271ff5967017491157f` |
| `pyproject.toml` | 1,591 | `f3c9df17d471263a1d8c4ff884af04aab7014df828ca358b7ba680c0de888ce7` |
| `code/download_pinned.py` | 4,246 | `482cba9244662b28948e8b9ea65cfbdf4906cf0b74c034c038fa5500c455048a` |
| `code/pinned_constants.py` | 15,624 | `65720289301f4d86e043abafa1a02397c1e41ca7f2765430a2b02b8221144c71` |
| `code/common.py` | 7,619 | `73046243c0c1870309ed2610c96270461eb3ec31683b1589fef2723d561fe1cd` |
| `code/build_dataset.py` | 51,774 | `d7db4d3339e6583256fd728943548dd66641780363a13cab83ed02ab6de72b61` |
| `code/validate_artifact.py` | 30,917 | `85ad7a1a8b84298efee16c22f2c0f6bb76b8db2f94db08e79ffa8c2649154480` |

The validation report recorded timestamp 2027-01-01T13:43:39Z. Documentation files and the generated checksum listing are recorded in `checksums.sha256`, which lists SHA-256 values for shipped files and excludes itself.

## Rebuild variance

Rebuilding at a later time changes the generated timestamp. As a result, `full_data_out.json`, `mini_data_out.json`, `preview_data_out.json`, and `validation_report.json` get different SHA-256 values. The call-ready manifest, class table, schema copy, provenance card, requirements file, all code files, the entry script `data.py`, and `pyproject.toml` stay byte-identical. All deterministic values remain the same across rebuilds. Those values include ids, strata, hashes, prompts, class members, counts, table hash, fingerprint, and 64 verified checks.

No paid calls, `OUT.jsonl`, answers, logprobs, costs, or behavioral outcomes exist in this artifact. The later experiment executor owns them. The `scratch/` directory and `.venv/` are disposable and never published.
