# What the returned list of word scores covers

## Summary

This documentation and source-code audit answers what the returned first-position probability list holds when the model's drawn token (a word piece the model can produce) falls outside the twenty most likely candidates, and what summing that list measures, for a fixed chat-completions request sending top_logprobs=20 to mistralai/mistral-nemo on Parasail through OpenRouter.

In standard vLLM Python chat serving on main and released tags v0.36.0 and v0.35.0, the request maps top_logprobs=20 to an internal candidate count of 20 (not 19) [18, 12]. The sampler builds 21 candidates: the drawn token in column 0 plus the 20 most likely tokens from torch.topk [10]. A Python dictionary inserts the drawn token first, then ranks 1 through 20; duplicate keys are silently ignored, preserving insertion order [13]. The chat helper takes the first 20 dictionary entries by itertools.islice [17, 19]. When the drawn token's rank r exceeds 20, the dictionary holds 21 distinct keys, and islice drops the 21st, which is the twentieth most likely token [13, 17, 19]. The returned list therefore holds {drawn token, rank 1, rank 2, ..., rank 19}, not the pure top twenty.

Summing exp(logprob) over these 20 entries gives L = p_s + S_19, where p_s is the drawn token's probability and S_19 is the sum of the 19 most likely tokens. This equals S_20 minus (p_20 minus p_s), where S_20 is the true top-twenty probability total and p_20 is the twentieth token's probability. The unlisted tail T = 1 minus L equals T_20 plus (p_20 minus p_s), where T_20 is the true tail beyond the top twenty [10, 13, 19]. Because p_s is at most p_20, the returned tail T is an upper bound on T_20.

For the audit protocol, logged T at most 0.01 implies T_20 at most 0.01, so the threshold is conservative: passing implies the true tail is below the cutoff. False rejection can occur when T_20 is at most 0.01 but T exceeds 0.01 because of the displacement excess p_20 minus p_s. When the drawn token is inside the top 19, no displacement occurs and L = S_20, T = T_20 exactly.

The OpenAI reference specification defines a different contract in which the list holds the most likely tokens and the content log probability is set to minus 9999.0 when the drawn token is outside the top 20 [7]. Standard vLLM does not follow this sentinel rule; it inserts the drawn token first and returns its true log probability [10, 19]. OpenRouter documents schema normalization but not value rewriting or sentinel injection [1, 4]; the gateway is closed source and no primary documentation was found on this point [1, 3, 5].

Parasail advertises vLLM compatibility and lists logprobs and top_logprobs as supported [6, 35, 37], but documents no deployed vLLM version, logprobs mode, or maximum logprobs cap [35, 36]. The analysis is therefore conditional on Parasail running standard vLLM Python chat defaults. An open PR (number 76815, retrieved as unmerged) proposes a rank filter that would make the list always hold the pure top-k, eliminating the displacement [28]. If merged and deployed, L = S_20 and T = T_20 for all ranks. Pilot checks should verify 20 entries, sampled-first placement, content-to-top equality, no sentinel, and the provider field.

## Research Findings

## Direct answer

When a request sends `top_logprobs=20` through the fixed protocol and the first drawn token falls outside the twenty most likely candidates, the returned probability list holds a mixed set of twenty entries, not the pure top twenty [10, 13, 17, 19]. Under stock vLLM Python chat serving, those twenty entries are the drawn (sampled) token at its true rank, followed by the nineteen most likely tokens in descending probability order [10, 13]. The twentieth most likely token is absent from the list [17, 19]. The sum of the listed probabilities is therefore `L = p_s + S_19 = S_20 - (p_20 - p_s)`, which is strictly below the true top-twenty sum `S_20`, and the unlisted tail `T = 1 - L = T_20 + (p_20 - p_s)` is at least the true top-twenty tail `T_20` [10, 13, 19].

The rest of this answer traces the claim through the request-to-engine mapping, the sampler, the dictionary construction, the chat serialization, the response schema, the rank-case arithmetic and its audit consequences, the version history, and the runtime gaps at Parasail and OpenRouter. Every factual statement cites sources by index; the full source list is in `sources.json`.

### Response schema and field paths

The OpenRouter OpenAPI specification defines `ChatTokenLogprob` with required fields `token`, `logprob`, `bytes`, and `top_logprobs`, where each `top_logprobs` array item requires `token`, `logprob`, and `bytes` [1]. The first generated position is the first entry of the `choices` array, then its `logprobs.content` first entry, whose own `token` and `logprob` describe the sampled token, and whose `top_logprobs` array holds the candidate list [1]. OpenRouter documents `top_logprobs` as an integer from 0 to 20 specifying the number of most likely tokens to return, and requires `logprobs=true` [2, 3]. OpenRouter states that it normalizes the response schema across models and providers to comply with the OpenAI Chat API [4]. This normalization is described as shape normalization; no value rewriting or sentinel injection is documented [1, 4].

The OpenAI reference, which is the parent specification that OpenRouter's schema tracks, describes a different contract for content log probabilities. OpenAI says each content `logprob` is the log probability of the token "if it is within the top 20 most likely tokens" and otherwise uses the value `-9999.0` to signify that the token is very unlikely [7]. OpenAI says the `top_logprobs` list holds "the most likely tokens" and that the number of entries returned can be fewer than requested [7]. Stock vLLM does not follow the OpenAI sentinel rule on the normal code path, as explained below [19].

The `ChatResult` schema in the OpenRouter OpenAPI specification has no top-level `provider` property, but the overview sample response includes a top-level `"provider": "OpenAI"` field, and batch schema descriptions refer to the sync-response provider field [1, 4]. This creates an ambiguity that a pilot check must resolve for Parasail responses.

### Request mapping: top_logprobs=20 to SamplingParams.logprobs=20

The vLLM chat completion protocol parses `top_logprobs` as a nullable integer with a pre-validator that maps `null` to 0, and a check requiring `logprobs=true` when `top_logprobs` is positive or -1 [18]. The method `to_sampling_params` sets `SamplingParams.logprobs = self.top_logprobs` when `logprobs` is true and no custom `logprob_token_ids` are provided [18]. So `top_logprobs=20` in the request becomes `SamplingParams.logprobs=20`, not 19 [18].

The default chat sampling parameters are `repetition_penalty=1.0`, `presence_penalty=0.0`, `frequency_penalty=0.0`, `temperature=1.0`, `top_p=1.0`, `top_k=0`, `min_p=0.0` [18]. The fixed protocol sends `temperature=1.0` and `top_p=1.0` explicitly and omits all other sampling fields, so the engine sees `top_k=0` (meaning all tokens considered), `min_p=0.0` (disabled), and no penalty terms [9, 18]. Under these settings, no sampling filter modifies the logit distribution before the first generated position [9, 15].

The engine configuration defaults `max_logprobs` to 20 and `logprobs_mode` to `raw_logprobs` [16, 8]. Validation rejects `num_logprobs > max_logprobs` strictly, so 20 passes under the default cap of 20 [15, 16]. A deployment with a cap below 20 would reject the request at validation [15, 16]. The `raw_logprobs` mode returns log probabilities computed from the raw logits before any logit processors such as temperature scaling or top-k/top-p filtering [8, 16]. Because the fixed protocol sends temperature 1.0, top_p 1.0, top_k 0, and min_p 0.0, the raw and processed distributions coincide at the first position, and `exp(logprob)` equals the full-vocabulary post-softmax probability [8, 11, 16].

The request state copies `sampling_params.logprobs` directly into `num_logprobs`: `None` becomes a sentinel for no logprobs, -1 becomes `vocab_size`, and a positive value stays as given [12]. The sampler reads `max_num_logprobs` over all active requests and calls `compute_topk_scores` with `num_logprobs` and the sampled token tensor [11, 12].

### Sampler candidate construction: 1 + 20 = 21 columns

In the fast path (no custom `logprob_token_ids`), the sampler builds the candidate tensor as follows [10]:

1. Column 0 is always the sampled token. The Triton kernel `_fill_logprob_token_ids_kernel` writes the sampled token id at column 0 with its valid-mask set to 1 [10].
2. If `num_logprobs > 0`, the function `_topk_token_ids` calls `torch.topk(logits, num_logprobs)` to find the `num_logprobs` largest logit values, returned largest first [10]. The resulting indices are concatenated after column 0, producing `1 + num_logprobs` columns [10].
3. For `num_logprobs=20`, this gives 21 columns: the sampled token, then the 20 most likely tokens in descending logit order [10].

