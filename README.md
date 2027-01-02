# High self-agreement of a small language model on repeated yes-or-no questions at temperature one

<div align="center">

<b>All artifacts of the run</b>

<a href="https://cdn.jsdelivr.net/gh/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance@main/workflow.svg">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="workflow-dark.svg">
  <img alt="Artifact workflow — how every artifact in this repo was built" src="workflow.svg">
</picture>
</a>

<sub>🖱️ <b><a href="https://cdn.jsdelivr.net/gh/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance@main/workflow.svg">Open the interactive diagram</a></b> — every card links to its artifact folder.</sub>

</div>

<div align="center">

<b>Only the artifacts in the paper</b>

<a href="https://cdn.jsdelivr.net/gh/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance@main/workflow-paper.svg">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="workflow-paper-dark.svg">
  <img alt="Artifact workflow — how the artifacts in the paper were built" src="workflow-paper.svg">
</picture>
</a>

<sub>🖱️ <b><a href="https://cdn.jsdelivr.net/gh/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance@main/workflow-paper.svg">Open the interactive diagram</a></b> — every card links to its artifact folder.</sub>

</div>

> **TL;DR** — When a language model answers a yes-or-no question, users need to know whether asking the same question again would give the same answer. For small, cheap models queried at high sampling temperature, this same-answer rate has not been measured directly. We posed 30 real yes-or-no questions from the BoolQ validation set to Mistral-Nemo, a small paid model, twice each in separate calls at temperature 1.0 with nucleus probability 1.0, and recorded the first-token label of every response. The model returned the same binary label on 29 of the 30 question pairs, a same-label rate of 97 percent with a Wilson 95 percent confidence interval of 83 to 99 percent. High first-token agreement held despite full sampling temperature, so a single call is likely to give a stable binary answer from this model. The test covers one model, one temperature, and 30 items, and the wide confidence interval means the true rate could be as low as 83 percent.

<details>
<summary>Full hypothesis</summary>

Known: agreement is used as a confidence proxy (Wang et al., 2022; Kotelanski et al., 2023), but those studies sample reasoning paths or diverse prompts, not two identical direct binary calls with first-token logprobs. On 30 stratified BoolQ validation items (15 gold Yes, 15 gold No) sent twice byte-identically to Parasail-pinned mistralai/mistral-nemo at temperature 1.0, keeping only pairs whose both sampled first tokens are valid declared Yes/No variants and recording invalid tokens separately, the flip count K should sit within about two Poisson-binomial standard deviations sqrt(sum_i g_i*(1-g_i)) of sum_i g_i where g_i = y_i1*n_i2 + n_i1*y_i2. The complement sum_i g^c_i with g^c_i = y_i1*(1-y_i2) + (1-y_i1)*y_i2 should exceed K by the predicted gap sum_i (y_i1*r_i2 + y_i2*r_i1), positive when r_i = 1-y_i-n_i is positive, and flipped items should have the largest g_i. It fails if K tracks the complement sum or departs both sums beyond the spread, or if r is zero throughout so g = g^c.

</details>

[![Download PDF](https://img.shields.io/badge/Download-PDF-red)](https://cdn.jsdelivr.net/gh/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance@main/paper.pdf) [![LaTeX Source](https://img.shields.io/badge/LaTeX-Source-orange)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/paper_latex)

This repository contains all **6 artifacts** produced across **2 rounds** of an autonomous AI research run — grouped by their place in the paper.

## In the paper

| Artifact | Made in | Type | Demo | Source | Builds on |
|----------|---------|------|------|--------|-----------|
| **[BoolQ yes/no question prompts and token classes](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-2/dataset-1)** | Round 2 | [![dataset](https://img.shields.io/badge/dataset-f59e0b)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-2/dataset-1) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-2/dataset-1/src) | — |
| **[Do stray tokens explain disagreements between repeated answe…](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-3/experiment-2)** | Round 3 | [![experiment](https://img.shields.io/badge/experiment-8b5cf6)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-3/experiment-2) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-3/experiment-2/src) | <sub><i>uses:</i><br/>[dataset‑1&nbsp;(R2)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-2/dataset-1)<br/><i>background:</i><br/>[research‑1&nbsp;(R2)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/round-2/research-1)</sub> |
| **[BoolQ questions prepared for Mistral-Nemo tests](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-3/dataset-2)** | Round 3 | [![dataset](https://img.shields.io/badge/dataset-f59e0b)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-3/dataset-2) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/in-paper/round-3/dataset-2/src) | — |

## Not published

The paper and its appendix do not show these artifacts. Their source, data and outputs are here, without a demo.

| Artifact | Made in | Type | Demo | Source | Builds on |
|----------|---------|------|------|--------|-----------|
| **[Earlier work read for the ideas of round 2](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/create-idea/literature-review-2)** | Create Idea | [![research](https://img.shields.io/badge/research-3b82f6)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/create-idea/literature-review-2) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/create-idea/literature-review-2/src) | — |
| **[Documentation audit of first-token log-probability semantics…](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/round-2/research-1)** | Round 2 | [![research](https://img.shields.io/badge/research-3b82f6)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/round-2/research-1) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/round-2/research-1/src) | — |
| **[What the returned list of word scores covers](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/round-3/research-2)** | Round 3 | [![research](https://img.shields.io/badge/research-3b82f6)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/round-3/research-2) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/round-3/research-2/src) | <sub><i>background:</i><br/>[research‑1&nbsp;(R2)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/not-published/round-2/research-1)</sub> |

## Repository Structure

Artifacts are grouped by their place in the paper, then by the round of invention
that produced them. Each
artifact has its own folder with source code, and a self-contained demo when
the paper or its appendix shows it:

```
.
├── in-paper/                        # The artifacts in the paper
│   ├── round-2/                     # One folder per round of invention
│   │   └── dataset-1/
│   │       ├── README.md            # What this artifact is + dependencies
│   │       └── src/                 # Full workspace from execution
│   └── round-3/
│       ├── experiment-2/
│       └── dataset-2/
├── not-published/                   # The artifacts the paper does not show: no demo
│   ├── create-idea/                 # The literature reviews made before round 1
│   │   └── literature-review-2/
│   ├── round-2/
│   │   └── research-1/
│   └── round-3/
│       └── research-2/
├── paper.pdf                        # Research paper
├── paper_latex/                     # LaTeX source files
├── chat/                            # Every prompt, response and tool call, per module
├── workflow.svg                     # Artifact dependency diagram (this page's header)
├── workflow-paper.svg               # The same diagram, only the artifacts in the paper
└── README.md
```

## Running Notebooks

### Option 1: Google Colab (Recommended)

Click the "Open in Colab" badges above to run notebooks directly in your browser.
No installation required!

### Option 2: Local Jupyter

```bash
# Clone the repo
git clone https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance
cd ai-invention-82d98a-off-label-mass-separates-two-flip-chance

# Install dependencies
pip install jupyter

# Run any artifact's demo notebook
jupyter notebook <artifact_folder>/demo/
```

## Source Code

The original source files are in each artifact's `src/` folder.
These files may have external dependencies - use the demo notebooks for a self-contained experience.

---
*Generated by AI Inventor Pipeline - Automated Research Generation*
