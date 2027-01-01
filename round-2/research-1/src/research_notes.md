# Are OpenRouter's first-token log probabilities the full-vocabulary odds? A documentation audit for mistralai/mistral-nemo on Parasail fp8

All sources retrieved 2027-01-01 UTC. No paid model calls were made for this audit.

Provider-level documentation does not establish that first-token log probabilities returned by OpenRouter are the full-vocabulary odds the model draws from. OpenRouter and OpenAI documentation state only that `logprobs` returns log probabilities of output tokens and that `top_logprobs` lists up to 20 most-likely tokens, with possibly fewer [1][2][8]. A full-vocabulary reading at temperature 1.0 is conditional on stock vLLM engine defaults together with Parasail's statement that it uses vLLM and supports all vLLM parameters [13][15]. Under stock vLLM defaults, the `logprobs_mode` is `raw_logprobs` and no sampling filter removes tokens when temperature is 1.0, top_p is 1.0, and top_k is disabled [16][17]. Raw log probabilities at temperature 1.0 therefore coincide with full-vocabulary softmax odds because no filter intervenes. Parasail does not document `logprobs`, `logprobs_mode`, or any cap on returned entries, and its server configuration can override defaults [15]. The listed-mass sum L and unlisted tail T = 1 - L are arithmetically valid over the listed entries. Interpreting T as a full-vocabulary unlisted tail and the residual r as full-vocabulary off-label odds remains conditional until pilot checks confirm the engine behaves as stock vLLM predicts.

## Fixed protocol definitions

The experiment protocol, defined before any data collection, fixes every parameter below. Pilot and runtime audits belong to later artifacts.

- **Model**: `mistralai/mistral-nemo` pinned to Parasail fp8.
- **API settings**: `temperature=1.0`, `top_p=1.0`, `max_tokens=16`, `logprobs=true`, `top_logprobs=20`, `provider={"only":["parasail"],"order":["parasail"],"allow_fallbacks":false}`. No penalty, `top_k`, or `min_p` fields sent.
- **Read position**: first generated token, from its `top_logprobs` array.
- **Listed mass**: L = sum of exp(logprob) over every listed entry.
- **Unlisted tail**: T = 1 - L.
- **Class masses**: y and n = sums over listed tokens in declared Yes and No classes. An absent class is treated as missing, never zero.
- **Residual**: r = 1 - y - n, computed only if both classes are present.
- **Readable call**: both classes present and T <= 0.01.
- **Exclusions**: calls failing audit checks are excluded. An unlisted sampled first token is counted as unlisted.
- **Scale**: 30 items (15 Yes-ground-truth, 15 No-ground-truth), each asked twice.

## Claim checklist

| Claim | Verdict | Evidence gist | Sources |
|-------|---------|---------------|---------|
| C1. Response schema path `choices[0].logprobs.content[0]` carries token, logprob, bytes, top_logprobs; response-level `provider` field present | Supported (schema path); loosely documented/conditional (provider field) | ChatTokenLogprob schema requires token/logprob/bytes/top_logprobs [1]; `provider` absent from ChatResult's 11 properties and Response TS sketch; appears only in overview Output example and OpenAPI batch text [4][5] | [1][4][5] |
| C2. Returned logprobs are full-vocabulary post-temperature odds | Not documented at provider level; conditional on vLLM engine defaults | No OpenRouter or Parasail doc defines logprob semantics beyond "log probability of the token" [1][2]; vLLM `raw_logprobs` default yields pre-filter log-softmax [16][21] | [1][2][13][16][21] |
| C3. `top_logprobs` returns up to 20 most-likely tokens per position | Supported with gaps | OpenRouter and OpenAI say 0-20 range, entries can be fewer [1][2][8]; no Parasail or Mistral cap documented; archived cookbook 0-5 is stale [9][10][15] | [1][2][8][9][10] |
| C4. Provider pin and parameter forwarding work as specified | Supported with gaps | `only`/`order`/`allow_fallbacks=false` restrict routing [3]; absent params omitted upstream [2]; all sent fields advertised for Parasail [7]; private-endpoint exception is a gap [3]; catalog default temperature 0.3 vs explicit 1.0 [6] | [2][3][6][7] |
| C5. Live snapshot confirms Parasail fp8 availability and pricing | Supported | Catalog $0.0290/M input, $0.0300/M output; Parasail $0.0300/M both; context 131,072; status 0; six endpoints; logprobs/top_logprobs advertised [6][7] | [6][7] |
| C6. `top_logprobs=20` within allowed range; no undocumented cap | Supported with gaps | 0-20 per OpenRouter/OpenAI [1][8]; vLLM `--max-logprobs` default 20 [16]; no Parasail cap documented; Mistral docs show no range [10]; cookbook 0-5 stale [9] | [1][8][9][10][16] |
| C7. Top-N list can omit the sampled token; sentinel and ordering details | Conditional on vLLM code inference | OpenAI documents -9999.0 sentinel for content logprob outside top 20 [8]; OpenRouter schema has no sentinel [1]; vLLM always returns sampled token logprob, sampled token first in list [17][22][24] | [1][8][17][22][23][24] |

