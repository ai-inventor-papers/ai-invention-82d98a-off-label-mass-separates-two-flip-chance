# Reproducibility record

This file documents how every source in the artifact was found, fetched, validated, and can be retraced. It is a companion to the structured result in research_out.json and the evidence ledger in the research report.

## Checked date and retrieval window

All sources were checked on 2027-01-01 UTC. The retrieval window ran from approximately 13:00 to 13:09 UTC on that date. Local evidence files were written between 13:00 and 13:08 UTC, with the window timestamp recorded at 13:09:36 UTC. The SHA-256 checksum list over the evidence directory was created afterward, around 13:25 UTC.

## Discovery searches

Eight discovery queries were run in two groups: four general web searches and four GitHub public API issue searches. Snippets returned by discovery queries were treated as pointers to sources, never as evidence. Every factual claim in the artifact is supported by a passage read from a fetched page or raw file, not from a search snippet.

### General web searches

All four general searches used the aii_fast_web_search.py script from the aii-web-tools skill, called with --max-results 10. The script tries multiple free search backends and returns the first working result set.

1. Query: `-9999.0 logprobs top_logprobs sentinel OpenRouter`. Engine that returned results: exa (ddg produced no results, ddgs failed, marginalia timed out). Results inspected: 10 of 10. Outcome: no primary OpenRouter or Parasail documentation of sentinel or value rewriting was found.

2. Query: `OpenRouter top_logprobs sampled token normalization logprobs`. Engine: ddgs (Brave/DuckDuckGo path). Results inspected: 10 of 10. Outcome: only broad OpenRouter documentation and support pages; no primary statement about value rewriting or sampled-token slot order.

3. Query: `site:openrouter.ai changelog logprobs top_logprobs`. Engine: exa. Results inspected: 9 of 10 (one fewer result returned by the engine). Outcome: discovery led to fetching the changelog; the later full-page regex search for "logprob" over the entire changelog page returned zero matches.

4. Query: `Parasail inference engine vLLM version logprobs_mode max_logprobs top_logprobs`. Engine: exa. Results inspected: 10 of 10. Outcome: found the Parasail documentation surface and llms-full text endpoint; fetched directly. No deployed version, SHA, log-probability mode, or cap detail was found.

### GitHub public API issue searches

All four GitHub searches used the public unauthenticated GitHub REST API endpoint `https://api.github.com/search/issues` with query parameters `q=<url-encoded query>&per_page=10` and the Accept header `application/vnd.github+json`. No authentication token was used. Results were inspected on the first page only (at most 10 items); the API-reported total_count is recorded below but items beyond the first page were not read.

5. Query: `repo:vllm-project/vllm top_logprobs sampled token`. API total_count as retrieved: 96. Items inspected: 10 (first page). Outcome: located relevant vLLM issues and pull requests including sampled-first and deduplication history.

6. Query: `repo:vllm-project/vllm chat_top_logprobs_limit`. API total_count: 4. Items inspected: 4 (all results). Outcome: identified the chat limit helper and related bug and fix pull requests.

7. Query: `repo:vllm-project/vllm logprobs -9999 sentinel`. API total_count: 5. Items inspected: 5 (all results). Outcome: located historical sentinel complaint issue number 9453; this is historical context only.

8. Query: `org:OpenRouterTeam top_logprobs sampled token logprob`. API total_count: 0. Items inspected: 0. Outcome: no issues or pull requests from the OpenRouterTeam account were found on this topic. No primary gateway documentation was found in any of the eight searches.

## Fetched URLs, scopes, and evidence files

Each item below gives the URL fetched, the method used, the scope of what was actually read, and the evidence file where the downloaded content was saved.

### OpenRouter documentation

- **OpenRouter OpenAPI JSON.** URL: `https://openrouter.ai/openapi.json`. Method: curl. Scope: full download, 3,785,805 bytes. Inspected schemas ChatTokenLogprob, ChatTokenLogprobs, ChatChoice, ChatResult, ChatRequest, and batch schemas. Searched every occurrence of "9999" and found only UUID fragments and example strings, not logprob sentinels. Evidence file: evidence/openrouter/openapi.json.