The function `compute_token_logprobs` computes the full-vocabulary log-softmax and gathers it at those 21 token ids, so each reported log probability is the natural log of the full-vocabulary softmax probability at that token [10]. No top-k renormalization is applied [10].

### Engine width and dictionary construction

The engine function `_append_rows` cuts each row to width `num_logprobs + 1` for a normal (non -1) request, giving 21 columns for `top_logprobs=20` [14]. Its docstring says the rows are cut to the requested width with sampled ranks [14].

The function `append_logprobs_for_next_position` in `vllm/logprobs.py` builds a Python dictionary by iterating over the sampled token first, then ranks 1 through `num_logprobs` (1 through 20) [13]. The code comment states that no special case is needed for the sampled token being in the topk, because inserting duplicated data into a dictionary twice is the same as doing it once [13]. Because Python dictionaries preserve insertion order and silently ignore a second insertion of the same key, the sampled token keeps its first position and any later duplicate from the top-k is dropped [13].

This means:

- If the sampled token is among the top 20 (rank r where 1 <= r <= 20), the dictionary has 20 distinct keys: the sampled token first, then the remaining 19 of the top 20 in rank order [13].
- If the sampled token is outside the top 20 (rank r > 20), there is no overlap between the sampled token and the top-20 set, so the dictionary has 21 distinct keys: the sampled token first, then ranks 1 through 20 [10, 13, 14].

### Chat serialization: islice to 20

The function `chat_top_logprobs_limit` returns the number of candidates to keep. Its docstring states: "How many of a position's logprob candidates `/v1/chat/completions` returns, in the engine's order (sampled token first): the first `top_logprobs`, none when it is unset, and all of them (`None`) for `top_logprobs=-1` or `logprob_token_ids` (`return_all`)" [17]. For `top_logprobs=20` without `logprob_token_ids`, the limit is 20 [17, 18].

The function `_get_top_logprobs` applies `itertools.islice(logprobs.items(), chat_top_logprobs_limit(...))` to take the first 20 dictionary entries, clamping each log probability with `max(p.logprob, -9999.0)` [19]. When the dictionary has 21 entries (rank r > 20), the islice takes the first 20: the sampled token and ranks 1 through 19, dropping rank 20 as the 21st entry [17, 19].

The function `_create_chat_logprobs` has a "present" branch that fires when the sampled token id exists as a key in the per-position dictionary [19]. It reads `step_token = step_top_logprobs[token_id]` and sets the content-level `logprob` to `max(step_token.logprob, -9999.0)` [19]. Because the sampler always inserts the sampled token as the first dictionary key, this branch is the normal stock path [10, 13, 19]. The content-level `logprob` therefore equals the first entry in the `top_logprobs` list (both are the sampled token's log probability) [19]. No -9999.0 sentinel appears on this normal path because the sampled token is always present [19].

A separate "missing" branch constructs the content token and bytes without supplying a `logprob` argument [19]. The protocol class `ChatCompletionLogProb` defaults `logprob` to -9999.0 [18]. The API router serializes with `generator.model_dump()` without `exclude_defaults`, so this default would be serialized as -9999.0 if the missing branch were reached [20]. It is not reached on the normal stock path [10, 13, 19].

A caller summing the returned list must not add the content entry's log probability separately to the sum of `top_logprobs` entries. On the stock path, the content entry's log probability equals the first `top_logprobs` entry's log probability (both are the sampled token's log probability), so adding it would double-count the drawn token's mass [19].

### Rank-case composition and the meaning of the sum

Define `p_1 >= p_2 >= ... >= p_V` as the full-vocabulary post-softmax probabilities at the first generated position under the fixed settings. Let the drawn token `s` have rank `r` and probability `p_s`. Let `S_k = sum_{i=1}^{k} p_i` be the top-k cumulative mass, so `S_20` is the true top-twenty mass and `T_20 = 1 - S_20` is the true tail beyond the top twenty. Let `L` be the sum of `exp(logprob)` over all entries in the returned `top_logprobs` list, and `T = 1 - L` be the unlisted mass.

**Case r <= 19** (drawn token is among the top 19). The dictionary has 20 distinct keys: the sampled token and the rest of the top 20. The islice takes all 20. The returned list is the pure top-twenty set, reordered so the sampled token is first and the remaining 19 are in descending probability. `L = S_20` and `T = T_20` exactly [13, 17, 19].

**Case r = 20** (drawn token is the twentieth most likely). The sampled token is rank 20; when inserted first, it duplicates the rank-20 entry in the top-k, so the dictionary still has 20 distinct keys (sampled first, then ranks 1 through 19, with rank 20 already accounted for by the sampled key). The returned list is the pure top-twenty set. `L = S_20` and `T = T_20`. The excess `p_20 - p_s = 0` [13, 19]. From the response alone, this case looks identical to the r > 20 case and cannot be distinguished without a full-candidate probe.

**Case r > 20** (drawn token is outside the top 20). The dictionary has 21 distinct keys. The islice takes 20: the sampled token `s` and ranks 1 through 19. Rank 20 is the 21st key and is dropped [13, 17, 19].

The returned list holds `{s, rank 1, rank 2, ..., rank 19}`, not the pure top twenty.

```
L = p_s + S_19
  = p_s + (S_20 - p_20)
  = S_20 + p_s - p_20
  = S_20 - (p_20 - p_s)
```

Because rank r > 20 implies `p_s <= p_20`, the difference `p_20 - p_s >= 0`. Therefore `L <= S_20`: the returned-list sum undercounts the true top-twenty mass by exactly `p_20 - p_s`.

```
T = 1 - L
  = 1 - S_20 + p_20 - p_s
  = T_20 + (p_20 - p_s)
```

So `T >= T_20`: the returned unlisted tail is an upper bound on the true top-twenty tail, inflated by the displaced rank-20 probability minus the drawn token's probability. The tail `T` includes `p_20` (the displaced token's mass) and excludes `p_s` (which now sits in the listed set), so `T` counts rank 20 as unlisted and the drawn token as listed. The bound is `T_20 <= T <= T_20 + p_20 <= 1 - S_19`.

**Alternative branches not taken by stock vLLM.** If the returned list were the pure top twenty with no drawn-token entry and the content log probability set to -9999.0 (the OpenAI reference specification [7]), then `L = S_20` and `T = T_20` exactly. If the returned list held the top twenty plus the drawn token as an extra twenty-first entry, then `L = S_20 + p_s` and `T = T_20 - p_s`. Stock vLLM chat serving takes neither of these branches; it takes the mixed-set branch described above [17, 19].

### Numeric examples

**Example A (audit pass, r > 20).** Suppose the sum of ranks 1 through 19 is `S_19 = 0.988`, `p_20 = 0.008`, and the drawn token has `p_s = 0.003`. Then `S_20 = 0.996`, `T_20 = 0.004`. The returned list sum is `L = 0.003 + 0.988 = 0.991`. The logged tail is `T = 1 - 0.991 = 0.009`. The excess is `p_20 - p_s = 0.005`, and indeed `T = 0.004 + 0.005 = 0.009`. The audit threshold `T <= 0.01` passes because `0.009 <= 0.01`. The true top-twenty tail `T_20 = 0.004` is well below the threshold. The bound `T <= 1 - S_19 = 0.012` holds.

**Example B (false rejection, r > 20).** Suppose `S_19 = 0.982`, `p_20 = 0.012`, `p_s = 0.004`. Then `S_20 = 0.994`, `T_20 = 0.006`. The returned list sum is `L = 0.004 + 0.982 = 0.986`. The logged tail is `T = 0.014`. The excess is `0.008`, and `T = 0.006 + 0.008 = 0.014 > 0.01`. The audit rejects this call even though the true top-twenty tail `T_20 = 0.006` is below the 0.01 threshold. This is a false rejection caused by the displacement of rank 20.

**Example C (r <= 19, no displacement).** When the drawn token is inside the top 19, the returned list is the pure top twenty. If `S_20 = 0.992`, then `L = 0.992`, `T = 0.008 = T_20`. No excess. The audit threshold reads the true tail directly [19].

### Audit protocol consequences

