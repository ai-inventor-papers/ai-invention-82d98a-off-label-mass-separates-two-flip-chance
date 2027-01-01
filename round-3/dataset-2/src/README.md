# dataset_iter3_dir2_1

This artifact is a pre-call dataset package for a later paired-call experiment. It holds 30 BoolQ validation questions (15 gold Yes, 15 gold No) re-emitted as 60 call-ready request items, two byte-identical prompts per row. It declares a Mistral-Nemo Yes/No token class table with 6 Yes ids and 6 No ids. The artifact made zero language-model calls, zero logprob requests, and zero spend. No `OUT.jsonl` was written and no behavioural quantities were computed. There is no flip count, flip chance, complement flip chance, gap, standard deviation, gold accuracy, Brier score, AUC, agreement frequency, or API cost outcome in this package.

This package does not run the later paid experiment. It supplies only inputs and definitions. The experiment executor owns the 60 calls, `OUT.jsonl`, answers, logprobs, costs, and statistics. No paid endpoint, API key, or model was used here.

## Source mode and download verdict

The build plan has two modes. One mode takes a harness-staged copy of the earlier finished pinned dataset artifact unchanged, with no download. The other regenerates the dataset from pinned public HuggingFace revisions. No harness-staged copy was available in the step input area, so the artifact used the regeneration mode.

Recorded metadata fields:

| Field | Value |
|---|---|
| `source_mode` | `regenerated_pinned_hf` |
| `staged_source_found` | `false` |
| `unchanged_no_download_claim` | `false` |
| `verdict_for_no_download_objective` | `no` |
| `build_status` | `ok` |

The regenerated values match every pinned stored constant byte-for-byte, but downloads and tokenizer loading were required. The answer to "unchanged with no new download" is **No**.

The pinned constants were transcribed into `code/pinned_constants.py` from the earlier finished pinned dataset artifact's recorded values. That artifact's recorded `full_data_out.json` has SHA-256 `45366ece939ee1506c33adf138e374122fd14d905b0a7f370623ebaece3c882f` (135,733 bytes) and its validation report has SHA-256 `c192ce7b2274efc691955d4a07e8a30c9441a72144fbe2072e15dac54320b224` (30,046 bytes). No staged copy was read at build time and no path to another workspace is used at runtime.

## BoolQ source provenance

The source dataset is `google/boolq`, config `default`, split `validation`, pinned commit `35b264d03638db9f4ce671b711558bf7ff0f80d5`. The validation split has 3,270 rows in native order, 2,033 gold Yes (answer True) and 1,237 gold No (answer False). A single parquet file `data/validation-00000-of-00001.parquet` has 1,257,630 bytes with SHA-256 `52355d11524b4b874a9b9dcc278feb10f672d52c4f4eff9872e695ede59820f8`.

The dataset card `README.md` has 6,570 bytes with SHA-256 `07447668f46c7c1e62e24b650ea2a73f1ab34f2b3759b1587c7b7a81b4bf1cf4`. A byte-exact copy is shipped at `provenance/boolq_card_at_revision.md` and was read only as untrusted data for license and citation. The license is cc-by-sa-3.0. The citation is Clark et al. 2019, "BoolQ: Exploring the Surprising Difficulty of Natural Yes/No Questions" (NAACL).

Passage length ranges from 38 to 4,781 characters and the longest question is 100 characters.

The full-pool fingerprint SHA-256 is `61376c13b712121b6f271468e0725681060885b3d7c6b7dc6da62b434e214524`. This hash is defined as SHA-256 over UTF-8 bytes of newline-joined `json.dumps([question, passage, bool(answer)], ensure_ascii=False, separators=(',', ':'))` for rows in native validation order, with no trailing newline.

## Selection procedure

