# dataset_iter2_dir2_1

Pre-call dataset artifact (`dataset_iter2_dir2_1`, artifact_type `dataset`). It builds fixed inputs for a later paired-call experiment on BoolQ validation questions answered by a Mistral-Nemo endpoint. The artifact contains 30 real BoolQ validation questions (15 gold Yes, 15 gold No), each with two byte-identical prompt copies, and a complete Yes/No token class table enumerated from the Mistral-Nemo tokenizer's full 131,072-id vocabulary. It makes zero model calls, zero logprob requests, writes no OUT.jsonl, spends nothing, and computes no behavioral quantities (no flip count K, no flip chance g, no complement flip chance g^c, no gap D, no standard deviation, no Brier score, no AUC, no agreement frequency, no costs). Those belong to the later experiment artifact. Only tokenizer artifacts were downloaded from the Mistral-Nemo repository; no model weights (.safetensors) were fetched.

All 26 validation checks pass (21 internal checks, 4 live rechecks, 1 report integrity check). No failure_report.json exists.

## Source provenance (BoolQ)

The source dataset is `google/boolq`, config `default`, split `validation`, pinned at commit SHA `35b264d03638db9f4ce671b711558bf7ff0f80d5` (verified against the Hub API). The validation split has 3,270 rows in native order: 2,033 rows with answer=True (gold Yes) and 1,237 rows with answer=False (gold No). Each row has three fields: `question` (string), `answer` (boolean), and `passage` (string). Passage lengths range from 38 to 4,781 characters and the longest question is 100 characters.

The pinned validation parquet file is `data/validation-00000-of-00001.parquet` (1,257,630 bytes, SHA-256 `52355d11524b4b874a9b9dcc278feb10f672d52c4f4eff9872e695ede59820f8`). The full-pool fingerprint is a SHA-256 over UTF-8 bytes of `'\n'.join(json.dumps([question, passage, bool(answer)], ensure_ascii=False, separators=(',',':'))` for each row in native order, with no trailing newline. Its value is `61376c13b712121b6f271468e0725681060885b3d7c6b7dc6da62b434e214524`.

Two retrieval paths are recorded. First, the aii-hf-datasets skill download produced `scratch/datasets/full_google_boolq_default_validation.json` (2,133,121 bytes, SHA-256 `4804db2df1aa9256002c00f228ddf63a3f269d0b69f1f6e6e9f9007aeb5f21d0`). That skill path uses the HF Datasets Server parquet API, which does not apply the `--revision` flag. Second, `build_dataset.py` independently fetches the pinned parquet at the commit SHA via `hf_hub_download(repo_type='dataset', ...)`; the rows and fingerprint match the skill file row-by-row and byte-hash exactly. Both retrieval steps are recorded in `metadata.source`.

The dataset card at the pinned revision is 6,570 bytes (SHA-256 `07447668f46c7c1e62e24b650ea2a73f1ab34f2b3759b1587c7b7a81b4bf1cf4`). A byte-exact copy is shipped at `provenance/boolq_card_at_revision.md` with the same hash. License and citation were parsed from this card at runtime, not assumed.