## Detailed findings

### C1. Response schema path and provider field

The OpenRouter ChatTokenLogprob schema requires four fields: `token`, `logprob`, `bytes`, and `top_logprobs` [1]. The ChatTokenLogprobs object carries both `content` and `refusal` siblings. The response path `choices[0].logprobs.content[0]` is therefore well-defined in documentation.

The top-level `provider` field is absent from the formal ChatResult schema, which lists 11 properties (alignment, choices, created, id, model, object, openrouter_metadata, safeguard_results, service_tier, system_fingerprint, usage) with six required [1]. It also does not appear in the overview Response TypeScript sketch [4]. It does appear in the overview Output example:

> `"provider": "OpenAI"`

in [4], section "Output", retrieved 2027-01-01 UTC. The OpenAPI batch specification also refers to "the `provider` field of sync responses" [5]. That overview example follows a cURL call to `/api/v1/responses` with an input/assistant prefill, so the endpoint association is ambiguous. Verdict: the response path is supported; the provider field is loosely documented and conditional. The pilot should verify it equals `"Parasail"`.

**Classification**: documentation (schema path); gap (provider field).

### C2. Log probability semantics

No OpenRouter or Parasail document defines what logprobs represent beyond the schema-level label. OpenRouter states:

> "Whether to return log probabilities of the output tokens or not. If true, returns the log probabilities of each output token returned."

in [2], section "Logprobs", retrieved 2027-01-01 UTC. The ChatTokenLogprob schema says only:

> "Log probability of the token"

in [1], section "ChatTokenLogprob", retrieved 2027-01-01 UTC.

A full-vocabulary post-temperature reading depends on vLLM's engine defaults. The vLLM `--logprobs-mode` argument defaults to `raw_logprobs` [16]:

> "Indicates the content returned in the logprobs and prompt_logprobs. Supported mode: 1) raw_logprobs, 2) processed_logprobs, 3) raw_logits, 4) processed_logits. Raw means the values before applying any logit processors, like bad words. Processed means the values after applying all processors, including temperature and top_k/top_p."

in [16], section "--logprobs-mode", retrieved 2027-01-01 UTC. At temperature 1.0 with top_p 1.0 and top_k disabled, raw and processed log probabilities are identical because no filter removes tokens, and temperature 1.0 leaves the softmax distribution unchanged. Parasail does not document `logprobs_mode` and its full-text snapshot contains zero matches for the term [15].

**Classification**: engine/code inference, not provider documentation.

### C3. Number of returned tokens

OpenRouter documents the `top_logprobs` parameter as:

> "Number of top log probabilities to return (0-20)"

in [1], section "ChatRequest", retrieved 2027-01-01 UTC. OpenAI adds a caveat:

> "In some cases, the number of returned tokens may be fewer than requested."

in [8], section "top_logprobs", retrieved 2027-01-01 UTC.

An archived OpenAI cookbook from December 2023 states:

> "`top_logprobs`: An integer between 0 and 5 specifying the number of most likely tokens to return at each token position"