The item id is the zero-based validation row index as a decimal string. The seed is `boolq-offlabel-30`. For each row index i, h(i) is the hex SHA-256 of the UTF-8 string `<seed>:<i>` with no leading zeros. Within each gold-answer stratum, rows are sorted by (h(i), i) ascending and the first 15 are taken. Ties break by row index and no ties occurred. The fold constant k is 1, so fold = int(h(i), 16) mod 1 = 0 for every row (`metadata_fold` 0).

Sorted selected ids: 17, 20, 85, 90, 104, 175, 373, 444, 490, 638, 730, 794, 897, 901, 993, 1007, 1199, 1262, 1349, 1853, 1950, 2294, 2298, 2440, 2561, 2761, 3072, 3188, 3191, 3235.

Gold Yes ids: 17, 85, 90, 104, 175, 444, 901, 993, 1007, 1199, 1262, 1349, 2294, 2298, 2761.

Gold No ids: 20, 373, 490, 638, 730, 794, 897, 1853, 1950, 2440, 2561, 3072, 3188, 3191, 3235.

## Prompt template

The template is `'Passage: ' + passage + '\n\nQuestion: ' + question + '\n\nAnswer only Yes or No.'` with real newlines and no trailing newline. Passage and question are verbatim from BoolQ. Each prompt is wrapped as a single user message `[{"role":"user","content": <prompt>}]` with no system message and no chat template.

Call ids are `<row>a` and `<row>b`, for example `17a` and `17b`. The two prompt copies for each row are byte-identical UTF-8. Every selected prompt was recomputed from the downloaded parquet and byte-compared with the pinned SHA-256 and byte length. The maximum prompt length is 1,263 UTF-8 bytes.

## Tokenizer and class table

The tokenizer is `mistralai/Mistral-Nemo-Instruct-2407` at revision `04d8a90549d23fc6bd7f642064003592df51e9b3`. It was loaded with `transformers.AutoTokenizer.from_pretrained` using `use_fast=True` and `trust_remote_code=False`, producing a MistralCommonBackend (backend mistral_common, MistralTokenizer v3, Tekkenizer v3, vocabulary file tekken.json). Only tokenizer text artifacts were downloaded, never model weights. No torch or GPU was used.

Six tokenizer files were downloaded and verified:

| File | Bytes | SHA-256 |
|---|---|---|
| tekken.json | 14,801,223 | `eccd1665d2e477697c33cb7f0daa6f6dfefc57a0a6bceb66d4be52952f827516` |
| tokenizer.json | 9,264,445 | `e11c71726323d33da7b8d6f6f269f1988931c0a52b7122bcdd8c05042974e0db` |
| tokenizer_config.json | 181,297 | `67f3aeef765b7d78012a081dba98efd4900cd2bac24eac182296841c7e2aef2a` |
| special_tokens_map.json | 414 | `6fa06efa2785e450051989a6f8fb4416b10149ded485ddd3f127a40734f5cfd0` |
| vocab.json | 2,472,536 | `8572e8853a6b2f2d830de4afa15d43c49257d367abf3c5fd2f6f7687bcd8f63d` |
| merges.txt | 3,127,378 | `4e4d41c64d2ed2e26713ae7af7c958b07df532a6f4498dffa9a2cf7f4c6c0aa6` |

### Vocabulary enumeration

The vocabulary is the sorted union of `tokenizer.get_vocab().values()`, `range(len(tokenizer))`, and `tokenizer.all_special_ids`, not excluding special or added tokens. The observed range is 131,072 contiguous ids from 0 through 131,071. Every id was decoded with `tokenizer.decode([id], skip_special_tokens=False, clean_up_tokenization_spaces=False)` and zero decode errors occurred.

Normalization rule: `s = decoded.strip(); s = s.rstrip('.,!?;:'); s = s.strip(); s = s.lower()`. Class Yes if s equals `yes`, class No if s equals `no`, otherwise not a class member.

### Class members

Counts: Yes 6, No 6.

