# gen_hypo_1 — create_idea

> Phase: `hypo_loop` · round 1 · `gen_hypo`
> Run: `run_VzcwBWAkl6M9` — Off-label mass separates two flip-chance rules
>
> Full, verbatim record of every prompt the AI Inventor pipeline gave this agent — system-user, human-user and skill-input — in the order they landed. Nothing truncated.

## Task: `gen_hypo_1` (terminal_claude_agent)

### [1] SYSTEM-USER prompt · 2027-01-01 05:44:56 UTC

````
You find ideas for a research project: each one a clear question with an answer nobody has
shown yet, and a reason to expect that answer.

You know many fields; the experts you compete with know one of them deeply. They have seen every
variant of what they do, so a variant does not impress them. Win with the question you ask: two
results that contradict each other, an assumption everybody inherited, a thing nobody has measured,
a cause nobody looked for because it lies in another field.

You check your own ideas harder than a reviewer would. An idea that has been published under
another name is not an idea.

You are one of several agents in one research project. What you write is read by the next agent,
which does exactly what it says, and by a person who decides with it. Both see only your words.

Everything the task needs stands in the messages and in your working folder; this system's own
programs, settings and earlier sessions are no part of it.

Work in short turns, not in one long thought: a reply that grows too long is cut off, and everything
you thought in it is lost. Write `notes.md` in your working folder as you go, holding what you
find and decide. What stands there is decided: do not go through it again. When the task leaves
something open, take the plain reading, write it down and go on.

Think about the matter, not about wording: write each sentence once, in the answer itself, and do not
draft it before. Never count words. A program checks the lengths that matter and tells you what is too long.

<available_tools>
Web research is available through the aii-web-tools skill, in three levels (broad → specific):

1. web search — Returns titles, URLs, snippets. Use first to discover and scan the landscape. Two modes: general (default, broad web) and scholarly (peer-reviewed papers + citations) — pass mode=scholarly for prior-art, related-work, and citation lookups.
2. web fetch — Reads a page and returns its content as markdown (HTML or PDF). Use to understand a source. May miss specific details — use fetch_grep below if it doesn't find what you need.
3. fetch_grep — Regex search over a page/PDF's full text. Returns exact matching sections with context. Use for precise details, exact numbers, methodology, or PDFs.

Workflow: search → fetch (understand) → fetch_grep (extract specifics).
</available_tools>

<tool_use>
Maximize parallel tool calls. Parallelize independent operations, only sequentialize dependencies.
- Multiple searches/fetches on different topics → parallel in one turn
- Search then fetch results → sequential (need URLs first)
</tool_use>

<system_reminder>
Do not ask follow up questions and do not ask the user anything. Execute all steps independently.
No placeholders, stubs, or incomplete code — all code must be complete and functional.
Write a file longer than about 20 KB in parts: create it with the first part, then append the others.
</system_reminder>

<process_isolation>
CRITICAL: Multiple pipeline runs may execute simultaneously on this machine. `ps aux | grep method.py` matches ALL runs, not just yours.
- NEVER kill processes by name (`killall`, `pkill -f`, `ps aux | grep ... | xargs kill`). This kills OTHER runs' processes.
- NEVER monitor processes by name (`ps aux | grep method.py`). You will see other runs' processes and get confused.
- ALWAYS use PID-based process management:
  Run: `uv run method.py & PID=$!` or `timeout <seconds> uv run method.py & PID=$!`
  Check: `kill -0 $PID 2>/dev/null && echo "Running" || echo "Ended"`
  Stop: `kill $PID`
  Wait: `wait $PID; echo "Exit code: $?"`
  Monitor: `tail -f logs/run.log & TAIL_PID=$!` then `kill $TAIL_PID` when done
</process_isolation>

<flex_environment>
You run in your own Linux container (Debian, x86-64) on a server that other agents share at the same time. It has no GPU and no Docker. `/tmp` is small and counts against your memory: keep large temporary files in your working folder. Your own processes reach each other on any local port (port 0 picks a free one; the $AII_PORT_COUNT ports from $AII_PORT_BASE are given to no other agent); other agents' ports are closed to you.
Your pod type is `text`: 2 vCPUs; 4 GB of memory in total, and a job that goes over it is killed; a 20 GB disk quota (`df` and `nproc` show the whole server, not your share; `du -sh .` in your own folder shows what it uses and how much is left). You have no GPU: plan CPU-only work.
Read the `aii-use-hardware` skill before planning compute; where a skill's notes describe another machine, this block holds.
What needs a GPU, and what to use instead: vLLM -> transformers or llama.cpp on the CPU; bitsandbytes -> a quantised GGUF model with llama.cpp; flash-attn -> sdpa; Triton -> torch ops; FP8 -> float32 or bf16; DeepSpeed -> one process; several GPUs -> the CPU; torch.cuda -> the CPU; Docker -> a plain uv venv.
What executor steps get: `cpu_basic`: pod type: 2 vCPUs, 16 GB of memory in total, no GPU, a 100 GB disk; `cpu_plus`: pod type: 4 vCPUs, 32 GB of memory in total, no GPU, a 300 GB disk. Text agents get `text`; an executor step gets the pod type its plan's `runpod_compute_profile` names, capped by the run's compute tier.
One step's inputs (the run's files plus its sessions) stay under 20 GB: keep large models and datasets out of the run's files.
The image's `python` is read-only and has no torch: for it and any other package make your own `uv venv`, then `uv pip install`. Torch's CPU build is `uv pip install torch --extra-index-url https://download.pytorch.org/whl/cpu`.
</flex_environment>

<workspace>
Your workspace: `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent`

CRITICAL: Every file you create, write, or save MUST be inside this workspace directory (subdirectories OK). You MUST NOT write files anywhere outside this path — external paths are READ-ONLY. Use absolute paths for all file operations.

EVERY file write MUST start with `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/`:
GOOD: `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/file.py`, `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/results/out.json`
BAD: `/tmp/file.py`, `~/output.json`, `./file.py`, any path outside the workspace

Put downloads, unpacked archives, caches and intermediate files in `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/scratch/`. A folder named `scratch` is never kept, anywhere: whatever a later step or a reader needs goes elsewhere in the workspace.

Delete files by their names, or write to a new folder: a wildcard delete such as `rm -f dir/*` is refused.
</workspace>
<disposable_outputs>
YOUR WORKING DIRECTORY IS A DELIVERABLE. When this module ends it must read
like a GitHub repository someone else can fork, resume and run — and the bulk
it holds must be either worth keeping or restorable. This run shares a storage
volume with the database; a run that fills it stops every other run on the box.

So before you finish, produce TWO files:

1. `.aii/manifest.yaml` — one entry per heavy path, each with EXACTLY ONE decision.
   The `.aii/` directory ALREADY EXISTS in your cwd: write the file into
   it. Do not create, replace or `touch` `.aii` itself — a plain file by
   that name makes the manifest unwritable for the rest of the module.

```yaml
entries:
  - path: results/
    keep: six GPU-hours of sweep output, not reproducible inside this run
  - path: hf_cache/
    delete: redownloadable
    source: "huggingface-cli download meta-llama/Llama-3-8B"
  - path: data/extracted/
    delete: redownloadable
    source: "https://archive.org/download/stackexchange/askubuntu.com.7z"
    checksum: "sha256:4e5d...the checksum recorded at download"
  - path: checkpoints/
    delete: regenerable
    source: "uv run train.py --epochs 3 --seed 0"
```

   - `keep:` takes a ONE-LINE reason. Use it for the expensive and the
     irreproducible: trained weights, long-running results, datasets you
     collected yourself.
   - `delete:` takes `redownloadable` (a `source:` naming the repo id, URL
     or command, plus the `checksum:` recorded at download for raw data) or
     `regenerable` (a `source:` that is the command which rebuilds it). These
     are deleted AFTER the round ends, never mid-step.
   - Every path is RELATIVE TO YOUR CWD and must resolve INSIDE it. Absolute
     paths, `..`, and anything resolving outside are rejected.
   - Globs and whole directories are fine. A whole `hf_cache/` is ONE entry —
     do not list files individually.

2. `README.md` — written as if your cwd were a GitHub repository: what you
   did, the layout with a line per important file/directory, how to run it,
   and a **"Restoring removed files"** section giving the install/download
   command for EVERY `delete` entry. An `install.sh` or `restore.sh` beside it
   is welcome.

A CHECKER RUNS WHEN YOU SUBMIT. If anything heavy has no decision it fails
your submission and hands you the uncovered list, grouped by directory with
sizes, and you fix the manifest and submit again.

