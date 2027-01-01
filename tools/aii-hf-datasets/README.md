The Hugging Face datasets skill: SKILL.md gives the dataset discovery, preview and download workflow, and scripts/ holds the ability-server commands and requirements.
Others use: SKILL.md, scripts/

What must not be broken:
- SKILL.md stays the skill loader's instruction file with its frontmatter, triggers and workflow intact; this README costs no agent until opened.
- scripts/ keeps the search, preview and download entry points and their CLI flags; task_categories.md stays the task-category notes.
Tested by skills/tests/test_dataset_downloads_stay_out_of_the_skill_folder.py (download requires output_dir).