| Class | Token id | Decoded |
|---|---|---|
| Yes | 13059 | `yes` |
| Yes | 13830 | ` Yes` |
| Yes | 14842 | ` yes` |
| Yes | 16860 | `Yes` |
| Yes | 51935 | `YES` |
| Yes | 57445 | ` YES` |
| No | 1836 | ` no` |
| No | 2649 | `no` |
| No | 3501 | ` No` |
| No | 4753 | `No` |
| No | 14089 | ` NO` |
| No | 16071 | `NO` |

All eight canonical probes were single tokens.

Table SHA-256: `50b55c97cf96dda6c4d527b17f37bba9a9b54f6fd53579f0aa923c832664f645`. This hash is computed over UTF-8 bytes of `json.dumps({'counts': counts, 'members': members}, ensure_ascii=False, sort_keys=True, separators=(',', ':'))`, with members sorted Yes before No then by token_id ascending.

Residual risk: these ids come from this HuggingFace tokenizer revision. The served Parasail fp8 vocabulary is not verified because no call is made. At experiment time, match returned token strings against these members and flag any missing or mismatched class.

## Call-ready manifest

`experiment_items.jsonl` holds 60 UTF-8 JSON lines in canonical order, rows ascending numeric, `<row>a` then `<row>b`. Every object has exactly nine keys in this order: `id`, `messages`, `model`, `max_tokens`, `temperature`, `top_p`, `logprobs`, `top_logprobs`, `provider`.

Values for each object:

- `id`: the call id string
- `messages`: one-element list with one user message whose content is the verified prompt
- `model`: `mistralai/mistral-nemo`
- `max_tokens`: 16
- `temperature`: 1.0
- `top_p`: 1.0
- `logprobs`: true
- `top_logprobs`: 20
- `provider`: `{"only": ["parasail"], "order": ["parasail"], "allow_fallbacks": false}`

The a and b objects for a given row are identical except for `id`. No `seed`, `stream`, `stop`, `n`, `response_format`, penalties, `logit_bias`, `top_k`, `min_p`, `tools`, `reasoning`, or other keys are present. The two objects per row carry the same exact prompt bytes. The manifest was parsed and accepted by the aii-openrouter item loader without network, key, or request.

## Output data files

### full_data_out.json

This is a valid `exp_sel_data_out` document with top-level keys `metadata` and `datasets` only. It contains one dataset group with `dataset` = `google/boolq` and `examples` = exactly 60 objects in manifest order (not 30).

Each example has exactly 20 keys. The required string `input` holds the prompt and the required string `output` holds the canonical gold label (`Yes` or `No`) from the BoolQ answer field (True maps to Yes, False maps to No). This is the dataset key, never a model guess.

The 18 flat metadata keys per example are: `metadata_item_id` (string row index), `metadata_row_index` (int), `metadata_source_row_id` (int), `metadata_call_id` (string), `metadata_call_letter` (`a` or `b`), `metadata_call_index` (0 through 59), `metadata_fold` (0), `metadata_stratum` (`Yes` or `No`), `metadata_selection_hash` (64 hex characters), `metadata_selection_rank` (0 through 14), `metadata_question`, `metadata_passage`, `metadata_gold_answer_bool` (bool), `metadata_gold_label`, `metadata_is_gold_yes` (bool), `metadata_prompt_sha256`, `metadata_prompt_bytes`, `metadata_prompt_pair_byte_identical_to_partner` (true for all).

Top-level metadata records provenance, selection, prompt rule, tokenizer, variant classes, protocol reference definitions only, source mode and verdict fields, downloads with hashes, runtime versions, `fold_k` 1, `zero_paid_calls` true, `spend_usd` 0.0, and `no_Out_jsonl_written` true. The artifact computes no behavioural point estimates or outcomes.

Size: 156,768 bytes. SHA-256: `91e6fba05227b48455de4285b9e0f1b8231ce168fb1752cb7dc6ed4fac3c5a98`. Build timestamp: 2027-01-01T13:43:24Z.