- **OpenRouter model endpoints for mistral-nemo.** URL: `https://openrouter.ai/api/v1/models/mistralai/mistral-nemo/endpoints`. Method: curl. Scope: full JSON response, 6,520 bytes. Provider name Parasail, tag parasail/fp8, status 0, context_length 131072, quantization fp8, supported_parameters including logprobs and top_logprobs and not min_p. Evidence file: evidence/openrouter/mistral-nemo-endpoints.json.

- **OpenRouter parameters page.** URL: `https://openrouter.ai/docs/api_reference/parameters`. Method: aii_fast_web_fetch.py fetch. Scope: first 50,338 rendered characters of a 117,720-character page. Truncated. Evidence file: evidence/openrouter/parameters.txt.

- **OpenRouter create chat completion page.** URL: `https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion`. Method: aii_fast_web_fetch.py fetch, then full-page grep for 9999 and sentinel with zero matches. Scope: first 50,287 rendered characters of a 375,378-character page. Truncated. Evidence file: evidence/openrouter/create-chat-completion.txt.

- **OpenRouter API reference overview.** URL: `https://openrouter.ai/docs/api_reference/overview`. Method: aii_fast_web_fetch.py fetch. Scope: first 50,350 rendered characters of a 353,289-character page. Truncated. Evidence file: evidence/openrouter/overview.txt.

- **OpenRouter changelog.** URL: `https://openrouter.ai/docs/changelog`. Method: aii_fast_web_fetch.py fetch, then full-page regex grep for "logprob" over the entire 2,426,056-character page, returning zero matches. Scope: first 40,239 characters saved to file; the full-page grep was run over the entire rendered page. Evidence file: evidence/openrouter/changelog.txt.

### OpenAI reference

- **OpenAI Chat Completions create reference.** Canonical URL: `https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create`. Fetch URL: the same URL with a .md suffix (`create.md`), yielding the Markdown form. Method: curl. Scope: full markdown, 74,120 bytes. The first fetch attempt returned an HTML form page; the file was replaced with the full markdown URL fetch. Evidence file: evidence/openai/create-chat-completion.md.

### Parasail documentation

- **Parasail parameters page.** URL: `https://docs.parasail.io/parasail-docs/api-reference/parameters`. Method: aii_fast_web_fetch.py fetch. Scope: full rendered page, 3,974 bytes. States Parasail supports all vLLM parameters; lists defaults; no logprobs or top_logprobs entries. Evidence file: evidence/parasail/parameters.txt.

- **Parasail chat completions page.** URL: `https://docs.parasail.io/parasail-docs/api-reference/chat-completions`. Method: aii_fast_web_fetch.py fetch. Scope: full rendered page, 9,767 bytes. Describes OpenAI-compatible chat completions; no logprob semantics. Evidence file: evidence/parasail/chat-completions.txt.

- **Parasail full documentation text.** URL: `https://docs.parasail.io/parasail-docs/llms-full.txt`. Method: curl. Scope: full text, 311,799 bytes. Counts: "vllm" 18 occurrences, "logprob" 0, "top_logprobs" 0, "logprobs_mode" 0, "max_logprobs" 0. Dedicated-deployment table lists engine default as VLLM. No deployed version or SHA. Evidence file: evidence/parasail/llms-full.txt.

### vLLM documentation pages

- **Engine arguments page.** URL: `https://docs.vllm.ai/en/stable/configuration/engine_args/`. Method: aii_fast_web_fetch.py targeted grep over 152,369 rendered characters; 6 matches extracted for max-logprobs default and raw/processed mode wording. Not a full page read. Evidence file: evidence/vllm/docs-engine-args-grep.txt.

- **SamplingParams documentation page.** URL: `https://docs.vllm.ai/en/stable/api/vllm/sampling_params/`. Method: aii_fast_web_fetch.py targeted grep over 58,374 rendered characters; 6 matches extracted for logprobs docstring and default values. Not a full page read. Evidence file: evidence/vllm/docs-sampling-params-grep.txt.

