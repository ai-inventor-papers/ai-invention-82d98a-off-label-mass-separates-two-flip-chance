---
name: aii-openrouter
description: "Calls the run's paid language models through aii-server or its free local model, with prices, budget, one-shot asks, resumable estimates and batches. Use whenever an experiment or evaluation must call a language model. NOT for your own reading or writing (use a subagent)."
metadata:
  about: >-
    Answers questions with AI models within shared experiment money. An AI agent uses it when an
    experiment or evaluation must ask a model one or many questions. It shows spent and left
    money and refuses paid calls once spent; the guide says try the free local model first where
    it fits and optionally estimate cost. Without it agents could waste money or invent answers
    if money or a model is missing.
  category: research-and-web
---

## What it is and the money

Aii-openrouter is one Python script with no dependencies that calls the run's language models
through aii-server. It reads `OPENROUTER_BASE_URL` and `OPENROUTER_API_KEY` only from the run's
environment and never prints them. When the environment has no key or address, or the run has
no OpenRouter key, the script stops with one sentence and no model is called.

The money belongs to the run. On the owner's own OpenRouter key the owner sets the amount for
LLM calls while artifacts are made, $10 by default, which the Test Idea experiments share.
Any other paid call with that key is refused. On the built-in key each phase has its own amount
set by the account's role; the Test Idea experiments share theirs (a regular account gets $7,
a superuser $20).

`budget` shows spent, limit, what is left and the pot of the amount the step's calls come from.
The money is shared by all experiments of the run. Once it is spent, every paid call is refused;
`:free` models and `local-llm` cost nothing and still work.

## Order of work

Try `local-llm` first where it fits; it is free and not counted, and it takes pictures as base64 data
URLs, up to 16 MiB in one request. Try a `:free` model where one fits; it never bills. Look up prices
with `models`. Run `batch --estimate` before spending. Run a few items first, then the whole batch.

## Commands

Find the skill folder:

```bash
SKILL="$(git rev-parse --show-toplevel 2>/dev/null || echo /ai-inventor)/.claude/skills/aii-openrouter"
```

```bash
# List paid models matching words, cheapest first, with context and prices per million tokens
python3 "$SKILL/scripts/aii_openrouter.py" models --limit 20
# Show spent, limit, what is left and the pot of the step's calls
python3 "$SKILL/scripts/aii_openrouter.py" budget
# Ask one model one question
python3 "$SKILL/scripts/aii_openrouter.py" ask --model <model> "Question?"
# Estimate a batch without sending POSTs; omit --estimate to run it
python3 "$SKILL/scripts/aii_openrouter.py" batch IN.jsonl OUT.jsonl --model <model> --max-tokens 512 --parallel 4 --estimate
```

Function form: copy the script next to the experiment's code, then import it.

```bash
cp "$SKILL/scripts/aii_openrouter.py" .
```

```python
from aii_openrouter import complete, complete_many
answer = complete([{"role": "user", "content": "Question?"}], model="<model>", max_tokens=512)
records = complete_many([{"id": "q1", "messages": [{"role": "user", "content": "Question?"}]}],
                        "OUT.jsonl", model="<model>", max_tokens=512, parallel=4)
```

`complete` returns one answer record. `complete_many` returns the records the output file holds.

## Rules

A refusal that concerns one model's price stops that model's items: the first fails with the
server's reason and the rest of that model fail unsent with the same reason, while other models,
':free' items and `local-llm` items go on. If every batch item failed for money, the command
exits 3 and `complete_many` raises the refusal. A refusal of this run or phase's spent pot stops
all paid calls still queued or in flight: ':free' items and `local-llm` items still run. Do not
rerun the batch after a refusal. The script prints each server refusal message once: it says why
the run refused the call, such as the money is spent, this model's price cannot fit, this key
may not pay for this use, or the run has no OpenRouter key. A wait on a key's own OpenRouter
limit is not a refusal; the script retries it a bounded number of times. Never invent, estimate
or simulate a model's answers. An empty paid answer is kept as a record, with the cost the
response reports in its usage, including empty `choices` that names a cost; empty free or local
answers fail that item. When the money or the model is missing, narrow the experiment and say
so in the results. Keep OUT.jsonl with the artifact; it is the evidence. The copied script goes
with the experiment's code.
