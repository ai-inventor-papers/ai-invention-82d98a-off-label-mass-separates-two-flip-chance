# Documentation audit of first-token log-probability semantics on OpenRouter with Parasail

## Summary

This documentation audit asks whether the first-token log probabilities returned by OpenRouter for mistralai/mistral-nemo (Parasail fp8) are the full-vocabulary odds the model draws from, with the 20 listed tokens as its most likely 20 and the rest forming an unlisted tail. The fixed protocol sends temperature=1.0, top_p=1.0, max_tokens=16, logprobs=true, top_logprobs=20, with no penalty, top_k, or min_p fields, pinned to Parasail via provider routing.

No vendor-level documentation from OpenRouter, Parasail, or Mistral states that returned log probabilities are full-vocabulary post-softmax odds. OpenRouter defines logprobs as "log probabilities of each output token" and top_logprobs as "the number of most likely tokens to return" in the range 0 to 20 [1][2]. OpenAI's reference, which OpenRouter's schema tracks, describes top_logprobs entries as "most likely tokens" and assigns a -9999.0 sentinel when the sampled token falls outside the top 20 [8]. Mistral's API docs list logprobs and top_logprobs fields with no descriptions and no range [10]. Parasail's documentation does not mention logprobs or top_logprobs at all, though its endpoint listing advertises support for both [7][13][14][15].

A conditional inference from vLLM engine defaults supports the full-vocabulary reading under the fixed settings. Parasail states that it "supports all parameters that vLLM supports" and uses vLLM as its engine [13][15]. Stock vLLM defaults logprobs_mode to raw_logprobs, which returns log probabilities computed from the raw (pre-processor) logits [16][21]. Because the fixed protocol sends temperature=1.0 and top_p=1.0, disables top_k and min_p by omission (vLLM defaults top_k to 0 meaning all tokens, min_p to 0.0), and sends no penalties [17], raw and processed logprobs coincide at the first generated position. Under these conditions, raw_logprobs values would equal the full post-temperature softmax distribution, but stock vLLM serving can return the sampled token first and displace the 20th most likely token [16][22][24].

Several gaps and contradictions qualify this inference. First, Parasail does not document logprobs_mode and does not guarantee raw_logprobs as its runtime default [15]. Second, vLLM's OpenAI-compatible serving code places the sampled token first in the candidate list, so when the sampled token falls outside the top 20, it displaces the 20th most-likely token from the returned list [22][24]. The returned 20 entries are then not purely the 20 most likely tokens. OpenRouter's schema has no caveat about this behavior, unlike OpenAI's -9999.0 sentinel documentation [8]. Third, the OpenRouter model catalog sets a model-level default temperature of 0.3 for mistral-nemo [6], but sending temperature=1.0 explicitly should override this because OpenRouter forwards explicit parameters [2]. Fourth, min_p is not advertised at the Parasail endpoint [7] and is not sent, so it falls to the engine default of 0.0 (disabled) [17], but this chain is inference, not a provider guarantee.

The live snapshot from 2027-01-01 UTC shows mistral-nemo priced at $0.0290 per million input tokens and $0.0300 per million output tokens at catalog level, with the Parasail fp8 endpoint at $0.0300 per million for both [6][7]. The model supports a 131,072-token context window across six listed endpoints [6][7].

The audit concludes that listed mass L, unlisted tail T, class masses y and n, and the readable-call threshold T less than or equal to 0.01 are valid arithmetic over the logged distribution. Reading T as the true unlisted tail of the full sampling distribution, and reading the residual r as full-vocabulary off-label odds, is conditional on pilot verification that Parasail behaves like stock vLLM defaults at runtime. Pilot checks are specified below.

## Research Findings

Provider-level documentation does not state that returned first-token log probabilities are the full-vocabulary odds from which the model samples. A full-vocabulary reading rests on a conditional inference from stock vLLM engine defaults, not on any vendor guarantee from OpenRouter, Parasail, or Mistral. The 20 listed tokens are documented as the most likely of the logged distribution, but stock vLLM code can displace the 20th token with the sampled token, so "most likely 20" is itself conditional. Each claim is traced below.

C1. Response reading path. The OpenRouter Chat Completions response's first choice carries a content log-probability entry with token, logprob, bytes, and a top_logprobs array [1]. This path is schema-supported and consistent with the OpenAI reference that OpenRouter tracks [4][8]. A top-level provider field (used by the protocol to confirm routing) appears in an OpenRouter documentation example and is referenced by the batch schema, but it is absent from the formal ChatResult schema, which lists 11 properties without provider [1][5]. The OpenAPI specification confirms the same 11 properties, with six required fields [5]. A pilot run should verify that the top-level provider field appears in synchronous chat completion responses and reads "Parasail".

C2. Log-probability semantics. OpenRouter defines logprobs as returning "log probabilities of each output token" and top_logprobs as "the number of most likely tokens to return at each token position, each with an associated log probability" [2]. OpenAI's reference says the same, adding that a sampled token outside the top 20 receives a logprob of -9999.0 [8]. Mistral's API docs list logprobs and top_logprobs fields with no descriptions [10], Mistral's chat completions guide contains no logprob or top_logprob details [11], and Mistral's sampling guide describes temperature and top_p without mentioning log probabilities [12]. None of these sources state that returned values are the full post-softmax distribution over all vocabulary tokens.

Parasail's documentation does not mention logprobs or top_logprobs anywhere [13][14][15]. Its full documentation snapshot has zero matches for "logprob", "top_logprob", "logprobs_mode", or "raw_logits" [15]. The Parasail endpoint listing for mistral-nemo advertises logprobs and top_logprobs as supported parameters [7], but advertising support differs from documenting semantics.