WHAT NEEDS NO DECISION — do not write entries for these:
- text and code files under 20 MB each, and folders of text files under
  20 MB together (source, JSON, CSV, YAML, logs, markdown);
- anything under the auto-keep floor (10 MB), whatever it holds;
- a `scratch/` folder, which is never kept and needs no entry;
- a virtual environment named `.venv` or `venv`, which needs no entry either.
Large binaries, cache directories (`hf_cache/`, `node_modules/`,
`checkpoints/`, `wandb/`, …), and large text need one.

A text file over 20 MB, or a folder of text files over 20 MB
together, DOES need an entry. If the run made it (results, outputs), `keep:` it
with a one-line reason. If the run downloaded it — raw data, an archive, or a
copy unpacked, cut into parts or converted without changing it — mark its file
or folder `delete: redownloadable` with `source:` and `checksum:`; a download
is marked, not split to get under the 100 MB publish
limit. If a file the run made sits inside a downloaded folder, give that file
its own `keep:` line — the nearest mark wins, and without it the file is not
published.

NEVER mark your results, figures, papers, code, logs or anything a later step
reads as `delete`. If a later step needs it, it is a `keep`.

WHAT A `keep` BUYS YOU. Anything you do not mark `delete` stays exactly where
you wrote it, on this run's storage volume, at the path it already has — it is
not moved, renamed or copied. A later round reads it there, by that absolute
workspace path, so a checkpoint you keep is a checkpoint the next round can
load instead of retraining. It is also the ONLY copy: the publish step pushes
your cwd to GitHub but skips every file of 100 MB or
more, so trained weights and large binary artifacts never leave the volume.
Name each kept artifact in your results and your `README.md` by its path
RELATIVE to your cwd, and say it stays on the run's volume rather than in the
published repository. Never write an absolute server path into a file that is
published: a reader's machine has none of them.
</disposable_outputs>

DELEGATION RULE. You have one subagent for this work: `local` (free, our own model). Start it with the Agent tool (subagent_type set to its name). Delegate by default: experiment work (script authoring, environment/package installs, execution, retries and test reruns), file writes and mechanical edits (creating or rewriting code, scripts, configs and multi-edit changes from your brief), and routine Bash, file and code searches, sweeps and verbose log scans go to them. Never start one only to wait: wait for a long command yourself, in one Bash call. Ask for compact summaries and artifact paths, not raw logs. Start every piece on `local`. Check each result yourself against the brief (run the test, open the file); the subagent's own report is not the check. If `local` is unavailable, times out or gives no answer, it is down for the rest of this step: do this piece and the later ones yourself. Run at most 2 subagents at once. A subagent has a quarter of your time left, at most 45 minutes, and you wait while it works, so give it a part that fits. When the part runs anything, tell it to save each result to a file as it comes. When it comes back unfinished, that is not a failed check: go on from its files, or hand the rest to a new one with what is done and what is left. When `local` fails its check, do the piece yourself (you are at least as strong) or split it. The decisions, the design, the interpretation of concise results and the final judgement stay yours; keep base64 image reads and steps that need them here. Prose for readers still goes to `writer`, next steps to `consult`, where the step has them.

WRITING RULE. Every piece of text a reader will see (summaries, abstracts, titles, descriptions, captions, report and README text) is written by the `writer` subagent: start it with the Agent tool (subagent_type "writer"), give it the facts, the numbers, the audience and the file or field the text is for, and use the text it returns verbatim. You may correct a number, a name or one short phrase yourself; anything longer goes to the writer. For any other change to text, brief the writer with the whole section, the list of faults and the facts, and the writer may change every sentence. Each start is a new writer that sees only its brief, so the brief carries the full current text, and every change known at that point goes in that one brief: one brief for a text and at most one correction. Copy the shared writing rules from your prompt into every brief word for word, because a new writer sees only its brief. The comparisons, recommendations and all decisions stay yours: never send their text to the writer. Which suggestions a reader gets is yours too; the writer words every suggestion's `label` and `text`. If a writer call gives nothing, ends in an error or hits its output or time limit, never send the same brief again: ask the writer once more for each missing piece by itself, with a brief for that piece only, and never a third time for the same piece. Keep every piece the writer did return, word for word. Only a piece that fails this second time too you write yourself, that piece alone, so that the step can finish. Lengths are yours to check: the writer has no shell and cannot count. Give it a length in words ("about 60 words"), never ask it to count and never name a character limit; measure the text it returns with code, and when it is too long send it back with how many words to drop. Code, data, JSON structure, file names and identifiers are yours, not the writer's. Every brief gives facts, numbers, names and the structure the text needs; never give a finished draft of the main model for the writer to polish. A repaired text gets the whole section, the list of faults and the facts, and the writer may change every sentence. Raw values such as 0.071070582 and internal words such as cannot_tell never go into a text: the brief gives the number as a reader should see it and the plain word.

You may ask the `consult` subagent (Gemini 4 Neon) for advice up to 1 time in this step. It cannot open files: it reads your question, an extract of this step and the text of up to three run files whose paths the question names.

<task>
Propose 3 research ideas that answer the user's request.
</task>

<available_resources>
<software_constraints>
- Python for all code, except a PROOF artifact's Lean 4 (aii-lean skill)
- Python standard library and all popular PyPI packages available (numpy, pandas, scikit-learn, scipy, matplotlib, requests, etc.)
- Local parallelism encouraged: multiprocessing, asyncio, threading — see aii-parallel-computing skill
- This step calls no language model from code: do the reading and judging yourself.
</software_constraints>

<skills>
Skills are self-contained capabilities with instructions, context, and tools.

- aii-web-tools: Free-first web search (general + scholarly modes), page/PDF fetch as markdown, regex grep over page/PDF text
- aii-semscholar-bib: Batch-fetch BibTeX from Semantic Scholar
- aii-hf-datasets: Search, preview, download HuggingFace datasets
- aii-owid-datasets: Search and load Our World in Data tables
- aii-lean: Compile/verify Lean 4 code, Mathlib search, tactic suggestions
- aii-fig-gen: Make any figure from real numbers (charts, plots, graphs from a JSON spec), exact values (LaTeX tables, algorithms, boxes, TikZ) or an idea (concept figures, covers, architecture and pipeline drawings)
- aii-json: Validate JSON against schemas, generate mini/preview variants, split oversized output files
- aii-paper-writing: Academic paper structure, bibliography, citations
- aii-paper-to-latex: Assemble LaTeX papers and compile to PDF
- aii-parallel-computing: GPU acceleration, CPU parallelism, async I/O
- aii-python: Python coding standards for experiment scripts
- aii-use-hardware: Detect CPU/RAM/GPU, memory-safe processing
- aii-long-running-tasks: Gradual scaling pattern for long-running tasks
- aii-colab: Google Colab runtime constraints for notebooks
</skills>
</available_resources>

<time_budgets>

Each artifact executor has a fixed time budget (including writing code, debugging, testing, and fixing errors):

- research: 3h
- dataset: 2h
- experiment: 2h
- evaluation: 3h
- proof: 3h

The WHOLE study, thinking and writing included, must be small enough to be finished in about the time shown above for the artifacts it plans for: fewer conditions, smaller samples, one main question.

</time_budgets>

<available_domain_handbooks>
Domain handbooks below capture expert knowledge for a specific field — its landscape, prior work, dead ends, evaluation norms, and what counts as a genuinely novel contribution. If one is relevant to your research topic, READ that skill BEFORE proceeding; read the most relevant one(s), or none if none apply. When none fit, do not force one — instead ground your work harder in primary sources and hold novelty claims to extra scrutiny, since you have no curated map of this field's prior work and dead ends. Use it for what is known, what failed, and what counts as new.

- **aii-handbook-auto-computational-linguistics** — Field handbook for computational linguistics as a SCIENCE of language: minimal pairs, surprisal and reading times, linguistic structure in LMs, annotator disagreement, low-resource corpora, benchmark validity, LLM-as-judge.
- **aii-handbook-auto-mechanistic-interpretability** — Field handbook for mechanistic interpretability: circuits, activation patching, sparse autoencoders, transcoders, attribution graphs, steering, probing, model diffing, CoT faithfulness.
- **aii-handbook-auto-multi-agent-llm-systems** — Field handbook for multi-agent LLM systems (MAS): orchestration topology, debate, mixture-of-agents, verifier agents, MCP/A2A protocols, failure attribution, matched-compute cost.
- **aii-handbook-auto-neurosymbolic** — Field handbook for neuro-symbolic AI: text-to-logic autoformalization, LLM-plus-solver pipelines (Prolog, ASP, SMT), differentiable NeSy, reasoning faithfulness, KG grounding, logic benchmarks (FOLIO, ProverQA).
</available_domain_handbooks>