in [9], section "top_logprobs", retrieved 2027-01-01 UTC. The same page carries the notice:

> "This archived recipe is read-only. It may use outdated models or APIs."

in [9], retrieved 2027-01-01 UTC. This 0-5 range contradicts the current 0-20 range and is stale. Mistral's schema shows a `top_logprobs` heading with type "integer | null" but provides no description or range [10]. Parasail docs mention no logprobs parameter at all [14][15].

**Classification**: supported (0-20 range); contradicted-but-stale (cookbook 0-5); gap (Mistral, Parasail).

### C4. Provider pin and parameter forwarding

OpenRouter's routing documentation supports the pin mechanism. For `allow_fallbacks`:

> "false: use only the primary/custom provider, and return the upstream error if it's unavailable."

in [1], section "ProviderPreferences", retrieved 2027-01-01 UTC. On parameter forwarding when `require_parameters` is omitted (default false):

> "specified in your request can still receive the request, but will ignore unknown parameters."

in [3], section "require_parameters", retrieved 2027-01-01 UTC. OpenRouter's parameter documentation states:

> "When a sampling parameter is absent from your request, OpenRouter omits it upstream rather than substituting a hardcoded value, so the provider applies its own default."

in [2], section introduction, retrieved 2027-01-01 UTC.

All protocol-sent fields (temperature, top_p, max_tokens, logprobs, top_logprobs) are advertised as supported for Parasail [7]. Parasail's own defaults match the protocol where they overlap: temperature 1.0, top_p 1.0, top_k -1 (disabled) [13]. The catalog model object carries a `default_parameters` temperature of 0.3 [6], but the explicit `temperature=1.0` in the request should override this, as OpenRouter forwards explicitly sent values [2]. The pilot should confirm this.

A gap exists for private endpoints:

> "Private endpoints you have access to stay eligible, as described in Disabling Fallbacks."

in [3], section "Private endpoints", retrieved 2027-01-01 UTC. With a non-empty `order` and fallbacks disabled, this exception is unlikely to apply but is not ruled out.

**Classification**: documentation (routing/forwarding); gap (private endpoint exception, default override).

### C5. Live snapshot

The live model listing [6] and endpoint listing [7] confirm Parasail fp8 availability. Details appear in the snapshot table below.

**Classification**: documentation (live API data).

### C6. Cap and range for top_logprobs=20

The requested value of 20 sits at the documented upper bound for both OpenRouter [1] and OpenAI [8]. The vLLM `--max-logprobs` argument defaults to 20:

> "The default value comes the default for the OpenAI Chat Completions API. -1 means no cap, i.e. all (output_length * vocab_size) logprobs are allowed to be returned and it may cause OOM."

in [16], section "--max-logprobs", retrieved 2027-01-01 UTC. No Parasail or Mistral documentation imposes a cap below 20 [10][15]. The pilot should count actual entries returned.

**Classification**: supported (range); gap (Parasail/Mistral cap undocumented).

### C7. Sampled token, sentinel, and ordering

OpenAI documents a sentinel for tokens outside the top 20:

> "The log probability of this token, if it is within the top 20 most likely tokens. Otherwise, the value `-9999.0` is used to signify that the token is very unlikely."

in [8], section "content logprob", retrieved 2027-01-01 UTC. The OpenRouter schema carries no equivalent sentinel caveat [1].

vLLM's SamplingParams documentation states:

> "the API will always return the log probability of the sampled token, so there may be up to `logprobs+1` elements in the response."

in [17], section "logprobs", retrieved 2027-01-01 UTC. The GPU logprob source places the sampled token in column 0 of the result tensor [22], and the serving helper confirms this order:

> "How many of a position's logprob candidates `/v1/chat/completions` returns, in the engine's order (sampled token first)"

in [24], retrieved 2027-01-01 UTC. If the sampled token falls outside the top N, the returned list includes it and displaces the Nth most-likely token. The serving source clamps content logprobs:

> `logprob=max(p[1].logprob, -9999.0)`

