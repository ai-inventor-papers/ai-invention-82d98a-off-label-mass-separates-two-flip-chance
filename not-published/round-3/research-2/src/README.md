# Which tokens does the returned probability list cover?

## Overview

This artifact answers a single question for a fixed chat-completions protocol: when a request sends `top_logprobs=20` to mistralai/mistral-nemo via OpenRouter pinned to Parasail (temperature 1, top_p 1, max_tokens 16, logprobs true, top_logprobs 20, no top_k, min_p, or penalty fields), and the model's first drawn token is not among the twenty most likely candidates, what does the returned probability list hold, and what does summing it measure?

The direct result, conditional on the Parasail endpoint running stock vLLM Python chat serving with default raw log-probability mode and a maximum log-probability cap of at least 20, is as follows. The returned list holds twenty entries [19]. Those entries are a mixed set: the drawn token first, then the nineteen most likely tokens in descending probability order, with the twentieth most likely token dropped [10, 13, 17, 19]. Summing exp(logprob) over these twenty entries gives a listed mass L equal to the drawn token's probability plus the sum of the top nineteen, which undercounts the true top-twenty mass S-20 by the difference p-20 minus p-s [10, 13, 19]. The unlisted tail T = 1 minus L therefore equals the true top-twenty tail T-20 plus that same non-negative difference, so T is an upper bound on T-20 [10, 13, 19]. The experiment's 0.01 audit threshold applied to this logged T is conservative: passing implies T-20 is at most 0.01. False rejection can occur when T-20 is within threshold but T exceeds it because of the displacement excess. When the drawn token is among the top nineteen, no displacement occurs: L = S-20 and T = T-20 exactly [13, 19].

The OpenAI reference specification defines a different contract in which the list holds only the most likely tokens and the content log probability is set to minus 9999.0 when the drawn token falls outside the top twenty [7]. Stock vLLM does not follow this sentinel rule on the normal code path; it inserts the drawn token first and returns its true log probability [10, 19].

This is a source-only audit. No live response was obtained, no paid call was made, no BoolQ experiment was run, and no figure was produced. All sources were checked on 2027-01-01 UTC. The analysis is conditional on the Parasail deployed runtime (version, mode, cap, frontend) and the undocumented OpenRouter gateway behavior, neither of which was observed.

Pilot checks are specified: the first 8 calls should verify 20 entries, sampled-first placement, content-to-top-entry equality, no minus-9999 sentinel, and the top-level provider field [19]. The Parasail deployed vLLM version, logprobs_mode, max_logprobs cap, and chat frontend remain open, as does the OpenRouter gateway's treatment of log-probability values.

Not found in the listed searches: any OpenRouter documentation of sentinel injection, value rewriting, or candidate reordering [1, 3, 5]; any Parasail documentation of log-probability mode, maximum log-probability cap, or deployed vLLM version [35, 36]; any OpenRouterTeam GitHub issue or discussion about log-probability semantics.

## File roles

The workspace contains the following deliverables and supporting files.

- **research_out.json** is the published result. It holds the structured answer, source records with supporting passages, slide text, and follow-up questions.

- **research_verification.json** is the quote check. It records the automated quote check that every supporting passage in research_out.json appears as text in the saved evidence, that citations resolve to sources 1 through 37, and that no bracket-zero appears.

- **.terminal_claude_agent_struct_out.json** is the raw response. It is the unprocessed structured output from the research agent, superseded by research_out.json and research_verification.json. It is retained for provenance but is not the published result.

- **research_report.md** is the research report prose. It holds the full evidence ledger, the claim-by-claim trace through the vLLM source code and documentation, rank-case arithmetic with worked examples, version history, contradictions, vendor gaps, and confidence assessment.

- **reproducibility.md** is the reproducibility companion. It records every search query, fetched URL, tool, scope, path correction, validation step, and how to retrace the investigation offline or online.

- **README.md** is this file.