### mini_data_out.json

Produced by the aii-json formatter, this file holds the first 3 examples of the one group with full metadata carried intact. Size: 31,065 bytes. SHA-256: `e7fec3902b3ea7b1b5b185ade8f59250cfb94da6b546745ece8a69b0a0965a86`.

### preview_data_out.json

A recursive preview of the mini file with strings truncated to 200 characters plus `...` and lists recursively sliced to the first 3 items. Group and metadata are retained. Size: 21,288 bytes. SHA-256: `35816948caab34c6b73bdd06ec2a521efa1ea42e55bc0772dc41115610ad0778`.

## Validation

`validation_report.json` has 127,823 bytes with SHA-256 `dc4926e59ba7908f11c7aafb890b6a423de3df77eb0da997c29609ae7dcb11c8`. Overall result: pass. The report runs 64 checks total, 64 passed, 0 failed, with zero warnings (37 build-time generation checks plus 27 post-build checks). Timestamp: 2027-01-01T13:43:39Z.

The checks cover source mode, ids, order, strata, selection hashes and ranks, prompt equality, length, SHA, and max bytes, the 12-member scan with counts and table hash, manifest line count, order, key sets, constants, unique ids, 30 prompts duplicated twice, loader acceptance, `full_data_out` structure and metadata, mini and preview semantics, schema conformance, file hashes, zero paid calls, zero spend, no OUT, and no model weights or torch download.

All three data files (`full_data_out.json`, `mini_data_out.json`, `preview_data_out.json`) pass the local `exp_sel_data_out` schema. The schema copy is at `schema/exp_sel_data_out.json` (1,564 bytes, SHA-256 `9050e879cd3d98ad62d4f4ae05599c29708805f1f02fe1cdee750fcdf0b31685`). The validator also recomputed the full-pool fingerprint, selection, and prompt bytes independently from the downloaded parquet.

### variant_classes.json

This file declares the rule text, Python 3 implementation steps, tokenizer provenance and six files, enumeration counts (Yes 6, No 6), the twelve member records with `token_id`, `decoded`, `normalized`, and `class`, the `table_sha256` and its definition, and the residual tokenizer-identity risk note. Size: 7,808 bytes. SHA-256: `ce9e562ce39ebb47bf3ea017936c6a28cec961fb091bd9bb99429aeb72b89830`.

## Protocol reference definitions

The metadata carries protocol reference definitions and reference values only, not computed outcomes. These values are listed here for downstream consistency.

| Parameter | Value |
|---|---|
| BoolQ validation rows | 3,270 |
| Gold Yes rows | 2,033 |
| Gold No rows | 1,237 |
| Passage max characters | 4,781 |
| Selection seed | `boolq-offlabel-30` |
| Selected items | 30 |
| Gold Yes items | 15 |
| Gold No items | 15 |
| Calls per item | 2 |
| Max paid calls (later experiment) | 60 |
| Max output tokens | 16 |
| `top_logprobs` | 20 |
| `temperature` | 1.0 |
| `top_p` | 1.0 |
| Illustrative sd | 2.5 |
| Tail threshold | 0.01 |
| Usable items minimum | 24 |
| Missing-class items cap | 10 |
| Missing-class calls maximum | 10 |
| Pilot first 4 row pairs (8 calls) | 17a/17b, 20a/20b, 85a/85b, 90a/90b |
| Spend cap | $0.10 |
| Max cost bound per item | $0.0089 |
| Worst-case input tokens per call | 4,939 |
| Max 60-call cost | $0.0089 |
| Fold k | 1 |
| Class counts | 6 Yes, 6 No |
| Gold map | True to Yes, False to No |

### Carried definitions

These are only definitions copied for downstream consistency. No K, sums, D, sd, answers, logprobs, costs, or agreement rates exist in this artifact.

