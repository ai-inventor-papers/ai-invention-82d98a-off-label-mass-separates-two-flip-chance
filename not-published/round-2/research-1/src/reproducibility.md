# Reproducibility

This is a documentation-only web research artifact. It makes no paid calls, runs no language model, collects no experimental data, and performs no statistical test. The pilot and runtime audits belong to later work. All cited web sources were retrieved on 2027-01-01 UTC; the search files were written around 10:33–10:36 UTC and the fetches and targeted greps around 10:31–10:41 UTC. No PDF was read. Captured text, HTML-to-text renderings, raw JSON, and source files lived only under the transient `scratch/` directory, which is neither kept nor published.

## Tooling

The research used the `aii-web-tools` skill helpers: `aii_fast_web_search.py` for web discovery and `aii_fast_web_fetch.py` for page fetching and exact regex grep. Some raw API and source records were downloaded with credential-free `curl`. Downloaded JSON and source files were inspected locally with `python3 -I`, which ignores user and working-directory imports. Representative command shapes were:

```bash
python aii_fast_web_search.py --query "site:openrouter.ai/docs top_logprobs logprobs chat completions" --max-results 10
python aii_fast_web_fetch.py fetch --url "https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion" --max-chars 10000
python aii_fast_web_fetch.py grep --url "https://docs.parasail.io/parasail-docs/llms-full.txt" --pattern "logprob|top_logprob|logprobs_mode|raw_logits" -i --max-matches 20
curl -sS -L "https://openrouter.ai/api/v1/models/mistralai/mistral-nemo/endpoints" -o endpoints.json
curl -sS -L "https://openrouter.ai/docs/api_reference/parameters.md"
curl -sS -L "https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/v1/worker/gpu/sample/logprob.py"
python3 -I -c 'import json,sys; obj=json.load(open(sys.argv[1],encoding="utf-8")); print(type(obj).__name__)' models.json
```

The helpers were run through the skill's configured interpreter; no absolute installation path is recorded here.

## Search queries, in order

Eight general searches were run, in this order. The search helper's result header names the engine that returned the list and notes engines that failed or returned nothing. Only the first page of each result list was read; snippets were used only for discovery, never as evidence for a claim.

1. `OpenRouter chat completion response top-level provider field provider name` — 8 listed results, returned through marginalia; ddg_html had no results and ddgs failed.
2. `site:openrouter.ai/docs top_logprobs logprobs chat completions` — 10 listed results, returned through exa; ddg_html had no results, ddgs failed, and marginalia timed out.
3. `Parasail inference API documentation logprobs top_logprobs OpenAI compatible` — 10 listed results, returned through exa, with the same engine failures noted.
4. `vLLM logprobs_mode raw_logits processed_logits processed_probs OpenAI server default` — 10 listed results, returned through exa, with ddg_html empty, ddgs failed, and marginalia timed out.
5. `Mistral API top_logprobs "between 0 and 5" logprobs chat completions` — 10 listed results, returned through exa; ddg_html had no results, ddgs failed, marginalia returned nothing.
6. `site:docs.mistral.ai logprobs top_logprobs` — 10 listed results, returned through exa, with ddg_html empty, ddgs failed, marginalia timed out.
7. `site:docs.parasail.io logprobs top_logprobs` — 10 listed results, returned through exa, with ddg_html empty, ddgs failed, marginalia timed out.
8. `OpenAI logprobs computed before temperature scaling raw distribution chat completions` — 10 listed results, returned through exa, with ddg_html empty, ddgs failed, marginalia timed out.

The eight lists contained 78 records in total. These were discovery records only. Saying that a detail was "not found" here means no such mention was found in the searches listed and the 25 retrieved sources, not that no query returned it.

## Fetched sources and times

The numbered source records in `research_out.json` and the report table are the 25 sources actually read. Their canonical URLs and the variant paths actually fetched where different are:

1. OpenRouter chat completion reference: `https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion`, with the markdown rendering at `https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion.md`.
2. OpenRouter parameters: `https://openrouter.ai/docs/api_reference/parameters`, with the markdown rendering at `https://openrouter.ai/docs/api_reference/parameters.md`.
3. OpenRouter provider routing: `https://openrouter.ai/docs/features/provider-routing`.
4. OpenRouter API overview: `https://openrouter.ai/docs/api_reference/overview`, with the markdown rendering at `https://openrouter.ai/docs/api_reference/overview.md`.
5. OpenRouter OpenAPI JSON: `https://openrouter.ai/openapi.json`.
6. OpenRouter live models listing: `https://openrouter.ai/api/v1/models`.
7. OpenRouter live endpoints listing for mistral-nemo: `https://openrouter.ai/api/v1/models/mistralai/mistral-nemo/endpoints`.
8. OpenAI Chat Completions create reference: `https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create`, with the markdown rendering at `https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create.md`.
9. Archived OpenAI Cookbook "Using logprobs" page: `https://cookbook.openai.com/examples/using_logprobs`, together with its 47-cell notebook record.
10. Mistral chat endpoint schema: `https://docs.mistral.ai/api/endpoint/chat`, read as the rendered schema and also in its `.md` variant.
11. Mistral chat completions guide: `https://docs.mistral.ai/inference/conversations/chat-completion`, with the markdown rendering at `https://docs.mistral.ai/inference/conversations/chat-completion.md`.
12. Mistral sampling guide: `https://docs.mistral.ai/inference/sampling/`.
13. Parasail parameters: `https://docs.parasail.io/parasail-docs/api-reference/parameters`.
14. Parasail Chat Completions reference: `https://docs.parasail.io/parasail-docs/api-reference/chat-completions`.
15. Parasail full documentation snapshot: `https://docs.parasail.io/parasail-docs/llms-full.txt`.
16. vLLM Engine Arguments: `https://docs.vllm.ai/en/stable/configuration/engine_args/`.
17. vLLM SamplingParams: `https://docs.vllm.ai/en/stable/api/vllm/sampling_params/`.
18. vLLM OpenAI-compatible server: `https://docs.vllm.ai/en/stable/serving/online_serving/openai_compatible_server/`.
19. vLLM pull request 21398 metadata and body: `https://api.github.com/repos/vllm-project/vllm/pulls/21398`.
20. vLLM issue 9453 metadata, title and body: `https://api.github.com/repos/vllm-project/vllm/issues/9453`.
21. vLLM GPU sampler source: `https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/v1/worker/gpu/sample/sampler.py`.
22. vLLM GPU logprob source: `https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/v1/worker/gpu/sample/logprob.py`.
23. vLLM chat serving source: `https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/openai/chat_completion/serving.py`.
24. vLLM shared serving helper: `https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/generate/base/serving.py`.
25. Hugging Face `generation_config.json` for Mistral-Nemo-Instruct-2407: `https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407/raw/main/generation_config.json`.

GitHub API responses containing escaped JSON strings were decoded as JSON before matching quotes. Auxiliary fetches used to locate the current vLLM files or inspect surrounding definitions included a repository tree listing, protocol and model helper files, alternate rendered and markdown schema forms, and other probe captures; they are not numbered sources and stayed in the transient capture area.

## Credentials and environment

All fetched URLs were public pages, raw files, or public JSON endpoints and required no account credential. No OpenRouter API key, paid call, or account login was used. The keyless search engines ddg_html, ddgs, and marginalia need no key; some queries were served through a configured Exa search path. If a reader enables that same path in the provided search helper, the relevant environment-variable name is `EXA_API_KEY`. No key value, credential file, or placeholder is recorded in this artifact. No secret was written to any published file.

## Retracing the work

1. Run the eight searches above in order or use the discovery queries to locate the 25 canonical URLs. Read the first result page only and treat snippets as pointers.
2. Fetch the 25 sources listed above, preferring live pages and adding the `.md` or rendered variants where named. At the recorded date these pages supplied the quoted text, API schemas, model and endpoint records, and source code.
3. Grep exact terms such as `logprobs`, `top_logprobs`, `logprobs_mode`, `raw_logprobs`, `provider`, `default_parameters`, `generation_config`, and `allow_fallbacks`; inspect JSON schemas and decoded API records with `python3 -I`.
4. Build each supporting passage by copying source text, keep its locator only where read, then compare it as a contiguous substring after collapsing whitespace and ignoring case. `research_verification.json` records that local comparison against the 2027-01-01 snapshots: 77 passages checked, 77 valid, 0 invalid, and 0 fetch errors. This is a local snapshot comparison, not a fresh live re-fetch and not proof that a passage entails a claim.
5. The resulting conclusion is that vendor-level documentation does not confirm full-vocabulary odds; the full-vocabulary reading rests on the stock vLLM defaults plus Parasail's statements about using vLLM and supporting its parameters. That inference needs the pilot checks listed in the report and `research_out.json`. If the pages or engine code later change, repeat the fetches and re-evaluate the conditional inference.

No experiment, pilot, model call, or statistical result was produced here.