- **evidence/** is the raw evidence directory, containing 74 downloaded evidence files with a SHA-256 checksum list. It is the deliberate kept copy of selected fetched pages and source files, stored before any summarization.

- **scratch/** contains intermediate downloads, drafts, notes, and tools. It is excluded from upload, is not published, and is regenerable from the evidence directory and the build scripts it contains.

- **.aii/manifest.yaml** is the manifest file. Its entries list is empty because no heavy path in this workspace exceeds the auto-keep floor. There are no delete entries and no kept-path entries beyond the defaults.

## Contents and reading guide

**research_out.json** is the starting point for any downstream consumer. It contains:

- The structured answer, which traces the request-to-engine mapping, sampler candidate construction, dictionary deduplication, chat serialization, and rank-case arithmetic with formulas and three worked numeric examples.
- Source records (sources 1 through 37), each with URL, title, summary of what was actually read, and optional supporting passages with locators.
- Slide text fields (card_question, card_explanation, card_setup, card_caption) for display. The card_caption is empty because no figure was produced.
- Three follow-up questions: pilot verification of entry count and placement, Parasail deployed runtime configuration, and OpenRouter gateway behavior.

**research_report.md** holds the full evidence ledger organized by claim, with verbatim quoted passages and their locators, the complete request-to-response trace in numbered steps, rank-case definitions and formulas, worked examples, a table of relevant pull requests and issues with their merge status, vendor gap descriptions, and the confidence assessment.

**reproducibility.md** holds the retrieval log: the eight discovery queries with tools and result counts, every fetched URL with method and byte count, path corrections, tool and credential descriptions (names only, no values), the validation procedure, and step-by-step retrace instructions.

**evidence/** holds the raw source snapshots: OpenRouter OpenAPI JSON, endpoint JSON, rendered documentation pages, the OpenAI Markdown reference, Parasail documentation text, vLLM raw source files at main and at tags v0.36.0, v0.35.0, and v0.9.2, vLLM documentation grep extracts, GitHub API records for releases, tags, pull requests, and issues, and web search result files. The checksum list is at evidence/SHA256SUMS.txt.

## No figure

No figure was produced for this artifact because the work is a source audit with no experimental data, no model outputs, and no computed statistics to chart. The slide is text-only. The card_figure path is empty and the card_caption is empty.

The source date for all evidence is 2027-01-01 UTC.

The confidence level is conditional. The vLLM source-code analysis carries high confidence across main and the two newest stable tags (v0.36.0 and v0.35.0) and the older v0.9.2, with all four showing the same sampled-first architecture. The runtime behavior at Parasail carries medium confidence because Parasail advertises vLLM compatibility [35, 37] and lists logprobs and top_logprobs as supported [6], but does not document the deployed version, mode, or cap [35, 36]. The OpenRouter gateway behavior is undocumented [1, 3, 5]. Pilot checks are specified to narrow these gaps.

## Evidence directory and file disposition

The evidence directory is the deliberately kept raw-source copy. It contains 74 content files totaling 6,777,397 bytes (under the 10 MB auto-keep floor, so no manifest entry is needed). Each file is the text or JSON as downloaded from the stated URL, saved before any summarization or processing. The checksum list at evidence/SHA256SUMS.txt was generated after all retained evidence was assembled, around 14:02 UTC on 2027-01-01.

The scratch directory (downloads, drafts, notes, tools) is excluded from upload and is not published. It is regenerable: the notes builder script in scratch/tools can rebuild scratch/notes/sources.json from the evidence files, and the drafts in scratch/drafts are intermediate copies superseded by the published deliverables.

### Manifest

The file .aii/manifest.yaml has an empty entries list. No heavy path in this workspace exceeds the auto-keep floor or requires a delete entry. There are no delete entries and therefore nothing to restore.

## Restoring removed files

There are no delete entries in the manifest. Nothing was marked for removal, so nothing needs to be restored.

## Upload exclusions

The following files and directories are excluded from upload to the public repository:

- **scratch/** (intermediate downloads, drafts, notes, and build tools; regenerable from evidence and deliverables)
- **.repl_agent.ptylog** (runtime terminal log)
- **.aii_claude_session.json** (agent session state)
- **.aii_cost_ledger.jsonl** (cost tracking ledger)

The evidence directory and all deliverables (research_out.json, research_verification.json, research_report.md, reproducibility.md, README.md, .aii/manifest.yaml) are kept and published. No API secrets appear in any published file.

## How outputs were produced

The prose in research_out.json and research_report.md was written by the writer subagent from a structured facts brief containing the source records, quoted passages, arithmetic formulas, and version history. The writer received the facts and the target structure; it did not have access to the evidence files directly.

The automated quote check recorded in research_verification.json was run locally over the saved research_out.json and the evidence files. It verifies text presence of each supporting passage in the evidence, checks citation indices against the source list, and reports any bracket-zero or out-of-range citation. The check role is recorded in that file.

The file .terminal_claude_agent_struct_out.json is the raw structured output from the research agent, identical at creation to the published result. It is superseded by the published result and the quote check, and is retained only for provenance.

The artifact is text-only. No charts, tables as images, or figures were produced because the work is a documentation and source-code audit with no experimental data.