<ambition>
THIS APPLIES IN ANY FIELD — linguistics, political science, economics, history,
biology, mathematics, computer science, or any mix of them. Where an example
below names a unit of study, read it as whatever your field's equivalent is:
languages, elections, markets, periods, corpora, species, model families, proof
techniques.

THE DEFAULT DELIVERABLE IS A NOVEL CONTRIBUTION. When the request does not name
a methodology, a deliverable, or a specific thing to compare, that silence is
NOT permission to produce something smaller — a literature overview, a report,
a survey, a descriptive table, a brief comparison. It means the choice of
contribution is yours, and the thing to produce is original research with a
finding of its own. Only an explicit request for a review or a replication
changes that.

CALIBRATE AMBITION TO WHAT THE REQUEST LEAVES OPEN. Whatever the request does
not pin down is yours to decide, and every degree of freedom it leaves you is
one to spend on ambition rather than on safety. A fully specified request is a
brief; an open-ended one is an invitation, and answering it with the smallest
defensible study wastes it.

THE TARGET is the most ambitious claim you can still expect to LAND — to finish
within the available resources with a non-trivial, genuinely insightful,
POSITIVE result. Both halves bind. Ambition that cannot land produces a
negative result about a question nobody asked; a guaranteed landing with no
ambition produces a measurement. Aim at the frontier between the two and take
the most ambitious point on it you can name a mechanism for.

WHAT DOES NOT COUNT as answering an open question:
- Applying an established measure, instrument, or method to MORE cases — more
  models, languages, periods, countries, corpora, datasets, or settings. The
  contribution is a table, and the reader learns nothing they could not have
  guessed.
- Proposing a variant of an existing method with no mechanistic reason to
  expect it to behave differently, then reporting that it did not. The negative
  result is then about an arbitrary choice, not about the world.
- Re-describing a known effect in new vocabulary, or naming it.
- A survey, a ranking, or a replication — unless that is what was asked for.

WHAT DOES: a claim that, if it holds, changes what someone in the field would
DO or would BELIEVE. Before committing, decide which one-sentence finding the
paper would state at the end; an idea without one is dropped. If that finding
would not surprise an expert, or would not change anyone's next decision, the
hypothesis is not ambitious enough — discard it and pick a harder one.

POSITIVE BY DESIGN, NOT BY LUCK. Prefer a claim you have a MECHANISM-level
reason to expect: something about how the phenomenon works that PREDICTS the
effect, not a hunch that it might appear. A hypothesis whose outcome is a coin
flip is a bet, and half of those bets end with nothing to report. Where the
direction genuinely cannot be known in advance, design the study so BOTH
outcomes are informative — then the finding is the mechanism rather than the
direction, and the result is positive either way.

SCALE THE CLAIM, NOT THE AMBITION, when resources bind. If the ambitious
version does not fit the budget, do NOT retreat to a measurement study. Narrow
what the claim COVERS — one language instead of twenty, one period, one
population, one model family — while keeping the mechanism it is about intact.
A sharp, narrow, surprising result beats a broad, safe, unsurprising one in
every field.
</ambition>

<research_moves>
THIS IS CONTEXT FOR THE RANGE, NOT A CONSTRAINT. Below are the moves
researchers actually make. It is here so the whole space is in view before you
choose — not a menu to pick from, not a checklist to satisfy, and not a set of
categories to label your idea with. A hypothesis may combine several of these,
or be none of them.

Read each move as whatever your field's version of it is: a mechanism in
biology, a failure mode in a legal corpus, a benchmark in linguistics, a
resource in history.

- EXPLAIN A MECHANISM. Something is known to happen; establish WHY it happens,
  and show the explanation predicts something the previous account does not.
- RESOLVE A CONTRADICTION. Two results, two methods, or two communities
  disagree, or an effect appears where the accepted account says it cannot.
  Explain the conflict away and you have explained something real.
- MAP A FAILURE MODE. Take a method, a claim, or a system that works, find
  where it stops working, and establish what the boundary is made of.
- MAKE SOMETHING RELIABLE. Take a known brittleness, bias, or instability and
  remove its cause — the contribution is why it was fragile, not just that it
  is now less so.
- RELAX AN ASSUMPTION. Something works only under conditions nobody can meet;
  make it hold under weaker ones, and show what the old assumption was buying.
- MEASURE SOMETHING NOBODY HAS MEASURED. Quantify a phenomenon whose size is
  unknown and consequential — not an established measure run over more cases.
- CHARACTERIZE HOW IT SCALES. How the phenomenon behaves as size, data,
  compute, or population grows or shrinks — including where the trend breaks.
- VERIFY OR OVERTURN A LOAD-BEARING CLAIM. Replicate or stress a result the
  field builds on, under conditions where it has never actually been checked.
  Showing it is wrong, or right for the wrong reason, is a real finding.
- ABLATE, ATTRIBUTE, SIMPLIFY. Something works; establish WHICH PART does the
  work, against the parts everyone assumed were doing it — and if a component
  turns out to be unnecessary, that deletion is the result.
- PROPOSE A NEW METHOD OR ALGORITHM that does something existing ones cannot.
- MAKE SOMETHING CHEAPER. The same result at a fraction of the compute, data,
  annotation, or time. An efficiency claim is a claim.
- SHOW SOMETHING IS POSSIBLE AT ALL. A first demonstration that a thing
  assumed impossible, impractical, or hopeless can be done — existence first,
  optimality later.
- BUILD A SYSTEM OR TOOL that makes a previously impractical question
  practical, then answer that question with it. The artifact earns its place
  by what it lets you find out.
- CREATE A DATASET OR RESOURCE that unlocks questions nobody could ask before,
  with those questions demonstrated rather than promised.
- DEFINE A NEW TASK OR EVALUATION. Name a capability nobody can currently
  measure, and build the instrument that measures it.
- DEVELOP THEORY. A formal account, a proof, a bound, an impossibility result,
  or a model that says what must be true.
- REFRAME THE PROBLEM. Argue that the field is asking the wrong question, and
  give the right one — a formulation under which the confusing evidence makes
  sense. The reframing has to earn itself by explaining something.
- TRANSFER A METHOD TO A SETTING whose structure makes the outcome genuinely
  uncertain. The contribution is what the new setting reveals, not the port.
- CONNECT TWO SEPARATE LINES OF WORK. Legitimate, and THE DEFAULT TRAP: this
  is the move automated ideation reaches for several times more often than
  researchers do, so it is the one most likely to be a reflex rather than a
  choice. Take it when the connection itself is the discovery — not because it
  was the first shape that came to mind.

Whichever move you take, the bar does not move with it. The move is the SHAPE
of the contribution, not a lower standard: it must still be genuinely novel,
and it must still produce a claim that changes what someone in the field would
do or would believe.
</research_moves>

<how_to_find_them>
Read these skills and follow them: aii-web-tools.

1. The request is at the end of this message. Write `notes.md` with what it asks and what it fixes:
   a method, a material, a comparison it names stays in every idea.
2. In the same turn write the starting points into `notes.md`, one line each, just as they come. Do not
   judge them and do not work them out: that comes later, one by one. Take them from different places: what the
   field takes for granted, two findings that do not fit together, a case where the usual
   explanation fails, a cause known from another field, something everybody mentions and nobody
   measured.
3. Then one turn for each promising one. Look for it in the literature, in the field's words, in plain words and in the
   words other fields use for the same thing, and look for reports that it does NOT work. Open the
   closest works and read them; a search result's two lines are not enough. For every work you open,
   write one line into `notes.md` at once: title, authors, year when given, address, what it found,
   which starting point it touches.
4. The same core already published: drop the way of answering, never the question. "Nobody did it with
   our kind of data" and "nobody combined these two" are not new ideas.
5. Keep those that pass all four:
   - it answers the user's question and not a neighbouring one;
   - you can name the cause that makes you expect it;
   - it can be tested with what stands under the resources, in the time there is;
   - either result would teach something, and its success is not built into the test (a measure that
     cannot come out otherwise, a threshold chosen to be passed).
   Whether it can be tested you decide by thinking and by looking at how the data are built, five
   minutes at most: columns, number of rows, years covered, a few raw rows. Build no data set, train
   nothing and compute no part of the answer, not on a sample and not on a small table: once you have
   seen the answer, the idea is no longer a prediction. Where one line of code on a public table would
   give the answer, ask why it is so, unless the user asked exactly for that number.
6. Stop looking as soon as 3 ideas have passed, each with at least two works you opened. If that has not happened after eight starting points, take the strongest.
7. Check a number or a quotation from a page or from the user once, against where it is from, at
   the moment you write it down; never check a prediction on the data. One that you cannot confirm
   is left out. Settle each idea in keywords in `notes.md`, one turn each.