The conditional inference proceeds as follows. Parasail states that it "supports all parameters that vLLM supports" and names VLLM as its engine [13][15]. Stock vLLM defaults logprobs_mode to raw_logprobs [16], which computes log probabilities from the raw logits before any logit processor modifies them [16][21]. The vLLM PR that introduced logprobs_mode describes four modes and notes that the mode is set at the model-config level, not per request [19]. An earlier vLLM issue reported that logprob values were affected by sampling parameters and incompatible with the OpenAI API [20], a complaint superseded by the later logprob-mode change [19][20]. Under raw_logprobs at the first generated position, raw and processed logprobs are identical when no logit processor changes the distribution. The fixed protocol sends temperature=1.0 and top_p=1.0 explicitly [2], sends no top_k or min_p fields, and sends no penalty fields. When these parameters are absent, OpenRouter omits them upstream so the provider applies its own defaults [2]. Parasail documents temperature default 1.0, top_p default 1.0, and top_k default -1 (disabled) [13]. vLLM's SamplingParams defaults are temperature=1.0, top_p=1.0, top_k=0 (all tokens), and min_p=0.0 (disabled) [17]. Because temperature=1.0 leaves the softmax unscaled, top_p=1.0 retains the full distribution, top_k is disabled, min_p is disabled, and no penalties apply, no processor alters the logits. Raw_logprobs therefore equals the full-vocabulary post-softmax log probabilities under these conditions.

This chain is inference, not a documented guarantee. Parasail does not document logprobs_mode [15], and a runtime configuration or version difference would break the chain silently.

C3. Top_logprobs range and cap. OpenRouter and OpenAI both document top_logprobs as an integer from 0 to 20 [1][2][8]. The archived OpenAI Cookbook states a 0 to 5 range [9], but this material predates the current 0 to 20 limit and is stale. Mistral's API docs list top_logprobs as "integer or null" with no range or description [10]. vLLM's engine default for max-logprobs is 20 [16]. No vendor documentation sets a cap below 20 for the Parasail endpoint, and the endpoint advertises top_logprobs support [7]. Both OpenAI and vLLM docs note that returned entries can be fewer than the requested number [8][17]. A pilot check should verify that 20 entries are returned at each position.

C4. Routing pin and parameter forwarding. The fixed protocol sets provider preferences with only=["parasail"], order=["parasail"], and allow_fallbacks=false [1][3]. This pins routing to Parasail's public endpoint and returns an upstream error if unavailable rather than falling to another provider [1][3]. With require_parameters omitted (default false), OpenRouter sends supported parameters and ignores unsupported ones [3], but every parameter in the fixed protocol (temperature, top_p, logprobs, top_logprobs, max_tokens) is advertised as supported at the Parasail endpoint [7]. Sending temperature=1.0 explicitly overrides any model-level default, because OpenRouter forwards explicit values [2]. The model catalog lists a default temperature of 0.3 for mistral-nemo [6], but this applies only when the temperature parameter is absent. One gap: OpenRouter documentation notes that with a non-empty order list, private endpoints the user has access to remain eligible [3]. A pilot run should confirm that the response provider is Parasail and that the explicit temperature and top_p values are accepted.

C5. Live snapshot. As of 2027-01-01 UTC, the OpenRouter model listing shows mistral-nemo at $0.0290 per million input tokens and $0.0300 per million output tokens, with a 131,072-token context window [6]. The Parasail fp8 endpoint is priced at $0.0300 per million tokens for both prompt and completion, with a reported uptime of 100% and a maximum completion length of 104,857 tokens [7]. The model's Hugging Face identifier is mistralai/Mistral-Nemo-Instruct-2407 [6]. Its generation_config.json on Hugging Face contains only bos/eos token IDs and a transformers version, with no sampling parameters [25]; it therefore supplies no model-repository temperature or top_p override for this checkpoint [18][25].

C6. Support for 20 entries. The request top_logprobs=20 falls within the documented 0 to 20 range at every level [1][2][8][16]. No vendor documentation caps the return below 20 for this endpoint. The docs do allow fewer entries than requested [8][17], so a pilot run should count actual entries and flag any position with fewer than 20.

C7. Sampled-token handling. The OpenAI reference states that when the sampled token falls outside the top 20 most likely tokens, its content logprob is -9999.0 [8]. OpenRouter's schema does not mention this sentinel [1]. In stock vLLM, the sampled token's logprob is always included, and the candidate list places the sampled token as column 0 [22][24]. The OpenAI-compatible chat serving helper slices the candidate list to the requested number of top_logprobs entries [23][24], so the sampled token appears in the returned list at the expense of the 20th most-likely token when the sampled token ranks outside the top 20. Under the fixed protocol, temperature=1.0 with full-vocabulary sampling makes low-ranked sampled tokens possible, though infrequent. The protocol counts an unlisted sampled first token as unlisted. A pilot run should record how often the sampled token appears in the top_logprobs list, whether any -9999.0 sentinel values appear, and whether the list ordering matches probability rank or places the sampled token first.

In summary, L and T arithmetic is valid over the logged distribution, and reading T as the full-vocabulary unlisted tail is conditional on runtime confirmation of stock vLLM defaults at Parasail. The experiment should proceed to pilot checks before treating y, n, r, and T as full-vocabulary quantities.

## Sources

[1] [Create a chat completion](https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion) — Retrieved 2027-01-01 UTC. Read the API-reference request and response schemas: top_logprobs is documented as 0-20; ChatTokenLogprob requires token, logprob, bytes and top_logprobs; ChatTokenLogprobs carries content and refusal siblings; ProviderPreferences describes only, order, allow_fallbacks and require_parameters; ChatResult lists 11 properties and six required fields and has no top-level provider property.

> top_logprobs: description: Number of top log probabilities to return (0-20) example: 5

Locator: ChatRequest schema, top_logprobs

> logprob: description: Log probability of the token format: double type: number token: description: The token type: string top_logprobs: description: Top alternative tokens with probabilities

Locator: ChatTokenLogprob schema

> refusal: description: Log probabilities for refusal tokens items: $ref: '#/components/schemas/ChatTokenLogprob'

Locator: ChatTokenLogprobs schema, refusal property

> content: description: Log probabilities for content tokens items: $ref: '#/components/schemas/ChatTokenLogprob'

Locator: ChatTokenLogprobs schema, content property

> false: use only the primary/custom provider, and return the upstream error if it's unavailable.

Locator: ProviderPreferences, allow_fallbacks

> service_tier: description: The service tier used by the upstream provider for this request example: default

Locator: ChatResult schema, service_tier property