The audit protocol (given protocol, not a web source) is the single method shown in the table beside this sentence and applies to readable calls at their first generated position: it computes `L` as the sum of `exp(logprob)` over the listed `top_logprobs` entries, assesses the unlisted tail `T = 1 - L` against the 0.01 acceptance ceiling, and asks for a listed entry from the declared Yes class and from the declared No class.
| Protocol-check cell (one row per cell) | Audit protocol method (single method column; lower is better for the unlisted tail, higher is better for class presence) |
|---|---|
| Listed mass at the first generated position | `L = sum exp(logprob)` over all listed `top_logprobs` entries; computed quantity, not a lower/higher comparison |
| Unlisted tail | `T = 1 - L`; protocol acceptance requires `T <= 0.01`; lower is better |
| Declared Yes class presence | Protocol acceptance asks for a listed entry in the declared Yes class; higher is better |
| Declared No class presence | Protocol acceptance asks for a listed entry in the declared No class; higher is better |

**Conservative acceptance.**

**Conservative acceptance.** When the audit logs `T <= 0.01`, the true top-twenty tail satisfies `T_20 <= T <= 0.01` because `T = T_20 + (p_20 - p_s)` and `p_20 - p_s >= 0` [10, 13, 19]. So passing the threshold on the logged list implies passing it on the true top-twenty tail. The audit is conservative with respect to the true tail.

**False rejection.** The audit can reject a call where `T_20 <= 0.01 < T`. This happens when the excess `p_20 - p_s` pushes `T` above the threshold even though the true tail is below it. The probability of this event depends on how often the drawn token falls outside the top 20 and how large `p_20 - p_s` is relative to `0.01 - T_20`. A rejected call has its residual set to null (never zero) with the reason reported, and its readable class masses y and n still enter the frequency comparison (given protocol).

**Accepted residual.** For an audit-passing call, the accepted residual `r = 1 - y - n` decomposes as `r = O + T`, where `O = L - y - n` is the visible listed off-label mass (the listed mass that belongs to neither the Yes nor the No class). The unlisted mass `T` includes any unlisted declared-class tokens (such as a displaced rank-20 Yes or No variant, or lower-ranked declared-class variants). Let `U_cls` be the total unlisted declared-class mass. Then the true full-vocabulary off-label mass is `O + (T - U_cls) = r - U_cls`. So the accepted residual `r` overstates the realized full-vocabulary off-label mass by `U_cls`, which is bounded by `T <= 0.01` on audit-passing calls [10, 13, 19]. This is a small and known bias.

The given protocol states that realized invalid tokens (tokens outside both declared classes) on audit-passing calls count against the sum `r`, and realized invalid tokens on audit-failing calls are reported separately.

**Double-counting warning.** The content entry's log probability equals the first `top_logprobs` entry's log probability (both are the sampled token) on the stock path [19]. Summing the content log probability separately into `L` would double-count `p_s`, inflate `L` above the true listed mass, and lower `T` below the true unlisted mass. The sum must run only over `top_logprobs` entries. A pilot check should verify that the content entry's log probability equals the first top-candidate log probability [19]. The log probabilities are natural logarithms of the softmax, so `exp(logprob)` recovers the probability [10].

### OpenRouter schema, sentinel, and gateway

OpenRouter accepts `top_logprobs` in the range 0 to 20 and describes it as "the number of most likely tokens to return" [2, 3]. The schema normalization statement says OpenRouter normalizes the response shape to the OpenAI Chat API [4]. No documentation of value rewriting, sentinel injection, or candidate reordering was found in the searches listed: the OpenAPI specification's only occurrences of 9999 are UUID fragments and example strings, not logprob sentinels [1]; the create-chat-completion page has no matches for 9999 or sentinel [3]; the changelog has zero matches for logprob [5]; and no primary document from OpenRouter or its GitHub was found describing gateway logprob behavior [1, 3, 4, 5].

Because the OpenRouter gateway is closed source, the absence of documentation does not prove the absence of rewriting. A pilot check comparing the content entry's log probability to the first top-candidate log probability, verifying 20 entries, and checking for -9999.0 values would confirm or refute gateway intervention.

### Parasail runtime gaps

The OpenRouter endpoint listing for mistralai/mistral-nemo shows a Parasail endpoint with provider name Parasail, tag `parasail/fp8`, status 0 (available), context length 131,072, quantization fp8, and `supported_parameters` including `logprobs` and `top_logprobs` [6].

Parasail's documentation states "Parasail supports all parameters that vLLM supports" [35, 36] and describes its chat completions API as "fully OpenAI-compatible" [37]. The dedicated-deployment table lists the engine default as VLLM [36]. However, the Parasail documentation does not mention `logprobs_mode`, `max_logprobs`, the deployed vLLM version or commit SHA, or any logprob semantics [35, 36, 37]. A search of the full Parasail docs text (311,799 characters) found 18 occurrences of "vllm" and zero occurrences of "logprob", "top_logprobs", "logprobs_mode", or "max_logprobs" [36].

This means the stock-vLLM analysis above is conditional on Parasail's actual runtime. If Parasail runs stock vLLM Python chat serving with `logprobs_mode=raw_logprobs`, `max_logprobs >= 20`, and no Rust frontend or gateway rewrite, then the mixed-set branch applies. If the deployment includes a merged equivalent of PR #76815 or PR #77576 (the rank-filter fix), the list becomes the pure top-k and `L = S_20`, `T = T_20` for all ranks. If `max_logprobs < 20`, the request errors at validation [15, 16, 35, 36]. If the Rust frontend is active, duplicate sampled-token entries without deduplication are a known open issue [30].

### Version history and contradictions

The newest stable vLLM release is v0.36.0, published 2026-12-25 [33, 34]. The prior stable release is v0.35.0, published 2026-12-08 [33, 34]. Both tags were inspected at the same source files as main: `max_logprobs` defaults to 20, `logprobs_mode` defaults to `raw_logprobs`, the fast path concatenates sampled column 0 with `torch.topk(logits, num_logprobs)`, the dictionary deduplication comment is present, and the chat helper uses `chat_top_logprobs_limit` with islice [21, 22]. The mechanics are the same as main; neither tag contains a rank-filter fix [21, 22, 10, 11, 13, 14, 17, 19].

Tag v0.9.2, published 2025-07-07 [33], shows an older architecture with the same sampled-first design. The sampler concatenates sampled token ids first with topk indices, uses `torch.topk` for the top-k, and a NOTE says it uses original logits before penalties and temperature for top-k logprobs [23]. The chat filter uses `enumerate(logprobs.items())` with `if top_logprobs and i < top_logprobs` and clamps with `max(logprob, -9999.0)` [24]. The sampled-first plus first-k architecture predates the logprobs-mode introduction [23, 24, 33].

PR #21398, by houseroad, was created 2025-07-22 and merged 2025-07-23 [25]. Its stated purpose was to choose among four logprobs modes (`raw_logprobs`, `processed_logprobs`, `raw_logits`, `processed_logits`) via model configuration, with `raw_logprobs` as the default [25, 16]. The PR description does not document candidate reordering or changes to the chat serialization [25].

PR #59518, by yinli-systems, was merged 2026-10-15 [29]. Its description explicitly states the convention: "The engine's per-position logprobs hold the sampled token first and then ranks `1..k`, so `k` distinct entries when the sampled token is in the top `k` and `k + 1` when it is not. `/v1/chat/completions` keeps the first `k` and `/v1/completions` the first `k + 1` (the OpenAI completions convention)." [29]. This is direct corroboration of the mechanics described above.

Issue #72314, by xinxuxin, opened 2026-12-07 and open as retrieved [27]. It identifies the behavior as a bug against the OpenAI specification: "`/v1/chat/completions` (`_get_top_logprobs`, via `chat_top_logprobs_limit`) and `/v1/responses` (`_topk_logprobs`) keep the first k entries in that order, so they return `[sampled, rank 1, ..., rank k-1]`: the real k-th most likely token is dropped and a token that is not among the k most likely is listed." [27]. It cites main commit 4de1ead663 [27].

PR #76815, by ayush-bothra, opened 2026-12-22, was open with `merged_at` null as retrieved [28]. It proposes filtering by `rank <= limit` in `iter_chat_top_logprobs`, so that the chat list returns the pure top-k tokens regardless of whether the sampled token is among them [28]. If this or an equivalent fix is merged and deployed, the r > 20 case would give `L = S_20` and `T = T_20`, the same as the r <= 20 case. The mixed-set formula would no longer apply [28].

PR #77576, by Baiiiiiiiiii, opened 2026-12-24, also open as retrieved [31]. It proposes the same rank-filter logic for the Rust chat formatter, stating the same root cause [31]. It is related to PR #76815 and also not merged [31].

