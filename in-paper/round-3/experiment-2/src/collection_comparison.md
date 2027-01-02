# Collection comparison (program-computed, no model)

- Collection: **BoolQ validation stratified 30-question set for the repeated-sampling flip experiment**
- Artifact: round-3/experiment-2 (round 3, id art_VkKmyIYKj1sY)
- What one item is: one BoolQ validation row: a passage and a yes-or-no question, asked twice under one prompt template
- How items were chosen: Stratified SHA-256 draw from google/boolq (config default, split validation, revision 35b264d03638db9f4ce671b711558bf7ff0f80d5) with seed boolq-offlabel-30: within each gold stratum (Yes and No separately), order zero-based validation row indices by SHA-256('<seed>:<decimal row index>') and take the first 15 gold Yes indices and the first 15 gold No indices; N=30; fold k=1.
- Items: 30; records: 60

No other readable collection file was found in this run, so nothing was compared.
Matching: Items are matched by id together with the same address or title, or by title alone; an item written under two different names can be missed.

Claim rule: When shared_item_count is greater than 0, a sentence that calls these collections separate or independent is WRONG; the source files below support the shared items and shares.
