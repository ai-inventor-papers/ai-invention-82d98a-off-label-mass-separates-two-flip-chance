# Repeated sampling agreement of Mistral-Nemo on yes/no questions

Does a language model give the same yes-or-no answer when the same question is asked twice under identical settings? This experiment sent 30 Google BoolQ validation questions to mistralai/mistral-nemo (Parasail fp8, an 8-bit floating-point quantised endpoint) through OpenRouter and compared each pair of answers. The headline result is 29 of 30 questions received the same first-token label both times (96.7%), but the recorded token-class probability masses did not match the realized sampled counts, so the verdict is contradicted.

## What was done

The staged dataset artifact `full_data_out.json` fixes 30 real Google BoolQ validation questions, 15 with gold label Yes and 15 with gold label No. Each question was asked twice, byte-identically, to mistralai/mistral-nemo pinned to the Parasail fp8 endpoint through OpenRouter. Generation settings were temperature 1.0, top_p 1.0, max_tokens 16, logprobs true, top_logprobs 20, no penalties. The first 4 pairs (8 calls) ran as a pilot batch, then the remaining 26 pairs (52 calls) ran as the main batch. At most 60 paid calls were allowed.

Parsing reads the first generated position only. Yes mass (y) and No mass (n) are each the sum of exp(logprob) over listed entries in the declared Yes and No token classes (6 token ids per class in the class table). Accepted off-label residual (r) equals 1 minus y minus n. The listed-mass audit requires both classes present among the top_logprobs entries and unlisted tail mass at most 0.01. A usable audited item has both calls readable and both calls passing the audit.

Two comparison rules apply. The two-label flip chance counts only pairs where one call sampled Yes and the other sampled No. The complement rule treats every non-Yes sampled token as No. The difference gap (d) for each item equals y1 times r2 plus y2 times r1 from the two calls' residuals and class masses. The off-label pair event (E_off) is one sampled Yes with one sampled invalid token, predicted by the gap D as the sum of d values. The complement pair count (C_comp) counts pairs with exactly one sampled Yes among the two tokens, predicted by the complement sum S_gc. A flip is a valid pair where one call sampled Yes and the other sampled No.

## Results

All 60 planned calls succeeded and all used the Parasail provider. All 60 readable calls had 20 top_logprobs entries with the sampled token first, and all passed the audit with 0 failures. The largest unlisted tail mass was 0.00036. No invalid sampled first tokens appeared. All 30 items are usable audited items. No readable calls were missing a declared class. The first 8 pilot calls passed the pilot gate, and the remaining 52 calls then ran.

Recorded spend was $0.00028005 (about $0.00028), matching the token-based estimate. The 60 calls used 9,166 prompt tokens and 169 completion tokens at $0.0300 per million tokens on both input and output, far below the $0.10 cap. The worst-case bound for 60 calls using the largest prompt of 1,263 UTF-8 bytes plus 16 output tokens is $0.0023.

## Agreement

29 of 30 questions got the same Yes/No first-token label both times (96.7%, Wilson 95% interval 83.3% to 99.4%). The same sampled first token appeared both times in 29 of 30 pairs as well. Exact answer text matched only 17 of 30 times (56.7%, interval 39.2% to 72.6%) because trailing punctuation or continuation words differed. Pair outcomes were 17 No+No, 12 Yes+Yes, and 1 Yes+No. The one flip is row 2298 ("can it rain if there are no clouds", gold Yes), where call a sampled Yes and call b sampled No.

Only 2 of 60 completions had extra words after Yes or No. Item 901 call b produced "Yes, cows can get up after being tipped." and item 3072 call b produced "No. The top sirloin is a specific part of the sirloin". All sampled first tokens belonged to declared classes. The first-token parse does not check whether the whole completion up to 16 tokens contains only Yes or No.

## Verdict

The verdict is **contradicted**. Marginal sampled Yes count was 25 versus expected recorded Yes mass sum 28.50 (spread 1.60, z = -2.18). Sampled No count was 35 versus expected recorded No mass sum 31.47 (spread 1.61, z = +2.19). Both depart beyond the 2-SD band. Invalid-token count on audit-pass calls was 0 versus sum r 0.029 (z = -0.17). Off-label pair count was 0 versus predicted gap 0.00719 (z = -0.085). Complement pair count was 1 versus complement sum 2.58 (z = -1.15). Two-label flip count was 1 versus sum 2.573 (z = -1.14, secondary check within band). All pair-level checks stayed within the 2-SD band. No near-zero zero-spread conditions applied.

Verdict precedence is cannot tell, then contradicted, then no difference, then consistent. Decisive contradiction flags are false. Contradicted means the recorded Yes/No marginal masses did not match the realized sampled counts beyond the two-SD band, while pair-level checks stayed within band.

## Verification

Dataset verification passed. Offline contract self-tests passed 33 of 33. Free budget preflight passed before paid calls. The independent output verifier passed 24 of 24 checks. Schema validation of `full_method_out.json`, `mini_method_out.json` and `preview_method_out.json` against exp_gen_sol_out passed under strict mode, with non-empty prediction fields.

## Repository layout

