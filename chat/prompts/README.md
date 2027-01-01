# Prompts

Complete, auto-generated record of **every prompt the AI Inventor system gave each agent** across this run — generated at repository-upload time so it captures all steps. For the full conversation (assistant turns, thinking, tool calls and results) see the sibling `../messages/` folder.

- Run: `run_VzcwBWAkl6M9` — Off-label mass separates two flip-chance rules

Each prompt is labelled by type and timestamped, with its full untruncated body:

- **SYSTEM-USER** — the pipeline-generated role/instruction prompt placed in the user slot.
- **HUMAN-USER** — the task / human-typed message into the agent stream.
- **SKILL-INPUT** — a skill the agent loaded; its `SKILL.md` instructions, verbatim.

Layout mirrors the run's module tree: one folder per high-level phase, a `round_N/` per iteration where the phase iterates, then each module — a single-task module is one `.md` file, a parallel module (gen_plan / gen_art / gen_viz / gen_demo_art) is a folder with one `.md` per task.

## Index

- **1. create_idea** — `hypo_loop`
  - round_1
    - `chat/prompts/1_create_idea/round_1/1_gen_hypo.md` — 6 prompts
    - `2_choose_idea/` — 4 task(s)
      - `chat/prompts/1_create_idea/round_1/2_choose_idea/choose_idea.md` — 9 prompts
      - `chat/prompts/1_create_idea/round_1/2_choose_idea/draw_figure_v1_14b0c87b.md` — 6 prompts
      - `chat/prompts/1_create_idea/round_1/2_choose_idea/draw_figure_v2_0633b8d3.md` — 10 prompts
      - `chat/prompts/1_create_idea/round_1/2_choose_idea/draw_figure_v3_a158f695.md` — 7 prompts
  - round_2
    - `chat/prompts/1_create_idea/round_2/1_gen_hypo.md` — 3 prompts
    - `2_choose_idea/` — 4 task(s)
      - `chat/prompts/1_create_idea/round_2/2_choose_idea/choose_idea.md` — 5 prompts
      - `chat/prompts/1_create_idea/round_2/2_choose_idea/draw_figure_v1_085791cc.md` — 7 prompts
      - `chat/prompts/1_create_idea/round_2/2_choose_idea/draw_figure_v2_8212395d.md` — 8 prompts
      - `chat/prompts/1_create_idea/round_2/2_choose_idea/draw_figure_v3_225991ed.md` — 7 prompts
- **2. test_idea** — `invention_loop`
  - round_1
    - `chat/prompts/2_test_idea/round_1/1_gen_strat.md` — 1 prompt
    - `2_choose_strategy/` — 4 task(s)
      - `chat/prompts/2_test_idea/round_1/2_choose_strategy/choose_strategy.md` — 7 prompts
      - `chat/prompts/2_test_idea/round_1/2_choose_strategy/draw_figure_v1_24e2b010.md` — 11 prompts
      - `chat/prompts/2_test_idea/round_1/2_choose_strategy/draw_figure_v2_76e9a919.md` — 8 prompts
      - `chat/prompts/2_test_idea/round_1/2_choose_strategy/draw_figure_v3_042c2ec1.md` — 11 prompts
  - round_2
    - `chat/prompts/2_test_idea/round_2/1_gen_strat.md` — 1 prompt
    - `2_choose_strategy/` — 4 task(s)
      - `chat/prompts/2_test_idea/round_2/2_choose_strategy/choose_strategy.md` — 5 prompts
      - `chat/prompts/2_test_idea/round_2/2_choose_strategy/draw_figure_v1_08560ba5.md` — 8 prompts
      - `chat/prompts/2_test_idea/round_2/2_choose_strategy/draw_figure_v2_3317a10f.md` — 9 prompts
      - `chat/prompts/2_test_idea/round_2/2_choose_strategy/draw_figure_v3_d24a4662.md` — 8 prompts
    - `3_gen_plan/` — 3 task(s)
      - `chat/prompts/2_test_idea/round_2/3_gen_plan/gen_plan_dataset_1.md` — 3 prompts
      - `chat/prompts/2_test_idea/round_2/3_gen_plan/gen_plan_experiment_1.md` — 1 prompt
      - `chat/prompts/2_test_idea/round_2/3_gen_plan/gen_plan_research_1.md` — 2 prompts
    - `4_gen_art/` — 2 task(s)
      - `chat/prompts/2_test_idea/round_2/4_gen_art/gen_art_dataset_1.md` — 16 prompts
      - `chat/prompts/2_test_idea/round_2/4_gen_art/gen_art_research_1.md` — 10 prompts
  - round_3
    - `chat/prompts/2_test_idea/round_3/1_gen_strat.md` — 2 prompts
    - `2_choose_strategy/` — 4 task(s)
      - `chat/prompts/2_test_idea/round_3/2_choose_strategy/choose_strategy.md` — 4 prompts
      - `chat/prompts/2_test_idea/round_3/2_choose_strategy/draw_figure_v1_f5a16ed3.md` — 8 prompts
      - `chat/prompts/2_test_idea/round_3/2_choose_strategy/draw_figure_v2_4e1926e7.md` — 8 prompts
      - `chat/prompts/2_test_idea/round_3/2_choose_strategy/draw_figure_v3_46038bdf.md` — 8 prompts
    - `3_gen_plan/` — 3 task(s)
      - `chat/prompts/2_test_idea/round_3/3_gen_plan/gen_plan_dataset_1.md` — 2 prompts
      - `chat/prompts/2_test_idea/round_3/3_gen_plan/gen_plan_experiment_1.md` — 1 prompt
      - `chat/prompts/2_test_idea/round_3/3_gen_plan/gen_plan_research_1.md` — 2 prompts
    - `4_gen_art/` — 3 task(s)
      - `chat/prompts/2_test_idea/round_3/4_gen_art/gen_art_dataset_2.md` — 15 prompts
      - `chat/prompts/2_test_idea/round_3/4_gen_art/gen_art_experiment_2.md` — 15 prompts
      - `chat/prompts/2_test_idea/round_3/4_gen_art/gen_art_research_2.md` — 15 prompts
    - `chat/prompts/2_test_idea/round_3/5_choose_artifacts.md` — 4 prompts
- **3. paper** — `paper`

Not included: the steps whose results are not published.