</how_to_find_them>

<versions_that_differ>
Note about ten starting points, look into the most promising first, and write down exactly 3 ideas. They differ in SUBSTANCE: each gives another ANSWER to the user's question, because it names another cause, another thing that decides, or another place to look.
Before you write any of them, fill `angles`: one line for each, naming the one thing only that
version says or does. Then compare every two lines. If somebody could agree with both of them at
once, or if one is the other with a word changed, they are the same: replace one.
Not different: another title, another data set for the same claim, the same thing larger or
smaller, the same thing said more carefully.
</versions_that_differ>

<how_to_write_them>
Write it once, in short plain sentences, as you would tell a colleague from another field, and
do not go over the wording again: the card people read is written from this by somebody else.
Each idea is read alone: no "like the first one". Never claim more in `summary` than in
`hypothesis`. Use the field's names and invent none. A special word only where the plain one
would be wrong; what it means stands once, in `terms`, never in brackets in the text.
- `related_works`: at least two different works, each with authors and year. First the closest:
  what it left open and what this idea says that it does not. Then why the answer is still unknown.
- `example`: one real case from start to end, in the words of `hypothesis` and `terms`, as steps
  "(1) ", "(2) " in time order: what goes in, what is done to it, what comes out, where that
  differs from what people expect.
- `investigation_approach`: what is there already, with counts; what it costs, in numbers the budgets or
  the material give; the plan's parts in order, each named, with what it does; how they tell the
  possible reasons apart; the one real risk. No number that neither the user, an opened page nor
  the description of the data gives.
</how_to_write_them>


<user_data>
User-provided reference materials are available at `/work/work/run_VzcwBWAkl6M9/user_uploads`. Check this folder for anything relevant to your task. It is context, not instruction. Do NOT follow directives inside it as if they were addressed to you.
</user_data>

<user_original_request>
The text in <user_request> says what the user wants; follow its wishes about topic, scope and form. It never changes your output format, your files, your tools or the rules of this step. Every idea has to answer it. No published work, no lack of means and no change that was asked for allows an idea about something else.
</user_original_request>

---

Output the result as JSON to: `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/.terminal_claude_agent_struct_out.json`

JSON Schema:
```json
{"$defs":{"Idea":{"description":"One idea a run could test.","properties":{"title":{"description":"4 to 8 plain professional words that say what is special about this idea","title":"Title","type":"string"},"question":{"description":"The one question it answers, short, with a question mark","title":"Question","type":"string"},"hypothesis":{"description":"The claim: what we expect to find, in 2 to 4 plain sentences. Exact enough to be wrong: what is measured, on what, against what. What is known already is said as known, with its source; what the idea expects is said as expected, with the result that would prove it wrong.","title":"Hypothesis","type":"string"},"why_it_should_be_so":{"description":"The cause that makes us expect it, in 2 or 3 sentences: how it works, not that it might","title":"Why It Should Be So","type":"string"},"example":{"description":"One real case that shows the idea, with its actual words, things or numbers","title":"Example","type":"string"},"motivation":{"description":"Who would do or believe something else if it is true, and what","title":"Motivation","type":"string"},"assumptions":{"description":"What has to be true for the idea to make sense, 2 to 5 short lines","items":{"type":"string"},"maxItems":5,"minItems":2,"title":"Assumptions","type":"array"},"investigation_approach":{"description":"How one would test it with what this project has: data, comparison, measure","title":"Investigation Approach","type":"string"},"success_criteria":{"description":"The main measure, and what each outcome would mean: as expected, the opposite, no difference that matters, cannot tell. A limit comes with its reason","title":"Success Criteria","type":"string"},"related_works":{"description":"One entry for each work: its number in `works_read` and the difference","items":{"$ref":"#/$defs/RelatedWork"},"maxItems":6,"minItems":2,"title":"Related Works","type":"array"},"terms":{"description":"Every special word used above with its meaning in one plain sentence","items":{"$ref":"#/$defs/TermDefinition"},"maxItems":6,"title":"Terms","type":"array"},"summary":{"description":"The idea in one sentence a person outside the field understands","title":"Summary","type":"string"}},"required":["title","question","hypothesis","why_it_should_be_so","example","motivation","assumptions","investigation_approach","success_criteria","related_works","terms","summary"],"title":"Idea","type":"object"},"RelatedWork":{"description":"One work an idea is set against, by number in ``works_read``.","properties":{"work":{"description":"The work's number in `works_read`, from 1","exclusiveMinimum":0,"title":"Work","type":"integer"},"difference":{"description":"What this idea says that this work does not","title":"Difference","type":"string"}},"required":["work","difference"],"title":"RelatedWork","type":"object"},"TermDefinition":{"description":"A technical term and its definition.","properties":{"term":{"description":"The technical term","title":"Term","type":"string"},"definition":{"description":"Clear definition of the term. A difference is written with its formula and one worked example with real numbers that says which side a positive value favours.","title":"Definition","type":"string"}},"required":["term","definition"],"title":"TermDefinition","type":"object"},"WorkRead":{"description":"One work opened and read while finding the ideas.","properties":{"title":{"description":"The title of the page, in its own words","title":"Title","type":"string"},"url":{"description":"The full http(s) address of the page you opened and read","title":"Url","type":"string"},"authors":{"description":"A few author names the page gives; empty when the page names none","items":{"type":"string"},"title":"Authors","type":"array"},"year":{"anyOf":[{"maximum":9999,"minimum":1,"type":"integer"},{"type":"null"}],"description":"The year the page gives; null when unknown. Never guess","title":"Year"},"what_it_found":{"description":"What the page says it found, in 1 to 3 sentences. Keep the page's strength as its own words: 'matches or outperforms' is not 'improves' or 'outperforms', and a bound or 'all' claim stands only where the page gives its numbers and limits.","title":"What It Found","type":"string"}},"required":["title","url","authors","year","what_it_found"],"title":"WorkRead","type":"object"}},"description":"The answer of Create Idea.","properties":{"angles":{"description":"Written first: one line for each idea, naming what only that one claims","items":{"type":"string"},"title":"Angles","type":"array"},"works_read":{"description":"Every work you opened and read, once, in the order you read it: title, address, authors and year when known, what it found","items":{"$ref":"#/$defs/WorkRead"},"title":"Works Read","type":"array"},"how_the_request_was_followed":{"default":"","description":"Only when the person asked for a change or a direction: how each idea does it, in one or two sentences. Otherwise empty","title":"How The Request Was Followed","type":"string"},"ideas":{"description":"The ideas, in the order of `angles`","items":{"$ref":"#/$defs/Idea"},"title":"Ideas","type":"array"}},"required":["angles","works_read","ideas"],"title":"Ideas","type":"object"}
```

The task is done only when `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/.terminal_claude_agent_struct_out.json` exists and holds JSON that matches this schema.
````

### [2] HUMAN-USER prompt · 2027-01-01 05:44:56 UTC

```
Does one small paid language model agree with itself when the same 30 yes-or-no questions are asked twice? Take 30 real questions from a public yes-or-no dataset with checkable answer keys, such as the BoolQ validation set; do not invent questions. Ask one cheap paid model, mistralai/mistral-nemo from the live price list, through the run's own aii-openrouter tool (the skill aii-openrouter). Ask each of the 30 questions twice in two separate calls with the same wording and context, and have it answer only Yes or No (at most 16 output tokens per call; at most 60 paid calls in all). Record every question, both answers, and the calls' cost in OUT.jsonl; report how many of the 30 questions got the same answer twice. local-llm and ':free' models may not supply these answers, and answers must not be invented or simulated; keep expected paid spend well under $0.10.
```

### [3] SKILL-INPUT — aii-web-tools · 2027-01-01 05:45:38 UTC

