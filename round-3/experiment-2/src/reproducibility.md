# Reproducing the repeated-sampling off-label experiment

This procedure rebuilds the checked outputs in this artifact folder. The experiment asked 30 fixed BoolQ validation questions twice, byte-identically, to `mistralai/mistral-nemo` on the pinned Parasail fp8 endpoint through the run's OpenRouter proxy. It recorded the first generated token's log-probability distribution, compared recorded Yes/No masses with realized sampled tokens, and checked the off-label residual predictions for two-call disagreements.

## 1. Get the artifact

The workspace is published as one folder inside a public GitHub repository. Clone that repository and change into the folder that contains `method.py` and `full_data_out.json` (the folder name is assigned by the repository, not by this run):

```bash
git clone <PUBLIC_REPOSITORY_URL> aii-artifacts
cd aii-artifacts/<folder-containing-method.py>
```

No path below is tied to the server's original workspace. Commands are run from that folder.

## 2. Runtime, system packages, Python and virtual environment

The recorded run used Linux x86-64 `cpu_basic` hardware: 2 vCPUs, 16 GB RAM, 100 GB disk quota, no GPU. CPython was 3.12.14. It ran on CPU only and peak memory was far below the quota. Approximate total wall-clock for the fresh paid phases was about 12 seconds (8 pilot calls plus 52 main calls); the subsequent resume-safe analysis/verification run took under a few seconds. The outer guards were 600 s for the pilot and 3,600 s for the rest phase.

The code imports only the Python standard library. No third-party Python packages were installed, so `pyproject.toml` has an empty pinned dependency list and `uv pip freeze --python .venv/bin/python` prints nothing.

On Ubuntu, provide `git`, CPython 3.12.14, the `venv` module, and GNU `timeout` (part of `coreutils`). No other apt package was needed by this experiment. The actual run's environment already provided Python 3.12.14 and `uv 0.6.14`; no system packages were installed during the run.

The local virtual environment in the recorded workspace was created as:

```bash
uv venv --python python3 .venv
uv pip freeze --python .venv/bin/python   # no output: dependencies are empty
```

The equivalent standard-library command on an Ubuntu machine with Python 3.12.14 is `python3 -m venv .venv`. Activating it is optional because the scripts use only the standard library; if desired, `. .venv/bin/activate`.

Verify the interpreter version before running:

```bash
python3 --version   # must report Python 3.12.14
```

## 3. Downloads, models, staged data and environment variables

No dataset, tokenizer or model weights were downloaded during this experiment. The 30 fixed rows and the 12-token Yes/No class table are already in the staged input `full_data_out.json` (135,733 bytes), copied from the dataset dependency artifact. The dataset source is `google/boolq`, config `default`, split `validation`, revision `35b264d03638db9f4ce671b711558bf7ff0f80d5`; the draw seed is `boolq-offlabel-30` and produced 15 gold-Yes and 15 gold-No rows. No tokenizer enumeration occurs; the class-table SHA is checked from the staged file.

The model is reachable only through the copied `aii_openrouter_logged.py` tool and the run's OpenRouter proxy. The two required environment variables are supplied by the proxy service and must be set by name only; never print their values:

- `OPENROUTER_BASE_URL`
- `OPENROUTER_API_KEY`

No `HF_HOME`, `HF_HUB_CACHE` or similar cache variable was overridden, and no free `:free` model or `local-llm` supplied any answer. Every paid call went through the logged proxy tool. The live price snapshot at 2027-01-01 UTC was $0.0300 per million prompt tokens and $0.0300 per million completion tokens on Parasail fp8; costs are also recorded per response in `raw_calls.jsonl`.

## 4. Protocol settings held fixed

For the two calls of each item, the settings were identical: `temperature=1.0`, `top_p=1.0`, `max_tokens=16`, `logprobs=true`, `top_logprobs=20`, `provider={"only":["parasail"],"order":["parasail"],"allow_fallbacks":false}`, with no penalties, top_k, min_p, seed, stop or response-format field. Prompt template per item was:

```text
Passage: <passage>

Question: <question>

Answer only Yes or No.
```