Issue #58680, by bluemelov1, opened 2026-09-25 and open as retrieved [30]. It reports that the Rust frontend (`VLLM_USE_RUST_FRONTEND=1`) with `top_logprobs=3` repeats the sampled token twice and holds only `k-1` distinct alternatives, because the Rust path prepends the sampled token without deduplication [30]. This is a different runtime variant from the Python dictionary path, which deduplicates by insertion [30, 13].

PR #36746, by mvanhorn, opened 2026-03-11 and open as retrieved [32]. It claims that `compute_topk_logprobs` duplicates the sampled token in the API response [32]. This claim conflicts with the main Python dictionary deduplication comment [13], with PR #59518's explicit test of inside/outside top-k [29], and with issue #58680's attribution of the duplication to the Rust frontend [30]. The PR appears stale and does not describe current main Python behavior [32, 13, 29, 30].

Issue #9453, by DIYer22, opened 2024-10-17 and closed 2025-06-25 [26]. It reported that logprob values were affected by sampling parameters such as `top_p=0.0001`, making subsequent entries show -9999.0 sentinels [26]. It was closed before PR #21398 introduced logprobs modes [26, 25]. It is historical motivation, not evidence about current behavior under the fixed settings [26].

### Confidence assessment

**High confidence** attaches to the stock vLLM Python chat-serving code path on main and tags v0.35.0 and v0.36.0: the request maps `top_logprobs=20` to `SamplingParams.logprobs=20`, the sampler builds 21 columns (sampled plus top 20), the dictionary deduplicates by insertion order, the chat helper takes the first 20 by islice, and the content log probability equals the first listed entry [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22]. The arithmetic of L and T follows directly from the code and the fixed settings [10, 13, 19]. Under the fixed protocol settings (temperature 1.0, top_p 1.0, top_k 0, min_p 0.0, no penalties), the raw-logprobs log probabilities are the natural logs of the full-vocabulary softmax [8, 10, 11, 16].

**Medium, conditional confidence** applies to the actual Parasail runtime. Parasail advertises vLLM compatibility and lists `logprobs` and `top_logprobs` as supported parameters [6, 35, 36, 37], but does not document the deployed vLLM version, `logprobs_mode`, `max_logprobs` cap, or whether the Python or Rust frontend is active [35, 36].

**Undocumented** is the OpenRouter gateway's treatment of logprob values, candidate ordering, and sentinel behavior [1, 3, 4, 5]. The gateway is closed source, and no primary documentation or changelog entry was found in the searches listed [1, 3, 5].

**What would change the conclusion:**

- If PR #76815 or PR #77576 or an equivalent rank-filter fix is merged and deployed at Parasail, the chat list becomes the pure top-k for all ranks: `L = S_20`, `T = T_20`, no displacement, no false rejection from excess [28, 31].
- If the Rust frontend is active at Parasail without deduplication, the returned list contains a duplicated sampled token and only `k-1` distinct alternatives, changing both the entry count and the sum [30].
- If `logprobs_mode` is set to `processed_logprobs` or a logits mode, the returned values are no longer full-vocabulary post-softmax probabilities under filters other than the fixed settings [8, 16, 25].
- If `max_logprobs` is set below 20 at the provider, the request errors and no list is returned [15, 16].
- If the OpenRouter gateway rewrites the candidate list (reordering, filtering, or injecting sentinels), the branch formulas change in ways that depend on the rewrite [1, 4].

**Limitations of this artifact.** No live response was observed. All claims about the returned list are conditional on the stock code path running at Parasail. Quote occurrence in a fetched page is an automatic check of text presence, not a semantic verification that the claim follows from the quote. General and GitHub searches inspect only first-page result lists. Several large rendered OpenRouter documentation pages were fetched only through the first 50,000 to 60,000 characters, and the changelog was truncated before a full-page regex search. Raw code files, the OpenAPI specification, the OpenAI markdown reference, and the full Parasail documentation text were read in full.

### Follow-up and open checks

Three questions remain open and are specified below in the `follow_up_questions` array. In summary: (1) the pilot's first 8 calls should verify 20 entries, sampled-first placement, content-top equality, no sentinel, and the provider field; (2) the Parasail deployed version, mode, cap, frontend, and a full-candidate probe should be checked; (3) the OpenRouter gateway's handling of logprob values, sentinel, and candidate rewriting should be verified.

## Sources