### vLLM raw source code at main

All files were fetched from `https://raw.githubusercontent.com/vllm-project/vllm/main/<path>` using curl. Each file was read in full. Representative files and sizes:

- vllm/v1/worker/gpu/sample/logprob.py (13,202 bytes)
- vllm/v1/worker/gpu/sample/sampler.py (14,650 bytes)
- vllm/v1/worker/gpu/sample/states.py (6,591 bytes)
- vllm/logprobs.py (22,489 bytes)
- vllm/v1/engine/logprobs.py (17,070 bytes)
- vllm/sampling_params.py (69,304 bytes)
- vllm/config/model.py (131,375 bytes)
- vllm/entrypoints/openai/chat_completion/protocol.py (52,653 bytes)
- vllm/entrypoints/openai/chat_completion/serving.py (53,373 bytes)
- vllm/entrypoints/openai/chat_completion/api_router.py (3,949 bytes)
- vllm/entrypoints/generate/base/serving.py (14,538 bytes)
- vllm/entrypoints/generate/base/protocol.py (12,194 bytes)
- vllm/v1/engine/input_processor.py (32,576 bytes)
- vllm/v1/outputs.py (18,401 bytes)
- vllm/v1/worker/gpu/model_runner.py (129,114 bytes)

Evidence files are under evidence/vllm/main/.

### vLLM raw source code at released tags

Selected files were fetched from `https://raw.githubusercontent.com/vllm-project/vllm/<tag>/<path>` using curl, read in full.

- **Tag v0.36.0** (SHA 770a0d5eab903ce8c34f7fd24334cb190dabae94): 14 files covering config, sampler, logprob, states, logprobs, engine/logprobs, chat_completion protocol and serving, generate/base protocol and serving, sampling_params, engine/input_processor, outputs, and serve/engine/protocol. Evidence files under evidence/vllm/v0.36.0/.

- **Tag v0.35.0** (SHA 4cc0dd4cb95e7cbe783e2532778520cfda95b914): 14 files, same set as v0.36.0. Evidence files under evidence/vllm/v0.35.0/.

- **Tag v0.9.2**: 5 selected files: vllm/v1/sample/sampler.py (8,389 bytes), vllm/entrypoints/openai/serving_chat.py (59,708 bytes), vllm/sampling_params.py (27,022 bytes), vllm/v1/engine/logprobs.py (7,179 bytes), vllm/v1/worker/gpu_model_runner.py (126,302 bytes). Evidence files under evidence/vllm/v0.9.2/.

### GitHub REST API fetches

All GitHub API reads used public unauthenticated curl with Accept: application/vnd.github+json. No authentication token was provided or needed. The eight issue and pull request records, the tags listing, and the retained ten-release response are stored under evidence/github/.

- **Releases listing.** URLs: `https://api.github.com/repos/vllm-project/vllm/releases?per_page=100&page=1` returned the full JSON list of 100 newest releases (3,948,017 bytes; read during research, not retained in evidence because of size); the retained top-ten release response is evidence/github/releases.json (553,563 bytes, with v0.36.0 and v0.35.0 present). Used dates and tags for v0.36.0 (2026-12-25), v0.35.0 (2026-12-08), v0.9.2 (2025-07-07); v0.9.2 was verified in the full 100-release response.

- **Tags listing.** URL: `https://api.github.com/repos/vllm-project/vllm/tags?per_page=10`. First 10 tags with SHAs. Used to confirm tag SHAs for v0.36.0 and v0.35.0.

- **PR 21398.** Full PR record: author houseroad, created 2025-07-22, merged 2025-07-23. Logprobs modes introduction.

- **PR 59518.** Full PR record: author yinli-systems, merged 2026-10-15. Documents sampled-first, first-k convention.

- **PR 76815.** Full PR record: author ayush-bothra, created 2026-12-22, open, merged_at null as retrieved. Proposes rank filter fix.