The message list had one user message and no system message. The two prompt copies per row were byte-identical (SHA-256 and byte length equal; maximum 1,263 UTF-8 bytes). Call ids are `<row>a` and `<row>b`. The first four pairs (ids 17, 20, 85, 90; 8 calls) formed the pilot at parallel 2; the remaining 26 pairs (52 calls) formed the main batch at parallel 4, sent only if the pilot gate held. No id recorded in `raw_calls.jsonl` was resent. Sampling at temperature 1.0 is nondeterministic.

## 5. Commands actually run, in order

The actual fresh run was orchestrated by:

```bash
python3 method.py
```

`method.py` executes the following stages in this order, with the same commands that were invoked during the recorded run. It is resume-safe: if all 60 call ids are already in `raw_calls.jsonl`, as in the published artifact, the paid phases send nothing and reuse the archived records.

1. Dataset verification, producing `dataset_check.json` (zero paid calls):
   ```bash
   python3 -c "from pathlib import Path; import core; core.write_json(Path('dataset_check.json'), core.verify_dataset())"
   ```
   This asserts 30 rows, 15/15 gold strata, byte-identical prompt copies, the class-table SHA, and prompt length at most 1,263 bytes; failure exits nonzero before any paid call.

2. Offline contract tests, producing `selftest_report.json` (zero paid calls):
   ```bash
   python3 selftest.py
   ```

3. Free budget preflight, producing `preflight.json` (no paid call):
   ```bash
   python3 aii_openrouter_logged.py budget
   ```
   Only `OPENROUTER_BASE_URL` and `OPENROUTER_API_KEY` are read; neither value is printed. This run started with $7.00 remaining and required at least $0.02.

4. Pilot batch, at most 8 paid calls, outer guard 600 s:
   ```bash
   timeout 600 python3 run_calls.py pilot
   ```

5. Pilot gate from the pilot records, writing `pilot_gate.json`; then, only if the gate is true, the main batch at most 52 paid calls, outer guard 3,600 s:
   ```bash
   timeout 3600 python3 run_calls.py rest
   ```
   `method.py` computes the gate itself before deciding whether to run stage 5. The gate requires all 8 pilot records to exist, be `ok=True`, have readable `logprobs.content[0].top_logprobs`, and report provider Parasail.

6. Analysis, producing `OUT.jsonl` and `calibration_results.json` (zero paid calls):
   ```bash
   python3 analyze.py
   ```

7. Independent stored-output verification, producing `checks_report.json` (zero paid calls):
   ```bash
   python3 verify_outputs.py
   ```

8. Final assembly of `full_method_out.json` in the `exp_gen_sol_out` schema, including 25 checks in its metadata and 60 call-level prediction-bearing examples assembled only from saved call records. `method.py` writes `logs/*.log` for these stages.

After the run, the independent raw-data re-derivation and placebo checks were executed once:

```bash
python3 results/recompute_headline.py
```

Optional deliverable formatting (the full/mini/preview files are already present):

```bash
python3 /ai-inventor/.claude/skills/aii-json/scripts/aii_json_format_mini_preview.py --input full_method_out.json
```

That helper writes `mini_method_out.json` and `preview_method_out.json` beside the full file. No paid calls are made by any of these post-run commands.

## 6. Expected output files and numbers

A successful clean run with the archived records yields:

- `OUT.jsonl`: 30 rows in dataset order, each with the question, passage, gold label, prompt, both actual answer texts, sampled first tokens/classes, y/n/r/L/T/O, audit flags, provider, per-call costs and pair quantities. Uncalled rows would have null answer text and costs, never fabricated text.
- `raw_calls.jsonl`: 60 records, 60 unique planned ids, `ok=True` for all 60, provider `Parasail` for all 60, 9166 prompt tokens and 169 completion tokens. All 60 readable calls have 20 top_logprobs entries, the sampled token first, both Yes and No classes present, and audit pass; maximum unlisted tail mass is 0.00036133243031111206 (reported in the summary as 0.00036). There are 0 invalid sampled first tokens, 0 sentinel entries, 0 malformed entries, and 0 missing classes.
- `calibration_results.json`: 30 usable audited items. Same first-token Yes/No label twice: 29/30 (96.7%, Wilson 95% interval 0.83329 to 0.99409). Same exact answer text twice: 17/30 (56.7%, interval 0.39197 to 0.72623). Pair outcomes: 17 No+No, 12 Yes+Yes, 1 Yes+No. The one flip is item 2298.
- Pair-level two-label flip check: K=1 versus S_g=2.572935, SD 1.375670, z=-1.143396 (within the 2-SD band). Complement check: C_comp=1 versus S_gc=2.580123, SD 1.377537, z=-1.147064. Off-label gap: E_off=0 versus D=0.00718808, SD 0.0847433, z=-0.084822. Invalid sampled tokens on audit-pass calls: C_I_A=0 versus sum r=0.0285758, SD 0.168964, z=-0.169124.
- Marginal checks: sampled Yes count 25 versus sum y 28.497187, SD 1.604308, z=-2.179872; sampled No count 35 versus sum n 31.474237, SD 1.608717, z=+2.191662. Both depart beyond 2 SD, so verdict is **contradicted**; reasons are `yes_marginal:abs_z_gt_2` and `no_marginal:abs_z_gt_2`. There are no near-zero zero-spread conditions and both decisive contradiction flags are false.
- Costs: recorded and token-based estimated spend both sum to $0.00028005 (rounded to eight decimals), below the $0.10 cap. The conservative 60-call bound using 1,263 prompt bytes plus 16 completion tokens at $0.0300/M is $0.0023022. The exact price snapshot is a dated record; if a reader repeats paid calls later, current provider prices may differ.
- `selftest_report.json`: 33/33 pass. `checks_report.json`: 24/24 pass. `dataset_check.json`: all dataset checks pass. `full_method_out.json`, `mini_method_out.json` and `preview_method_out.json`: strict exp_gen_sol_out schema-valid complete/mini/preview outputs with wrapper fields under metadata. The full output has 60 call-level dataset examples, each with non-empty string `predict_first_token_class` and `predict_sampled_token` fields taken from the saved call; `input` is the byte-identical prompt and `output` is that call's actual recorded completion text. `metadata.results` still holds the full 30-pair metrics verbatim, and `OUT.jsonl` still has 30 item rows.
- `results/recompute_headline.json`: independently rebuilt numbers with `published_mismatch_count: 0` against stored aggregates. Its fixed-seed placebo (seed 20270101) drawing sampled classes from recorded per-call y/n/residual masses produces no marginal departure (z=-0.310 and +0.327), so the observed contradiction is not reproduced on that placebo; across 200 fixed placebo seeds only 11 show a chance marginal departure. Shuffling the 60 actual sampled labels across call slots leaves marginal totals unchanged but makes the pair-level K and complement checks depart (z=7.580 and 7.564), confirming those paired-mass checks are sensitive to pairing. The off-label E_off control remains uninformative in that shuffle because the recorded sample has zero invalid sampled tokens.

## 7. Exact-reproduction caveat

`raw_calls.jsonl` is the recorded evidence: running the analysis commands above without deleting it reproduces every number exactly. Deleting `raw_calls.jsonl` and `OUT.jsonl` starts a fresh paid sample; because temperature is 1.0, call sampling is nondeterministic and a fresh 60-call run will generally not produce the same answers or agreement counts. A reader must not claim the published sample is regenerated identically from fresh API draws; the archived raw file is what makes the published analysis exact.

The independent recomputation in `results/recompute_headline.py` reads `raw_calls.jsonl` and `full_data_out.json` directly, imports none of `core.py`, `analyze.py` or `verify_outputs.py`, and rebuilds the headline counts, masses, z scores, intervals, costs and verdict from those raw inputs before cross-checking `calibration_results.json`. Its missing `tokenizer_identity_mismatches`/sentinel-related code paths are not exercised because the live sample has none; all headline claims, all-call/all-provider/all-audit/all-usable statements and the two extra-word completion ids are checked directly from the raw records.

## 8. Files a reader can inspect

`README.md` gives the experiment summary and layout; `reproducibility.json` stores commands, hashes and the cost ledger; `collection.json` lists the 30 named BoolQ items and their two records each; `pyproject.toml` records the empty pinned dependency set; `results/` holds the independent audit script and output; `logs/` holds the recorded stage logs; `full_data_out.json` is the staged input. No scratch download or removed data file needs restoring.