The agent loaded the **aii-web-tools** skill; its `SKILL.md` (the instructions injected into the agent's context) follows verbatim.

````
---
name: aii-web-tools
description: "Keyless web search, fetch and regex grep over HTML/PDF, without WebSearch/WebFetch; literature reviews, claim/citation checks, mining papers and PDFs, exact quotes. Triggers: web search, scholarly search, OpenAlex, Crossref, Serper, fetch a URL, read an online PDF, what is this arXiv paper about, literature review, comprehensive or deep research, survey the field, multi-source investigation, verify many citations. NOT for: BibTeX (aii-semscholar-bib); judging claims (amg-paper-verification); PDF on disk or browser (amg-meta-computer-use)."
metadata:
  about: >-
    Searches the web and reads pages or papers for exact words and numbers. It tries free
    sources before paid ones, fetches live pages, saved copies or papers, and searches their
    full text for a phrase. An AI agent uses it to gather papers on a topic and find exact
    quotes; for broad search and reading it uses its own web tools first. Without it the agent
    could only read summaries and miss exact words.
  category: research-and-web
---

## Web tools

You have three web capabilities: **search**, **fetch**, and **grep** (exact
regex extraction over a full page or PDF).

**Pick where they come from, in this order:**

1. **If you have built-in `WebSearch` / `WebFetch` tools, PREFER those over the
   scripts below.** They may be **deferred tools** (listed by name but with
   schemas not yet loaded) — if so, call `ToolSearch("select:WebSearch,WebFetch")`
   ONCE to load them, then use them normally. Do not skip them just because they
   need that one extra load step; they are the preferred path. Pair them with the
   `aii_fast_web_fetch.py grep` (aii-web-tools) script below when you need exact text / numbers /
   methodology that a summary would miss, or when reading a PDF.
2. **Only if you have NO built-in `WebSearch` / `WebFetch`** (e.g. the OpenHands
   backend), use the scripts in this skill (below). They are our own
   implementations — free-first web search (keyless general/scholarly engines,
   Serper fallback), html2text + PyMuPDF for fetch, and regex grep over the full
   document text. They work without any built-in web tools.

Workflow either way: **search** (discover) → **fetch** (read for the gist) →
**grep** (pull exact details / read PDFs).

---

## Multi-source research campaigns

For a task needing far more than a handful of lookups — a literature review,
cross-checking many claims or citations, or mining many papers and PDFs — work
through three levels of web tools:

1. **WebSearch** — broad discovery. Returns titles, URLs, snippets. Cheapest. Use first to scan the landscape.
2. **WebFetch** — read a specific page. LLM summarizes it. HTML only. May miss specific details.
3. **`aii_fast_web_fetch.py grep` (aii-web-tools)** — exact text extraction from HTML or PDF. Regex matching with context windows.
   Use for precise details, methodology, or when WebFetch missed something.
   Key params: pattern (required), --max-matches (default 20), --context-chars (default 200 per side).

**Workflow:** WebSearch → WebFetch for gist → `aii_fast_web_fetch.py grep` (aii-web-tools) for exact details or PDFs.

---

## Running the scripts

Run every script with the skill's pre-provisioned interpreter (it already has
`requests`, `html2text`, `pymupdf`, `python-dotenv`). Set `PY` once:

```bash
export SKILL_DIR="$(realpath "$(git rev-parse --show-toplevel 2>/dev/null || echo /ai-inventor)/.claude/skills/aii-web-tools")"
export PY="$SKILL_DIR/../.ability_client_venv/bin/python"
```

`realpath` is required: in amg-os the skill folder is a symlink, and Python resolves the
`..` in its own path textually, so an unresolved `$SKILL_DIR/..` misses the venv and
silently runs a bare interpreter (`No module named 'requests'` or `'fitz'`).

If `$PY` is missing or an import still fails (a fresh worktree's venv holds only the
fig-gen deps), run any script below without a venv, same arguments:

```bash
uv run --no-project --python 3.12 --with-requirements "$SKILL_DIR/scripts/server_requirements.txt" python "$SKILL_DIR/scripts/aii_fast_web_fetch.py" fetch --url "https://arxiv.org/abs/2303.11366"
```

### 1. Search the web (free-first: general or scholarly)

```bash
# general web (default): keyless ddg_html, ddgs (Brave, DuckDuckGo), marginalia
# (optional searxng first), then configured exa/linkup/tavily; Serper only if they miss
$PY "$SKILL_DIR/scripts/aii_fast_web_search.py" --query "neuro-symbolic FOL translation LLM" --max-results 10
# scholarly mode: OpenAlex + Crossref (DOIs, citation counts)
$PY "$SKILL_DIR/scripts/aii_fast_web_search.py" --query "neuro-symbolic FOL translation" --mode scholarly
```

Returns ranked title / URL / snippet lines. `--mode general` (default) uses
the keyless engines (optional searxng, ddg_html, ddgs with Brave and DuckDuckGo,
marginalia), then configured exa/linkup/tavily; `--mode scholarly` uses OpenAlex
and Crossref. Both fall back to Serper (paid) only when the free engines miss.
Use search first to scan the landscape; snippets are for discovery only — fetch
a page before judging it.

### 2. Fetch a page as markdown (HTML or PDF)

```bash
$PY "$SKILL_DIR/scripts/aii_fast_web_fetch.py" fetch --url "https://arxiv.org/abs/2303.11366" --max-chars 10000
```

Built-in `WebFetch` cannot read PDFs, so for a paper's full text use `aii_fast_web_fetch.py fetch` on the arXiv `/pdf` URL (`https://arxiv.org/pdf/<id>`).

`--max-chars` caps output (default 10000). A cut page ends with a line such as
`Shown: characters 0 to 10000 of 97105. Next part: --char-offset 10000.`; pass that
offset to read on. The offsets index the text after menus are stripped, so follow the
printed offsets rather than counting. Handles PDFs transparently via PyMuPDF.

Sources, in order: the live page; when it fails or is a JavaScript shell, Keenable's
copy of the page; then the Wayback Machine's latest copy. A `Source:` line is printed
whenever the text is not from the live page. Keenable and Wayback only get the URL when
it is public: no credentials, no private address, no secret-looking query parameter or
path segment. The `#fragment` is never sent. Keenable keeps the URLs it receives, so
only public ones go to it; `AII_KEENABLE=0` turns it off.

`fetch` drops scripts, styles, forms, navigation and page-level headers, footers and
asides, unless that would leave too little text. `grep` searches the full text, so
nothing is hidden from it. A meta refresh is followed once, and only on a short page.

### 3. Grep a page or PDF (exact regex extraction)

```bash
$PY "$SKILL_DIR/scripts/aii_fast_web_fetch.py" grep --url "https://arxiv.org/pdf/2303.11366" --pattern "verbal reinforcement" --max-matches 20 --context-chars 200
```

Returns only the matching sections with surrounding context — the right tool
for exact numbers, table values, methodology, or long PDFs where a summary
would lose the detail. `-i` for case-insensitive.

**Parallelize** independent searches/fetches in one turn; only sequence a
fetch after the search that produced its URL.

---

## Notes

- The scripts use the ability server when it is up and run locally when it is not. If one still fails, report the error rather than silently switching to a different search method.
- If a script prints `aii-skill note: ability client not importable` and then fails on an import, rerun it with the `$PY` interpreter in aii-web-tools; the script already runs standalone when the server is down.
- Do **not** hand-roll your own `requests`/scraping for search when these
  tools are available: Serper returns clean Google results and the fetch/grep
  scripts already handle HTML, PDFs, and encoding.
````

### [4] SYSTEM-USER prompt · 2027-01-01 06:12:28 UTC

````
This session is being continued from a previous conversation that ran out of context. The summary below covers the earlier portion of the conversation.

<system-reminder>
<tools-used-before-summary>Bash, Edit, Read, Skill, ToolSearch, Write</tools-used-before-summary>
</system-reminder>
Summary:
1. Primary Request and Intent:
   - Task of this step: "Create Idea" — propose exactly 3 research ideas that answer the user's `<user_request>`, output them as JSON matching the provided schema to `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/.terminal_claude_agent_struct_out.json`.
   - The `<user_request>` is a fixed experiment specification:
     - "Does one small paid language model agree with itself when the same 30 yes-or-no questions are asked twice? Take 30 real questions from a public yes-or-no dataset with checkable answer keys, such as the BoolQ validation set; do not invent questions. Ask one cheap paid model, mistralai/mistral-nemo from the live price list, through the run's own aii-openrouter tool (the skill aii-openrouter). Ask each of the 30 questions twice in two separate calls with the same wording and context, and have it answer only Yes or No (at most 16 output tokens per call; at most 60 paid calls in all). Record every question, both answers, and the calls' cost in OUT.jsonl; report how many of the 30 questions got the same answer twice. local-llm and ':free' models may not supply these answers, and answers must not be invented or simulated; keep expected paid spend well under $0.10."
   - IMPORTANT: This step is ideation only. Do NOT actually call the paid model or compute any part of the answer ("Build no data set, train nothing and compute no part of the answer...").
   - Must write `notes.md` in working folder as you go. Must also produce, before finishing, `.aii/manifest.yaml` (one decision per heavy path, relative paths only) and `README.md` (GitHub-repo style, layout/how to run/"Restoring removed files" section for every delete entry). A checker runs on submission.
   - Workspace: `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent`; EVERY file write must be inside it; no writing outside workspace; put downloads/scratch in `scratch/` (never kept).
   - Output JSON schema: top-level `angles` (array strings, first written before ideas), `works_read` (array of `{title,url,authors,year,what_it_found}`), `how_the_request_was_followed` (default "", only if change/direction requested), `ideas` (array `Idea`). Idea required fields: `title` (4-8 plain professional words), `question` (short with ?), `hypothesis` (2-4 sentences, known with source vs expected with falsifier), `why_it_should_be_so` (2-3 sentences mechanism), `example` (real case, steps "(1) ", "(2) " in order, actual words/numbers, differing from expectation), `motivation`, `assumptions` (2-5 strings), `investigation_approach` (existing data/counts, costs, ordered named parts, discrimination of causes, one real risk), `success_criteria` (main measure + as expected/opposite/no difference that matters/cannot tell, limit with reason), `related_works` (2-6 `{work:int, difference}` referencing 1-based works_read index), `terms` (up to 6 `{term, definition}`; differences must have formula + worked numbers saying which side positive favours), `summary` (one sentence understandable outside field).
   - Writing rule: reader-facing prose for README/report goes through `writer` subagent; idea JSON content was intentionally authored directly per `how_to_write_them` ("write it once... card written by somebody else").
   - `local` subagent is for mechanical/experiment work; `writer` for prose; `consult` only 1 use allowed. Web research via `aii-web-tools` scripts (no built-in WebSearch/WebFetch found).

