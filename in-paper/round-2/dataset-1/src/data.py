#!/usr/bin/env python3
"""Build the fixed BoolQ/Mistral-Nemo dataset artifact.

This is the public entry point for the chosen single dataset. It delegates to
build_dataset.py, which fetches the pinned source/tokenizer artifacts into
scratch/, verifies hashes, and writes full_data_out.json.
"""

from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from build_dataset import main

if __name__ == "__main__":
    sys.exit(main())
