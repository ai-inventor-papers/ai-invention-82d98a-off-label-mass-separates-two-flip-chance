# Which tokens does the returned probability list cover?

## Conclusion

Under stock vLLM Python chat serving with default raw log-probability mode and a maximum log-probability cap of 20 or higher, requesting `top_logprobs=20` at the first generated position produces exactly 20 distinct entries [10, 13, 17, 19]. When the drawn token ranks among the 20 most likely, those 20 entries are the pure top 20 and their exponential sum L equals S-20, the true top-20 mass, so the unlisted tail T = 1 minus L equals T-20 [13, 19]. When the drawn token ranks outside the top 20, the engine builds 21 distinct candidates (the drawn token at column zero plus the 20 most likely) and the chat helper takes the first 20 in engine order, yielding the drawn token first followed by ranks 1 through 19, with the rank-20 token dropped [10, 13, 17, 19, 27, 29]. The exponential sum over this mixed list is L = p-s + S-19 = S-20 + p-s minus p-20, and the missing tail is T = 1 minus L = T-20 + p-20 minus p-s, an upper bound on the true top-20 tail T-20 because the non-negative excess p-20 minus p-s inflates T [10, 13, 19]. The Parasail runtime configuration and the OpenRouter gateway behavior are not observed in this source audit and remain conditional on pilot verification [1, 4, 5, 6, 35, 36, 37].

---

## 1. Scope and method

This report audits the first-position log-probability list composition for a fixed request protocol: mistralai/mistral-nemo via OpenRouter's chat-completions endpoint, provider pinned to Parasail, temperature 1.0, top_p 1.0, max_tokens 16, logprobs true, top_logprobs 20, no top_k, min_p, or penalty options (given protocol). The audit compares stock vLLM source code on the current main branch and on released tags v0.36.0 and v0.35.0 [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22], the vLLM documentation for engine arguments and sampling parameters [8, 9], the GitHub issue and pull-request history [25, 26, 27, 28, 29, 30, 31, 32], the OpenRouter interface and schema documentation [1, 2, 3, 4, 5, 6], the OpenAI Chat Completions API reference as the parent specification [7], and the Parasail provider documentation [35, 36, 37].

All 37 source records were checked on 2027-01-01 UTC. Source pages were fetched and read as rendered text or raw files. The OpenRouter OpenAPI JSON (3,785,805 bytes) [1], raw vLLM code files [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20], the OpenAI Markdown reference [7], and Parasail's full documentation text (311,799 characters) [36] were downloaded and read in full. Four rendered pages were read through about the first 50,000 characters of larger totals: the parameters page at 117,720 characters [2], the create-chat page at 375,378 characters [3], the overview at 353,289 characters [4], and the changelog at 2,426,056 characters [5]. The changelog was first truncated then searched in full by regex for "logprob" with zero matches [5]. Truncation limits the completeness of text-presence checks on the rendered pages. No experiment was run, no live response was obtained, and no paid model call was made. The presence of a quoted passage in a fetched page is a text occurrence check, not a verification that the claim follows from it semantically. Full details of every search query and fetch are recorded in the companion reproducibility note.

---

## 2. Claim and evidence ledger

### 2.1 OpenRouter normalized response shape

The OpenRouter OpenAPI specification defines `ChatTokenLogprob` as requiring three fields: `token`, `logprob`, and `bytes`, plus a nested `top_logprobs` array whose items each require `token`, `logprob`, and `bytes` [1]. The request parameter `top_logprobs` accepts an integer from 0 to 20 [1, 2, 3]. The OpenRouter parameters page states:

> "An integer between 0 and 20 specifying the number of most likely tokens to return at each token position, each with an associated log probability. logprobs must be set to true if this parameter is used." [2, Top Logprobs section]

The overview page says OpenRouter "normalizes the schema across models and providers to comply with the OpenAI Chat API" [4]. This is shape normalization. No documentation of value rewriting, reordering, or a minus-9999 sentinel was found in the searched pages of the OpenAPI JSON [1], the create-chat reference [3], the parameters page [2], the overview [4], or the changelog [5]. A full-page grep for "logprob" over the changelog returned zero matches [5]. A GitHub search for issues or discussions by the OpenRouterTeam account returned zero results relevant to log-probability semantics.

The `ChatResult` schema in the OpenAPI JSON has no top-level `provider` property, but the overview page shows a sample response containing `"provider": "OpenAI"` at the top level, and the batch schema descriptions refer to a provider field matching sync responses [1, 4]. This is a schema-versus-example ambiguity to be resolved at pilot time.

### 2.2 OpenAI reference wording and the minus-9999 sentinel

The OpenAI Chat Completions API reference (the parent specification that OpenRouter and vLLM track) documents different behavior from stock vLLM. For the request:

> "An integer between 0 and 20 specifying the maximum number of most likely tokens to return at each token position, each with an associated log probability. In some cases, the number of returned tokens may be fewer than requested. `logprobs` must be set to `true` if this parameter is used." [7, Request body: top_logprobs field]

For the response content log-probability:

> "The log probability of this token, if it is within the top 20 most likely tokens. Otherwise, the value `-9999.0` is used to signify that the token is very unlikely." [7, Response: ChatCompletionChoiceLogprobs content/refusal and top item logprob field description]