[1] [OpenRouter OpenAPI specification](https://openrouter.ai/openapi.json) — Read the full JSON specification (3,785,805 bytes). Inspected components.schemas ChatTokenLogprob, ChatTokenLogprobs, ChatChoice, ChatResult, ChatRequest and batch schemas. ChatTokenLogprob requires token, logprob, bytes and top_logprobs; each top_logprobs item requires token, logprob, bytes. ChatResult has no top-level provider property; batch schema descriptions refer to a sync-response provider field. Request top_logprobs is documented 0-20. Searched every 9999 occurrence: UUID/example fragments only, no -9999 logprob sentinel.

[2] [API Parameters | OpenRouter](https://openrouter.ai/docs/api_reference/parameters) — Fetched the rendered parameters page (first 50,337 bytes of a 117,720-character page). Read the logprobs and top_logprobs parameter entries. top_logprobs is optional integer; the page states 0-20 and the most-likely-tokens wording, and requires logprobs=true. Other sampling parameters listed.

> An integer between 0 and 20 specifying the number of most likely tokens to return at each token position, each with an associated log probability. logprobs must be set to true if this parameter is used.

Locator: Top Logprobs section

[3] [Create a chat completion | OpenRouter API Reference](https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion) — Fetched rendered page (first 50,287 bytes of a 375,378-character page). Read request fields logprobs and top_logprobs and provider preference parameter. Page says top_logprobs is 0-20 ("Number of top log probabilities to return (0-20)"). A full-page grep for 9999|sentinel over the page found none; hits only CSS/SSE unrelated text checked earlier.

[4] [API Reference overview | OpenRouter](https://openrouter.ai/docs/api_reference/overview) — Fetched rendered overview (first 50,350 bytes of a 353,289-character page). Read the normalization statement that OpenRouter normalizes the schema across models and providers to comply with the OpenAI Chat API, the TypeScript response shape, and a chat.completion sample output showing a top-level "provider": "OpenAI". The overview does not document value rewriting or a -9999 sentinel.

> This means that `choices` is always an array, even if the model only returns one completion.

Locator: CompletionsResponse format paragraph

[5] [API Changelog | OpenRouter](https://openrouter.ai/docs/changelog) — Fetched rendered changelog (first 40,239 bytes of a 2,426,056-character page) and ran full-page grep for logprob; 0 matches. No changelog entry on logprobs/top_logprobs ordering, sentinel, or normalization was found in the searched page or related searches.

[6] [OpenRouter model endpoints for mistralai/mistral-nemo](https://openrouter.ai/api/v1/models/mistralai/mistral-nemo/endpoints) — Read the full JSON response (6,520 bytes) for model mistralai/mistral-nemo and its endpoints. The Parasail endpoint is named Parasail | mistralai/mistral-nemo, provider_name Parasail, tag parasail/fp8, status 0, context_length 131072, quantization fp8, max_completion_length null, pricing prompt/completion 0.00000003 per token, and supported_parameters includes logprobs and top_logprobs (plus temperature, top_p, top_k, max_tokens, penalties, seed, stop; no min_p).

[7] [Create chat completion | OpenAI API Reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) — Read the Markdown version of the reference (74,120 bytes; fetched .md). The request top_logprobs description gives range 0-20, most-likely tokens, fewer returned entries possible, and requires logprobs=true. Response field descriptions say a token log probability is -9999.0 when it is outside top 20 and the top list has most likely tokens, possibly fewer than requested. This is OpenAI baseline semantics, not a statement about Parasail.

> An integer between 0 and 20 specifying the maximum number of most likely tokens to return at each token position, each with an associated log probability. In some cases, the number of returned tokens may be fewer than requested. `logprobs` must be set to `true` if this parameter is used.

Locator: Request body: top_logprobs field

> The log probability of this token, if it is within the top 20 most likely tokens. Otherwise, the value `-9999.0` is used to signify that the token is very unlikely.

Locator: Response: ChatCompletionChoiceLogprobs content/refusal and top item logprob field description

> List of the most likely tokens and their log probability, at this token position. The number of entries may be fewer than the requested `top_logprobs`.

Locator: Response: top_logprobs array description

[8] [Engine Arguments | vLLM documentation](https://docs.vllm.ai/en/stable/configuration/engine_args/) — Ran targeted full-page grep on the rendered stable docs page (6 matches in 152,369 chars). Read --max-logprobs (default 20, -1 no cap, default from OpenAI Chat Completions API) and --logprobs-mode (raw before processors vs processed after temperature/top_k/top_p; default raw_logprobs). Did not read the entire docs page.

> The default value comes the default for the OpenAI Chat Completions API. -1 means no cap, i.e. all (output_length * vocab_size) logprobs are allowed to be returned and it may cause OOM.

Locator: --max-logprobs option section

> Raw means the values before applying any logit processors, like bad words. Processed means the values after applying all processors, including temperature and top_k/top_p.

Locator: --logprobs-mode option section

[9] [SamplingParams | vLLM documentation](https://docs.vllm.ai/en/stable/api/vllm/sampling_params/) — Ran targeted full-page grep on rendered docs (6 matches in 58,374 chars). Read logprobs class attribute wording: specified most likely tokens plus chosen token, up to logprobs+1 elements, -1 all vocab; read max_tokens=16, min_p=0 disabled, temperature=1.0, top_k=0 all tokens, top_p=1.0 all tokens entries.

> Number of log probabilities to return per output token. When set to `None`, no probability is returned. If set to a non-`None` value, the result includes the log probabilities of the specified number of most likely tokens, as well as the chosen tokens. Note that the implementation follows the OpenAI API: The API will always return the log probability of the sampled token, so there may be up to `logprobs+1` elements in the response. When set to -1, return all `vocab_size` log probabilities.

Locator: logprobs class attribute entry

[10] [vllm/v1/worker/gpu/sample/logprob.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/v1/worker/gpu/sample/logprob.py) — Read the raw file (13,202 bytes). compute_topk_scores fast path (no logprob_token_ids) makes column 0 the sampled token and concatenates topk indices from _topk_token_ids(logits, num_logprobs), 21 columns for num_logprobs=20. _topk_token_ids docstring says IDs of k largest logits, largest first; torch.topk. _fill_logprob_token_ids_kernel comment says Column 0 always the sampled token, always valid and stores sampled at column 0. compute_token_logprobs computes full-vocabulary log-softmax at requested token ids.

> Ids of the `k` largest logits in each row, largest first.

Locator: function _topk_token_ids docstring

>         # Fast path: no request asked for custom logprob_token_ids.
>         logprob_token_ids = sampled_token_ids.unsqueeze(-1)
>         if num_logprobs > 0:
>             topk_indices = _topk_token_ids(logits, num_logprobs)
>             logprob_token_ids = torch.cat((logprob_token_ids, topk_indices), dim=1)

Locator: function compute_topk_scores, fast path max_per_req_token_ids == 0

>     # Column 0: always the sampled token, always valid.
>     sampled = tl.load(sampled_token_ids_ptr + batch_idx)
>     tl.store(out_token_ids_ptr + batch_idx * out_token_ids_stride, sampled)
>     tl.store(out_valid_mask_ptr + batch_idx * out_valid_mask_stride, 1)
> 

Locator: kernel _fill_logprob_token_ids_kernel, column 0 initialization

[11] [vllm/v1/worker/gpu/sample/sampler.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/v1/worker/gpu/sample/sampler.py) — Read raw file (14,650 bytes). Sampler init default logprobs_mode="raw_logprobs"; get_logprobs_dims takes max_num_logprobs from request states; __call__ uses raw logits unless logprobs_mode in PROCESSED_LOGPROBS_MODES and calls compute_topk_scores(logits, num_logprobs, sampled, ..., logits_mode=raw/processed logits flag). Default request sampling filters don't change first-position raw distribution when temp=1 top_p=1 top_k=0 min_p=0 no penalties.

>             logprobs_tensors = compute_topk_scores(
>                 logits,
>                 num_logprobs,
>                 sampled,
>                 cu_num_logits,
>                 logprob_token_ids_state=self.logprob_token_ids_state,
>                 expanded_idx_mapping=input_batch.expanded_idx_mapping,
>                 max_per_req_token_ids=max_per_req_token_ids,
>                 logits_mode=self.logprobs_mode in ("raw_logits", "processed_logits"),

Locator: Sampler.__call__ compute_topk_scores call

[12] [vllm/v1/worker/gpu/sample/states.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/v1/worker/gpu/sample/states.py) — Read raw file (6,591 bytes). Request state copies sampling_params.logprobs directly into num_logprobs: None becomes NO_LOGPROBS, -1 becomes vocab_size, positive value stays as requested. max_num_logprobs returns max over request states. Confirms top_logprobs=20 becomes internal num_logprobs=20 without subtracting one.

>         num_logprobs = sampling_params.logprobs
>         if num_logprobs is None:
>             num_logprobs = NO_LOGPROBS
>         elif num_logprobs == -1:
>             num_logprobs = self.vocab_size

Locator: SamplingStates request-state setup: num_logprobs assignment

[13] [vllm/logprobs.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/logprobs.py) — Read raw file (22,489 bytes). append_logprobs_for_next_position builds dict comprehension over sampled token first then topk rank 1..num_logprobs; comment says duplicate insertion into dict twice is same as once, so sampled inserted first keeps first position and later duplicate ignored; dict preserves insertion order. Also inspected FlatLogprobs._position; same conceptual dedup/order.

>     # We do not need a special case for the sampled token
>     # being in the topk, since inserting duplicated data
>     # into a dictionary twice is the same as doing it once.
>     topk_ranks = range(1, num_logprobs + 1)
>     ranks = itertools.chain((rank,), topk_ranks)

Locator: append_logprobs_for_next_position

[14] [vllm/v1/engine/logprobs.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/v1/engine/logprobs.py) — Read raw file (17,070 bytes). _update_sample_logprobs asserts num_logprobs and comments Sampler puts sampled logprob in first; _append_rows docstring says [n, S] rows cut to requested width with sampled ranks; width = num_logprobs+1 for normal k, so top_logprobs=20 keeps 21 candidate columns for dict construction. Fully confirms k+1 is engine width, then chat cut trims.

>         """Appends `[n, S]` engine rows, cut to the requested width, with the
>         `[n]` ranks of their sampled tokens."""

Locator: _append_rows docstring

>         width = token_ids.shape[1] if num_logprobs == -1 else num_logprobs + 1
>         token_ids, logprobs = token_ids[:, :width], logprobs[:, :width]

Locator: _append_rows width cut

[15] [vllm/sampling_params.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/sampling_params.py) — Read raw file (69,304 bytes). logprobs docstring repeats specified most likely tokens plus sampled token and up to logprobs+1 elements; num_logprobs property returns self.logprobs; verify() calls _validate_logprobs. _validate_logprobs sets max from model_config.max_logprobs (or vocab if -1), converts -1 to vocab, and raises only when num_logprobs > max_logprobs. Thus top_logprobs=20 passes default max 20; a cap below 20 rejects.

>     """Number of log probabilities to return per output token. When set to
>     `None`, no probability is returned. If set to a non-`None` value, the
>     result includes the log probabilities of the specified number of most
>     likely tokens, as well as the chosen tokens. Note that the implementation
>     follows the OpenAI API: The API will always return the log probability of
>     the sampled token, so there may be up to `logprobs+1` elements in the
>     response. When set to -1, return all `vocab_size` log probabilities."""

Locator: SamplingParams.logprobs docstring

[16] [vllm/config/model.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/config/model.py) — Read raw file (131,375 bytes). ModelConfig.max_logprobs default 20 ge=-1 with docstring (max logprobs when specified in SamplingParams; default from OpenAI Chat Completions API; -1 no cap can OOM); logprobs_mode default raw_logprobs with docstring listing raw_logprobs, processed_logprobs, raw_logits, processed_logits and explaining raw before processors vs processed after temperature/top_k/top_p.

>     max_logprobs: int = Field(default=20, ge=-1)
>     """Maximum number of log probabilities to return when `logprobs` is
>     specified in `SamplingParams`. The default value comes the default for the
>     OpenAI Chat Completions API. -1 means no cap, i.e. all (output_length *
>     vocab_size) logprobs are allowed to be returned and it may cause OOM."""
>     logprobs_mode: LogprobsMode = "raw_logprobs"
>     """Indicates the content returned in the logprobs and prompt_logprobs.
>     Supported mode:
>     1) raw_logprobs, 2) processed_logprobs, 3) raw_logits, 4) processed_logits.
>     Raw means the values before applying any logit processors, like bad words.
>     Processed means the values after applying all processors, including
>     temperature and top_k/top_p.
>     Note: for prompt_logprobs, processed_* and raw_* yield identical results
>     because prompt tokens do not go through sampling processors.
>     """

Locator: ModelConfig max_logprobs and logprobs_mode fields/docstrings

[17] [vllm/entrypoints/generate/base/serving.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/entrypoints/generate/base/serving.py) — Read raw file (14,538 bytes). chat_top_logprobs_limit docstring explicitly says how many candidates /v1/chat/completions returns in engine order sampled token first: first top_logprobs, none unset, all for top_logprobs=-1 or logprob_token_ids return_all; body returns None for return_all/top_logprobs=-1 else top_logprobs or 0. completion helper first logprobs+1 convention.

> """How many of a position's logprob candidates `/v1/chat/completions`
>     returns, in the engine's order (sampled token first): the first
>     `top_logprobs`, none when it is unset, and all of them (`None`) for
>     `top_logprobs=-1` or `logprob_token_ids` (`return_all`). Shared with
>     chat derender so the two cannot drift."""

Locator: chat_top_logprobs_limit docstring

[18] [vllm/entrypoints/openai/chat_completion/protocol.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/entrypoints/openai/chat_completion/protocol.py) — Read raw file (52,653 bytes). ChatCompletionLogProb sets token str, logprob float default -9999.0, bytes optional; ChatCompletionLogProbsContent adds top_logprobs list. ChatCompletionRequest has logprobs bool default False and top_logprobs nullable-int prevalidator null->0 with check_logprobs requiring logprobs=true for positive/-1; no numeric upper bound here. Default chat sampling map repetition 1.0 penalties 0 temp1 top_p1 top_k0 min_p0. to_sampling_params sets logprobs=self.top_logprobs if logprobs and no logprob_token_ids, else None; logprob_token_ids passed. Thus request top_logprobs=20 maps SamplingParams.logprobs=20.

> class ChatCompletionLogProb(OpenAIBaseModel):
>     token: str
>     logprob: float = -9999.0
>     bytes: list[int] | None = None
> 
> 
> class ChatCompletionLogProbsContent(ChatCompletionLogProb):
>     # Workaround: redefine fields name cache so that it's not
>     # shared with the super class.
>     field_names: ClassVar[set[str] | None] = None
>     top_logprobs: list[ChatCompletionLogProb] = Field(default_factory=list)

Locator: ChatCompletionLogProb and ChatCompletionLogProbsContent classes

> # Default sampling parameters for chat completion requests
>     _DEFAULT_SAMPLING_PARAMS: ClassVar[dict] = {
>         "repetition_penalty": 1.0,
>         "presence_penalty": 0.0,
>         "frequency_penalty": 0.0,
>         "temperature": 1.0,
>         "top_p": 1.0,
>         "top_k": 0,
>         "min_p": 0.0,
>     }

Locator: ChatCompletionRequest._DEFAULT_SAMPLING_PARAMS

>             logprobs=(
>                 self.top_logprobs
>                 if self.logprobs and not self.logprob_token_ids
>                 else None
>             ),

Locator: ChatCompletionRequest.to_sampling_params logprobs/logprob_token_ids mapping

[19] [vllm/entrypoints/openai/chat_completion/serving.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/entrypoints/openai/chat_completion/serving.py) — Read raw file (53,373 bytes). create_chat_completion calls _create_chat_logprobs with output.top_logprobs dict and num_output_top_logprobs=request.top_logprobs, return_all=bool(logprob_token_ids). _get_top_logprobs iterates itertools.islice(logprobs.items(), chat_top_logprobs_limit(top_logprobs, return_all)) and clamps max(p.logprob,-9999.0), constructing token/logprob/bytes. _create_chat_logprobs present branch if sampled token key exists uses step_token=step_top_logprobs[token_id], content logprob=max(step_token.logprob,-9999.0), top list from same dict; missing branch builds content token/bytes without logprob argument. Present branch is normal stock path because sampled token inserted first.

> def _get_top_logprobs(
>         self,
>         logprobs: dict[int, Logprob],
>         top_logprobs: int | None,
>         tokenizer: TokenizerLike | None,
>         should_return_as_token_id: bool,
>         return_all: bool = False,
>     ) -> list[ChatCompletionLogProb]:
>         return [
>             ChatCompletionLogProb(
>                 token=(
>                     token := self._get_decoded_token(
>                         p[1],
>                         p[0],
>                         tokenizer,
>                         return_as_token_id=should_return_as_token_id,
>                     )
>                 ),
>                 logprob=max(p[1].logprob, -9999.0),
>                 bytes=list(token.encode("utf-8", errors="replace")),
>             )
>             for p in itertools.islice(
>                 logprobs.items(), chat_top_logprobs_limit(top_logprobs, return_all)
>             )
>         ]

Locator: _get_top_logprobs islice and clamp

>                 step_token = step_top_logprobs[token_id]
>                 step_decoded = step_token.decoded_token
> 
>                 logprobs_content.append(
>                     ChatCompletionLogProbsContent(
>                         token=self._get_decoded_token(
>                             step_token,
>                             token_id,
>                             tokenizer,
>                             should_return_as_token_id,
>                         ),
>                         logprob=max(step_token.logprob, -9999.0),
>                         bytes=(
>                             None
>                             if step_decoded is None
>                             else list(step_decoded.encode("utf-8", errors="replace"))
>                         ),

Locator: _create_chat_logprobs present-token branch, step_token lookup and content/top building

[20] [vllm/entrypoints/openai/chat_completion/api_router.py at main | vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/entrypoints/openai/chat_completion/api_router.py) — Read raw file (3,949 bytes). Successful ChatCompletionResponse route returns JSONResponse(content=generator.model_dump()) without exclude_defaults, so pydantic field defaults are serialized. Combined with protocol logprob default -9999.0, fallback missing-token branch would serialize logprob -9999.0 rather than omit the field; normal stock path does not take fallback because sampled token is in dict.

>     if isinstance(generator, ErrorResponse):
>         return JSONResponse(
>             content=generator.model_dump(), status_code=generator.error.code
>         )
> 
>     elif isinstance(generator, ChatCompletionResponse):
>         return JSONResponse(
>             content=generator.model_dump(),
>             headers=metrics_header(metrics_header_format),
>         )
> 

Locator: create_chat_completion ErrorResponse and ChatCompletionResponse JSONResponse model_dump branches

[21] [vLLM source tree at tag v0.36.0](https://github.com/vllm-project/vllm/tree/v0.36.0) (2026) — Checked raw tag v0.36.0 source files (config/model.py, sample/sampler.py, sample/logprob.py, sample/states.py, logprobs.py, engine/logprobs.py, chat_completion/protocol.py and serving.py, generate/base/serving.py, sampling params, outputs, etc.). max_logprobs default 20 and logprobs_mode raw_logprobs at config lines 319/324; fast path still concatenates sampled col0 + torch.topk(logits, num_logprobs, dim=-1).indices; dict dedup and width num_logprobs+1; chat_top_logprobs_limit docstring sampled-token-first and islice. No behavior change vs main in the audited path. Tag/release date and SHA from releases/tags API.

[22] [vLLM source tree at tag v0.35.0](https://github.com/vllm-project/vllm/tree/v0.35.0) (2026) — Checked raw tag v0.35.0 source files (same set). max_logprobs default 20 and logprobs_mode raw_logprobs at config lines 308/313; fast path still concatenates sampled col0 + torch.topk(logits, num_logprobs, dim=-1).indices; dict dedup comment; engine width num_logprobs+1; chat_top_logprobs_limit docstring sampled-token-first and islice. No behavior change vs main in the audited path.

[23] [vllm/v1/sample/sampler.py at tag v0.9.2 | vLLM](https://github.com/vllm-project/vllm/blob/v0.9.2/vllm/v1/sample/sampler.py) (2025) — Read raw tag v0.9.2 sampler (8,389 bytes). NOTE says original logits before penalties/temperature used for top-k logprobs; no logprobs_mode config yet. forward computes raw_logprobs then samples; gather_logprobs takes torch.topk(num_logprobs) then concatenates sampled token ids first with topk_indices; rank; returns width num_logprobs+1. Shows sampled-first architecture predates logprobs_mode PR.

>         # NOTE(woosuk): Use the original logits (before any penalties or
>         # temperature scaling) for the top-k logprobs.
>         # This is different from the V0 sampler, which uses the logits that
>         # is used for sampling (after penalties and temperature scaling).
>         # TODO(rob): provide option for logprobs post sampling.
>         # See https://vllm-dev.slack.com/archives/C07UUL8E61Z/p1735907856007919 # noqa: E501

Locator: Sampler.forward NOTE on original logits

> # Concatenate together with the topk.
>         indices = torch.cat((token_ids, topk_indices), dim=1)
>         logprobs = torch.cat((token_logprobs, topk_logprobs), dim=1)

Locator: Sampler.gather_logprobs concatenation of sampled then topk

[24] [vllm/entrypoints/openai/serving_chat.py at tag v0.9.2 | vLLM](https://github.com/vllm-project/vllm/blob/v0.9.2/vllm/entrypoints/openai/serving_chat.py) (2025) — Read raw tag v0.9.2 serving_chat.py (59,708 bytes). _get_top_logprobs returns ChatCompletionLogProb entries from enumerate(logprobs.items()) filtered by `top_logprobs and i < top_logprobs`, clamps max(logprob,-9999.0); _create_chat_logprobs present/missing token branches similar. Chat keeps first k in dict insertion order, sampled first architecture already present.

> def _get_top_logprobs(
>             self, logprobs: dict[int, Logprob], top_logprobs: Optional[int],
>             tokenizer: AnyTokenizer,
>             should_return_as_token_id: bool) -> list[ChatCompletionLogProb]:
>         return [
>             ChatCompletionLogProb(token=(token := self._get_decoded_token(
>                 p[1],
>                 p[0],
>                 tokenizer,
>                 return_as_token_id=should_return_as_token_id)),
>                                   logprob=max(p[1].logprob, -9999.0),
>                                   bytes=list(
>                                       token.encode("utf-8", errors="replace")))
>             for i, p in enumerate(logprobs.items())
>             if top_logprobs and i < top_logprobs
>         ]

Locator: OpenAIServingChat._get_top_logprobs first-k enumerate filter

[25] [PR #21398: [Sampler] Introduce logprobs mode for logging](https://github.com/vllm-project/vllm/pull/21398) (houseroad; 2025) — Read GitHub pull API record (title by houseroad; created 2025-07-22; merged 2025-07-23). Purpose says can specify logprobs mode to log different content; four modes raw_logprobs, processed_logprobs, raw_logits, processed_logits; chosen via model config, not per SamplingParams. Test plan passed four tests. No change to candidate order asserted.

> So we can specify logprobs mode to log different content in the logprobs in the response.

Locator: Body, Purpose paragraph

[26] [Issue #9453: Logprob values are affected by sampling parameters and are incompatible with OpenAI API](https://github.com/vllm-project/vllm/issues/9453) (DIYer22; 2024) — Read GitHub issue API record (title by DIYer22; created 2024-10-17; closed 2025-06-25). Bug complaint says logprob should reflect ideal probability independent of sampling parameters, and with top_p 0.0001 only first top token correct while subsequent entries were sentinel -9999.0; closed before logprobs-mode PR #21398 merged. Historical motivation, not current behavior proof for fixed params.

> I would like vLLM's logprob to be consistent with OpenAI's behavior because logprob should reflect the ideal probability of a token being sampled, independent of the sampling parameters.

Locator: Body, bug description opening paragraph

[27] [Issue #72314: chat/Responses top_logprobs lists sampled token instead of kth most likely token](https://github.com/vllm-project/vllm/issues/72314) (xinxuxin; 2026) — Read GitHub issue API record (title by xinxuxin; created 2026-12-07; state open as retrieved). Root cause: engine entry sampled first then rank1..k; when non-greedy sample rank>k entry has k+1 candidates. Chat/Responses keep first k, returning sampled + ranks1..k-1 and dropping true kth; top_logprobs=1 reports sampled as most likely for every non-argmax sample. Minimal repro rank3 k2 returns [c,a] expected [a,b]. Calls it a bug against OpenAI most-likely wording; main cited 4de1ead663.

> For each output position the engine's logprobs entry holds the sampled token first, then ranks 1..k (`append_logprobs_for_next_position` in `vllm/logprobs.py`).

Locator: Body, Describe the bug first paragraph

> `/v1/chat/completions` (`_get_top_logprobs`, via `chat_top_logprobs_limit`) and `/v1/responses` (`_topk_logprobs`) keep the first k entries in that order, so they return `[sampled, rank 1, ..., rank k-1]`: the real k-th most likely token is dropped and a token that is not among the k most likely is listed.

Locator: Body, Describe the bug second paragraph

[28] [PR #76815: Filter chat/Responses top_logprobs by rank <= k](https://github.com/vllm-project/vllm/pull/76815) (ayush-bothra; 2026) — Read GitHub issue/pull API record (title by ayush-bothra; created 2026-12-22; state open; pull_request.merged_at null as retrieved). Motivation/root cause repeats sampled first + ranks1..k and chat/Responses keeping first k; modifications propose iter_chat_top_logprobs keeping lp.rank <= limit; main reproduction [c,a], PR would return [a,b]; completions/logprobs.py unchanged. Not merged as retrieved.

> Both returned `[sampled, rank 1, ..., rank k-1]`, dropping the true `k`-th most likely token and listing a token outside the top `k`.

Locator: Body, Motivation Previously section

> With `top_logprobs=1`, every non-argmax sample reported the sampled token as the most likely token.

Locator: Body, Motivation Previously section

[29] [PR #59518: Apply each endpoint top_logprobs cut in derender](https://github.com/vllm-project/vllm/pull/59518) (yinli-systems; 2026) — Read GitHub issue/pull API record (title by yinli-systems; created 2026-09-30; merged 2026-10-15). Purpose explicitly states engine logprobs sampled first then ranks1..k: k distinct if sampled in topk, k+1 if not; chat keeps first k, completions first k+1; Rust drops repeated sampled entry; tests build engine dicts sampled rank1/inside/outside topk; describes cut helper drift. Merged corroboration of mechanics.

> The engine's per-position logprobs hold the sampled token first and then ranks `1..k`, so `k` distinct entries when the sampled token is in the top `k` and `k + 1` when it is not. `/v1/chat/completions` keeps the first `k` and `/v1/completions` the first `k + 1` (the OpenAI completions convention).

Locator: Body, Purpose first paragraph

[30] [Issue #58680: Rust frontend top_logprobs repeats sampled token](https://github.com/vllm-project/vllm/issues/58680) (bluemelov1; 2026) — Read GitHub issue API record (title by bluemelov1; created 2026-09-25; state open). Rust frontend with VLLM_USE_RUST_FRONTEND=1 and logprobs true top_logprobs3 greedy repeats sampled Red twice and holds k-1 distinct alternatives vs Python control dedup; describes prepend without dedup. Also reports unrelated context-budget issue. Alternative Rust-frontend runtime variant, not current Python dict path.

> The sampled token's entry seems to be prepended to the engine's top-k list without de-duplication. The list therefore holds k-1 distinct alternatives, and the sampled token is counted twice.

Locator: Body, bug item 1

[31] [PR #77576: List only the top_logprobs most likely tokens in Rust chat logprobs](https://github.com/vllm-project/vllm/pull/77576) (Baiiiiiiiiii; 2026) — Read GitHub issue/pull API record (title by Baiiiiiiiiii; created 2026-12-24; state open). Motivation: Rust chat formatter keeps first k, drops rank k; example top_logprobs2 rank3 C main [C,A], PR [A,B]; proposes after dedup keeping tokens ranked within top_logprobs (rank<=k); waits/related to #76815; not merged as retrieved.

> With `top_logprobs = k`, the engine returns, per position, the sampled token first and then ranks 1 to k.

Locator: Body, Motivation first sentence

[32] [PR #36746: Deduplicate sampled token in top_logprobs output](https://github.com/vllm-project/vllm/pull/36746) (mvanhorn; 2026) — Read GitHub issue/pull API record (title by mvanhorn; created 2026-03-11; state open). Claims compute_topk_logprobs duplicates sampled token and API response duplicates; proposes extra topk, stable removal, slice. Conflicts with main Python dict dedup comment, PR #59518 reference/tests, and issue #58680 attributing repeats to Rust frontend; unresolved/stale claim, not current main Python behavior.

> The sampled token is prepended, then `topk` tokens are appended without checking for overlap.

Locator: Body, Root Cause paragraph

[33] [vLLM releases listing (GitHub API)](https://api.github.com/repos/vllm-project/vllm/releases?per_page=100&page=1) — Read GitHub releases API response (100 newest releases). Listed newest stable v0.36.0 published 2026-12-25 with tag/commit target main; previous stable v0.35.0 published 2026-12-08; v0.9.2 published 2025-07-07. Used dates to anchor version history.

[34] [vLLM tags listing (GitHub API)](https://api.github.com/repos/vllm-project/vllm/tags?per_page=10) — Read GitHub tags API first 10 tags. v0.36.0 SHA 770a0d5eab903ce8c34f7fd24334cb190dabae94; v0.35.0 SHA 4cc0dd4cb95e7cbe783e2532778520cfda95b914; used SHAs/refs to check raw tag files.

[35] [Parameters | Parasail Docs](https://docs.parasail.io/parasail-docs/api-reference/parameters) — Read full rendered page (3,974 bytes). Says Parasail supports all parameters vLLM supports; defaults temperature 1.0, top_p 1.0, top_k -1 disabled, max_tokens None, repetition_penalty 1.0, presence/frequency penalty 0.0, seed None. No logprobs/top_logprobs entries or logprobs semantics on this page.

> Parasail supports all parameters that vLLM supports. These parameters control the randomness, diversity, and length of model outputs.

Locator: Sampling parameters intro

[36] [Parasail documentation full text (llms-full.txt)](https://docs.parasail.io/parasail-docs/llms-full.txt) — Downloaded full docs text (311,799 chars) and searched. Found vLLM support sentence repeated; dedicated deployment table says engine defaults to VLLM. Counts: vllm 18 occurrences, logprob 0, top_logprobs 0, logprobs_mode 0, max_logprobs 0; version mentions generic only. No deployed vLLM version/SHA, logprobs_mode, max_logprobs, or logprob semantics documented.

> Parasail supports all parameters that vLLM supports. These parameters control the randomness, diversity, and length of model outputs.

Locator: API parameters / vLLM support sentence

[37] [Chat Completions | Parasail Docs](https://docs.parasail.io/parasail-docs/api-reference/chat-completions) — Read rendered page (9,767 bytes). Calls endpoint OpenAI-compatible chat completions API for serverless and dedicated inference and fully OpenAI-compatible; compatibility matrix lists POST /v1/chat/completions for serverless and dedicated yes. No logprobs/top_logprobs fields or semantics discussed; no sentinel.

> OpenAI-compatible chat completions API for serverless and dedicated model inference.

Locator: Page opening line

> Parasail provides a fully OpenAI-compatible chat completions endpoint. Point your existing OpenAI SDK at Parasail's base URL—no code changes needed beyond the URL and API key.

Locator: Intro first paragraph

## Verification

Numbered citations resolve to unique listed sources. Passage checks test text occurrence, not claim truth or entailment. Author/year metadata and locators are not independently verified. Details: `research_verification.json`.

- Source [2]: text found — An integer between 0 and 20 specifying the number of most likely tokens to return at each token posi
- Source [4]: text found — This means that `choices` is always an array, even if the model only returns one completion.
- Source [7]: text found — An integer between 0 and 20 specifying the maximum number of most likely tokens to return at each to
- Source [7]: text found — The log probability of this token, if it is within the top 20 most likely tokens. Otherwise, the val
- Source [7]: text found — List of the most likely tokens and their log probability, at this token position. The number of entr
- Source [8]: text found — The default value comes the default for the OpenAI Chat Completions API. -1 means no cap, i.e. all (
- Source [8]: text found — Raw means the values before applying any logit processors, like bad words. Processed means the value
- Source [9]: text found — Number of log probabilities to return per output token. When set to `None`, no probability is return
- Source [10]: text found — Ids of the `k` largest logits in each row, largest first.
- Source [10]: text found — # Fast path: no request asked for custom logprob_token_ids.
        logprob_token_ids = sampled_toke
- Source [10]: text found — # Column 0: always the sampled token, always valid.
    sampled = tl.load(sampled_token_ids_ptr + ba
- Source [11]: text found — logprobs_tensors = compute_topk_scores(
                logits,
                num_logprobs,
      
- Source [12]: text found — num_logprobs = sampling_params.logprobs
        if num_logprobs is None:
            num_logprobs = 
- Source [13]: text found — # We do not need a special case for the sampled token
    # being in the topk, since inserting dupli
- Source [14]: text found — """Appends `[n, S]` engine rows, cut to the requested width, with the
        `[n]` ranks of their s
- Source [14]: text found — width = token_ids.shape[1] if num_logprobs == -1 else num_logprobs + 1
        token_ids, logprobs =
- Source [15]: text found — """Number of log probabilities to return per output token. When set to
    `None`, no probability is
- Source [16]: text found — max_logprobs: int = Field(default=20, ge=-1)
    """Maximum number of log probabilities to return wh
- Source [17]: text found — """How many of a position's logprob candidates `/v1/chat/completions`
    returns, in the engine's o
- Source [18]: text found — class ChatCompletionLogProb(OpenAIBaseModel):
    token: str
    logprob: float = -9999.0
    bytes:
- Source [18]: text found — # Default sampling parameters for chat completion requests
    _DEFAULT_SAMPLING_PARAMS: ClassVar[di
- Source [18]: text found — logprobs=(
                self.top_logprobs
                if self.logprobs and not self.logprob_t
- Source [19]: text found — def _get_top_logprobs(
        self,
        logprobs: dict[int, Logprob],
        top_logprobs: int
- Source [19]: text found — step_token = step_top_logprobs[token_id]
                step_decoded = step_token.decoded_token

  
- Source [20]: text found — if isinstance(generator, ErrorResponse):
        return JSONResponse(
            content=generator.
- Source [23]: text found — # NOTE(woosuk): Use the original logits (before any penalties or
        # temperature scaling) for 
- Source [23]: text found — # Concatenate together with the topk.
        indices = torch.cat((token_ids, topk_indices), dim=1)

- Source [24]: text found — def _get_top_logprobs(
            self, logprobs: dict[int, Logprob], top_logprobs: Optional[int],

- Source [25]: text found — So we can specify logprobs mode to log different content in the logprobs in the response.
- Source [26]: text found — I would like vLLM's logprob to be consistent with OpenAI's behavior because logprob should reflect t
- Source [27]: text found — For each output position the engine's logprobs entry holds the sampled token first, then ranks 1..k 
- Source [27]: text found — `/v1/chat/completions` (`_get_top_logprobs`, via `chat_top_logprobs_limit`) and `/v1/responses` (`_t
- Source [28]: text found — Both returned `[sampled, rank 1, ..., rank k-1]`, dropping the true `k`-th most likely token and lis
- Source [28]: text found — With `top_logprobs=1`, every non-argmax sample reported the sampled token as the most likely token.
- Source [29]: text found — The engine's per-position logprobs hold the sampled token first and then ranks `1..k`, so `k` distin
- Source [30]: text found — The sampled token's entry seems to be prepended to the engine's top-k list without de-duplication. T
- Source [31]: text found — With `top_logprobs = k`, the engine returns, per position, the sampled token first and then ranks 1 
- Source [32]: text found — The sampled token is prepended, then `topk` tokens are appended without checking for overlap.
- Source [35]: text found — Parasail supports all parameters that vLLM supports. These parameters control the randomness, divers
- Source [36]: text found — Parasail supports all parameters that vLLM supports. These parameters control the randomness, divers
- Source [37]: text found — OpenAI-compatible chat completions API for serverless and dedicated model inference.
- Source [37]: text found — Parasail provides a fully OpenAI-compatible chat completions endpoint. Point your existing OpenAI SD

## Follow-up Questions

- On the first 4 pilot pairs (8 paid calls), does every first-position response contain exactly 20 top_logprobs entries with the sampled token first, does the content entry's log probability equal the first top-candidate log probability with no minus 9999.0 sentinel, does the listed total L sum to at most 1.0, and does the top-level provider field read Parasail?
- What vLLM release or commit, logprobs_mode setting, max_logprobs cap, and chat frontend (Python or Rust) does the Parasail parasail/fp8 endpoint actually run, and does a full-candidate diagnostic probe (top_logprobs set to minus 1 or logprob_token_ids if accepted) confirm sampled-first ordering plus rank-20 displacement when the drawn token falls outside the top 20?
- Does the OpenRouter gateway rewrite logprob values, reorder the candidate list, inject a minus 9999.0 sentinel for drawn tokens outside the top 20, or filter entries before forwarding the provider's response, and can this be confirmed by comparing a controllable reference provider's raw response with the OpenRouter-delivered response for the same request?

---
The agent's own notes, with what this report leaves out: `research_notes.md`.

*Generated by AI Inventor Pipeline*
