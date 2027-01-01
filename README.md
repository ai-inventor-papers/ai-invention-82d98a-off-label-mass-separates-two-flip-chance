# Off-label mass separates two flip-chance rules

<div align="center">

<a href="https://cdn.jsdelivr.net/gh/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance@main/workflow.svg">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="workflow-dark.svg">
  <img alt="Artifact workflow — how every artifact in this repo was built" src="workflow.svg">
</picture>
</a>

<sub>🖱️ <b><a href="https://cdn.jsdelivr.net/gh/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance@main/workflow.svg">Open the interactive diagram</a></b> — every card links to its artifact folder.</sub>

</div>

> **Hypothesis** — Known: agreement is used as a confidence proxy (Wang et al., 2022; Kotelanski et al., 2023), but those studies sample reasoning paths or diverse prompts, not two identical direct binary calls with first-token logprobs.

<details>
<summary>Full hypothesis</summary>

Known: agreement is used as a confidence proxy (Wang et al., 2022; Kotelanski et al., 2023), but those studies sample reasoning paths or diverse prompts, not two identical direct binary calls with first-token logprobs. On 30 stratified BoolQ validation items (15 gold Yes, 15 gold No) sent twice byte-identically to Parasail-pinned mistralai/mistral-nemo at temperature 1.0, keeping only pairs whose both sampled first tokens are valid declared Yes/No variants and recording invalid tokens separately, the flip count K should sit within about two Poisson-binomial standard deviations sqrt(sum_i g_i*(1-g_i)) of sum_i g_i where g_i = y_i1*n_i2 + n_i1*y_i2. The complement sum_i g^c_i with g^c_i = y_i1*(1-y_i2) + (1-y_i1)*y_i2 should exceed K by the predicted gap sum_i (y_i1*r_i2 + y_i2*r_i1), positive when r_i = 1-y_i-n_i is positive, and flipped items should have the largest g_i. It fails if K tracks the complement sum or departs both sums beyond the spread, or if r is zero throughout so g = g^c.

</details>

This repository contains all **6 artifacts** produced across **2 rounds** of an autonomous AI research run — round by round, exactly in the order they were invented.

## Create Idea

| Artifact | Type | Demo | Source | Builds on |
|----------|------|------|--------|-----------|
| **[Earlier work read for the ideas of round 2](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/create-idea/literature-review-2)** | [![research](https://img.shields.io/badge/research-3b82f6)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/create-idea/literature-review-2) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/create-idea/literature-review-2/src) | — |

## Round 2

| Artifact | Type | Demo | Source | Builds on |
|----------|------|------|--------|-----------|
| **[BoolQ yes/no question prompts and token classes](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-2/dataset-1)** | [![dataset](https://img.shields.io/badge/dataset-f59e0b)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-2/dataset-1) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-2/dataset-1/src) | — |
| **[Documentation audit of first-token log-probability semantics…](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-2/research-1)** | [![research](https://img.shields.io/badge/research-3b82f6)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-2/research-1) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-2/research-1/src) | — |

## Round 3

| Artifact | Type | Demo | Source | Builds on |
|----------|------|------|--------|-----------|
| **[Do stray tokens explain disagreements between repeated answe…](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-3/experiment-2)** | [![experiment](https://img.shields.io/badge/experiment-8b5cf6)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-3/experiment-2) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-3/experiment-2/src) | <sub><i>uses:</i><br/>[dataset‑1&nbsp;(R2)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-2/dataset-1)<br/><i>background:</i><br/>[research‑1&nbsp;(R2)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-2/research-1)</sub> |
| **[BoolQ questions prepared for Mistral-Nemo tests](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-3/dataset-2)** | [![dataset](https://img.shields.io/badge/dataset-f59e0b)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-3/dataset-2) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-3/dataset-2/src) | — |
| **[What the returned list of word scores covers](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-3/research-2)** | [![research](https://img.shields.io/badge/research-3b82f6)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-3/research-2) | — | [![Source Code](https://img.shields.io/badge/Source_Code-2962FF)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-3/research-2/src) | <sub><i>background:</i><br/>[research‑1&nbsp;(R2)](https://github.com/ai-inventor-papers/ai-invention-82d98a-off-label-mass-separates-two-flip-chance/tree/main/round-2/research-1)</sub> |

## Repository Structure

Artifacts are grouped by the round of invention that produced them. Each
artifact has its own folder with source code and a self-contained demo:

```
.
├── create-idea/                     # The literature reviews made before round 1
│   └── literature-review-2/
│       ├── README.md                # What this artifact is + dependencies
│       └── src/                     # Full workspace from execution
├── round-2/                         # One folder per round of invention
│   ├── dataset-1/
│   └── research-1/
├── round-3/
│   ├── experiment-2/
│   ├── dataset-2/
│   └── research-2/
├── tools/                           # Helper scripts that the artifacts' code runs
├── chat/                            # Every prompt, response and tool call, per module
├── workflow.svg                     # Artifact dependency diagram (this page's header)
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