For the top list:

> "List of the most likely tokens and their log probability, at this token position. The number of entries may be fewer than the requested `top_logprobs`." [7, Response: top_logprobs array description]

OpenAI's specification thus promises pure most-likely entries in the top list, assigns minus-9999.0 to the content log-probability when the drawn token falls outside the top 20, and allows fewer than the requested number. Stock vLLM does not implement this sentinel on the normal code path because the drawn token is always inserted first in the dictionary and therefore always present [10, 13, 19]. The "most likely" wording in both OpenAI [7] and OpenRouter [2] does not match the stock vLLM behavior of inserting the drawn token regardless of rank.

### 2.3 Request mapping to sampling parameters

The vLLM chat completion protocol class `ChatCompletionRequest` maps the request `top_logprobs` value directly to `SamplingParams.logprobs` when `logprobs` is true and no custom `logprob_token_ids` are set [18]:

> `logprobs=( self.top_logprobs if self.logprobs and not self.logprob_token_ids else None ),` [18, ChatCompletionRequest.to_sampling_params logprobs/logprob_token_ids mapping]

A request with `top_logprobs=20` therefore sets `SamplingParams.logprobs=20`, not 19 [18]. The prevalidator converts null to 0 and requires `logprobs=true` for any positive or minus-1 value [18].

### 2.4 Default sampling parameters

The chat completion request class defines default sampling parameters [18]:

> `"repetition_penalty": 1.0, "presence_penalty": 0.0, "frequency_penalty": 0.0, "temperature": 1.0, "top_p": 1.0, "top_k": 0, "min_p": 0.0` [18, ChatCompletionRequest._DEFAULT_SAMPLING_PARAMS]

The vLLM documentation confirms that `top_k=0` means "consider all tokens" and `min_p=0.0` means disabled [9]. Under the fixed protocol (temperature 1.0, top_p 1.0, no top_k, no min_p, no penalties), these defaults leave the full-vocabulary softmax distribution unchanged at the first generated position, so the raw and processed log-probability modes coincide [8, 11, 16].

### 2.5 Maximum log-probabilities default and raw mode

The model configuration sets a default cap and mode [16]:

- `max_logprobs: int = Field(default=20, ge=-1)` [16, ModelConfig max_logprobs and logprobs_mode fields/docstrings]
- `logprobs_mode: LogprobsMode = "raw_logprobs"` [16, same source passage]

The engine arguments documentation states:

> "The default value comes the default for the OpenAI Chat Completions API. -1 means no cap, i.e. all (output_length * vocab_size) logprobs are allowed to be returned and it may cause OOM." [8, --max-logprobs option section]

> "Raw means the values before applying any logit processors, like bad words. Processed means the values after applying all processors, including temperature and top_k/top_p." [8, --logprobs-mode option section]

Validation rejects `num_logprobs > max_logprobs` strictly, so `top_logprobs=20` passes under the default cap of 20 [15, 16]. A deployment with a cap below 20 would reject the request at validation time [15].

### 2.6 Sampler candidate construction and the fast path

The sampler state copies `sampling_params.logprobs` into `num_logprobs` directly: None becomes a sentinel for no log-probabilities, minus-1 becomes `vocab_size`, and a positive value stays as requested [12]:

The state code begins with `num_logprobs = sampling_params.logprobs`; its following branches map None and minus-1 to NO_LOGPROBS and self.vocab_size [12, SamplingStates request-state setup: num_logprobs assignment].

The sampler calls `compute_topk_scores` with the raw logits (under default `raw_logprobs` mode) and the per-request `num_logprobs` [11]:

The sampler passes `logits`, `num_logprobs`, and `sampled` to `compute_topk_scores` (the full call continues with other arguments) [11, Sampler.__call__ compute_topk_scores call].

The fast path in `compute_topk_scores` (no custom `logprob_token_ids`) builds the candidate columns as the sampled token at column zero concatenated with the top-k indices [10]:

The fast path first assigns `logprob_token_ids = sampled_token_ids.unsqueeze(-1)`, then under `if num_logprobs > 0:` obtains `topk_indices = _topk_token_ids(logits, num_logprobs)` and concatenates `logprob_token_ids = torch.cat((logprob_token_ids, topk_indices), dim=1)` [10, function compute_topk_scores, fast path].

The `_topk_token_ids` function returns the "Ids of the `k` largest logits in each row, largest first" [10, function _topk_token_ids docstring], using `torch.topk` which sorts descending by default.

The Triton kernel comment confirms:

> "Column 0: always the sampled token, always valid." [10, kernel _fill_logprob_token_ids_kernel, column 0 initialization]

For `num_logprobs=20`, this produces 1 + 20 = 21 candidate columns. The function `compute_token_logprobs` computes the full-vocabulary log-softmax and gathers values at the requested token IDs, with no top-k renormalization [10].

### 2.7 Engine width and row cutting

The engine's `_append_rows` function documents:

> "Appends `[n, S]` engine rows, cut to the requested width, with the `[n]` ranks of their sampled tokens." [14, _append_rows docstring]

The width is `num_logprobs + 1` for a normal positive count [14]:

> `width = token_ids.shape[1] if num_logprobs == -1 else num_logprobs + 1` [14, _append_rows width cut]

For `num_logprobs=20`, the engine keeps 21 columns, consistent with the sampler output.

### 2.8 Dictionary deduplication and insertion order

The function `append_logprobs_for_next_position` in `vllm/logprobs.py` builds a dictionary comprehension that iterates over the sampled token first and then over the top-k ranks 1 through `num_logprobs` [13]:

```text
# We do not need a special case for the sampled token
# being in the topk, since inserting duplicated data
# into a dictionary twice is the same as doing it once.
topk_ranks = range(1, num_logprobs + 1)
ranks = itertools.chain((rank,), topk_ranks)
```
[13, append_logprobs_for_next_position]

Python dictionary insertion order is preserved, and a duplicate key assignment does not move the first entry. When the drawn token ranks inside the top 20, the duplicate collapses and the dictionary holds 20 distinct keys. When the drawn token ranks outside the top 20, there is no overlap and the dictionary holds 21 distinct keys: the drawn token first, then ranks 1 through 20 in descending probability order [10, 13].

### 2.9 Chat log-probability limit and islice

The `chat_top_logprobs_limit` helper documents:

> "How many of a position's logprob candidates `/v1/chat/completions` returns, in the engine's order (sampled token first): the first `top_logprobs`, none when it is unset, and all of them (`None`) for `top_logprobs=-1` or `logprob_token_ids` (`return_all`). Shared with chat derender so the two cannot drift." [17, chat_top_logprobs_limit docstring]

For `top_logprobs=20` without `logprob_token_ids` and without minus-1, the limit is 20.

The `_get_top_logprobs` function iterates with `itertools.islice(logprobs.items(), chat_top_logprobs_limit(top_logprobs, return_all))` and clamps each log-probability with `max(p[1].logprob, -9999.0)` [19, _get_top_logprobs islice and clamp].

When the dictionary holds 21 entries (drawn rank above 20), `islice` takes the first 20: the drawn token first, then ranks 1 through 19. The rank-20 token, which is the 21st key, is dropped [13, 17, 19, 27, 29].

### 2.10 Content entry log-probability and the missing-token branch

The `_create_chat_logprobs` function has a present-token branch that looks up the sampled token in the dictionary [19]:

The branch looks up `step_token = step_top_logprobs[token_id]` and builds content with `logprob=max(step_token.logprob, -9999.0)` [19, _create_chat_logprobs present-token branch].