BoolQ is released under the Creative Commons Share-Alike 3.0 license (cc-by-sa-3.0, <https://creativecommons.org/licenses/by-sa/3.0/>).

```bibtex
@inproceedings{clark2019boolq,
  title =     {BoolQ: Exploring the Surprising Difficulty of Natural Yes/No Questions},
  author =    {Clark, Christopher and Lee, Kenton and Chang, Ming-Wei, and Kwiatkowski, Tom and Collins, Michael, and Toutanova, Kristina},
  booktitle = {NAACL},
  year =      {2019},
}
```

Paper: <https://arxiv.org/abs/1905.10044>. Source repository: <https://github.com/google-research-datasets/boolean-questions>.

Eight broad HuggingFace dataset searches were run during source selection. Candidates included google/boolq (76,629 downloads, 117 likes), ChilleD/StrategyQA, tasksource/strategy-qa, voidful/StrategyQA, lighteval/boolq_helm (answer strings with punctuation), tasksource/boolq-natural-perturbations (perturbed seed variants), and ustc-zhangzm/BoolQuestions. The alternatives are different tasks, perturbed or derivative variants, or inconsistent field shapes. The official `google/boolq` default validation split was chosen as the standard natural yes/no reading-comprehension benchmark with boolean answer keys.

## Tokenizer provenance and class table

The tokenizer is from `mistralai/Mistral-Nemo-Instruct-2407` at revision `04d8a90549d23fc6bd7f642064003592df51e9b3` (Hub API verified). The base repository `mistralai/Mistral-Nemo-Base-2407` at revision `a4477a2f977929a969745b69bbd62e03043551a5` was also checked. The Instruct and Base `tekken.json` and `tokenizer.json` files are byte-identical; only `tokenizer_config.json` differs (Instruct 181,297 bytes vs. Base 177,080 bytes). The Instruct repository was selected.

The tokenizer was loaded with `transformers.AutoTokenizer.from_pretrained` using `use_fast=True` and `trust_remote_code=False`, producing a MistralCommonBackend (backend `mistral_common`; MistralTokenizer version v3; Tekkenizer v3 whose file is `tekken.json`). Package versions: transformers 5.27.1, tokenizers 0.23.3, mistral-common 1.13.1, huggingface_hub 2.9.0, datasets 5.2.0, pyarrow 27.0.0.

Six tokenizer artifacts were downloaded and hashed (no weights):

| File | Bytes | SHA-256 |
|---|---|---|
| `tekken.json` | 14,801,223 | `eccd1665d2e477697c33cb7f0daa6f6dfefc57a0a6bceb66d4be52952f827516` |
| `tokenizer.json` | 9,264,445 | `e11c71726323d33da7b8d6f6f269f1988931c0a52b7122bcdd8c05042974e0db` |
| `tokenizer_config.json` | 181,297 | `67f3aeef765b7d78012a081dba98efd4900cd2bac24eac182296841c7e2aef2a` |
| `special_tokens_map.json` | 414 | `6fa06efa2785e450051989a6f8fb4416b10149ded485ddd3f127a40734f5cfd0` |
| `vocab.json` | 2,472,536 | `8572e8853a6b2f2d830de4afa15d43c49257d367abf3c5fd2f6f7687bcd8f63d` |
| `merges.txt` | 3,127,378 | `4e4d41c64d2ed2e26713ae7af7c958b07df532a6f4498dffa9a2cf7f4c6c0aa6` |

Vocabulary enumeration took the union of `tokenizer.get_vocab().values()`, `range(len(tokenizer))`, and `tokenizer.all_special_ids`; special and added tokens were not excluded. Observed `len(tokenizer)` = 131,072, `vocab_size` = 131,072, `get_vocab` entries 130,044, `all_special_ids` = ids 0 through 999 (1,000 ids), enumerated ids 0 through 131,071 contiguous (131,072 ids). Each single id was decoded with `tokenizer.decode([id], skip_special_tokens=False, clean_up_tokenization_spaces=False)` with zero decode errors. A cross-check via `tokenizers.Tokenizer.from_file` on `tokenizer.json` enumerated 131,072 ids with zero errors and the same 6/6 class token ids.

The normalization rule is: a token id is in the Yes class or the No class when its decoded single-token text after stripping surrounding whitespace and trailing `. , ! ? ; :` lowercases to `yes` or `no`. The implementation is four steps: `s = decoded.strip(); s = s.rstrip('.,!?;:'); s = s.strip(); s = s.lower();` class Yes if `s == 'yes'`, No if `s == 'no'`, else not a class member.

Class counts: Yes 6, No 6.

| Class | token_id | decoded | normalized |
|---|---|---|---|
| Yes | 13059 | `yes` | `yes` |
| Yes | 13830 | ` Yes` | `yes` |
| Yes | 14842 | ` yes` | `yes` |
| Yes | 16860 | `Yes` | `yes` |
| Yes | 51935 | `YES` | `yes` |
| Yes | 57445 | ` YES` | `yes` |
| No | 1836 | ` no` | `no` |
| No | 2649 | `no` | `no` |
| No | 3501 | ` No` | `no` |
| No | 4753 | `No` | `no` |
| No | 14089 | ` NO` | `no` |
| No | 16071 | `NO` | `no` |

A canonical-probe diagnostic checked that ` Yes`, `Yes`, `yes`, `YES`, ` No`, `No`, `no`, and `NO` all exist as single tokens with the ids listed above. No trailing-punctuation single-token class members were found, although the declared rule strips trailing punctuation.

Table SHA-256 is computed over UTF-8 bytes of `json.dumps({'counts': counts, 'members': members}, ensure_ascii=False, sort_keys=True, separators=(',',':'))` with members sorted by class (Yes before No) then `token_id` ascending. Value: `50b55c97cf96dda6c4d527b17f37bba9a9b54f6fd53579f0aa923c832664f645`.

## Fixed rules and definitions

**Selection.** Item id is the zero-based validation row index as a decimal string. The seed is `boolq-offlabel-30`. For each row index i, h(i) = SHA-256 hex digest of UTF-8 bytes of `<seed>:<i>` where i is the decimal row index with no leading zeros. Within each stratum (gold Yes and gold No separately), sort by (h(i), i) ascending and take the first 15. Ties break by row index; no hash ties occurred. N = 30, fold k = 1 (fold = int(h(i), 16) mod 1 = 0 for every row, so metadata_fold = 0 everywhere and there is a single fold with no held-out split).

The 30 selected item ids, sorted by numeric row index: `17`, `20`, `85`, `90`, `104`, `175`, `373`, `444`, `490`, `638`, `730`, `794`, `897`, `901`, `993`, `1007`, `1199`, `1262`, `1349`, `1853`, `1950`, `2294`, `2298`, `2440`, `2561`, `2761`, `3072`, `3188`, `3191`, `3235`.

Gold Yes ids (15): 17, 85, 90, 104, 175, 444, 901, 993, 1007, 1199, 1262, 1349, 2294, 2298, 2761. Gold No ids (15): 20, 373, 490, 638, 730, 794, 897, 1853, 1950, 2440, 2561, 3072, 3188, 3191, 3235.

Selection ranks 0 through 14 within each stratum follow the hash ordering (rank 0 = lowest (h(i), i)). Examples in `full_data_out.json` are sorted by ascending numeric row index, not rank. Each row stores stratum, rank, and h(i).

**Prompt.** The template is `'Passage: ' + passage + '\n\nQuestion: ' + question + '\n\nAnswer only Yes or No.'` (real newlines, no trailing newline, passage and question verbatim with no stripping or normalization). The message list is exactly one user message `[{"role":"user","content": <prompt>}]` with no system message. Call ids are `<row>a` and `<row>b` (e.g., `17a`, `17b`). For all 30 items, the two prompt copies are byte-identical in UTF-8 (identical SHA-256 and byte lengths recorded, `metadata_prompts_byte_identical` true everywhere). The maximum prompt length is 1,263 UTF-8 bytes.

## Reference values and downstream shared protocol (not computed here)

```text
Selection: 'Item id is the zero-based validation row index as a decimal string; seed is boolq-offlabel-30; within each stratum order row ids by SHA-256(<seed>:<row>), take the first 15 gold Yes ids and the first 15 gold No ids; N=30; fold k=1 (SHA-256 number modulo 1 gives the single fold, no held-out split).' Prompt: for each item the same message list, a single user message with content 'Passage: <passage>\n\nQuestion: <question>\n\nAnswer only Yes or No.', sent as call id '<row>a' and '<row>b' with byte-identical messages. Class table: 'a token id is in the Yes class or the No class when its decoded single-token text after stripping surrounding whitespace and trailing . , ! ? ; : lowercases to yes or no.' Reference values: BoolQ validation 3270 rows; gold No (answer=False) 1237; gold Yes (answer=True) 2033; passage max 4781 chars; seed 'boolq-offlabel-30'; N=30; 15/15; calls per item 2; max paid calls 60 (later artifact only); max output tokens 16; top_logprobs 20; temperature 1.0; top_p 1.0; illustrative sd 2.5; tail_threshold 0.01 (later audit only). Downstream shared protocol carried here for consistency but NOT computed in this artifact: a valid pair is one whose both sampled first tokens belong to the declared classes; an invalid first token is recorded separately; a flip is a valid pair with one sampled Yes and one sampled No; for any usable item an invalid pair contributes 0 flips so the expectation of K does not renormalize by valid-pair retention; two-label flip chance g = y1*n2 + n1*y2; complement flip chance g^c = y1*(1 - y2) + (1 - y1)*y2; g^c - g = y1*r2 + y2*r1 when r = 1 - y - n; Poisson-binomial sd sqrt(sum_i g_i*(1 - g_i)); audit listed mass L = sum exp(logprob) over every listed top_logprobs entry, T = 1 - L, both declared classes present, a readable/audited call requires T <= 0.01, r = O + T with O = L - y - n, failing calls flagged audit_fail and excluded from every count and pair comparison; on audited calls sampled first tokens partition into listed Yes, listed No, listed invalid and unlisted with probabilities y, n, O, T. The dataset artifact supplies only classes/ids/prompts; the experiment artifact performs the calls and the audit.
```

These downstream quantities are carried into `metadata.protocol_reference.restatement_verbatim` for consistency but are not computed here. No model outcomes, logprobs, costs, or OUT.jsonl exist in this artifact. The later experiment artifact owns the mistralai/mistral-nemo model via the run's aii-openrouter tool, provider Parasail only/order (no fallbacks), with temperature 1.0, top_p 1.0, max_tokens 16, logprobs true, top_logprobs 20, exactly 2 calls per item, and at most 60 paid calls (pilot first 4 pairs = 8 calls then resume). The user target for spend is well under $0.10.

## Layout

- `data.py` -- public entry point; imports and runs the same builder as `build_dataset.py`.
- `artifact_common.py` -- shared pinned constants, SHA-256/fingerprint/table-hash formulas, normalization and classification helpers, and mini/preview payload and truncation helpers for the `exp_sel_data_out` shape.
- `build_dataset.py` -- verifies pinned BoolQ parquet and card hashes, validates the 3,270-row pool, draws the stratified 15+15 ids by SHA-256, builds prompts, enumerates the full Mistral-Nemo vocabulary and class table, writes `full_data_out.json` and `provenance/boolq_card_at_revision.md`. Writes `failure_report.json` and exits nonzero on hard failure.
- `validate_dataset.py` -- 26 checks (21 internal spec checks, 4 live rechecks when resources exist, report absolute-path integrity). Writes `validation_report.json` (and `failure_report.json` on failure).
- `full_data_out.json` -- complete artifact in the `exp_sel_data_out` grouped shape: top-level `metadata` (with nested `variant_classes` and `fold_k` = 1) and `datasets` holding one dataset group named `google/boolq` with the 30 example rows. 135,733 bytes.
- `mini_data_out.json` -- the full artifact with each dataset group's `examples` sliced to the first 3; top-level metadata including nested `variant_classes` intact. Produced by the aii-json formatter. 39,395 bytes.
- `preview_data_out.json` -- recursive preview truncation of the mini: strings longer than 200 characters cut to 200 + `"..."`, lists recursively sliced to first 3 items (so the preview shows only the first 3 `item_ids` and the first 3 class members; counts and `table_sha256` stay full). Dataset group and metadata including nested `variant_classes` retained. Produced by the aii-json formatter. 20,934 bytes.
- `validation_report.json` -- 26 checks (name, expected, observed, pass), output SHA-256 values, `overall_pass` true, no warnings. 30,046 bytes.
- `provenance/boolq_card_at_revision.md` -- byte-exact HF BoolQ dataset card at the pinned revision. 6,570 bytes.
- `pyproject.toml` -- project metadata (name dataset_iter2_dir2_1, version 1.0.0, requires-python >=3.12) and the same 59 exact pinned dependencies as `requirements.txt`. 1,572 bytes.
- `requirements.txt` -- pip freeze of the workspace venv (59 pinned packages). 1,055 bytes.
- `reproducibility.md` -- complete step-by-step reproduction instructions covering environment setup, build commands, and expected outputs.
- `restore.sh` -- creates venv, installs requirements, recreates the optional skill-download pool JSON, runs `build_dataset.py` (which fetches pinned raw artifacts), regenerates mini/preview through the shared helpers, runs `validate_dataset.py`.
- `.aii/manifest.yaml` -- heavy-path manifest; `entries: []` (no heavy paths need a decision).
- `scratch/` -- non-published intermediates: dataset pool JSON at `scratch/datasets/full_google_boolq_default_validation.json`, HF cache at `scratch/hf/hub`, logs at `scratch/logs/`. Never kept or published.
- `.venv/` -- local Python 3.12 environment (about 540 MB), not published.

## Column dictionary

Each of the 30 example rows has exactly 21 keys:

| Key | Type | Description |
|---|---|---|
| `input` | string | Prompt string (passage + question + instruction). |
| `output` | string | Gold label, `"Yes"` or `"No"`. |
| `metadata_fold` | int | Always 0 (single fold, k = 1). |
| `metadata_item_id` | string | Zero-based validation row index as a decimal string. |
| `metadata_row_index` | int | Validation row index (0 through 3,269). |
| `metadata_question` | string | BoolQ question text. |
| `metadata_passage` | string | BoolQ passage text. |
| `metadata_gold_answer_bool` | bool | Native boolean answer (`true` or `false`). |
| `metadata_gold_label` | string | `"Yes"` or `"No"`. |
| `metadata_stratum` | string | `"Yes"` (gold Yes) or `"No"` (gold No). |
| `metadata_selection_rank` | int | Rank 0 through 14 within the stratum (hash order). |
| `metadata_selection_hash` | string | 64-character hex SHA-256 of `<seed>:<row>`. |
| `metadata_call_id_a` | string | `"<row>a"`, e.g. `"17a"`. |
| `metadata_call_id_b` | string | `"<row>b"`, e.g. `"17b"`. |
| `metadata_prompt_a` | string | Prompt copy a (byte-identical to `input`). |
| `metadata_prompt_b` | string | Prompt copy b (byte-identical to `input`). |
| `metadata_prompt_sha256_a` | string | SHA-256 of prompt a UTF-8 bytes. |
| `metadata_prompt_sha256_b` | string | SHA-256 of prompt b UTF-8 bytes. |
| `metadata_prompt_bytes_a` | int | UTF-8 byte length of prompt a. |
| `metadata_prompt_bytes_b` | int | UTF-8 byte length of prompt b. |
| `metadata_prompts_byte_identical` | bool | Always `true`. |

There is no per-row nested metadata dict; all metadata fields are flat `metadata_*` keys.

`full_data_out.json` follows the `exp_sel_data_out` grouped schema. Its top-level keys are `metadata` and `datasets`. `metadata` has sub-keys `artifact_id`, `artifact_type`, `build_status`, `generated_at_utc`, `source`, `selection`, `prompt`, `protocol_reference`, `validation`, `variant_classes` (with sub-keys `rule_text`, `rule_implementation`, `tokenizer`, `enumeration`, `counts`, `members`, `table_sha256`, `table_sha256_definition`), and `fold_k` (1). `datasets` is an array containing one dataset group: `dataset` = `google/boolq` and `examples` = the 30 rows. Each row uses `input`, `output`, and the 19 flat `metadata_*` keys listed above; there is no per-row `dataset`, `split`, `context`, or nested `metadata` key.

## How to run

Prerequisites: `uv`, Python 3.12, CPU only (no GPU or torch needed), network access to huggingface.co for the pinned downloads. The build runs in under one minute; decoding 131,072 ids takes about one to two seconds; peak memory stays far under 16 GB.

**1. Environment:**

```bash
uv venv .venv --python=3.12
uv pip install --python .venv/bin/python -r requirements.txt
```

**2. Build** (auto-fetches pinned parquet, card, and tokenizer artifacts into `scratch/hf/hub` and verifies SHA-256 constants):

```bash
export HF_HOME="$PWD/scratch/hf"
export HF_HUB_CACHE="$PWD/scratch/hf/hub"
.venv/bin/python data.py
```

The public entry point `data.py` delegates to `build_dataset.py`; running `.venv/bin/python build_dataset.py` with the same exports is equivalent. Or run `bash restore.sh`, which wraps all steps including optional skill pool recreation, mini/preview regeneration, and validation. `restore.sh` was tested end-to-end in a fresh scratch copy and passed all 26 checks; it did not produce the recorded final files, which came from the individual commands above.

**3. Optional skill pool download** (provides the extra skill JSON for `live_source_pool_recheck`):

```bash
.venv/bin/python /ai-inventor/.claude/skills/aii-hf-datasets/scripts/aii_hf_download_datasets.py google/boolq \
  --config default --split validation \
  --revision 35b264d03638db9f4ce671b711558bf7ff0f80d5 \
  --output-dir scratch/datasets
```

The build works without this file via the pinned parquet.

**4. Mini and preview:**

```bash
.venv/bin/python /ai-inventor/.claude/skills/aii-json/scripts/aii_json_format_mini_preview.py --format exp_sel_data_out --input full_data_out.json
```

This writes `mini_data_out.json` and `preview_data_out.json` beside `full_data_out.json`. For the grouped schema it slices each dataset group's `examples` to the first 3 for mini and recursively truncates that mini for preview, retaining the dataset group and top-level metadata including nested `variant_classes`. `restore.sh` includes an equivalent fallback using `artifact_common.build_mini_payload` and `artifact_common.build_preview_payload`.

**5. Validate:**

```bash
export HF_HOME="$PWD/scratch/hf"
.venv/bin/python validate_dataset.py
```

Exit 0 and `overall_pass` true on success. If live resources are absent, the validator skips live checks with warnings but still runs internal checks. A mismatch or exit 1 writes `failure_report.json`. The validator accepts `--full`, `--mini`, `--preview`, `--report`, `--pool-file`, and `--hf-cache-dir`.

All three JSON outputs also pass the aii-json `exp_sel_data_out` schema validation. To check the full file:

```bash
.venv/bin/python /ai-inventor/.claude/skills/aii-json/scripts/aii_json_validate_schema.py --format exp_sel_data_out --file full_data_out.json
```

The same check passes for `mini_data_out.json` and `preview_data_out.json`.

## Restoring removed files

`.aii/manifest.yaml` has `entries: []`. There are no delete entries or heavy kept paths. All kept deliverables are small text files under 20 MB and stay in the repository. `scratch/` is never kept, and `.venv/` is excluded from publishing.

To recreate the removed local environment and raw downloads, run:

```bash
bash restore.sh
```

This creates `.venv` from `requirements.txt`, recreates the optional skill-download pool JSON, runs `build_dataset.py` (which fetches the pinned raw artifacts with `hf_hub_download` at the pinned revisions), regenerates mini/preview through `artifact_common.build_mini_payload` and `artifact_common.build_preview_payload`, and runs validation.

Equivalent manual commands:

```bash
uv venv .venv --python=3.12
uv pip install --python .venv/bin/python -r requirements.txt
export HF_HOME="$PWD/scratch/hf"
export HF_HUB_CACHE="$PWD/scratch/hf/hub"
.venv/bin/python build_dataset.py
```

Raw artifacts that are re-downloaded and checksum-verified by the builder: the pinned BoolQ parquet `data/validation-00000-of-00001.parquet` (SHA-256 `52355d11524b4b874a9b9dcc278feb10f672d52c4f4eff9872e695ede59820f8`, 1,257,630 bytes), the BoolQ card `README.md` (SHA-256 `07447668f46c7c1e62e24b650ea2a73f1ab34f2b3759b1587c7b7a81b4bf1cf4`, 6,570 bytes), and the six Mistral-Nemo Instruct tokenizer artifacts listed above, plus the Base repository's `tekken.json`, `tokenizer.json`, and `tokenizer_config.json` for comparison. All are fetched by `hf_hub_download` with pinned revision SHAs. No model weights (.safetensors) are fetched.

If a rebuilt `full_data_out.json` receives a new `generated_at_utc` timestamp, regenerate mini/preview, rerun `validate_dataset.py` and the aii-json schema checks, and update the recorded hashes.

## Validation results

`validation_report.json` records 26 checks total, 26 passed, zero warnings, and no failure details. `overall_pass` is true. All three JSON outputs (full, mini, preview) also pass the aii-json `exp_sel_data_out` schema validation.

The checks break down as 21 internal spec checks, 4 live rechecks (`live_source_pool_recheck`, `live_pinned_parquet_recheck`, `live_tokenizer_reexamination`, `live_provenance_card_hash`), and 1 report absolute-path integrity check. All four live checks ran and passed.

Output file hashes:

| File | Bytes | SHA-256 |
|---|---|---|
| `full_data_out.json` | 135,733 | `45366ece939ee1506c33adf138e374122fd14d905b0a7f370623ebaece3c882f` |
| `mini_data_out.json` | 39,395 | `fb11968b8a19ed4bf8252d93746279a1dd0da8176a23d565acb86d99a86b9801` |
| `preview_data_out.json` | 20,934 | `e5c0dad6395fce42ad167700551851d78ec9718e4e5b3e6dc15ddd61cedfcd6c` |
| `validation_report.json` | 30,046 | `c192ce7b2274efc691955d4a07e8a30c9441a72144fbe2072e15dac54320b224` |

## Limitations and scope

- One benchmark (BoolQ validation) and one model tokenizer. The stratified 15/15 sample does not match the BoolQ validation prevalence of 2,033 gold Yes to 1,237 gold No (about 62% to 38%), so downstream results cannot be called a dataset-wide rate.
- N = 30 and two calls per item are fixed by protocol and far below typical study power. The illustrative Poisson-binomial standard deviation is about 2.5 flips. The downstream experiment must report uncertainty and a two-standard-deviation band. There is no calibration or test split (k = 1, no held-out evidence).
- No behavioral measures are computed here: no flip count K, no flip rate, no flip chance g or complement flip chance g^c, no gap D, no accuracy, no Brier score or AUC, no agreement frequency, no cost. These belong to the experiment artifact that writes OUT.jsonl.
- The token class table comes from the HF Mistral-Nemo-Instruct-2407 tokenizer, not confirmed against the served Parasail fp8 vocabulary by any call in this artifact. The later experiment must match decoded token strings from returned `top_logprobs` against this table. This is an explicit residual tokenizer-identity risk.
- Preview truncation cuts strings and lists for display. `full_data_out.json` and `mini_data_out.json` are authoritative for complete members, item ids, and all hash values.