in [23], retrieved 2027-01-01 UTC. A missing-step branch appends a token entry without an explicit logprob value [23]. The protocol counts an unlisted sampled first token as unlisted. The pilot should inspect membership, ordering, and sentinel presence.

**Classification**: code inference (vLLM); gap (OpenRouter sentinel undocumented).

## Contradictions and gaps

1. **ChatResult vs overview provider field.** The formal ChatResult schema [1] and the Response TS sketch [4] omit `provider`. The overview Output example [4] and OpenAPI batch text [5] mention it. Association with a specific endpoint is ambiguous.
2. **Cookbook 0-5 vs current 0-20.** The archived OpenAI cookbook [9] states a 0-5 range. Current OpenRouter [1] and OpenAI [8] documentation state 0-20. The cookbook is self-labeled as outdated.
3. **Mistral blank documentation.** The Mistral schema shows `top_logprobs` and `logprobs` headings with no descriptions and no range [10].
4. **Parasail zero logprobs documentation.** The full Parasail docs snapshot returns zero matches for logprob-related terms [15]. The chat completions reference [14] does not mention logprobs.
5. **Sentinel divergence.** OpenAI documents -9999.0 [8]. OpenRouter's schema defines `logprob` as "Log probability of the token" with no sentinel [1]. vLLM code clamps to -9999.0 and places the sampled token first [22][23][24].
6. **Catalog default temperature 0.3 vs explicit 1.0.** The model catalog entry carries `default_parameters` with temperature 0.3 [6]. An explicitly sent temperature 1.0 should override it per forwarding rules [2], but this needs pilot confirmation.
7. **HF generation_config.json override risk.** vLLM can apply `generation_config.json` from the model repository [18]. The file for Mistral-Nemo-Instruct-2407 contains only `bos_token_id`, `eos_token_id`, and `transformers_version` [25], so no sampling override exists there, but Parasail's server is not guaranteed to use this file.
8. **Private endpoint exception.** With `only` and `order` set and fallbacks disabled, private endpoints remain eligible [3]. The risk is low but unverified.
9. **Endpoint advertises support, not behavior.** The advertised `supported_parameters` list confirms the provider accepts the fields. It does not confirm how the engine processes them [7].

## Live snapshot

| Property | Value |
|----------|-------|
| Model | `mistralai/mistral-nemo` |
| Catalog input price | $0.0290 per million tokens |
| Catalog output price | $0.0300 per million tokens |
| Parasail input price | $0.0300 per million tokens |
| Parasail output price | $0.0300 per million tokens |
| Context window | 131,072 tokens |
| Quantization | fp8 |
| Status | 0 (operational) |
| Endpoint count | 6 |
| Supported params (Parasail) | temperature, top_p, top_k, logprobs, top_logprobs, max_tokens, frequency_penalty, presence_penalty, repetition_penalty, seed, stop, and others |
| min_p advertised for Parasail | No |
| min_p in catalog model object | Present at model level only |

Sources: [6][7], retrieved 2027-01-01 UTC.

## What this means for the experiment audit

The documentation audit finds that provider-level sources do not confirm full-vocabulary semantics for the returned log probabilities. The reading depends on vLLM engine defaults at Parasail, which are inferred from code and from Parasail's statement that it supports all vLLM parameters [13]. Only if a pilot confirms the following conditions can y, n, r, and the T <= 0.01 threshold be read as full-vocabulary odds:

1. The response `provider` field equals `"Parasail"`.
2. Exactly 20 `top_logprobs` entries are returned per position.
3. Listed-mass L is close to 1.0 and is additive (exp-sum of listed logprobs plus T = 1.0 within floating-point tolerance).
4. Explicit `temperature=1.0` is accepted and forwarded (not replaced by the catalog default 0.3).
5. No sentinel -9999.0 appears in listed logprobs, and the sampled token is among the listed entries.

If any check fails, the experiment should exclude that call or limit conclusions to the logged distribution rather than full-vocabulary odds. No experiment calls were made in this audit.

## Source index