- `full_method_out.json` -- Schema-valid complete output. Wrapper fields (artifact, question, verdict, results, file names and checks) are under metadata because exp_gen_sol_out permits only metadata and datasets at top level. metadata.results holds calibration_results.json verbatim. `datasets[0].examples` has 60 prediction-bearing examples, one per actual paid call: `input` is the byte-identical prompt, `output` is that call's API-recorded completion text, and `predict_first_token_class` plus `predict_sampled_token` report the realized first sampled class and token. metadata_* fields add item, call, mass, audit, provider, cost and pair diagnostics; OUT.jsonl remains the 30-question pair table.
- `mini_method_out.json` and `preview_method_out.json` -- Formatted three-example mini and truncated preview copies generated from `full_method_out.json`.
- `collection.json` -- Named list of the 30 BoolQ items with id, question title, source address and the number of records (two calls each).
- `reproducibility.md` -- Complete Ubuntu reproduction procedure with environment, commands, seeds, settings and expected outputs.
- `pyproject.toml` -- Project metadata with Python 3.12 requirement and the empty pinned dependency list (standard library only).
- `OUT.jsonl` -- 30 rows, one per question, with both calls' answers, costs, logprob masses, audit flags and pair-level quantities.
- `raw_calls.jsonl` -- 60 raw paid response records with provider, logprobs list, usage and cost_usd.
- `calibration_results.json` -- Aggregates, per-call masses, tests, verdict, secondary flip check, limitations and cost totals.
- `pilot_gate.json` -- Pilot gate pass/fail record.
- `dataset_check.json` -- Dataset verification output.
- `selftest_report.json` -- Offline self-test results (33 of 33).
- `checks_report.json` -- Independent verifier results (24 of 24).
- `preflight.json` -- Free budget preflight record.
- `phase_status_pilot.json` and `phase_status_rest.json` -- Phase completion status.
- `core.py` -- Shared logic for parsing, auditing and comparison rules.
- `aii_openrouter_logged.py` -- Logging-only copy of the aii_openrouter.py tool. Only `_paid_result` is extended with provider, logprobs and response_id fields. Behaviour is otherwise unchanged.
- `run_calls.py` -- Sends paid calls in pilot or rest phase.
- `analyze.py` -- Aggregates results and runs calibration tests.
- `verify_outputs.py` -- Independent output verifier.
- `selftest.py` -- Offline contract self-tests.
- `method.py` -- End-to-end orchestrator.
- `full_data_out.json` -- Staged finished dataset artifact with the 30 fixed items and the Yes/No class table.
- `logs/` -- Phase logs.
- `scratch/` -- Empty intermediate folder, never kept.
- `.aii/manifest.yaml` -- Storage decisions.
- `reproducibility.json` -- Commands, file hashes and cost ledger summary.
- `prose.json` -- Writer-supplied summary and limitation sentences.
- `results/recompute_headline.py` -- Independent standard-library script that rebuilds the headline numbers from raw records without importing the production analysis code, plus placebo and shuffled-label checks.
- `results/recompute_headline.json` -- Output of that independent recomputation and published cross-check.
- `card/figure.png` -- Two-panel slide figure of the 29/30 same-first-word count and the actual versus expected Yes/No answer counts.
- `card/figure_spec.json` -- Chart spec used to render `card/figure.png`.

## How to run

```bash
python3 selftest.py
python3 aii_openrouter_logged.py budget
python3 run_calls.py pilot
python3 run_calls.py rest
python3 analyze.py
python3 verify_outputs.py
python3 method.py
python3 results/recompute_headline.py
```

Complete Ubuntu setup, pinned Python-environment details and per-stage commands are in `reproducibility.md`.

`method.py` runs dataset verification, offline tests, free budget preflight, pilot gate, main batch (only if pilot gate holds), analysis, verifier and final assembly. Only `OPENROUTER_BASE_URL` and `OPENROUTER_API_KEY` are needed for paid phases. Neither variable is printed. This run had both set by the environment.

The pipeline is resume-safe. `run_calls.py` filters ids already present in `raw_calls.jsonl` and never resends recorded ids. `full_data_out.json` is already in the workspace, so no downloads or tokenizer loads occur. Prerequisites are Python 3.12 standard library only, network access only for paid calls through the run proxy, and a price snapshot of Parasail fp8 at $0.0300 per million prompt and completion tokens.

To obtain a fresh sample of draws from scratch, delete `raw_calls.jsonl` and `OUT.jsonl` first, because existing records are reused and temperature 1.0 sampling is not deterministic.

## Restoring removed files

`.aii/manifest.yaml` has `entries: []` because every file is small text, all under 20 MB. The largest file is `full_method_out.json` at about 366 KB. No heavy download and no generated binary exists. `scratch/` is never kept and needs no restore. No delete entries exist, so no install, download or regeneration command is required for removed data. Every input and output file stays in the repository at its relative path.

The google/boolq dataset is not downloaded by the pipeline because the staged dataset artifact already supplies the fixed rows and class table. If rebuilding the dataset were ever needed, the source would be google/boolq validation with the staged selection rule, but no delete entry or restore command applies.

## Deviations and checks

Wrapper fields are carried under metadata because of the exp_gen_sol_out schema constraint. Dataset examples are one row per actual paid call (60 here) rather than one per question pair, so prediction fields and the example-count floor are met from saved call records without adding questions or paid calls; the full pair metrics remain in metadata.results. Item identity equality is checked as a decimal string of the stored integer item id. No protocol step was skipped or replaced. No non-scored protocol check failed. The two scored marginal tests depart by design and yield the contradicted verdict. Calibration-of-correctness quantities are not computed because the predicted outcome is two-call agreement or disagreement, not correctness. Parsing checks only the first generated position.

All verification gates listed above passed.

## Upload ignore patterns

Transient cache and session plumbing are ignored on upload.

```
(^|/)scratch/
(^|/)__pycache__/
(^|/)\.venv/
^\.repl_agent\.ptylog$
^\.aii_claude_session\.json$
```
