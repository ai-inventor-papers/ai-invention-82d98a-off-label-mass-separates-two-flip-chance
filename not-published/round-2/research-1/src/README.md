# README

This workspace holds a documentation-only research artifact. It audits published API and engine documentation for `mistralai/mistral-nemo` on Parasail fp8, using the fixed request settings `temperature=1.0`, `top_p=1.0`, `max_tokens=16`, `logprobs=true`, `top_logprobs=20`, and the Parasail-only provider route. It makes no paid OpenRouter calls, runs no experiment, and collects no data. The user's repeated 30-question self-agreement experiment belongs to a later phase.

The central verdict is that provider-level documentation does not confirm that the returned first-token log probabilities are the full-vocabulary odds the model samples from [1][2][8][10][13][15]. The full-vocabulary reading is a conditional inference: stock vLLM defaults return raw log probabilities at these settings, and Parasail documentation says it supports all vLLM parameters, but Parasail does not guarantee its server uses those defaults [13][16][17]. The 20 listed tokens are documented as the most likely tokens of the logged distribution [1][2][8], but stock vLLM serving can put the sampled token first and displace the 20th most-likely token [22][24]. A pilot is needed before the experiment treats the listed mass `L` and unlisted tail `T = 1 - L` as odds over the full vocabulary.

## Layout

- `research_out.json` — **the published result**. It holds the structured answer with numbered citations, 25 source records with supporting passages, the card fields, and three follow-up questions.
- `research_report.md` — the full narrative audit, including the claim-by-claim findings, the protocol, the evidence tables, contradictions, and open items.
- `research_verification.json` — **the quote check**. It records a local normalized comparison of the 77 supporting passages with the captured snapshots: all 77 are valid. This is not a fresh live re-fetch of the URLs.
- `reproducibility.md` — the methods actually used: ordered search queries, fetched sources and capture times, tools, credential-free public access, and retracing steps.
- `README.md` — this guide.
- `.aii/manifest.yaml` — the heavy-path manifest, with no kept heavy paths: `entries: []`.
- `.terminal_claude_agent_struct_out.json` — the raw structured response for machine reading, **superseded by `research_out.json` as the published result**.
- `scratch/` — transient downloaded snapshots and local work files. It is not kept or published and is excluded by the upload ignore patterns; the captures are not required to read the published artifact.
- `.aii_claude_session.json`, `.aii_cost_ledger.jsonl`, and `.repl_agent.ptylog` — runtime-only records, excluded by the ignore patterns and not research deliverables.

No figure was produced: `card_figure` and `card_caption` are both empty. The audit works with text; it has no source data from which to draw a chart or table image. All cited web sources were retrieved on 2027-01-01 UTC. Their live content can change later, so dates are part of the source records.

## How to read or retrace

There is no runnable experiment or inference script here. To check the claims, read `research_out.json` with `research_report.md` alongside it; the report expands each numbered claim and the evidence. To retrace the web work, follow `reproducibility.md`, which gives the search queries in order and the fetched URLs. After newly fetching those sources, use the same normalized comparison described there for the supporting passages. A reader should expect the same conclusion if the same vendor pages and engine code still hold those statements; if Parasail publishes logprob-mode or ordering details later, the conditional part may become stronger or change.

The searches were discovery only: the first page of each result list was read, snippets were not treated as evidence, and every cited detail was checked on a fetched page or raw record. No mention of logprob semantics was found in the Parasail full documentation snapshot [15] among the 25 retrieved sources.

## Restoring removed files

There are no `delete` entries in `.aii/manifest.yaml`, so no kept file was removed and no restore command is needed. The `scratch/` directory holds only transient captures; it is excluded from publication rather than kept as a heavy artifact. To recreate those captures, run the public fetch, grep, and `curl` commands recorded in `reproducibility.md`.