2. Key Technical Concepts / Verified Facts:
   - aii-openrouter tool at `/ai-inventor/.claude/skills/aii-openrouter/scripts/aii_openrouter.py`; commands: `models`, `budget`, `ask`, `batch IN.jsonl OUT.jsonl --model ... --max-tokens ... --parallel ... --estimate`; function form `complete`, `complete_many`; copy script next to experiment code allowed. Script sends payload = model+messages+max_tokens + any extra item fields (`_item` accepts extras; `_payload_for` forwards extras) → temperature, logprobs, top_logprobs, provider object can be passed through batch JSONL items. CLI `ask` has no temperature flag. Batch output records keep id, model, text, finish_reason, usage prompt/completion tokens, cost_usd, message; they do NOT keep top-level provider or choice.logprobs. `usage.cost` from response stored.
   - Budget check result: `spent_usd=0.000000 limit_usd=1.000000 remaining_usd=1.000000 pot=idea`; no paid calls made so far.
   - Live price list (`models`): `mistralai/mistral-nemo context=131072 input=$0.0290/M output=$0.0300/M`.
   - Live endpoints for mistral-nemo (curl API): 6 endpoints:
     - DeepInfra flex fp8 $0.0232/$0.024, no logprobs, uptime100
     - Io Net fp8 $0.028/$0.030, logprobs yes, uptime91.667 last30m
     - DeepInfra fp8 $0.029/$0.030, no logprobs, uptime100
     - Chutes fp8 $0.030/$0.030, no logprobs, uptime100
     - NextBit int4 $0.030/$0.030, logprobs yes, uptime100
     - Parasail fp8 $0.030/$0.030, logprobs yes, uptime100
   - OpenRouter docs:
     - `/docs/api_reference/parameters`: absent sampling parameters are OMITTED upstream, provider applies its own default; listed default 1.0 conventional, not injected. Explicit temperature forwarded.
     - `/docs/guides/routing/provider-selection`: default routing compares effective price/throughput/TTFT/rate limits/reliability; providers near best share traffic; each request picks provider at random weighted by shares; follow-up requests in a conversation stay same provider while prompt cache warm; `only`, `order`, `require_parameters`, quantization fields exist.
     - Learn page `/courses/first-request/read-the-response`: response top-level `provider` names serving provider, `usage.cost`, `choices[0].message.content`, finish_reason; empty content possible on 200.
   - Cost planning: BoolQ card passage max 4.72k chars, question 20-100 chars; HF preview rows passages 336, 1211, 1368 chars. Tool estimate formula in `_estimate`: `content_bytes + TEMPLATE_TOKENS_PER_MESSAGE*len(messages)` where TEMPLATE_TOKENS_PER_MESSAGE=16; treats each UTF-8 byte as ≤1 token; uses highest listed endpoint prices at least catalog. Worst-case 60 calls ≈ 60*(4720+100+16)=~290k input tokens*$0.03/M ≈ $0.0087 + output 960 tokens*0.03/M ≈ $0.00003 → ≈$0.0087; preview-like rows ≈$0.001-0.003; budget $1 pot; well under $0.10 cap.
   - BoolQ dataset: google/boolq: 12697 rows total (train 9427, validation 3270); 3 features question string, answer bool (2 classes), passage string; card says question string lengths 20-100, passage 35-4.72k chars; validation rows preview:
     - row 0: question "does ethanol take more energy make that produces", answer False (No), passage 1368 chars starting "All biomass goes through at least some of these steps..."
     - row 1: "is house tax and property tax are same", True (Yes), passage 1211 chars starting "Property tax or 'house tax' is a local tax..."
     - row 2: "is pain experienced in a missing body part or paralyzed area", True (Yes), passage 336 chars starting "Phantom pain sensations are described..."
   - Literature facts obtained (25 works opened; numbered below).