Because the sampled token is always inserted first in the dictionary [10, 13], this lookup always succeeds on the normal stock code path, so the missing-token branch is not reached. The content entry's log-probability therefore equals the first top-list entry's log-probability (both are the sampled token's raw log-softmax value) [19]. No minus-9999 sentinel appears in normal operation.

The protocol model class `ChatCompletionLogProb` sets a default `logprob = -9999.0` [18]:

> `class ChatCompletionLogProb(OpenAIBaseModel): token: str logprob: float = -9999.0 bytes: list[int] | None = None` [18, ChatCompletionLogProb and ChatCompletionLogProbsContent classes]

The missing-token branch constructs the content object without an explicit logprob argument, so the default minus-9999.0 would be used if reached [18]. The API router serializes with `generator.model_dump()` without `exclude_defaults` [20]:

> `return JSONResponse( content=generator.model_dump(), headers=metrics_header(metrics_header_format), )` [20, create_chat_completion ChatCompletionResponse JSONResponse model_dump]

This means defaults are serialized. On the normal stock path, however, the real sampled log-probability is written, not the default.

### 2.11 Parasail compatibility and absence of detail

Parasail's documentation states:

> "Parasail supports all parameters that vLLM supports. These parameters control the randomness, diversity, and length of model outputs." [35, Sampling parameters intro]

> "OpenAI-compatible chat completions API for serverless and dedicated model inference." [37, Page opening line]

> "Parasail provides a fully OpenAI-compatible chat completions endpoint. Point your existing OpenAI SDK at Parasail's base URL—no code changes needed beyond the URL and API key." [37, Intro first paragraph]

The OpenRouter endpoint listing for mistral-nemo shows Parasail with provider_name "Parasail", tag "parasail/fp8", status 0, context_length 131072, quantization fp8, and `supported_parameters` including `logprobs` and `top_logprobs` [6]. No `min_p` appears in the supported parameters [6].

A full-text search of the Parasail documentation (311,799 characters) found 18 occurrences of "vllm", zero occurrences of "logprob", zero of "top_logprobs", zero of "logprobs_mode", and zero of "max_logprobs" [36]. The documentation does not state a deployed vLLM version, commit SHA, log-probability mode, or maximum log-probability cap [35, 36, 37].

### 2.12 OpenRouter gateway: not documented

No primary documentation of log-probability value rewriting, sentinel insertion, reordering, or normalization beyond shape was found in the searched portions of the OpenRouter OpenAPI specification [1], create-chat page [3], parameters page [2], overview page [4], or changelog [5]. A search of the changelog for "logprob" returned zero matches [5]. The OpenRouter gateway is closed source, so the absence of documentation does not prove the absence of rewriting, and the report cannot assert either way.

### 2.13 Release tags and version history

The newest stable vLLM release is v0.36.0, published 2026-12-25, with tag SHA `770a0d5eab903ce8c34f7fd24334cb190dabae94` [33, 34]. The prior stable release is v0.35.0, published 2026-12-08, with tag SHA `4cc0dd4cb95e7cbe783e2532778520cfda95b914` [33, 34]. Both tags were inspected at the same source files as main: `max_logprobs` default 20, `logprobs_mode` default `raw_logprobs`, the fast-path concatenation of sampled column zero plus `torch.topk`, the dictionary deduplication comment, the engine width of `num_logprobs + 1`, and the `chat_top_logprobs_limit` docstring specifying sampled-first with `islice` [21, 22]. No behavior change was found in the audited code path between main, v0.36.0, and v0.35.0.

The older tag v0.9.2 (published 2025-07-07 [33]) predates the log-probability modes introduced in PR 21398 and uses a different sampler architecture, but the sampled-first convention is already present [23]:

```text
        # NOTE(woosuk): Use the original logits (before any penalties or
        # temperature scaling) for the top-k logprobs.
```
[23, Sampler.forward NOTE on original logits]

> "Concatenate together with the topk. indices = torch.cat((token_ids, topk_indices), dim=1)" [23, Sampler.gather_logprobs concatenation of sampled then topk]

The v0.9.2 chat filter uses `enumerate(logprobs.items())` with `if top_logprobs and i < top_logprobs` to keep the first k entries [24, OpenAIServingChat._get_top_logprobs first-k enumerate filter]. The sampled-first, first-k architecture therefore predates the mode system.

### 2.14 History: merged and open pull requests and issues

**PR 21398** (by houseroad, merged 2025-07-23) introduced four log-probability modes (`raw_logprobs`, `processed_logprobs`, `raw_logits`, `processed_logits`) via model configuration [25]:

> "So we can specify logprobs mode to log different content in the logprobs in the response." [25, Body, Purpose paragraph]

The PR description documents the four modes and does not describe any change to candidate ordering or chat serialization. Under the fixed protocol settings, `raw_logprobs` and `processed_logprobs` yield the same values at the first position because temperature 1.0 and top_p 1.0 are identity operations [8, 16, 25].

**PR 59518** (by yinli-systems, merged 2026-10-15) explicitly documents the engine's per-position layout [29]:

> "The engine's per-position logprobs hold the sampled token first and then ranks `1..k`, so `k` distinct entries when the sampled token is in the top `k` and `k + 1` when it is not. `/v1/chat/completions` keeps the first `k` and `/v1/completions` the first `k + 1` (the OpenAI completions convention)." [29, Body, Purpose first paragraph]

This merged PR corroborates the sampled-first convention and the chat first-k cut.

**Issue 72314** (by xinxuxin, opened 2026-12-07, open as retrieved) reports the behavior as a bug against the OpenAI "most likely" wording [27]:

> "For each output position the engine's logprobs entry holds the sampled token first, then ranks 1..k (`append_logprobs_for_next_position` in `vllm/logprobs.py`)." [27, Body, Describe the bug first paragraph]

> "`/v1/chat/completions` (`_get_top_logprobs`, via `chat_top_logprobs_limit`) and `/v1/responses` (`_topk_logprobs`) keep the first k entries in that order, so they return `[sampled, rank 1, ..., rank k-1]`: the real k-th most likely token is dropped and a token that is not among the k most likely is listed." [27, Body, Describe the bug second paragraph]

**PR 76815** (by ayush-bothra, opened 2026-12-22, open with `merged_at` null as retrieved) proposes a rank filter `iter_chat_top_logprobs` that would keep only entries with `rank <= limit` [28]:

> "Both returned `[sampled, rank 1, ..., rank k-1]`, dropping the true `k`-th most likely token and listing a token outside the top `k`." [28, Body, Motivation Previously section]

> "With `top_logprobs=1`, every non-argmax sample reported the sampled token as the most likely token." [28, Body, Motivation Previously section]

This PR is not merged as retrieved, so it does not affect the current stock behavior.

**PR 77576** (by Baiiiiiiiiii, opened 2026-12-24, open as retrieved) is the Rust-frontend counterpart of PR 76815 [31]:

> "With `top_logprobs = k`, the engine returns, per position, the sampled token first and then ranks 1 to k." [31, Body, Motivation first sentence]

Also not merged as retrieved.

**Issue 58680** (by bluemelov1, opened 2026-09-25, open as retrieved) reports a Rust-frontend-specific bug where the sampled token is repeated without deduplication [30]:

> "The sampled token's entry seems to be prepended to the engine's top-k list without de-duplication. The list therefore holds k-1 distinct alternatives, and the sampled token is counted twice." [30, Body, bug item 1]

This is a Rust frontend variant (`VLLM_USE_RUST_FRONTEND=1`), not the Python dictionary path that deduplicates by insertion [13, 30].

**PR 36746** (by mvanhorn, opened 2026-03-11, open and stale as retrieved) claims that `compute_topk_logprobs` duplicates the sampled token in the API response [32]:

> "The sampled token is prepended, then `topk` tokens are appended without checking for overlap." [32, Body, Root Cause paragraph]

This claim conflicts with the Python dictionary deduplication comment in `logprobs.py` on main [13], the merged PR 59518 which documents and tests deduplication [29], and issue 58680 which attributes repetition to the Rust frontend [30]. PR 36746 appears to be stale and does not describe the current main Python behavior.

**Issue 9453** (by DIYer22, opened 2024-10-17, closed 2025-06-25) is a historical complaint that log-probability values were affected by sampling parameters [26]:

> "I would like vLLM's logprob to be consistent with OpenAI's behavior because logprob should reflect the ideal probability of a token being sampled, independent of the sampling parameters." [26, Body, bug description opening paragraph]

This issue was closed before the log-probability modes PR 21398 was merged [25, 26] and is historical motivation. Under the fixed protocol settings, this concern does not apply because raw_logprobs at temperature 1.0 with no top-k or min-p filtering gives the full-vocabulary softmax distribution [8, 16].

---

## 3. Response shape and request path

The response path for the first generated position follows this structure:

The top-level response object is `ChatResult`, containing an array `choices`. The first entry of the choices array has a `logprobs` object. That object has a `content` array. The first content entry is a `ChatCompletionLogProbsContent` object with fields `token` (the sampled token string), `logprob` (the sampled token's log-probability), `bytes` (the UTF-8 byte list), and `top_logprobs` (the list of candidate entries) [1, 18, 19]. Each `top_logprobs` entry has `token`, `logprob`, and `bytes` [1, 18].

The content entry's `logprob` equals the log-probability of the first entry of `top_logprobs` because both are the sampled token's value [19]. The content entry should not be added separately when summing the list, as that would double-count the drawn token's probability.

The OpenRouter schema requires `token`, `logprob`, and `bytes` on both the content entry and the top-list entries [1]. Stock vLLM builds the same fields [18, 19].

The top-level `provider` field is present in the OpenRouter overview example but absent from the `ChatResult` schema [1, 4]. At pilot time, the actual presence and value of this field should be verified.

The default minus-9999.0 log-probability is serialized only if the missing-token branch is reached, which does not occur on the normal stock code path [18, 19, 20]. No minus-9999 sentinel appears in the top-list entries under normal operation.

---

## 4. Request-to-engine-to-dictionary-to-chat trace

The following numbered steps trace how the request `top_logprobs=20` produces the returned list.

1. **Request parsing.** `ChatCompletionRequest` receives `logprobs=true` and `top_logprobs=20`. The prevalidator converts null to 0. The `to_sampling_params` method sets `SamplingParams.logprobs = 20` (not 19) because the mapping is `logprobs = self.top_logprobs` [18].

2. **Validation.** `SamplingParams._validate_logprobs` checks `num_logprobs <= max_logprobs`. Under the default `max_logprobs=20`, the value 20 passes; a cap below 20 would raise an error [15, 16].

3. **State initialization.** The sampler state copies `SamplingParams.logprobs` (20) into `num_logprobs` unchanged [12]. The maximum over all concurrent requests, `max_num_logprobs`, governs the sampler's tensor allocation [12].

4. **Raw log-probability mode.** Under the default `logprobs_mode="raw_logprobs"`, the sampler uses the raw logits (before any logit processors) [11, 16]. With the fixed protocol settings, the raw and processed distributions coincide at the first position [8, 16].

5. **Candidate construction.** `compute_topk_scores` fast path: column zero is `sampled_token_ids.unsqueeze(-1)` (the drawn token); columns 1 through 20 are `_topk_token_ids(logits, 20)` returning the 20 largest-logit token IDs sorted descending [10]. The concatenation produces 21 columns. `compute_token_logprobs` computes the full-vocabulary natural-log softmax and gathers values at these 21 IDs, with no top-k renormalization [10].

6. **Engine row cut.** `_append_rows` sets `width = num_logprobs + 1 = 21` and slices the tensor to 21 columns [14].

7. **Dictionary construction.** `append_logprobs_for_next_position` iterates the sampled token (rank of the drawn token) first, then ranks 1 through 20 in descending probability order. Python dictionary insertion preserves order; a duplicate key (when the drawn token is among the top 20) keeps the first entry [13]. The dictionary therefore holds 20 distinct keys when the drawn rank is at most 20, or 21 distinct keys when the drawn rank exceeds 20.

8. **Chat list cut.** `_get_top_logprobs` calls `itertools.islice(logprobs.items(), chat_top_logprobs_limit(20, False))`, which takes the first 20 entries [17, 19]. Each entry's log-probability is clamped with `max(logprob, -9999.0)` [19].

9. **Content construction.** `_create_chat_logprobs` looks up `step_top_logprobs[token_id]` (the drawn token) in the dictionary, which always succeeds because the drawn token was inserted first [19]. The content `logprob` is the same value as the first top-list entry.

10. **Serialization.** `model_dump()` serializes all fields including defaults [20]. The response JSON contains the `content` array with the content entry and the `top_logprobs` list.

---

## 5. Rank cases and arithmetic

### Definitions

Let p-1 >= p-2 >= ... >= p-V be the full-vocabulary post-softmax probabilities at the first generated position under raw log-probability mode with temperature 1.0. The drawn token s has rank r and probability p-s. Define:

- S-19 = sum of p-i for i = 1 to 19 (mass of the 19 most likely tokens)
- S-20 = S-19 + p-20 (mass of the 20 most likely tokens)
- T-20 = 1 minus S-20 (true tail beyond the top 20)
- T-19 = 1 minus S-19 = T-20 + p-20
- L = sum of exp(logprob) over the 20 returned list entries
- T = 1 minus L (unlisted mass from the returned list)

### Case 1: drawn rank at most 19

The drawn token is among the top 19. The dictionary holds 20 entries after deduplication: the drawn token first (which is also among ranks 1 through 19), then the remaining ranks up to 20. The islice returns all 20, which are the pure top 20 tokens, reordered with the drawn token first [13, 17, 19].

L = S-20. T = T-20. The unlisted tail is exact.

### Case 2: drawn rank equals 20

The drawn token is the 20th most likely token. The dictionary inserts the drawn token first (rank 20), then ranks 1 through 19, then rank 20 again (duplicate, ignored). The dictionary holds 20 distinct keys. The islice returns all 20, which are the pure top 20 tokens [13, 19].

L = S-20. T = T-20. The unlisted tail is exact. The excess p-20 minus p-s is zero.

This case looks identical to the drawn-rank-above-20 case from the list alone: both produce 20 entries with the drawn token first. A consumer cannot distinguish rank 20 from rank above 20 without a full-candidate probe (requesting `top_logprobs=-1` or `logprob_token_ids` to see all candidates).

### Case 3: drawn rank above 20

The drawn token has rank r > 20 and probability p-s < p-20. The dictionary holds 21 distinct keys: the drawn token first, then ranks 1 through 20 [10, 13]. The islice takes the first 20: [s, rank-1, rank-2, ..., rank-19]. The rank-20 token is the 21st key and is dropped [13, 17, 19, 27, 29].

The returned list is a mixed set, not the pure top 20. It contains the drawn token plus ranks 1 through 19.

L = p-s + S-19 = S-20 + p-s minus p-20 = S-20 minus (p-20 minus p-s)

T = 1 minus L = T-20 + (p-20 minus p-s)

Because p-s <= p-20, the excess (p-20 minus p-s) is non-negative. Therefore T-20 <= T <= T-19.

The unlisted tail T is an upper bound on the true top-20 tail T-20. It includes the displaced rank-20 probability and excludes the drawn token's probability from the true tail.

### Alternative: OpenAI-style pure top 20 with content sentinel

If the serving implementation returned a pure top-20 list in the top entries and assigned minus-9999.0 to the content log-probability when the drawn token falls outside the top 20 (as OpenAI's specification describes [7]), then L = S-20 and T = T-20 in all cases. Stock vLLM chat serving does not follow this pattern [10, 13, 19].

### Alternative: top 20 plus drawn as extra entry

A hypothetical implementation returning the top 20 plus the drawn token as a 21st entry would give L = S-20 + p-s and T = T-20 minus p-s. Stock vLLM chat serving does not produce this pattern because the islice caps at 20 [17, 19].

### Worked examples

**Example A (pass).** S-19 = 0.988, p-20 = 0.008, p-s = 0.003.
S-20 = 0.988 + 0.008 = 0.996. T-20 = 0.004.
L = 0.003 + 0.988 = 0.991. T = 1 minus 0.991 = 0.009.
Excess = 0.008 minus 0.003 = 0.005. Check: T = 0.004 + 0.005 = 0.009.
T <= 0.01 so the audit passes. T-20 = 0.004 <= 0.01, so this is a correct accept.

**Example B (false rejection).** S-19 = 0.982, p-20 = 0.012, p-s = 0.004.
S-20 = 0.982 + 0.012 = 0.994. T-20 = 0.006.
L = 0.004 + 0.982 = 0.986. T = 1 minus 0.986 = 0.014.
Excess = 0.012 minus 0.004 = 0.008. Check: T = 0.006 + 0.008 = 0.014.
T = 0.014 > 0.01 so the audit fails, even though T-20 = 0.006 <= 0.01. This is a false rejection: the true top-20 tail is within threshold but the logged tail exceeds it because of the displaced rank-20 probability.

**Example C (rank inside top 20).** S-20 = 0.992. L = 0.992. T = 0.008 = T-20. No excess. The audit passes.

---

## 6. Audit consequences for the given protocol

The given protocol (BoolQ validation rows, gold split, seed `boolq-offlabel-30`, 15 items per gold class, N = 30, first-position class probabilities, tail threshold 0.01, null never zero, usable item both calls pass) uses the first-position log-probability list to compute listed mass L, tail T = 1 minus L, Yes-class mass y, No-class mass n, and residual r = 1 minus y minus n.

### Conservative accept

When the logged T is at most 0.01, the true top-20 tail T-20 is at most T, so T-20 is at most 0.01. The threshold is conservative: passing the audit on the logged list implies passing on the true top-20 tail [10, 13, 19].

### False rejection

When the true T-20 is at most 0.01 but T exceeds 0.01 (as in example B), the call fails the audit even though the true tail is within threshold. The failing call's residual is marked null (never zero) with the reason reported, and its readable class masses y and n still enter the Yes/No frequency comparison (given protocol).

### Accepted residual interpretation

For audit-pass calls, the accepted residual r = O + T, where O = L minus y minus n is the visible listed off-label mass and T is the unlisted tail. The unlisted tail T includes any unlisted declared-class probability (Yes or No token variants ranked below 20 or at exactly rank 20 when displaced). Let U-cls denote the unlisted declared-class mass. Then U-cls <= T <= 0.01 on pass calls.

The true full-vocabulary off-label mass is O + (T minus U-cls) = r minus U-cls. The accepted residual r therefore overstates the realized off-label mass by U-cls, bounded by T which is at most 0.01 per pass call.

### Invalid-token accounting

Realized invalid tokens (first sampled tokens not in either declared class) on audit-pass calls count against the sum of r over audit-pass calls (given protocol). Realized invalid tokens on audit-failing calls are reported separately and are not compared with accepted residual (given protocol).

### Do not double-count the content entry

The first content entry's log-probability equals the log-probability of the first entry in the `top_logprobs` list on the stock code path [19]. Summing exp(logprob) over the `top_logprobs` list already includes the drawn token. Adding the content entry's exp(logprob) separately would double-count p-s, inflating L and understating T. The sum should run over the `top_logprobs` entries only.

---

## 7. Vendor gaps

### OpenRouter

OpenRouter normalizes the response shape to the OpenAI Chat API [4] and requires `token`, `logprob`, and `bytes` on log-probability entries [1]. The range for `top_logprobs` is 0 to 20 [1, 2, 3]. No primary documentation of sentinel insertion, value rewriting, reordering, or log-probability normalization beyond shape was found in the listed searches [1, 2, 3, 4, 5]. The changelog grep for "logprob" returned zero matches [5]. The `ChatResult` schema lacks a top-level `provider` property while the overview example includes one [1, 4]. The gateway is closed source, so the absence of documentation does not prove the absence of rewriting.

### Parasail

Parasail advertises OpenAI compatibility and vLLM-style support [35, 37]. The endpoint listing shows both `logprobs` and `top_logprobs` as supported parameters [6]. The documentation states "Parasail supports all parameters that vLLM supports" [35], and the dedicated deployment table lists the engine default as VLLM [36]. The documentation lacks a deployed vLLM version or commit SHA, a log-probability mode setting, a maximum log-probability cap, a frontend specification (Python or Rust), and log-probability semantics [35, 36, 37]. Counts from the full documentation text: "vllm" 18 occurrences, "logprob" zero, "top_logprobs" zero, "logprobs_mode" zero, "max_logprobs" zero [36].

### Conditional runtime branches

The stock vLLM Python chat serving analysis applies to Parasail only if the deployment runs stock Python serving with default `raw_logprobs` mode, `max_logprobs` at or above 20, and no Rust frontend or gateway rewrite. The following conditions would change the behavior:

- **Merged rank filter (PRs 76815, 77576).** If a rank-filter equivalent lands and is deployed, the chat list becomes the pure top-k by rank, so drawn rank above 20 gives ranks 1 through 20; L = S-20; T = T-20 [28, 31].
- **Rust frontend.** The Rust frontend prepends the sampled token without deduplication, producing k minus 1 distinct alternatives and a repeated sampled entry [30].
- **Other modes or filters.** Processed log-probability mode with actual top-k or min-p filtering, or logit modes, would change exp(logprob) away from the full-vocabulary probability [8, 16].
- **Cap below 20.** A `max_logprobs` cap below 20 would reject the request at validation time [15, 16].
- **Gateway rewrite.** An undocumented OpenRouter gateway rewrite could reorder, sentinel, or normalize the list [1, 4, 5].

---

## 8. History and contradictions

The newest stable vLLM release is v0.36.0 (2026-12-25, SHA `770a0d5eab903ce8c34f7fd24334cb190dabae94`) [33, 34]. The prior stable release is v0.35.0 (2026-12-08, SHA `4cc0dd4cb95e7cbe783e2532778520cfda95b914`) [33, 34]. Both tags and the current main branch share the same log-probability mechanics in the audited path: sampled at column zero, dictionary deduplication, engine width k + 1, chat first-k islice [21, 22]. The older v0.9.2 (2025-07-07) has a different sampler architecture but the same sampled-first concatenation and first-k chat filter [23, 24, 33].

### Key contradictions

1. **OpenAI "most likely" wording versus stock vLLM behavior.** OpenAI's specification says the top list holds the "most likely tokens" [7]. Stock vLLM inserts the drawn token regardless of rank [10, 13, 27]. Issue 72314 reports this as a bug [27].

2. **PR 36746 duplication claim versus Python deduplication.** PR 36746 claims the sampled token is duplicated in the API response [32]. The main Python code's dictionary deduplication comment contradicts this [13], as do PR 59518 [29] and issue 58680 which attributes duplication to the Rust frontend [30].

3. **PR 76815 and 77576 (open, unmerged) versus current stock behavior.** These PRs propose a rank filter that would change the returned list to pure top-k [28, 31]. As retrieved, they are open and not merged, so they do not affect the current stock code. If merged and deployed, the formulas in section 5 change.

4. **Issue 58680 (Rust duplicate) versus Python dedup.** The Rust frontend repeats the sampled token [30], but the Python dictionary path deduplicates [13]. The runtime frontend determines which behavior occurs.

5. **Issue 9453 (historical).** The complaint about sampling-parameter-affected log-probabilities [26] predates the mode system [25] and does not apply under the fixed protocol settings.

---

## 9. Confidence, limits, and what would change the conclusion

**High confidence** applies to the stock vLLM Python chat code analysis on main and tags v0.35.0 and v0.36.0: the sampled-first insertion, dictionary deduplication, engine width k + 1, chat first-k islice, and the resulting rank-case arithmetic [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22]. The arithmetic is conditional on exp(logprob) equaling the full-vocabulary raw probability, which holds at the fixed settings [8, 16].

**Conditional medium confidence** applies to the actual Parasail runtime, which is inferred from "supports all parameters that vLLM supports" [35] and the vLLM engine default [36] but lacks documentation of the deployed version, mode, cap, or frontend [35, 36, 37].

**Undocumented** is the OpenRouter gateway behavior regarding log-probability values, ordering, and sentinel insertion [1, 2, 3, 4, 5].

### What would flip the conclusion

- **Rank filter deployed.** If PRs 76815 or 77576 (or equivalent) are merged and deployed at Parasail, the chat list becomes pure top-k by rank. L = S-20 and T = T-20 in all cases [28, 31].
- **Rust frontend.** If Parasail uses the Rust frontend, the sampled token is repeated without deduplication, giving k minus 1 distinct alternatives [30].
- **Non-default modes or filters.** Processed mode with actual top-k or min-p filtering changes the log-probability semantics [8, 16].
- **Cap below 20.** A `max_logprobs` setting below 20 would reject the request [15, 16].
- **Gateway rewrite.** An OpenRouter gateway that rewrites, reorders, or inserts a sentinel would change the list composition.

### Limits

- Four rendered documentation pages were read through about the first 50,000 characters of larger totals [2, 3, 4, 5]. The OpenAPI JSON [1], raw code files [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20], OpenAI Markdown [7], and Parasail full text [36] were read in their entirety. The changelog was first truncated then searched fully by regex for "logprob" with zero matches [5].
- No live response was obtained. All claims are from source text and documentation.
- Quote presence in a fetched page is a text occurrence check, not semantic verification.

---

## 10. Closest prior work and bug reports

The following GitHub issues and pull requests discuss the same behavior. No documentation from OpenRouter or Parasail addressing sampled-token displacement or list composition was found in the listed searches.

| Reference | Status | Relevance |
|-----------|--------|-----------|
| Issue 72314 [27] | Open | Reports sampled-first displacement as a bug |
| PR 76815 [28] | Open, unmerged | Proposes rank filter fix for Python |
| PR 77576 [31] | Open, unmerged | Proposes rank filter fix for Rust |
| PR 59518 [29] | Merged | Documents sampled-first, first-k convention |
| PR 21398 [25] | Merged | Introduces log-probability modes; description does not mention reorder |
| Issue 9453 [26] | Closed | Historical complaint, pre-mode system |
| Issue 58680 [30] | Open | Rust frontend duplicate bug |
| PR 36746 [32] | Open, stale | Conflicting duplication claim |

This report is a source audit, not an experimental result. It confirms the code-level mechanics and derives the list-composition arithmetic; it does not replace pilot verification of the actual runtime.

---

## 11. Open checks

### Check 1: pilot entry count, order, content equality, sentinel, and provider

On the first four pilot pairs (eight calls), inspect the first generated position of every readable response. Verify: (a) the `top_logprobs` list contains exactly 20 entries (expected for stock vLLM with vocabulary larger than 20); (b) the first entry of the top candidates list is the sampled first token; (c) the first content entry's log-probability equals the first top-list entry's log-probability, and both equal the natural-log probability (exp gives a value between 0 and 1); (d) no minus-9999 or minus-9999.0 sentinel appears in any `logprob` field; (e) the top-level `provider` field is present and reads "Parasail"; (f) the `bytes` field is present (and possibly null) on every entry. Compare the first and last listed logprobs to recognize the pattern where the drawn token ranks outside the top 19 (first entry's logprob lower than the second entry's logprob).

### Check 2: Parasail deployed version, mode, cap, frontend, and full-candidate probe

Determine what vLLM release or commit SHA, `logprobs_mode`, `max_logprobs` cap, and chat frontend (Python or Rust) Parasail's `parasail/fp8` endpoint actually runs. Confirm that `top_logprobs=20` succeeds. If the cap is below 20, the request fails at validation. A full-candidate diagnostic outside the fixed protocol (requesting `top_logprobs=-1` or `logprob_token_ids` if accepted) would expose the sampled-first ordering plus the rank-20 entry, distinguishing drawn rank 20 from drawn rank above 20 and confirming displacement.

### Check 3: OpenRouter gateway rewrite and sentinel

Determine whether the OpenRouter gateway rewrites log-probability values, reorders the list, inserts a minus-9999 sentinel, or normalizes beyond shape. The gateway is closed source and undocumented on this point [1, 3, 4, 5]. Compare a controllable reference provider response or use pilot checks (content/top item zero equality, no sentinel, list count of 20) to detect any rewrite. If the gateway rewrites, the branch formulas in section 5 change.