[2] [Parameters](https://openrouter.ai/docs/api_reference/parameters) — Retrieved 2027-01-01 UTC. Read the full parameters page. It states that absent sampling parameters are omitted upstream and provider defaults apply, while explicitly sent values are forwarded. It defines logprobs as log probabilities of output tokens, top_logprobs as 0-20 most-likely tokens at each position, and top_k disabled by default; it also lists conventional defaults for temperature, top_p, penalties and min_p.

> When a sampling parameter is absent from your request, OpenRouter omits it upstream rather than substituting a hardcoded value, so the provider applies its own default. The "Default" listed for each parameter below is the conventional value, not one OpenRouter injects. Explicitly sending it (e.g. `temperature: 1.0`) is still forwarded and may differ from omitting it (for example, it can affect provider-side cache keys).

Locator: Introduction

> Whether to return log probabilities of the output tokens or not. If true, returns the log probabilities of each output token returned.

Locator: Logprobs

> An integer between 0 and 20 specifying the number of most likely tokens to return at each token position, each with an associated log probability. logprobs must be set to true if this parameter is used.

Locator: Top Logprobs

> This limits the model's choice of tokens at each step, making it choose from a smaller set. A value of 1 means the model will always pick the most likely next token, leading to predictable results. By default this setting is disabled, making the model to consider all choices.

Locator: Top K

> This setting limits the model's choices to a percentage of likely tokens: only the top tokens whose probabilities add up to P. A lower value makes the model's responses more predictable, while the default setting allows for a full range of token choices.

Locator: Top P

[3] [Provider Routing](https://openrouter.ai/docs/features/provider-routing) — Retrieved 2027-01-01 UTC. Read the full provider-routing page: the provider object accepts only, order, allow_fallbacks and require_parameters; default routing ignores unknown parameters for providers that do not support all of them; order tries named providers one at a time; private endpoints remain eligible when fallbacks are disabled.

> OpenRouter will try them one at a time and proceed to other providers if none are operational.

Locator: Ordering Specific Providers

> Private endpoints you have access to stay eligible, as described in Disabling Fallbacks.

Locator: Ordering Specific Providers, private endpoints

> specified in your request can still receive the request, but will ignore unknown parameters.

Locator: require_parameters, default routing paragraph

> If you set `only` or `ignore`, default routing picks among the endpoints that remain, including when they all belong to one provider.

Locator: Default Routing

> If you set `order`, OpenRouter keeps your provider sequence and uses default routing to pick among each provider’s endpoints.

Locator: Default Routing

[4] [API Reference overview](https://openrouter.ai/docs/api_reference/overview) — Retrieved 2027-01-01 UTC. Read overview intro, Completions request and response sections. The page says schemas are similar to OpenAI and normalized across models/providers. Its Output example in the Responses section shows a chat.completion object with a provider field, after a cURL call to /api/v1/responses with input/prefill; the Chat Completions TypeScript Response sketch has no provider property and no logprobs field.

> OpenRouter's request and response schemas are very similar to OpenAI's APIs, with a few small differences.

Locator: Introduction

> At a high level, **OpenRouter normalizes the schema across models and providers** so you only need to learn one.

Locator: CompletionsResponse format

> "object": "chat.completion", "created": 1795430642, "model": "openai/gpt-5.2", "provider": "OpenAI", "system_fingerprint": null, "service_tier": "default"

Locator: Responses section, Output example

> type Response = { id: string; // Depending on whether you set "stream" to "true" and // whether you passed in "messages" or a "prompt", you // will get a different output shape choices: (NonStreamingChoice | StreamingChoice | NonChatChoice)[]; created: number; // Unix timestamp model: string; object: 'chat.completion' | 'chat.completion.chunk'; system_fingerprint?: string; // Only present if the provider supports it // Usage data is always returned for non-streaming. // When streaming, usage is returned exactly once in the final chunk // before the [DONE] message. Unlike OpenAI's spec, this chunk contains // a non-empty choices array: a choice with a content-free delta that // repeats the finish_reason of the stream. usage?: ResponseUsage;

Locator: CompletionsResponse format, Chat Completions TypeScript Response sketch

[5] [OpenRouter OpenAPI specification](https://openrouter.ai/openapi.json) — Retrieved 2027-01-01 UTC. Read the OpenAPI JSON schema records. ChatResult lists 11 properties (alignment, choices, created, id, model, object, openrouter_metadata, safeguard_results, service_tier, system_fingerprint, usage), requires six (id, choices, created, model, object, system_fingerprint), and has no provider property. A batch-item provider description refers to the same name as the provider field of sync responses.

> Provider OpenRouter assigned to run the batch, using the same name as the `provider` field of sync responses.

Locator: BatchListItem provider property description

> "usage": { "$ref": "#/components/schemas/ChatUsage" } }, "required": [ "id", "choices", "created", "model", "object", "system_fingerprint" ],

Locator: ChatResult schema, required list

[6] [OpenRouter live model listing (mistralai/mistral-nemo record)](https://openrouter.ai/api/v1/models) — Retrieved 2027-01-01 UTC. Read the raw live models JSON (489 model records) and inspected the mistralai/mistral-nemo object. It lists prompt price $0.0290 per million tokens and completion price $0.0300 per million, context length 131,072, Hugging Face ID mistralai/Mistral-Nemo-Instruct-2407, model-level supported_parameters including min_p/logprobs/top_logprobs, and default_parameters temperature 0.3.

> "id":"mistralai/mistral-nemo","canonical_slug":"mistralai/mistral-nemo","hugging_face_id":"mistralai/Mistral-Nemo-Instruct-2407","is_open_weight":true,"name":"Mistral: Mistral Nemo","created":1721347200

Locator: models JSON, mistralai/mistral-nemo object

> "context_length":131072,"architecture":{"modality":"text->text","input_modalities":["text"],"output_modalities":["text"],"tokenizer":"Mistral","instruct_type":null},"pricing":{"prompt":"0.000000029","completion":"0.00000003"}

Locator: models JSON, mistralai/mistral-nemo object, pricing and context

> "supported_parameters":["frequency_penalty","logit_bias","logprobs","max_tokens","min_p","parallel_tool_calls","presence_penalty","repetition_penalty","response_format","seed","stop","structured_outputs","temperature","tool_choice","tools","top_k","top_logprobs","top_p"],"default_parameters":{"temperature":0.3}

Locator: models JSON, mistralai/mistral-nemo object, supported_parameters and default_parameters

[7] [OpenRouter live endpoints listing for mistralai/mistral-nemo](https://openrouter.ai/api/v1/models/mistralai/mistral-nemo/endpoints) — Retrieved 2027-01-01 UTC. Read the raw live endpoints JSON (six endpoints) and inspected the Parasail record. Parasail serves tag parasail/fp8 with quantization fp8, status 0, context length 131,072, maximum completion tokens 104,857, prompt and completion price $0.0300 per million each, uptime 100% in the three reported windows, and advertised supported_parameters including temperature, top_p, top_k, logprobs and top_logprobs; min_p is not advertised there. The record has no provider_url or default_parameters key.

> "name":"Parasail | mistralai/mistral-nemo","model_id":"mistralai/mistral-nemo","model_name":"Mistral: Mistral Nemo","context_length":131072,"pricing":{"prompt":"0.00000003","completion":"0.00000003","discount":0},"provider_name":"Parasail","tag":"parasail/fp8","service_tier":null,"quantization":"fp8","max_completion_tokens":104857,"max_prompt_tokens":null

Locator: endpoints JSON, Parasail endpoint record, identity/pricing/quantization

> "supported_parameters":["max_tokens","temperature","top_p","frequency_penalty","presence_penalty","repetition_penalty","seed","stop","top_k","logit_bias","response_format","structured_outputs","logprobs","top_logprobs"],"supports_tool_choice":{"none":true,"auto":true,"required":true,"function":true},"status":0,"uptime_last_30m":100,"uptime_last_5m":100,"uptime_last_1d":100

Locator: endpoints JSON, Parasail endpoint record, supported_parameters/status/uptime

[8] [Chat Completions create reference (OpenAI)](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) — Retrieved 2027-01-01 UTC. Read the request and response logprob fields. logprobs returns log probabilities of output tokens; top_logprobs is 0-20 most-likely tokens at each position and may return fewer than requested; content logprob is -9999.0 when the sampled token is outside the top 20 most-likely tokens; the top_logprobs list may contain fewer entries than requested.

> Whether to return log probabilities of the output tokens or not. If true, returns the log probabilities of each output token returned in the `content` of `message`.

Locator: Request body, logprobs

> An integer between 0 and 20 specifying the maximum number of most likely tokens to return at each token position, each with an associated log probability. In some cases, the number of returned tokens may be fewer than requested. `logprobs` must be set to `true` if this parameter is used.

Locator: Request body, top_logprobs

> The log probability of this token, if it is within the top 20 most likely tokens. Otherwise, the value `-9999.0` is used to signify that the token is very unlikely.

Locator: Response content logprob description

> List of the most likely tokens and their log probability, at this token position. The number of entries may be fewer than the requested `top_logprobs`.

Locator: Response top_logprobs description

[9] [Using logprobs (archived OpenAI Cookbook recipe)](https://cookbook.openai.com/examples/using_logprobs) (James Hills (OpenAI), Shyamal Anadkat (OpenAI); 2023) — Retrieved 2027-01-01 UTC. Read the archived page and 47-cell notebook dated Dec 20, 2023 by James Hills (OpenAI) and Shyamal Anadkat (OpenAI), marked read-only and possibly outdated. It states a 0-5 top_logprobs range and defines a logprob as log(p) with 0.0 meaning 100%; this contradicts current 0-20 documentation and is not evidence for Mistral or Parasail behavior.

> `top_logprobs`: An integer between 0 and 5 specifying the number of most likely tokens to return at each token position, each with an associated log probability. `logprobs` must be set to `true` if this parameter is used.

Locator: Request parameters

> This archived recipe is read-only. It may use outdated models or APIs.

Locator: Archived notice

> To simplify, a logprob is `log(p)`, where `p` = probability of a token occurring at a specific position based on the previous tokens in the context.

Locator: Log probabilities of output tokens

> Logprob can be any negative number or `0.0`. `0.0` corresponds to 100% probability.

Locator: Log probabilities of output tokens, key points

[10] [Chat endpoint API schema (Mistral)](https://docs.mistral.ai/api/endpoint/chat) — Retrieved 2027-01-01 UTC. Read the rendered API schema and its .md variant. Request headings for logprobs and top_logprobs appear blank, with no description, allowed range or cost cap; the rendered schema shows types integer or null. The temperature description recommends 0.0-0.7 and says the default varies by model; the response schema includes token_id alongside bytes/token/logprob fields, and no logprob semantics beyond field names is documented.

> ##### logprobs boolean | null ##### max_tokens integer | null The maximum number of tokens to generate in the completion. The token count of your prompt plus max_tokens cannot exceed the model's context length.

Locator: Request schema, blank logprobs heading

> ##### top_logprobs integer | null ##### top_p number | null Nucleus sampling, where the model considers the results of the tokens with top_p probability mass. So 0.1 means only the tokens comprising the top 10% probability mass are considered. We generally recommend altering this or temperature but not both.

Locator: Request schema, top_logprobs heading and top_p

> What sampling temperature to use, we recommend between 0.0 and 0.7. Higher values like 0.7 will make the output more random, while lower values like 0.2 will make it more focused and deterministic. We generally recommend altering this or top_p but not both. The default value varies depending on the model you are targeting. Call the /models endpoint to retrieve the appropriate value.

Locator: Request schema, temperature

> ##### ChatCompletionResponseTokenLogprobs ##### bytes array<integer>* required ##### logprob number* required ##### token string* required ##### token_id integer* required

Locator: Response schema, token logprob fields

[11] [Chat completions guide (Mistral)](https://docs.mistral.ai/inference/conversations/chat-completion) — Retrieved 2027-01-01 UTC. Read the full markdown guide page: it introduces text generation with Chat Completions, chat messages, multi-turn conversations and OpenAI compatibility; the page has no logprob or top_logprob mentions.

> Generate text with the Chat Completions API, send chat messages, handle multi-turn conversations, and use OpenAI compatibility.

Locator: Page summary block

> The [Chat Completion API](/api/endpoint/chat) accepts a list of chat messages as input and generates a response.

Locator: Chat completion section

[12] [Sampling guide (Mistral)](https://docs.mistral.ai/inference/sampling/) — Retrieved 2027-01-01 UTC. Read the Temperature, Top P and summary sections. Temperature scales predicted-token probabilities from a softmax distribution; Top P is applied after Temperature and retains the top tokens within a probability mass; the page has no logprob mentions.

> During text generation, LLMs predict tokens with associated probabilities using a softmax function. Temperature scales these probabilities: higher temperatures flatten the distribution, making outputs more varied, while lower temperatures amplify differences, favoring more likely tokens.

Locator: Temperature

> Top P considers only the top tokens until reaching 50% probability. ↓ Other tokens' probabilities are set to 0, and the remaining tokens' probabilities are adjusted.

Locator: Top P

> **Interaction with Temperature** : Top P is applied after Temperature. * 3. **Impact on Outputs** : Top P avoids considering very unlikely tokens, maintaining output quality and coherence.

Locator: To Summarize bullets

[13] [Parameters (Parasail)](https://docs.parasail.io/parasail-docs/api-reference/parameters) — Retrieved 2027-01-01 UTC. Read the full Parasail parameters page. It states that Parasail supports all parameters that vLLM supports. It lists temperature default 1.0, top_p default 1.0, top_k default -1 (disabled), max_tokens default None, repetition_penalty 1.0, presence_penalty 0.0 and frequency_penalty 0.0; the page has no min_p, logprobs or top_logprobs mention.

> Sampling parameters for the Parasail chat completions and text completions APIs. Parasail supports all parameters that vLLM supports. These parameters control the randomness, diversity, and length of model outputs.

Locator: Introduction

> ### `temperature` (default: 1.0) Controls randomness in token selection. * Higher values (>1.0) increase randomness. * Lower values (<1.0) make outputs more deterministic.

Locator: Sampling parameters, temperature

> ### `top_p` (Nucleus Sampling) (default: 1.0) Controls the probability mass of token selection. * Only considers tokens that sum up to `top_p` probability. * Lower values (for example, 0.9) limit token choices to more likely options.

Locator: Sampling parameters, top_p

> ### `top_k` (default: -1, disabled) Limits token selection to the top `k` most probable tokens. * Lower values (for example, `top_k=50`) make output more deterministic. * If `-1`, this setting is ignored. * Since `top_k` is not in the OpenAI spec, pass it in the `extra_body` field.

Locator: Sampling parameters, top_k

[14] [Chat Completions API reference (Parasail)](https://docs.parasail.io/parasail-docs/api-reference/chat-completions) — Retrieved 2027-01-01 UTC. Read the full page: endpoint compatibility matrix, request parameters table and response description. It says Parasail provides a fully OpenAI-compatible chat completions endpoint, request sampling defaults include temperature 1.0, top_p 1.0, top_k -1 and max_tokens None, a successful request returns a chat.completion object whose shape matches OpenAI, and the page has no logprobs or top_logprobs mention.

> OpenAI-compatible chat completions API for serverless and dedicated model inference.

Locator: Page header

> Parasail provides a fully OpenAI-compatible chat completions endpoint. Point your existing OpenAI SDK at Parasail's base URL—no code changes needed beyond the URL and API key.

Locator: Introduction

> These fields follow the OpenAI schema. For exhaustive field semantics, see the [OpenAI chat completions reference](https://platform.openai.com/docs/api-reference/chat/create).

Locator: Request parameters, closing paragraph

> A successful request returns a `chat.completion` object. The response shape matches OpenAI:

Locator: Response

[15] [Parasail full documentation snapshot](https://docs.parasail.io/parasail-docs/llms-full.txt) — Retrieved 2027-01-01 UTC. Read the full llms-full.txt snapshot (305 KB; 5,357 lines; searched all text). Dedicated deployment engine defaults to VLLM, and the Parameters page says Parasail supports all parameters that vLLM supports. Full snapshot grep found zero matches for logprob, top_logprob, logprobs_mode, processed_logits or raw_logits, so Parasail documentation gives no statement about returned-logprob semantics or mode.

> | `engine` | string | No | Inference engine. Defaults to `VLLM`. | | `engineTask` | string | No | Engine task mode. Defaults to `AUTO`. |

Locator: Creating a Deployment table, engine row

> Parasail supports all parameters that vLLM supports. These parameters control the randomness, diversity, and length of model outputs.

Locator: Parameters section, introduction

[16] [Engine Arguments (vLLM)](https://docs.vllm.ai/en/stable/configuration/engine_args/) — Retrieved 2027-01-01 UTC. Read the --max-logprobs and --logprobs-mode sections. --max-logprobs defaults to 20 and -1 means no cap. --logprobs-mode offers processed_logits, processed_logprobs, raw_logits and raw_logprobs; raw means before logit processors and processed means after all processors including temperature/top_k/top_p; the documented default is raw_logprobs.

> The default value comes the default for the OpenAI Chat Completions API. -1 means no cap, i.e. all (output_length * vocab_size) logprobs are allowed to be returned and it may cause OOM. Default: `20`

Locator: --max-logprobs section

> Possible choices: `processed_logits`, `processed_logprobs`, `raw_logits`, `raw_logprobs` Indicates the content returned in the logprobs and prompt_logprobs. Supported mode: 1) raw_logprobs, 2) processed_logprobs, 3) raw_logits, 4) processed_logits. Raw means the values before applying any logit processors, like bad words. Processed means the values after applying all processors, including temperature and top_k/top_p. Note: for prompt_logprobs, processed__and raw__ yield identical results because prompt tokens do not go through sampling processors. Default: `raw_logprobs`

Locator: --logprobs-mode section

[17] [SamplingParams (vLLM)](https://docs.vllm.ai/en/stable/api/vllm/sampling_params/) — Retrieved 2027-01-01 UTC. Read the class-attribute sections for temperature, top_k, top_p, min_p, penalties, max_tokens and logprobs. Defaults are temperature 1.0, top_k 0, top_p 1.0, min_p 0.0, repetition_penalty 1.0, presence_penalty 0.0, frequency_penalty 0.0 and max_tokens 16. For logprobs it says the result includes most-likely tokens plus chosen tokens, always log-probability of the sampled token, up to logprobs+1 elements, and -1 returns all vocab_size log probabilities.

> Number of log probabilities to return per output token. When set to `None`, no probability is returned. If set to a non-`None` value, the result includes the log probabilities of the specified number of most likely tokens, as well as the chosen tokens. Note that the implementation follows the OpenAI API: The API will always return the log probability of the sampled token, so there may be up to `logprobs+1` elements in the response. When set to -1, return all `vocab_size` log probabilities.

Locator: logprobs class attribute

> `temperature = 1.0` `class-attribute` `instance-attribute` ¶ Controls the randomness of the sampling. Lower values make the model more deterministic, while higher values make the model more random. Zero means greedy sampling.

Locator: temperature class attribute

> `top_k = 0` `class-attribute` `instance-attribute` ¶ Controls the number of top tokens to consider. Set to 0 (or -1) to consider all tokens.

Locator: top_k class attribute

> `top_p = 1.0` `class-attribute` `instance-attribute` ¶ Controls the cumulative probability of the top tokens to consider. Must be in (0, 1]. Set to 1 to consider all tokens.

Locator: top_p class attribute

> `min_p = 0.0` `class-attribute` `instance-attribute` ¶ Represents the minimum probability for a token to be considered, relative to the probability of the most likely token. Must be in [0, 1]. Set to 0 to disable this.

Locator: min_p class attribute

[18] [OpenAI-compatible server (vLLM)](https://docs.vllm.ai/en/stable/serving/online_serving/openai_compatible_server/) — Retrieved 2027-01-01 UTC. Read the extra_body and generation-config parts of the page. It says vLLM supports some non-OpenAI parameters such as top_k by passing them in extra_body. By default the server applies generation_config.json from the Hugging Face repository if it exists, which can override default values of sampling parameters; the page does not define returned-logprob semantics.

> vLLM supports some parameters that are not supported by OpenAI, `top_k` for example. You can pass these parameters to vLLM using the OpenAI client in the `extra_body` parameter of your requests, i.e. `extra_body={"top_k": 50}` for `top_k`.

Locator: Extra parameters section

> By default, the server applies `generation_config.json` from the Hugging Face model repository if it exists. This means the default values of certain sampling parameters can be overridden by those recommended by the model creator.

Locator: Generation configuration section

[19] [[Sampler] Introduce logprobs mode for logging (vLLM PR 21398)](https://api.github.com/repos/vllm-project/vllm/pulls/21398) (houseroad; 2025) — Retrieved 2027-01-01 UTC. Read GitHub metadata and PR body: author houseroad, opened 2025-07-22, merged 2025-07-23. The body says the PR introduces four logprobs modes (raw_logprobs, processed_logprobs, raw_logits, processed_logits) to log different response content, and chooses model configuration rather than SamplingParams for the mode.

> So we can specify logprobs mode to log different content in the logprobs in the response.

Locator: PR body, Purpose

> We use model config instead of SampleParams since we don't think there is real use case to mix things in the serving instance.

Locator: PR body, Purpose

[20] [[Bug]: Logprob values are affected by sampling parameters and are incompatible with OpenAI API (vLLM issue 9453)](https://api.github.com/repos/vllm-project/vllm/issues/9453) (DIYer22; 2024) — Retrieved 2027-01-01 UTC. Read GitHub metadata and issue body: author DIYer22, opened 2024-10-17, closed 2025-06-25. The title reports an old bug that logprob values were affected by sampling parameters and incompatible with the OpenAI API; it is historical evidence of a past complaint, superseded by the later logprobs-mode PR, not current default documentation.

> Logprob values are affected by sampling parameters and are incompatible with OpenAI API

Locator: Issue title

[21] [vLLM GPU sampler source (sampler.py)](https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/v1/worker/gpu/sample/sampler.py) — Retrieved 2027-01-01 UTC. Read the current GPU sampler source. Sampler accepts logprobs_mode default "raw_logprobs"; when logprobs are requested, processed modes switch logits to processed_logits and call compute_topk_scores with logits_mode set for raw_logits/processed_logits. No publication year or author is stated in the raw file.

> req_states: RequestState, logprobs_mode: LogprobsMode = "raw_logprobs", num_speculative_tokens: int = 1, use_fp64_gumbel: bool = False, enable_trace_replay: bool = False,

Locator: Sampler.__init__ signature

> if self.logprobs_mode in PROCESSED_LOGPROBS_MODES: logits = processed_logits expanded_logits = logits.shape[0] != idx_mapping_np.shape[0] cu_num_logits = cu_num_logits_np.tolist() if expanded_logits else None logprobs_tensors = compute_topk_scores( logits, num_logprobs, sampled, cu_num_logits, logprob_token_ids_state=self.logprob_token_ids_state, expanded_idx_mapping=input_batch.expanded_idx_mapping, max_per_req_token_ids=max_per_req_token_ids, logits_mode=self.logprobs_mode in ("raw_logits", "processed_logits"), )

Locator: sampler sampling branch, logprobs tensor mode selection

[22] [vLLM GPU logprob source (logprob.py)](https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/v1/worker/gpu/sample/logprob.py) — Retrieved 2027-01-01 UTC. Read the current GPU logprob source. In the fast path, compute_topk_scores concatenates sampled_token_ids as column 0 with top-k token indices, and a Triton kernel computes log-sum-exp over the full vocabulary then returns normalized logprobs for requested token IDs; comments identify column 0 as always the sampled token. No publication year or author is stated in the raw file.

> if max_per_req_token_ids == 0: # Fast path: no request asked for custom logprob_token_ids. logprob_token_ids = sampled_token_ids.unsqueeze(-1) if num_logprobs > 0: topk_indices = _topk_token_ids(logits, num_logprobs) logprob_token_ids = torch.cat((logprob_token_ids, topk_indices), dim=1)

Locator: compute_topk_scores fast path

> # Column 0: always the sampled token, always valid. sampled = tl.load(sampled_token_ids_ptr + batch_idx) tl.store(out_token_ids_ptr + batch_idx * out_token_ids_stride, sampled) tl.store(out_valid_mask_ptr + batch_idx * out_valid_mask_stride, 1)

Locator: _fill_logprob_token_ids_kernel

> # NOTE(woosuk): To save GPU memory, we do not materialize the full # [batch_size, vocab_size] logprobs tensor. The kernel computes # max + logsumexp per row and only emits logprobs at `token_ids`.

Locator: compute_token_logprobs and _topk_log_softmax_kernel

[23] [vLLM OpenAI chat serving source (serving.py)](https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/openai/chat_completion/serving.py) — Retrieved 2027-01-01 UTC. Read the logprob helper methods in the OpenAI-compatible chat serving module. _get_top_logprobs slices logprobs.items() by chat_top_logprobs_limit and clamps each listed logprob with max(..., -9999.0); _create_chat_logprobs clamps the content logprob and builds the top list through _get_top_logprobs; when the step map lacks the sampled token it appends a content token with no explicit logprob field. No publication year or author is stated in the raw file.

> return [ ChatCompletionLogProb( token=( token := self._get_decoded_token( p[1], p[0], tokenizer, return_as_token_id=should_return_as_token_id, ) ), logprob=max(p[1].logprob, -9999.0), bytes=list(token.encode("utf-8", errors="replace")), ) for p in itertools.islice( logprobs.items(), chat_top_logprobs_limit(top_logprobs, return_all) ) ]

Locator: _get_top_logprobs

> step_token = step_top_logprobs[token_id] step_decoded = step_token.decoded_token logprobs_content.append( ChatCompletionLogProbsContent( token=self._get_decoded_token( step_token, token_id, tokenizer, should_return_as_token_id, ), logprob=max(step_token.logprob, -9999.0), bytes=( None if step_decoded is None else list(step_decoded.encode("utf-8", errors="replace")) ), top_logprobs=self._get_top_logprobs( step_top_logprobs, num_output_top_logprobs, tokenizer, should_return_as_token_id, return_all=bool(logprob_token_ids), ), ) )

Locator: _create_chat_logprobs, present-token branch

> if step_top_logprobs is None or step_top_logprobs.get(token_id) is None: if should_return_as_token_id: token = format_token_id_placeholder(token_id) else: if tokenizer is None: raise ValueError( "Unable to get tokenizer because `skip_tokenizer_init=True`" ) token = tokenizer.decode(token_id) logprobs_content.append( ChatCompletionLogProbsContent( token=token, bytes=list(token.encode("utf-8", errors="replace")), ) )

Locator: _create_chat_logprobs, missing-token branch

[24] [vLLM shared serving helper (generate/base/serving.py)](https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/generate/base/serving.py) — Retrieved 2027-01-01 UTC. Read the chat_top_logprobs_limit helper in the shared serving module. Its docstring says /v1/chat/completions returns the first top_logprobs candidates in the engine's order (sampled token first), none when unset, and all candidates for top_logprobs=-1 or logprob_token_ids (return_all); it is shared with chat derender. No publication year or author is stated in the raw file.

> How many of a position's logprob candidates `/v1/chat/completions` returns, in the engine's order (sampled token first): the first `top_logprobs`, none when it is unset, and all of them (`None`) for `top_logprobs=-1` or `logprob_token_ids` (`return_all`). Shared with chat derender so the two cannot drift.

Locator: chat_top_logprobs_limit docstring

> if return_all or top_logprobs == -1: return None return top_logprobs or 0

Locator: chat_top_logprobs_limit body

[25] [Generation configuration for mistralai/Mistral-Nemo-Instruct-2407](https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407/raw/main/generation_config.json) — Retrieved 2027-01-01 UTC. Read the raw generation_config.json: its entire content has only _from_model_config true, bos_token_id 1, eos_token_id 2 and transformers_version 4.43.0.dev0. It contains no sampling parameters such as temperature or top_p, so it supplies no model-repository sampling override for this checkpoint; the raw file states no publication year or author.

> { "_from_model_config": true, "bos_token_id": 1, "eos_token_id": 2, "transformers_version": "4.43.0.dev0" }

Locator: entire raw generation_config.json

## Verification

Numbered citations resolve to unique listed sources. Passage checks test text occurrence, not claim truth or entailment. Author/year metadata and locators are not independently verified. Details: `research_verification.json`.

- Source [1]: text found — top_logprobs: description: Number of top log probabilities to return (0-20) example: 5
- Source [1]: text found — logprob: description: Log probability of the token format: double type: number token: description: T
- Source [1]: text found — refusal: description: Log probabilities for refusal tokens items: $ref: '#/components/schemas/ChatTo
- Source [1]: text found — content: description: Log probabilities for content tokens items: $ref: '#/components/schemas/ChatTo
- Source [1]: text found — false: use only the primary/custom provider, and return the upstream error if it's unavailable.
- Source [1]: text found — service_tier: description: The service tier used by the upstream provider for this request example: 
- Source [2]: text found — When a sampling parameter is absent from your request, OpenRouter omits it upstream rather than subs
- Source [2]: text found — Whether to return log probabilities of the output tokens or not. If true, returns the log probabilit
- Source [2]: text found — An integer between 0 and 20 specifying the number of most likely tokens to return at each token posi
- Source [2]: text found — This limits the model's choice of tokens at each step, making it choose from a smaller set. A value 
- Source [2]: text found — This setting limits the model's choices to a percentage of likely tokens: only the top tokens whose 
- Source [3]: text found — OpenRouter will try them one at a time and proceed to other providers if none are operational.
- Source [3]: text found — Private endpoints you have access to stay eligible, as described in Disabling Fallbacks.
- Source [3]: text found — specified in your request can still receive the request, but will ignore unknown parameters.
- Source [3]: text found — If you set `only` or `ignore`, default routing picks among the endpoints that remain, including when
- Source [3]: text found — If you set `order`, OpenRouter keeps your provider sequence and uses default routing to pick among e
- Source [4]: text found — OpenRouter's request and response schemas are very similar to OpenAI's APIs, with a few small differ
- Source [4]: text found — At a high level, **OpenRouter normalizes the schema across models and providers** so you only need t
- Source [4]: text found — "object": "chat.completion", "created": 1795430642, "model": "openai/gpt-5.2", "provider": "OpenAI",
- Source [4]: text found — type Response = { id: string; // Depending on whether you set "stream" to "true" and // whether you 
- Source [5]: text found — Provider OpenRouter assigned to run the batch, using the same name as the `provider` field of sync r
- Source [5]: text found — "usage": { "$ref": "#/components/schemas/ChatUsage" } }, "required": [ "id", "choices", "created", "
- Source [6]: text found — "id":"mistralai/mistral-nemo","canonical_slug":"mistralai/mistral-nemo","hugging_face_id":"mistralai
- Source [6]: text found — "context_length":131072,"architecture":{"modality":"text->text","input_modalities":["text"],"output_
- Source [6]: text found — "supported_parameters":["frequency_penalty","logit_bias","logprobs","max_tokens","min_p","parallel_t
- Source [7]: text found — "name":"Parasail | mistralai/mistral-nemo","model_id":"mistralai/mistral-nemo","model_name":"Mistral
- Source [7]: text found — "supported_parameters":["max_tokens","temperature","top_p","frequency_penalty","presence_penalty","r
- Source [8]: text found — Whether to return log probabilities of the output tokens or not. If true, returns the log probabilit
- Source [8]: text found — An integer between 0 and 20 specifying the maximum number of most likely tokens to return at each to
- Source [8]: text found — The log probability of this token, if it is within the top 20 most likely tokens. Otherwise, the val
- Source [8]: text found — List of the most likely tokens and their log probability, at this token position. The number of entr
- Source [9]: text found — `top_logprobs`: An integer between 0 and 5 specifying the number of most likely tokens to return at 
- Source [9]: text found — This archived recipe is read-only. It may use outdated models or APIs.
- Source [9]: text found — To simplify, a logprob is `log(p)`, where `p` = probability of a token occurring at a specific posit
- Source [9]: text found — Logprob can be any negative number or `0.0`. `0.0` corresponds to 100% probability.
- Source [10]: text found — ##### logprobs boolean | null ##### max_tokens integer | null The maximum number of tokens to genera
- Source [10]: text found — ##### top_logprobs integer | null ##### top_p number | null Nucleus sampling, where the model consid
- Source [10]: text found — What sampling temperature to use, we recommend between 0.0 and 0.7. Higher values like 0.7 will make
- Source [10]: text found — ##### ChatCompletionResponseTokenLogprobs ##### bytes array<integer>* required ##### logprob number*
- Source [11]: text found — Generate text with the Chat Completions API, send chat messages, handle multi-turn conversations, an
- Source [11]: text found — The [Chat Completion API](/api/endpoint/chat) accepts a list of chat messages as input and generates
- Source [12]: text found — During text generation, LLMs predict tokens with associated probabilities using a softmax function. 
- Source [12]: text found — Top P considers only the top tokens until reaching 50% probability. ↓ Other tokens' probabilities ar
- Source [12]: text found — **Interaction with Temperature** : Top P is applied after Temperature. * 3. **Impact on Outputs** : 
- Source [13]: text found — Sampling parameters for the Parasail chat completions and text completions APIs. Parasail supports a
- Source [13]: text found — ### `temperature` (default: 1.0) Controls randomness in token selection. * Higher values (>1.0) incr
- Source [13]: text found — ### `top_p` (Nucleus Sampling) (default: 1.0) Controls the probability mass of token selection. * On
- Source [13]: text found — ### `top_k` (default: -1, disabled) Limits token selection to the top `k` most probable tokens. * Lo
- Source [14]: text found — OpenAI-compatible chat completions API for serverless and dedicated model inference.
- Source [14]: text found — Parasail provides a fully OpenAI-compatible chat completions endpoint. Point your existing OpenAI SD
- Source [14]: text found — These fields follow the OpenAI schema. For exhaustive field semantics, see the [OpenAI chat completi
- Source [14]: text found — A successful request returns a `chat.completion` object. The response shape matches OpenAI:
- Source [15]: text found — | `engine` | string | No | Inference engine. Defaults to `VLLM`. | | `engineTask` | string | No | En
- Source [15]: text found — Parasail supports all parameters that vLLM supports. These parameters control the randomness, divers
- Source [16]: text found — The default value comes the default for the OpenAI Chat Completions API. -1 means no cap, i.e. all (
- Source [16]: text found — Possible choices: `processed_logits`, `processed_logprobs`, `raw_logits`, `raw_logprobs` Indicates t
- Source [17]: text found — Number of log probabilities to return per output token. When set to `None`, no probability is return
- Source [17]: text found — `temperature = 1.0` `class-attribute` `instance-attribute` ¶ Controls the randomness of the sampling
- Source [17]: text found — `top_k = 0` `class-attribute` `instance-attribute` ¶ Controls the number of top tokens to consider. 
- Source [17]: text found — `top_p = 1.0` `class-attribute` `instance-attribute` ¶ Controls the cumulative probability of the to
- Source [17]: text found — `min_p = 0.0` `class-attribute` `instance-attribute` ¶ Represents the minimum probability for a toke
- Source [18]: text found — vLLM supports some parameters that are not supported by OpenAI, `top_k` for example. You can pass th
- Source [18]: text found — By default, the server applies `generation_config.json` from the Hugging Face model repository if it
- Source [19]: text found — So we can specify logprobs mode to log different content in the logprobs in the response.
- Source [19]: text found — We use model config instead of SampleParams since we don't think there is real use case to mix thing
- Source [20]: text found — Logprob values are affected by sampling parameters and are incompatible with OpenAI API
- Source [21]: text found — req_states: RequestState, logprobs_mode: LogprobsMode = "raw_logprobs", num_speculative_tokens: int 
- Source [21]: text found — if self.logprobs_mode in PROCESSED_LOGPROBS_MODES: logits = processed_logits expanded_logits = logit
- Source [22]: text found — if max_per_req_token_ids == 0: # Fast path: no request asked for custom logprob_token_ids. logprob_t
- Source [22]: text found — # Column 0: always the sampled token, always valid. sampled = tl.load(sampled_token_ids_ptr + batch_
- Source [22]: text found — # NOTE(woosuk): To save GPU memory, we do not materialize the full # [batch_size, vocab_size] logpro
- Source [23]: text found — return [ ChatCompletionLogProb( token=( token := self._get_decoded_token( p[1], p[0], tokenizer, ret
- Source [23]: text found — step_token = step_top_logprobs[token_id] step_decoded = step_token.decoded_token logprobs_content.ap
- Source [23]: text found — if step_top_logprobs is None or step_top_logprobs.get(token_id) is None: if should_return_as_token_i
- Source [24]: text found — How many of a position's logprob candidates `/v1/chat/completions` returns, in the engine's order (s
- Source [24]: text found — if return_all or top_logprobs == -1: return None return top_logprobs or 0
- Source [25]: text found — { "_from_model_config": true, "bos_token_id": 1, "eos_token_id": 2, "transformers_version": "4.43.0.

## Follow-up Questions

- How many top_logprobs entries does Parasail return at the first generated position when top_logprobs=20 is requested, and is any entry count below 20 observed across 30 items?
- Does the synchronous chat completion response include a top-level provider field reading "Parasail", and does the response confirm that explicitly sent temperature=1.0 and top_p=1.0 are accepted rather than overridden?
- How often does the sampled first token appear inside the top_logprobs list versus outside it, does the list order place the sampled token first or in probability-rank order, and do any -9999.0 sentinel logprob values appear?

---
The agent's own notes, with what this report leaves out: `research_notes.md`.

*Generated by AI Inventor Pipeline*