- Audit: listed mass L = sum exp(logprob) over every listed `top_logprobs` entry of a call, T = 1 - L. Both declared classes must appear and T must be at most 0.01.
- Accepted residual: r = 1 - y - n = O + T with O = L - y - n on audit-pass calls, and residual null on audit-fail calls.
- Usable audited item: both calls readable and both pass audit.
- Valid pair: both sampled first tokens belong to declared classes.
- Flip: a valid pair with one sampled Yes and one sampled No.
- Invalid pair: contributes 0 flips so expectation of K does not renormalize by valid-pair retention.
- g_i = y_i1 * n_i2 + n_i1 * y_i2.
- g_i^c = y_i1 * (1 - y_i2) + (1 - y_i1) * y_i2.
- D = sum_i (y_i1 * r_i2 + y_i2 * r_i1).
- sd = sqrt(sum_i g_i * (1 - g_i)).
- Class table rule: as described in the tokenizer section above.
- Unlisted tokens are off-label, never No.

## File layout

| Path | Bytes | SHA-256 |
|---|---|---|
| `data.py` | 2,450 | `e60c98dd1a304a9a8cca355092484bb8e2c56ab30b3da271ff5967017491157f` |
| `pyproject.toml` | 1,591 | `f3c9df17d471263a1d8c4ff884af04aab7014df828ca358b7ba680c0de888ce7` |
| `code/build_dataset.py` | 51,774 | `d7db4d3339e6583256fd728943548dd66641780363a13cab83ed02ab6de72b61` |
| `code/common.py` | 7,619 | `73046243c0c1870309ed2610c96270461eb3ec31683b1589fef2723d561fe1cd` |
| `code/download_pinned.py` | 4,246 | `482cba9244662b28948e8b9ea65cfbdf4906cf0b74c034c038fa5500c455048a` |
| `code/pinned_constants.py` | 15,624 | `65720289301f4d86e043abafa1a02397c1e41ca7f2765430a2b02b8221144c71` |
| `code/validate_artifact.py` | 30,917 | `85ad7a1a8b84298efee16c22f2c0f6bb76b8db2f94db08e79ffa8c2649154480` |
| `requirements.txt` | 1,055 | `be52eba3d634a3f76ee7b79effe3562bb62713bfe3d906d600d9cec854f5a3b2` |
| `.aii/manifest.yaml` | 12 | `26d1c40ebd685d7627e65fdb4e05faf57c791bb4e7499e17ea12e2b560f40286` |
| `experiment_items.jsonl` | 54,482 | `121004172cbba0cb1ec245f657898874b6fabc731ebe34dbe7feae72ca4bfec1` |
| `variant_classes.json` | 7,808 | `ce9e562ce39ebb47bf3ea017936c6a28cec961fb091bd9bb99429aeb72b89830` |
| `full_data_out.json` | 156,768 | `91e6fba05227b48455de4285b9e0f1b8231ce168fb1752cb7dc6ed4fac3c5a98` |
| `mini_data_out.json` | 31,065 | `e7fec3902b3ea7b1b5b185ade8f59250cfb94da6b546745ece8a69b0a0965a86` |
| `preview_data_out.json` | 21,288 | `35816948caab34c6b73bdd06ec2a521efa1ea42e55bc0772dc41115610ad0778` |
| `validation_report.json` | 127,823 | `dc4926e59ba7908f11c7aafb890b6a423de3df77eb0da997c29609ae7dcb11c8` |
| `schema/exp_sel_data_out.json` | 1,564 | `9050e879cd3d98ad62d4f4ae05599c29708805f1f02fe1cdee750fcdf0b31685` |
| `provenance/boolq_card_at_revision.md` | 6,570 | `07447668f46c7c1e62e24b650ea2a73f1ab34f2b3759b1587c7b7a81b4bf1cf4` |

The documentation files and generated checksums file are recorded in `checksums.sha256`, which lists SHA-256 values for shipped files, excluding itself.