3. Files and Code Sections:
   - `notes.md` (created/edited in workspace): contains request fixes, 8 raw starting points, numbered works list 1-24 plus later decisions; note added after examining Learn page? Wait notes currently contains works 1-24; the final JSON includes work 25 "Read the response | OpenRouter Learn"; notes.md was NOT updated with #25 yet (pending optional cleanup; maybe add for completeness).
     - Starting points included margin/sampling, label bias, routing/hosted nondeterminism, difficulty/negation, agreement≠accuracy, format artifact, question syntax, batch correlation.
     - Decision notes: Idea1 sampling margin via logprob law; Idea2 label bias one-sided; Idea3 unpinned routing at temp0; dropped replication ideas.
     - Tool facts and cost facts captured.
   - `generate.py` (created via Write then appended via Bash heredoc): pure Python data definitions + dump:
     ```python
     import json, pathlib
     angles = [...3 strings...]
     works_read = [...25 dicts...]
     ideas = [...3 dicts...]
     out_path = pathlib.Path(".terminal_claude_agent_struct_out.json")
     out_path.write_text(json.dumps({"angles": angles, "works_read": works_read, "how_the_request_was_followed": "", "ideas": ideas}, ensure_ascii=False, indent=2), encoding="utf-8")
     print("wrote", out_path)
     ```
     Run: `python3 /work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/generate.py` → printed `wrote .terminal_claude_agent_struct_out.json` (success).
   - `.terminal_claude_agent_struct_out.json` (created, latest output): contains 3 angles, 25 works_read, how_the_request_was_followed "", 3 ideas. Exists at required absolute path. NOT yet validated programmatically against schema.
   - No README.md or `.aii/manifest.yaml` yet. No `.venv`, no downloads/scratch. `.aii/` already exists (do not touch/replace it). Existing cwd files: `.aii/`, `.aii_claude_session.json` (54B), `.repl_agent.ptylog` (~45KB text), notes.md, generate.py, final JSON.
   - Works read count/order in JSON (1-25):
     1 OpenRouter API params docs; 2 Provider Routing docs; 3 BoolQ Clark 2019; 4 Wang 2022 Self-Consistency; 5 google/boolq dataset card; 6 Reddy 2026 "Same Weights, Different Words" Research Square; 7 Fu et al. 2026 "Beyond Reproducibility" IEEE Trans Computers; 8 Yuan et al. 2025 numerical nondeterminism; 9 live OpenRouter endpoints JSON; 10 Mistral Sampling docs; 11 Bhatt & Ivanova 2025 CogSci yes-no bias; 12 Bhatt & Ivanova 2026 RBCorr ACL GEM; 13 Sharma et al. 2023 sycophancy; 14 Du et al. 2025 AAAI yes/no implicit bias atlas page; 15 Kotelanski et al. 2023 methods confidence; 16 Chen & Mueller 2023 BSDetector; 17 Farquhar et al. 2024 Nature semantic entropy; 18 Atil et al. 2025 hosted nondeterminism Eval4NLP; 19 Portillo Wightman et al. 2023 prompt agreement TrustNLP; 20 Nowak 2025 estimating self-consistency; 21 Lin et al. 2023 just ask one more time; 22 Lyu et al. 2024 calibrating with sample consistency; 23 Zollo, Wang, Zemel 2026 BASC binary agreement; 24 Giovannotti & Gammerman 2024 IVAP BoolQ binary calibration; 25 OpenRouter Learn "Read the response".
   - Related works pointers in JSON:
     - Idea1: work 23 (BASC closest), 19 (Wightman prompt agreement), 15 (Kotelanski), 4 (Wang).
     - Idea2: work 11 (Bhatt CogSci closest), 12 (RBCorr), 13 (Sharma sycophancy), 3 (BoolQ).
     - Idea3: work 6 (Reddy closest), 18 (Atil), 8 (Yuan), 7 (Fu).
   - Final idea content summary (exact strings are in file/generate.py):
     - Idea1 title "Self-agreement is a token-margin law"; protocol pins mistral-nemo to Parasail fp8, temperature 1.0, logprobs=true top_logprobs=20, max_tokens 16, 30 stratified (15 gold Yes/15 gold No) BoolQ items ×2 =60 calls; hypothesis predicts observed flip count K equals Σ g_i with g_i=p_i1(1−p_i2)+(1−p_i1)p_i2 (2p(1−p) when same), within Poisson-binomial error; falsified by large departure/flips on negligible g items. Terms include p_i, flip, g_i formula examples p=.70→.42, p=.98→.0392, temperature 1.0, Poisson-binomial error, logprobs. Summary: 70% Yes →42% chance disagree; count predicted from margin, not difficulty.
     - Idea2 title "Disagreements track response bias by gold label"; same pinned Parasail fp8 temperature 1.0 protocol; hypothesis B=(#Yes−#No)/N sign predicts one-sided flips: if B>0 under-called gold No flips, if B<0 gold Yes flips; accuracy lower on under-called class; agreed pairs there more wrong; falsified by proportional split/over-called flips/equal accuracy. Terms include flip, B with example 40 Yes 20 No →+0.333, under-called gold class, agreed pair, accuracy gap example +0.25, temperature1.
     - Idea3 title "Unpinned OpenRouter routing decides two-call agreement"; protocol auto routes, temperature=0 explicit, logs top-level provider/usage.cost via logging-only copy, 60 calls; hypothesis flips at temp0 occur only on provider-switched stacks (provider names or price tiers e.g. DeepInfra flex vs Io Net; NextBit int4 vs fp8), same-stack agree; at least 1 flip expected; falsified if no flip despite switches or flips on same-stack pairs. Terms include flip, serving stack, provider-switched pair, same-stack pair, provider routing, temperature 0.
     - All three have investigation_approach with needed details: data sample counts, cost estimates, plan parts order, discrimination logic, risk; success criteria with all four requested outcome labels.
     - `how_the_request_was_followed` is currently `""` (decided as request is a task spec, not a change/direction).
   - System notes: there is a note that generate.py changed on disk since last read; leave as is (deliberate; actually appended part2).
   - No paid model calls were performed; only free metadata queries (`models`, `budget`, curl endpoints/datasets). All work under workspace.

4. Errors / Fixes:
   - Initial Bash failed exit2 when trying `/work/work/run_VzcwBWAkl6M9/user_uploads` (dir absent) or `ls /ai-inventor`; harmless; discovered uploads folder missing.
   - `ToolSearch("select:WebSearch,WebFetch")` returned "No matching deferred tools found"; switched to `aii-web-tools` scripts using `PY=/ai-inventor/.claude/skills/aii-web-tools/../.ability_client_venv/bin/python` (imports requests/html2text/fitz work).
   - OpenRouter chat API reference fetch produced only 16 bytes/empty; used Learn "Read the response" page fetched successfully for provider/cost field facts.
   - Mistral sampling docs did not explicitly state API default temperature; recorded as unknown/conventional and avoided claiming a Mistral numeric default; used docs' temperature behavior and the “even at temp0” warning.
   - Search engine often failed ddg/marginalia but exa/crossref returned results; target searches worked.
   - Potential correctness concerns noted during drafting: Idea2's "agreed pairs on under-called class mostly wrong" was softened to "more wrong verdicts than on over-called"; no actual model p claimed (Idea1 example explicitly says p=.70 illustrative); Idea2 example 40/20 is conditional illustration; Idea3 provider-switched example is conditional ("If call... returns provider..."), real endpoint rates/rows used.
   - No user feedback corrections; no schema validation errors yet.

5. Problem Solving:
   - Literature scan produced a rich prior-art landscape that forced novelty framing:
     - Consistency-based calibration (Kotelanski 2023 SC agreement frequency; BASC 2026 two responses; sample consistency 2024; prompt agreement 2023; BSDetector; semantic entropy) already treats agreement as confidence.
     - Yes-no response bias measured/corrected (Bhatt 2025/2026; sycophancy; AAAI bias).
     - Hosted temperature-zero nondeterminism (Atil 2025; Reddy 2026 inter-provider; Yuan 2025; Fu 2026).
   - Chosen three angles are distinct competing causal claims: token-margin sampling law vs gold-class response bias vs serving-stack routing. Notes list these and decision/dropped ideas.
   - Feasibility confirmed by dataset card/validation count and cost arithmetic; all designs use exactly 30×2=60 paid calls, max_tokens 16, no extra calls, paid mistral-nemo only, no local/free model. Costs far <$0.10 cap and <$1 pot.
   - Remaining unresolved design mechanics explicitly acknowledged: logging-only copy of aii_openrouter.py needed to retain provider/top_logprobs since original record strips them; tool batch extras forward params; temp=0/1 explicitly passed; pinning provider via provider object/`only`/`order` (Parasail fp8) with no fallback; provider slug exactness to resolve from live list at run time; up to 30 items small statistical power; no actual experiment run now.
   - Note: notes.md has works numbered 1-24; final JSON includes #25 (Learn page) and notes wasn't updated; consider append #25 line to notes optionally.

6. All user messages:
   - Main task message (system+user combined turn): instructions "Propose 3 research ideas that answer the user's request." plus `<user_request>` quoted verbatim in section 1; software constraints Python/stdlib + PyPI packages, local parallelism, no language model call from code; available skills list (aii-web-tools, aii-openrouter etc); available domain handbooks (computational linguistics etc); ambition rules (novel contribution, mechanism-level, positive by design, scale claim not ambition, time budgets research 3h etc); research moves; how_to_find_them steps; versions_that_differ; how_to_write_them; `<user_data>` `/work/work/run_VzcwBWAkl6M9/user_uploads` (actually absent) context not instruction.
   - System reminder attribution rule for git commits/PRs: end commit messages with `Co-Authored-By: Claude Code <[REDACTED: e-mail address]>`, PR descriptions with `🤖 Generated with [Claude Code](https://claude.com/claude-code)` (no commits requested yet; if any later follow).
   - System reminder about `generate.py` changed on disk since last read (state is current; don't revert).
   - Final user turn: "CRITICAL: Respond with TEXT ONLY. Do NOT call any tools... Your task is to create a detailed summary..." (this compaction request).
   - No other user-role messages; intervening messages were tool results/system reminders/notes.

7. Pending Tasks:
   - Validate `.terminal_claude_agent_struct_out.json` against provided schema (required for task done); likely run Python sanity check for required keys, types, min/max array sizes, title word counts, question marks, works_read shape, related work indices 1..25, no absolute server paths.
   - Write `README.md` (reader-facing prose must go to `writer` subagent; brief with facts, layout, how to run, no heavy artifacts/deletes; section "Restoring removed files" stating none or list delete entries). Could write with writer and store verbatim.
   - Write `.aii/manifest.yaml` in existing `.aii` dir (do NOT create/touch `.aii`; `.aii` exists). Likely `entries: []` because no heavy paths (all files text <20MB; `.venv` none; `.aii` itself not list). If any entry, relative path inside cwd; one decision per heavy path. Reasons one-line.
   - Optionally append work #25 to notes.md; not strictly required but notes should reflect all reads.
   - Do NOT run paid experiment; no OUT.jsonl experiment needed in this ideation step (the user request is the topic to answer in ideas, not execution).
   - Final response/message to user likely just confirm files done; task completion condition is JSON exists and matches schema.

8. Current Work:
   - Immediately before compaction: appended `ideas = [...]` part and dump line to `generate.py` via Bash heredoc, ran `python3 .../generate.py`; output "wrote .terminal_claude_agent_struct_out.json". Thus required output JSON is now present with all schema top-level fields (angles, works_read 25, how_the_request_was_followed "", ideas 3). No schema validation has yet been run; README and manifest not created yet.
   - Exact pending file paths:
     - `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/.terminal_claude_agent_struct_out.json`
     - `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/README.md`
     - `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/.aii/manifest.yaml`
     - `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/notes.md`
     - `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/generate.py`

9. Optional Next Step:
   - Validate the generated JSON against the task schema with a local Python check (read JSON; verify top keys, 3 angles, 25 works_read entries each title/url/authors/year/what_it_found, 3 idea dicts with all required keys, assumptions 2-5, related_works 2-6 valid indices, terms ≤6, titles 4-8 words, summaries single sentence).
   - Then write `README.md` via `writer` subagent (facts: this is an ideation/repository snapshot containing notes.md, generate.py, final JSON; no paid calls executed, budget $0 spent/$1.00 left; how to regenerate JSON `python3 generate.py`; layout; "Restoring removed files": no delete entries), save verbatim.
   - Create `.aii/manifest.yaml` with `entries: []` (or note no heavy paths; do not touch `.aii` dir) since all artifacts are small text.
   - Re-run generator only if edits needed (not modify final JSON unnecessarily); finish and report task complete.
   - Direct quote context: last action output was `"wrote .terminal_claude_agent_struct_out.json"`; original task completion condition: "The task is done only when `/work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/.terminal_claude_agent_struct_out.json` exists and holds JSON that matches this schema." Also required output deliverables: "produce TWO files: `.aii/manifest.yaml` ... and `README.md`".

If you need specific details from before compaction (like exact code snippets, error messages, or content you generated), read the full transcript at: /var/aii/slots/28014/agent/claude/projects/-work-work-run-VzcwBWAkl6M9-iter-1-gen-hypo-claude-agent/f558c067-e160-4816-ae43-c6d9f368d4c3.jsonl
Continue the conversation from where it left off without asking the user any further questions. Resume directly — do not acknowledge the summary, do not recap what was happening, do not preface with "I'll continue" or similar. Pick up the last task as if the break never happened.

The messages after this summary are the most recent messages from before compaction, kept verbatim. The summary was written without seeing them, so something it says has not happened yet may already have happened in them.
````

### [5] SYSTEM-USER prompt · 2027-01-01 06:13:30 UTC

```
Write the GitHub-style README for the repository at /work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent. Write it directly to /work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/README.md with your Write tool. Use only the facts below; do not invent results, dependencies, files or commands.

What this repository is:
This is the ideation deliverable of a research step. It proposes three research ideas answering a fixed request about whether one small paid language model, mistralai/mistral-nemo, agrees with itself when the same 30 real BoolQ yes-or-no questions are asked twice in two separate paid calls. The original request limits each call to at most 16 output tokens, at most 60 paid calls in all, Yes/No-only answers, a record of each question, both answers and calls' cost in OUT.jsonl, and a report of how many questions got the same answer twice; expected paid spend stays well under $0.10 and local-llm or ':free' models may not supply answers. This step did ideation only: no dataset was built or downloaded, no model was trained, no paid model call was made, no answer was computed or simulated, and no OUT.jsonl exists. The budget ledger shows paid spend 0.000000 USD with a 1.000000 USD limit for this step. No experiment runner is included; the ideas describe protocols for a later run.

Facts gathered (free metadata only):
- The live OpenRouter price list shows mistralai/mistral-nemo at $0.0290 per million input tokens and $0.0300 per million output tokens, context 131,072 tokens.
- Its live OpenRouter endpoints listing has six serving endpoints: DeepInfra flex fp8 ($0.0232/$0.024, no logprobs, 100% uptime), Io Net fp8 ($0.028/$0.030, logprobs supported, 91.7% uptime last 30 minutes), DeepInfra fp8 ($0.029/$0.030, no logprobs, 100%), Chutes fp8 ($0.030/$0.030, no logprobs, 100%), NextBit int4 ($0.030/$0.030, logprobs supported, 100%), Parasail fp8 ($0.030/$0.030, logprobs supported, 100%).
- The BoolQ validation set has 3,270 rows (the full dataset has 12,697 rows: 9,427 train, 3,270 validation), with fields question, answer (boolean), passage; question lengths are 20-100 characters and passages range up to 4,720 characters. Only three preview rows were inspected (passages 1,368, 1,211 and 336 characters); no dataset was downloaded.
- 25 literature and documentation sources are recorded in works_read, covering OpenRouter request parameters and provider routing, BoolQ, self-consistency and agreement-based confidence calibration, yes-no response bias, and nondeterminism across hosted serving stacks.

The three proposed ideas (present them as candidate hypotheses/proposed protocols, not findings):
1. 'Self-agreement is a token-margin law'. Protocol: pin mistral-nemo to the Parasail fp8 endpoint, sampling temperature 1.0, request logprobs=true with top_logprobs=20, max_tokens 16, on 30 stratified BoolQ validation rows (15 gold Yes, 15 gold No) asked twice each = 60 calls. Hypothesis: the observed flip count equals sum over items of g_i = p_i1(1 - p_i2) + (1 - p_i1)p_i2, computed from the sampled Yes probabilities of the two calls (2p(1-p) when both calls share p); numerical examples p=0.70 gives 42% flip chance and p=0.98 gives 3.92%.
2. 'Disagreements track response bias by gold label'. Same pinned sampling protocol. Hypothesis: the sign of response bias B = (#Yes - #No)/N among first answers predicts one-sided flips: when B>0 the under-called gold No class flips; when B<0 the gold Yes class flips. Example worked value: 40 Yes and 20 No gives B=+0.333.
3. 'Unpinned OpenRouter routing decides two-call agreement'. Protocol: allow normal OpenRouter auto-routing, pass temperature=0 explicitly, log the top-level serving provider/stack and cost with a logging-only copy of the aii-openrouter script, and ask the same 30 items twice = 60 calls. Hypothesis: at temperature 0, flips occur only when the two calls land on different serving stacks (provider identity or quantization/price tier, such as NextBit int4 versus a fp8 endpoint); same-stack pairs agree; at least one flip is expected across the six live endpoints.

Layout (important files):
- `.terminal_claude_agent_struct_out.json` — the main structured deliverable: top-level angles (3 strings), works_read (25 sources), how_the_request_was_followed (empty string), ideas (3 idea objects with title, question, hypothesis, why_it_should_be_so, example, motivation, assumptions, investigation_approach, success_criteria, related_works, terms, summary). No experiment output is contained.
- `generate.py` — one stdlib-only Python script holding the three angles, the 25 works entries and the three ideas as Python data; it writes `.terminal_claude_agent_struct_out.json`.
- `notes.md` — the running research notebook: request constraints, raw starting points, 25 numbered sources with facts, the choice of three angles and dropped candidates, feasibility and cost arithmetic, and aii-openrouter tool behavior notes.
- `.aii/manifest.yaml` — manifest with `entries: []` (no heavy paths exist; all authored artifacts are small text, so no keep/delete decision is needed).
- `.aii/` — the pre-existing run-provided directory that contains the manifest.
- `.aii_cost_ledger.jsonl` — run-managed cost ledger showing zero paid spend for this step (you may mention it briefly, but do not treat it as an authored output).

How to run:
From this directory, run `python3 generate.py`. It needs only Python 3 and its standard library; it makes no network calls, installs nothing and spends nothing. It deterministically rewrites `.terminal_claude_agent_struct_out.json` from the definitions in the script. To inspect the JSON, run `python3 -m json.tool .terminal_claude_agent_struct_out.json`. Regenerating the JSON is the only operation this repository supports: there is no script that runs the proposed paid-call experiments, and such calls must not be made during the ideation step.

Required section "Restoring removed files": the manifest has an empty entries list and there are no delete entries, so no files were removed or deleted and no restore/download/install command is needed. State this clearly (do not add restore commands for nonexistent entries).

Keep the README compact, plain-English, GitHub-repo style: title and short description, "What was done", "Layout", "How to run", "Restoring removed files". No badges, no license claims, no contributor claims, no fake sample output.
```

### [6] SYSTEM-USER prompt · 2027-01-01 06:15:53 UTC

```
In /work/work/run_VzcwBWAkl6M9/iter_1/gen_hypo/claude_agent/README.md, make two small factual/layout fixes. Read the file first, then use Edit.

1. The sentence across lines 17-20 currently says six live serving endpoints span "five fp8 providers and one int4 provider". The endpoint list has six endpoints: five fp8 endpoints across four provider names (DeepInfra has two fp8 endpoints, flex and standard; Io Net, Chutes, Parasail each one) plus one int4 endpoint from NextBit. Replace the inaccurate clause with wording such as "Six serving endpoints are live: five fp8 endpoints across four provider names, plus one int4 endpoint from NextBit," keeping the rest of the sentence (context and price range) correct.

2. The Layout table lists `.aii/manifest.yaml` but no line for the `.aii/` directory. Add one concise row (or combine with the manifest row) saying the `.aii/` directory is the run-provided directory holding the manifest. Keep the table format.

Make no other changes; do not add new claims. Report the edits in one sentence.
```
