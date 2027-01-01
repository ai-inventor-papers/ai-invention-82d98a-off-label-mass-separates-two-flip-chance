The Hugging Face dataset scripts: search, preview and download commands for the ability server, with shared endpoint helpers, a prerequisite check and server requirements.
Others use: aii_hf_search_datasets.py, aii_hf_preview_datasets.py, aii_hf_download_datasets.py, check-env.sh, server_requirements.txt

What must not be broken:
- The three commands keep their CLI flags and argument order, the ability registrations aii_hf_datasets__search_datasets, aii_hf_datasets__preview_datasets and aii_hf_datasets__download_datasets, and core_search_datasets, core_preview_dataset and core_download_dataset.
- aii_hf_endpoints.py stays the shared endpoint module imported by the three scripts; check-env.sh and server_requirements.txt stay the names the ability decorator declares and the server reads.
- Downloading still requires output_dir: core_download_dataset returns "output_dir is required" and writes nothing when it is absent, while the CLI default resolves under the caller's current folder.
Tested by skills/tests/test_dataset_downloads_stay_out_of_the_skill_folder.py (output_dir refusal); search and preview have no local test beyond the layout door check.