- **PR 77576.** Full PR record: author Baiiiiiiiiii, created 2026-12-24, open as retrieved. Rust chat rank filter.

- **PR 36746.** Full PR record: author mvanhorn, created 2026-03-11, open as retrieved. Stale duplication claim.

- **Issue 9453.** Full issue record: author DIYer22, created 2024-10-17, closed 2025-06-25. Historical sampling-parameter complaint.

- **Issue 72314.** Full issue record: author xinxuxin, created 2026-12-07, open as retrieved. Reports sampled-first displacement as a bug.

- **Issue 58680.** Full issue record: author bluemelov1, created 2026-09-25, open as retrieved. Rust frontend duplicate.

- **Tag trees and commit listings.** Used GitHub contents/tree or commits APIs for selected paths to resolve 404 guesses and locate correct file paths at older tags. These were navigation aids and are not quoted as supporting passages.

## Path corrections and 404 resolutions

Several initial path guesses returned 404 errors and were corrected by consulting tag trees via the GitHub contents API.

- `vllm/v1/worker/gpu_model_runner.py` returned 404. Corrected to `vllm/v1/worker/gpu/model_runner.py` (the gpu subdirectory was added between releases).

- `vllm/v1/worker/gpu/output_processor.py` returned 404. Replaced by `vllm/v1/engine/logprobs.py`, which handles the engine-side logprob row cutting.

- v0.9.2 old sampler path guesses returned 404. Corrected to `vllm/v1/sample/sampler.py` and `vllm/entrypoints/openai/serving_chat.py` after tag-tree lookup.

- The OpenAI HTML page fetch first returned an HTML form page. Corrected by refetching the markdown URL ending in `create.md`; the final evidence file is 74,120 bytes.

## Tools, environment, and credentials

### Tools used

- **aii_fast_web_search.py**: general web search tool from the aii-web-tools skill, run with its provisioned interpreter. Tries multiple free search backends (DuckDuckGo, Exa, Brave, Marginalia) and returns the first working set.
- **aii_fast_web_fetch.py**: web page fetch and grep tool from the same skill. Fetches rendered text or runs regex searches over full pages.
- **curl**: direct HTTP GET for raw files, JSON API endpoints, and the OpenAI markdown reference.
- **python3 -I**: isolated Python interpreter for the notes builder script.

### Environment variable names

Only two skill environment variables were read: `SKILL_DIR` (the skill directory path) and `PY` (the Python interpreter path for the skill). No API key names, values, or secrets were read or used. No OPENROUTER_API_KEY was consumed. No paid model call was made via aii-openrouter or any other tool. All GitHub reads were public unauthenticated curl. All web searches used free search backends.

## Local validation

### Notes builder

The script `scratch/tools/build_sources.py` was run with `python3 -I scratch/tools/build_sources.py` from the workspace root. It reads the saved evidence files and builds `scratch/notes/sources.json`, containing 37 source records with 42 supporting passages. Each supporting passage is checked as a normalized substring present in the corresponding saved evidence snapshot. Passages must have at least 10 words or at least 50 characters; short passages that failed this rule were removed during building.

The result was 37 sources and 42 passages, all passing the text-presence check.

### Nature of the text-presence check

The passage occurrence check verifies that the quoted text appears as a normalized substring in the saved evidence file. Normalization collapses whitespace. This is a text-presence test, not a semantic verification that the claim follows from the passage. An inaccessible or changed source is unverified. The role of the quote check is separately recorded in research_verification.json, which is the automated quote-check artifact for this workspace.

## Evidence directory

The evidence directory contains 74 content files totaling 6,777,397 bytes. A 74-line SHA-256 checksum list file is at evidence/SHA256SUMS.txt, updated around 14:02 UTC on 2027-01-01.

The evidence directory is the deliberate, kept raw-source copy. Every evidence file is the text or JSON as downloaded from the stated URL, saved before any summarization or note-building. The checksum file was generated from these files using sha256sum after all downloads completed.