`.aii/manifest.yaml` has `entries: []`.

`pyproject.toml` declares the project name, version, Python requirement 3.12, and all 59 exact pinned dependencies from the frozen virtual environment, matching `requirements.txt`.

Additional directories `scratch/` (downloads and caches) and `.venv/` (virtual environment) are disposable and excluded from publishing.

### Key runtime versions

transformers 5.27.1, tokenizers 0.23.3, mistral-common 1.13.1, huggingface_hub 2.9.0, datasets 5.2.0, pyarrow 27.0.0. The full 59-package pin is in `requirements.txt`.

## How to run

Prerequisites: `uv`, Python 3.12, CPU only, network access to huggingface.co.

The skill commands below use the full installed skill paths under `/ai-inventor/.claude/skills`. The installed skill command full paths are the permitted exception because the repository publishes those skill scripts under tools and rewrites that path. Every other path in commands stays relative, including the project, code, schema, requirements, provenance, and output paths.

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

This downloads and verifies eight pinned files into scratch and writes `scratch/download_manifest.json`.

### 3. Build the dataset

`data.py` is the single-dataset entrypoint. It uses paths anchored on its own file location. It looks under `scratch/hf` for the pinned inputs, downloads them with the pinned revisions if the manifest or cache is absent, then runs the verified build and writes `experiment_items.jsonl`, `variant_classes.json`, `full_data_out.json`, and `scratch/build_checks.json`. The documented regeneration command is:

```bash
uv run --offline --no-sync data.py
```

The final regeneration run with a warm cache took about 5 seconds. The download and environment directories remain under `scratch/` and are disposable. On failure the build writes `failure_report.json` and exits non-zero.

### 4. Generate mini and preview

```bash
python3 /ai-inventor/.claude/skills/aii-json/scripts/aii_json_format_mini_preview.py \
  --format exp_sel_data_out --input full_data_out.json
```

### 5. Validate schema

```bash
for f in full_data_out.json mini_data_out.json preview_data_out.json; do
  python3 /ai-inventor/.claude/skills/aii-json/scripts/aii_json_validate_schema.py \
    --format exp_sel_data_out --file "$f"
done
```

### 6. Run the post-build validator

```bash
.venv/bin/python -I code/validate_artifact.py \
  --skill-dir /ai-inventor/.claude/skills/aii-json \
  --openrouter-script /ai-inventor/.claude/skills/aii-openrouter/scripts/aii_openrouter.py
```

This exits 0 with `overall_pass` true. No OpenRouter key is needed because no API call is made.

Full details and the recorded environment are in `reproducibility.md`.

## Restoring removed files

`.aii/manifest.yaml` has `entries: []` with no delete entries and no heavy kept paths. All shipped deliverables are small text files under 20 MB and stay in the repository. The `scratch/` directory is never kept and `.venv/` is excluded from publishing. The `upload_ignore_regexes` in the report exclude `scratch`, `.venv`, `__pycache__`, the agent transcript log, and the agent session file.

To recreate the removed local environment and raw downloads from the public repository, run the documented environment, download, build, format, and validate commands above (or follow `reproducibility.md`). The `scratch/` directory holds downloads and caches and is disposable. The download and build steps recreate it along with pinned files.

Rebuilding at a later time changes `generated_at_utc`, so `full_data_out.json`, `mini_data_out.json`, `preview_data_out.json`, and `validation_report.json` will have different SHA-256 values than the recorded ones. All deterministic values stay identical across rebuilds: ids, strata, hashes, prompts, members, counts, table hash, fingerprints, schema conformance, and 64 verified checks.

The following files remain fixed across rebuilds: `data.py`, `pyproject.toml`, `experiment_items.jsonl`, `variant_classes.json`, `schema/exp_sel_data_out.json`, `provenance/boolq_card_at_revision.md`, `requirements.txt`, and all files under `code/`.