| # | Source | URL | Retrieved |
|---|--------|-----|-----------|
| [1] | OpenRouter API Reference, chat completion | https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion | 2027-01-01 UTC |
| [2] | OpenRouter API Parameters | https://openrouter.ai/docs/api_reference/parameters | 2027-01-01 UTC |
| [3] | OpenRouter Provider Routing | https://openrouter.ai/docs/features/provider-routing | 2027-01-01 UTC |
| [4] | OpenRouter API Reference overview | https://openrouter.ai/docs/api_reference/overview | 2027-01-01 UTC |
| [5] | OpenRouter OpenAPI specification | https://openrouter.ai/openapi.json | 2027-01-01 UTC |
| [6] | OpenRouter models listing, mistralai/mistral-nemo | https://openrouter.ai/api/v1/models | 2027-01-01 UTC |
| [7] | OpenRouter model endpoints, mistralai/mistral-nemo | https://openrouter.ai/api/v1/models/mistralai/mistral-nemo/endpoints | 2027-01-01 UTC |
| [8] | OpenAI Chat Completions create reference | https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create | 2027-01-01 UTC |
| [9] | OpenAI Cookbook, "Using logprobs" (archived Dec 2023) | https://cookbook.openai.com/examples/using_logprobs | 2027-01-01 UTC |
| [10] | Mistral Chat endpoint API docs | https://docs.mistral.ai/api/endpoint/chat | 2027-01-01 UTC |
| [11] | Mistral chat completions guide | https://docs.mistral.ai/inference/conversations/chat-completion | 2027-01-01 UTC |
| [12] | Mistral Sampling guide | https://docs.mistral.ai/inference/sampling/ | 2027-01-01 UTC |
| [13] | Parasail API Parameters | https://docs.parasail.io/parasail-docs/api-reference/parameters | 2027-01-01 UTC |
| [14] | Parasail Chat Completions API reference | https://docs.parasail.io/parasail-docs/api-reference/chat-completions | 2027-01-01 UTC |
| [15] | Parasail llms-full docs snapshot | https://docs.parasail.io/parasail-docs/llms-full.txt | 2027-01-01 UTC |
| [16] | vLLM Engine Arguments | https://docs.vllm.ai/en/stable/configuration/engine_args/ | 2027-01-01 UTC |
| [17] | vLLM SamplingParams API | https://docs.vllm.ai/en/stable/api/vllm/sampling_params/ | 2027-01-01 UTC |
| [18] | vLLM OpenAI-compatible server | https://docs.vllm.ai/en/stable/serving/online_serving/openai_compatible_server/ | 2027-01-01 UTC |
| [19] | vLLM PR 21398 | https://api.github.com/repos/vllm-project/vllm/pulls/21398 | 2027-01-01 UTC |
| [20] | vLLM issue 9453 | https://api.github.com/repos/vllm-project/vllm/issues/9453 | 2027-01-01 UTC |
| [21] | vLLM GPU sampler source | https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/v1/worker/gpu/sample/sampler.py | 2027-01-01 UTC |
| [22] | vLLM GPU logprob source | https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/v1/worker/gpu/sample/logprob.py | 2027-01-01 UTC |
| [23] | vLLM OpenAI chat serving source | https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/openai/chat_completion/serving.py | 2027-01-01 UTC |
| [24] | vLLM shared serving helper | https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/generate/base/serving.py | 2027-01-01 UTC |
| [25] | HF generation_config.json for Mistral-Nemo-Instruct-2407 | https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407/raw/main/generation_config.json | 2027-01-01 UTC |

## Open items

1. Does the response `provider` field appear and equal `"Parasail"` for calls routed with the fixed `only`/`order` pin?
2. How many `top_logprobs` entries does Parasail actually return when 20 are requested, and does the count ever fall below 20?
3. Is the explicit `temperature=1.0` forwarded and accepted, or does the catalog default of 0.3 override it?
4. Do listed logprobs sum (via exp) to within floating-point tolerance of 1.0, confirming no unlisted tail from filtering?
5. Does the sampled token always appear among the listed entries, or does the vLLM sampled-first displacement occur, and does any -9999.0 sentinel appear in the returned logprobs?