## How to retrace this investigation

A reader who wants to verify this artifact can proceed in two ways: offline verification against the saved evidence, or online re-fetching for independent confirmation.

### Offline verification (no network needed)

1. From the workspace root, run `sha256sum -c evidence/SHA256SUMS.txt` to confirm the 74 raw evidence files match their saved hashes.

2. Read the saved evidence files directly to check any quoted passage or claimed fact. The notes builder can be rerun with `python3 -I scratch/tools/build_sources.py` to regenerate scratch/notes/sources.json and recheck every passage as a normalized substring in the evidence.

3. Recompute the arithmetic from the cited code files. Given probabilities p1 through p20 and a drawn probability ps, verify L = ps + S19, T = 1 minus L = T20 + p20 minus ps, and work through the three numeric examples (A, B, C) in the answer.

4. Run the quote-check script used for research_verification.json over research_out.json. This checks that sources 1 through 37 are unique, that each supporting passage is present in the evidence, that citations in the answer and report resolve only to indices 1 through 37, and that no bracket-zero appears.

### Online re-fetching (network required)

1. Repeat the eight discovery queries listed above using the same tools (aii_fast_web_search.py for general searches, public GitHub API for issue searches) and compare results. Search engine rankings may change, but the same primary sources should be discoverable.

2. Re-fetch each URL listed above with curl or the fetch tool and compare content to the saved evidence files. Public pages may have been updated since 2027-01-01.

3. For vLLM raw source files, fetch from the same tag SHAs (v0.36.0 SHA 770a0d5eab903ce8c34f7fd24334cb190dabae94, v0.35.0 SHA 4cc0dd4cb95e7cbe783e2532778520cfda95b914) to get the exact code state as of the retrieval date. The main branch may have changed.

4. No BoolQ dataset rows, no model generation, no paid OpenRouter call, and no figure generation are part of retrace. The artifact is a source audit with no experimental component.

## Limitations and first-page caveats

- General web searches returned at most 10 results per query (query 1 returned 10, query 2 returned 10, query 3 returned 9, query 4 returned 10). Snippets were discovery only, never evidence. Results beyond the first page were not inspected.

- GitHub API issue searches inspected only the first page of 10 items. Query 5 had an API total_count of 96, but only the first 10 items were read. Queries 6 through 8 returned 4, 5, and 0 items respectively, and all returned items were inspected.

- Four rendered OpenRouter documentation pages were saved through only the first 50,000 to 60,000 characters of much larger totals. The changelog was first truncated at 40,239 characters, then searched in full by regex (zero matches for "logprob"). Any content appearing only in the unsaved portion of these pages would be missed by the text-presence check but was searched where possible via full-page grep.

- The OpenRouter OpenAPI JSON, the OpenAI Markdown reference, raw vLLM code files at all tags, and the full Parasail documentation text were read in their entirety. vLLM documentation pages (engine arguments and sampling parameters) were fetched via targeted grep only, not full-page reads.

- No live provider response was observed. The Parasail deployed vLLM version, log-probability mode, maximum log-probability cap, and chat frontend remain unverified by this artifact. The OpenRouter gateway's treatment of log-probability values remains undocumented.

- Source dates are as retrieved on 2027-01-01. Subsequent PR merges, deployments, or documentation updates may change behavior. Quote occurrence in a source file is a text-presence check, not a semantic proof that the claim follows from the passage.

## Workspace structure and transience

The evidence directory is deliberately kept as the raw source copy. It is under the 10 MB auto-keep floor and requires no manifest entry.

The scratch directory (containing downloads, drafts, notes, and tools) is excluded from upload, is not published, and is regenerable. The notes builder script in scratch/tools can regenerate scratch/notes/sources.json from the evidence files. The drafts in scratch/drafts are intermediate working copies superseded by the published research_out.json and the research report.

Runtime logs and session files (.repl_agent.ptylog, .aii_claude_session.json, .aii_cost_ledger.jsonl) are excluded from upload.
