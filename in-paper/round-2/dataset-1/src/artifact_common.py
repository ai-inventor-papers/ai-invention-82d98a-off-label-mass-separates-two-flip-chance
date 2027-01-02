"""artifact_common.py

Shared constants, exact spec strings, formulas, normalization, and truncation
helpers for the pinned BoolQ validation dataset artifact (artifact_id
"dataset_iter2_dir2_1").  Importing this module executes no I/O: it only defines
constants and pure helper functions.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

# ---------------------------------------------------------------------------
# Artifact identity / build constants
# ---------------------------------------------------------------------------
ARTIFACT_ID = "dataset_iter2_dir2_1"
ARTIFACT_TYPE = "dataset"
BUILD_STATUS_OK = "ok"
BUILD_STATUS_FAILED = "failed"

# ---------------------------------------------------------------------------
# Pinned dataset constants (google/boolq, default config, validation split)
# ---------------------------------------------------------------------------
DATASET_REPO = "google/boolq"
DATASET_CONFIG = "default"
DATASET_SPLIT = "validation"
DATASET_REVISION = "35b264d03638db9f4ce671b711558bf7ff0f80d5"
OUTPUT_DATASET_NAME = DATASET_REPO
OUTPUT_SCHEMA_FORMAT = "exp_sel_data_out"

PARQUET_PATH = "data/validation-00000-of-00001.parquet"
PARQUET_SIZE_BYTES = 1257630
PARQUET_SHA256 = "52355d11524b4b874a9b9dcc278feb10f672d52c4f4eff9872e695ede59820f8"

ROWS_TOTAL = 3270
GOLD_YES = 2033
GOLD_NO = 1237

PASSAGE_MAX_CHARS = 4781
PASSAGE_MIN_CHARS = 38

EXPECTED_FULL_POOL_FINGERPRINT_SHA256 = (
    "61376c13b712121b6f271468e0725681060885b3d7c6b7dc6da62b434e214524"
)

FULL_POOL_FINGERPRINT_RULE = (
    "SHA-256 over UTF-8 bytes of '\\n'.join(json.dumps([question, passage, "
    "bool(answer)], ensure_ascii=False, separators=(',',':')) for each row in "
    "native validation order); no trailing newline"
)

ROW_ORDER_TEXT = "native validation order with row_index 0..3269"

DATASET_FIELDS = ["question", "answer", "passage"]
DATASET_FIELD_TYPES = {"question": "string", "answer": "boolean", "passage": "string"}

# ---------------------------------------------------------------------------
# Dataset card constants (README.md at the pinned revision)
# ---------------------------------------------------------------------------
DATASET_CARD_PATH = "README.md"
DATASET_CARD_SIZE_BYTES = 6570
DATASET_CARD_SHA256 = (
    "07447668f46c7c1e62e24b650ea2a73f1ab34f2b3759b1587c7b7a81b4bf1cf4"
)
DATASET_CARD_LOCAL_COPY = "provenance/boolq_card_at_revision.md"

EXPECTED_LICENSE = "cc-by-sa-3.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/3.0/"
LICENSE_TEXT = "BoolQ is released under the Creative Commons Share-Alike 3.0 license."

CITATION_SHORT = (
    "Clark et al. 2019, BoolQ: Exploring the Surprising Difficulty of Natural "
    "Yes/No Questions (NAACL 2019)"
)
PAPER_URL = "https://arxiv.org/abs/1905.10044"
SOURCE_REPOSITORY_URL = "https://github.com/google-research-datasets/boolean-questions"

EXPECTED_CITATION_BLOCK = """@inproceedings{clark2019boolq,
  title =     {BoolQ: Exploring the Surprising Difficulty of Natural Yes/No Questions},
  author =    {Clark, Christopher and Lee, Kenton and Chang, Ming-Wei, and Kwiatkowski, Tom and Collins, Michael, and Toutanova, Kristina},
  booktitle = {NAACL},
  year =      {2019},
}"""

CITATION_REQUIRED_SUBSTRINGS = ("clark2019boolq", "NAACL")

CARD_LICENSE_SOURCE_TEXT = (
    "HF dataset card README.md at pinned revision (YAML frontmatter + Licensing "
    "Information section); card sha256 "
    + DATASET_CARD_SHA256
)

# ---------------------------------------------------------------------------
# Skill-download (scratch) JSON constants
# ---------------------------------------------------------------------------
DEFAULT_POOL_FILE_REL_PATH = (
    "scratch/datasets/full_google_boolq_default_validation.json"
)
EXPECTED_SKILL_DOWNLOAD_SHA256 = (
    "4804db2df1aa9256002c00f228ddf63a3f269d0b69f1f6e6e9f9007aeb5f21d0"
)
EXPECTED_SKILL_DOWNLOAD_SIZE_BYTES = 2133121

# ---------------------------------------------------------------------------
# Tokenizer constants (Mistral-Nemo Instruct primary; Base comparison)
# ---------------------------------------------------------------------------
TOKENIZER_REPO = "mistralai/Mistral-Nemo-Instruct-2407"
TOKENIZER_REVISION = "04d8a90549d23fc6bd7f642064003592df51e9b3"
BASE_REPO = "mistralai/Mistral-Nemo-Base-2407"
BASE_REVISION = "a4477a2f977929a969745b69bbd62e03043551a5"

EXPECTED_TOKENIZER_CLASS = "MistralCommonBackend"
EXPECTED_BACKEND = "mistral_common"
EXPECTED_BACKEND_TOKENIZER_CLASS = "MistralTokenizer"
EXPECTED_BACKEND_TOKENIZER_VERSION = "v3"
EXPECTED_TEKKENIZER_CLASS = "Tekkenizer"
EXPECTED_TEKKENIZER_VERSION = "v3"

EXPECTED_VOCAB_SIZE = 131072
EXPECTED_TOKENIZER_LEN = 131072
EXPECTED_GET_VOCAB_ENTRIES = 130044
EXPECTED_SPECIAL_IDS_COUNT = 1000
EXPECTED_SPECIAL_IDS_MIN = 0
EXPECTED_SPECIAL_IDS_MAX = 999
EXPECTED_ID_MIN = 0
EXPECTED_ID_MAX = 131071
EXPECTED_IDS_ENUMERATED = 131072

EXPECTED_CLASS_COUNTS = {"Yes": 6, "No": 6}
EXPECTED_TABLE_SHA256 = (
    "50b55c97cf96dda6c4d527b17f37bba9a9b54f6fd53579f0aa923c832664f645"
)

# Tokens adjoined to tokens.json cross-check (tokenizers.Tokenizer.from_file)
EXPECTED_TOKENIZER_JSON_VOCAB_SIZE = 131072

# Expected tokenizer artifacts (sizes/sha256 verified at pinned revision).
# Order matches the spec's "files" list.
TOKENIZER_FILE_SPECS = [
    {
        "filename": "tekken.json",
        "expected_size_bytes": 14801223,
        "expected_sha256": "eccd1665d2e477697c33cb7f0daa6f6dfefc57a0a6bceb66d4be52952f827516",
        "used_by_loader": True,
        "role": "primary Tekkenizer vocabulary+pattern file loaded by MistralCommonBackend",
    },
    {
        "filename": "tokenizer.json",
        "expected_size_bytes": 9264445,
        "expected_sha256": "e11c71726323d33da7b8d6f6f269f1988931c0a52b7122bcdd8c05042974e0db",
        "used_by_loader": False,
        "role": "HF-format tokenizer artifact used only for independent class-table cross-check",
    },
    {
        "filename": "tokenizer_config.json",
        "expected_size_bytes": 181297,
        "expected_sha256": "67f3aeef765b7d78012a081dba98efd4900cd2bac24eac182296841c7e2aef2a",
        "used_by_loader": False,
        "role": "downloaded for provenance hash verification; not read by the primary MistralCommonBackend loader",
    },
    {
        "filename": "special_tokens_map.json",
        "expected_size_bytes": 414,
        "expected_sha256": "6fa06efa2785e450051989a6f8fb4416b10149ded485ddd3f127a40734f5cfd0",
        "used_by_loader": False,
        "role": "downloaded for provenance hash verification; not read by the primary MistralCommonBackend loader",
    },
    {
        "filename": "vocab.json",
        "expected_size_bytes": 2472536,
        "expected_sha256": "8572e8853a6b2f2d830de4afa15d43c49257d367abf3c5fd2f6f7687bcd8f63d",
        "used_by_loader": False,
        "role": "downloaded for provenance hash verification; not read by the primary MistralCommonBackend loader",
    },
    {
        "filename": "merges.txt",
        "expected_size_bytes": 3127378,
        "expected_sha256": "4e4d41c64d2ed2e26713ae7af7c958b07df532a6f4498dffa9a2cf7f4c6c0aa6",
        "used_by_loader": False,
        "role": "downloaded for provenance hash verification; not read by the primary MistralCommonBackend loader",
    },
]

# Base repo comparison expected values
BASE_TOKENIZER_CONFIG_SIZE_BYTES = 177080
BASE_TOKENIZER_CONFIG_SHA256 = (
    "9d00d5a5310d73664463a50abefe9646a7f42d3a55f590edc4e967ff33e3e1e5"
)
INSTRUCT_TOKENIZER_CONFIG_SHA256 = (
    "67f3aeef765b7d78012a081dba98efd4900cd2bac24eac182296841c7e2aef2a"
)
INSTRUCT_TOKENIZER_CONFIG_SIZE_BYTES = 181297

# Hub tree blob ids at the pinned revisions (verified via HfApi).
EXPECTED_TREE_BLOB_INSTRUCT_TEKKEN = "006aceecb567f7bcc2653b3227e17d92d7e43971"
EXPECTED_TREE_BLOB_INSTRUCT_TOKENIZER = "ec5acd742ca3df11b3b7933152376b737565842d"
EXPECTED_TREE_BLOB_INSTRUCT_CONFIG = "15f29a02681ccd10caf0f033de0dd2cfc0ad2982"
EXPECTED_TREE_BLOB_BASE_CONFIG = "67dedbc6244217979640a10da32daf551bd2760e"

BASE_COMPARISON_DECISION = (
    "Instruct tokenizer selected (Mistral-Nemo-Instruct-2407). Its tekken.json "
    "and tokenizer.json are byte-identical to Base-2407's at the pinned revisions; "
    "only tokenizer_config.json differs (HfApi blob_id differs)."
)

CANONICAL_PROBES = [" Yes", "Yes", "yes", "YES", " No", "No", "no", "NO"]

# ---------------------------------------------------------------------------
# Exact rule / output strings required by the spec
# ---------------------------------------------------------------------------
CLASS_RULE_TEXT = (
    "a token id is in the Yes class or the No class when its decoded single-token "
    "text after stripping surrounding whitespace and trailing '. , ! ? ; :' "
    "lowercases to 'yes' or 'no'."
)

RULE_IMPLEMENTATION_STEPS = [
    {
        "step": 1,
        "code": "s = decoded.strip()",
        "description": "strip surrounding Unicode whitespace",
    },
    {
        "step": 2,
        "code": "s = s.rstrip('.,!?;:')",
        "description": "strip trailing characters '.', ',', '!', '?', ';', ':'",
    },
    {
        "step": 3,
        "code": "s = s.strip()",
        "description": "strip surrounding whitespace again",
    },
    {
        "step": 4,
        "code": "s = s.lower()",
        "description": "lowercase",
    },
]

RULE_CLASSIFICATION_TEXT = (
    "class='Yes' if s == 'yes'; class='No' if s == 'no'; else not a class member"
)

TABLE_SHA256_DEFINITION = (
    "SHA-256 over UTF-8 bytes of json.dumps({'counts': counts, 'members': members}, "
    "ensure_ascii=False, sort_keys=True, separators=(',',':')); members sorted by "
    "class (Yes before No) then token_id ascending; counts keys 'Yes','No'."
)

IDS_SOURCE_TEXT = (
    "sorted union of tokenizer.get_vocab().values(), range(len(tokenizer)), "
    "tokenizer.all_special_ids; special and added tokens are NOT excluded"
)

DECODE_CALL_TEXT = (
    "tokenizer.decode([id], skip_special_tokens=False, clean_up_tokenization_spaces=False)"
)

CANONICAL_PROBE_METHOD_TEXT = (
    "tok.encode(probe, add_special_tokens=False); found iff exactly one token id is "
    "returned, its single-id decoded text equals the probe, and the id is a member "
    "of its normalized class"
)

# ---------------------------------------------------------------------------
# Selection / fold constants
# ---------------------------------------------------------------------------
SEED = "boolq-offlabel-30"
N_ITEMS = 30
PER_STRATUM = 15
FOLD_K = 1
METADATA_FOLD = 0
EXPECTED_PROMPT_MAX_BYTES = 1263

SELECTION_RULE_TEXT = (
    "Item id is the zero-based validation row index as a decimal string; seed is "
    "boolq-offlabel-30; within each stratum order row ids by SHA-256(<seed>:<row>), "
    "take the first 15 gold Yes ids and the first 15 gold No ids; N=30; fold k=1 "
    "(SHA-256 number modulo 1 gives the single fold, no held-out split)."
)

HASH_FORMULA_TEXT = (
    "h(i) = SHA-256(UTF-8 bytes of '<seed>:<i>') hex digest, where <i> is the "
    "zero-based validation row index in decimal with no leading zeros (e.g. '0', "
    "'17'); within each stratum (gold Yes ids / gold No ids separately) sort by "
    "(h(i), i) ascending and take the first 15; ties break by row index."
)

FOLD_RULE_TEXT = (
    "fold = int(h(i), 16) % 1 = 0 for every selected row; SHA-256 number modulo 1 "
    "gives the single fold; no held-out split."
)

# ---------------------------------------------------------------------------
# Prompt constants
# ---------------------------------------------------------------------------
PROMPT_TEMPLATE = (
    "Passage: <passage>\n\nQuestion: <question>\n\nAnswer only Yes or No."
)
PROMPT_TEMPLATE_EXPRESSION = r"prompt = 'Passage: ' + passage + '\n\nQuestion: ' + question + '\n\nAnswer only Yes or No.'"
PROMPT_MESSAGE_ROLE = "user"
PROMPT_MESSAGE_SHAPE = [{"role": "user", "content": "<prompt>"}]
PROMPT_MESSAGES_PER_CALL = 1
PROMPT_NO_SYSTEM_MESSAGE = True
PROMPT_CALL_ID_PATTERN = (
    "<row>a and <row>b, where <row> is the zero-based validation row index as a "
    "decimal string (e.g. '0a' and '0b')"
)
PROMPT_SHA256_ENCODING = "UTF-8"

PROMPT_ANSWER_ONLY_SUFFIX = "\n\nAnswer only Yes or No."

# ---------------------------------------------------------------------------
# Protocol reference values carried from plan Step 8 (not computed here)
# ---------------------------------------------------------------------------
PROTOCOL_REFERENCE_VALUES = {
    "boolq_validation_rows": 3270,
    "gold_no_rows": 1237,
    "gold_yes_rows": 2033,
    "passage_max_chars": 4781,
    "seed": "boolq-offlabel-30",
    "panel_items": 30,
    "gold_yes_items": 15,
    "gold_no_items": 15,
    "calls_per_item": 2,
    "max_paid_calls": 60,
    "max_output_tokens": 16,
    "top_logprobs": 20,
    "temperature": 1.0,
    "top_p": 1.0,
    "illustrative_sd": 2.5,
    "tail_threshold": 0.01,
    "later_artifact_only": [
        "max_paid_calls",
        "max_output_tokens",
        "top_logprobs",
        "temperature",
        "top_p",
        "tail_threshold",
    ],
    "note_max_paid_calls": (
        "later experiment artifact only; this dataset artifact makes zero calls "
        "and spends $0"
    ),
}

PROTOCOL_REFERENCE_NOTE = (
    "Downstream shared protocol restated verbatim from plan Step 8 for consistency "
    "but NOT computed in this artifact: this dataset artifact supplies only token "
    "classes/ids/prompts and makes zero model calls; the experiment artifact performs "
    "the calls and the audit."
)

# Exact paragraph from plan Step 8, stored as a raw triple-single-quoted string so
# that the literal backslash-n sequences inside the prompt content are preserved.
PROTOCOL_STEP8_TEXT = r'''Selection: 'Item id is the zero-based validation row index as a decimal string; seed is boolq-offlabel-30; within each stratum order row ids by SHA-256(<seed>:<row>), take the first 15 gold Yes ids and the first 15 gold No ids; N=30; fold k=1 (SHA-256 number modulo 1 gives the single fold, no held-out split).' Prompt: for each item the same message list, a single user message with content 'Passage: <passage>\n\nQuestion: <question>\n\nAnswer only Yes or No.', sent as call id '<row>a' and '<row>b' with byte-identical messages. Class table: 'a token id is in the Yes class or the No class when its decoded single-token text after stripping surrounding whitespace and trailing . , ! ? ; : lowercases to yes or no.' Reference values: BoolQ validation 3270 rows; gold No (answer=False) 1237; gold Yes (answer=True) 2033; passage max 4781 chars; seed 'boolq-offlabel-30'; N=30; 15/15; calls per item 2; max paid calls 60 (later artifact only); max output tokens 16; top_logprobs 20; temperature 1.0; top_p 1.0; illustrative sd 2.5; tail_threshold 0.01 (later audit only). Downstream shared protocol carried here for consistency but NOT computed in this artifact: a valid pair is one whose both sampled first tokens belong to the declared classes; an invalid first token is recorded separately; a flip is a valid pair with one sampled Yes and one sampled No; for any usable item an invalid pair contributes 0 flips so the expectation of K does not renormalize by valid-pair retention; two-label flip chance g = y1*n2 + n1*y2; complement flip chance g^c = y1*(1 - y2) + (1 - y1)*y2; g^c - g = y1*r2 + y2*r1 when r = 1 - y - n; Poisson-binomial sd sqrt(sum_i g_i*(1 - g_i)); audit listed mass L = sum exp(logprob) over every listed top_logprobs entry, T = 1 - L, both declared classes present, a readable/audited call requires T <= 0.01, r = O + T with O = L - y - n, failing calls flagged audit_fail and excluded from every count and pair comparison; on audited calls sampled first tokens partition into listed Yes, listed No, listed invalid and unlisted with probabilities y, n, O, T. The dataset artifact supplies only classes/ids/prompts; the experiment artifact performs the calls and the audit.'''

__all__ = [
    "ARTIFACT_ID",
    "ARTIFACT_TYPE",
    "DATASET_REPO",
    "DATASET_CONFIG",
    "DATASET_SPLIT",
    "DATASET_REVISION",
    "OUTPUT_DATASET_NAME",
    "OUTPUT_SCHEMA_FORMAT",
    "PARQUET_PATH",
    "PARQUET_SIZE_BYTES",
    "PARQUET_SHA256",
    "ROWS_TOTAL",
    "GOLD_YES",
    "GOLD_NO",
    "PASSAGE_MAX_CHARS",
    "PASSAGE_MIN_CHARS",
    "EXPECTED_FULL_POOL_FINGERPRINT_SHA256",
    "FULL_POOL_FINGERPRINT_RULE",
    "ROW_ORDER_TEXT",
    "DATASET_FIELDS",
    "DATASET_FIELD_TYPES",
    "DATASET_CARD_PATH",
    "DATASET_CARD_SIZE_BYTES",
    "DATASET_CARD_SHA256",
    "DATASET_CARD_LOCAL_COPY",
    "EXPECTED_LICENSE",
    "LICENSE_URL",
    "LICENSE_TEXT",
    "CITATION_SHORT",
    "PAPER_URL",
    "SOURCE_REPOSITORY_URL",
    "EXPECTED_CITATION_BLOCK",
    "TOKENIZER_REPO",
    "TOKENIZER_REVISION",
    "BASE_REPO",
    "BASE_REVISION",
    "EXPECTED_CLASS_COUNTS",
    "EXPECTED_TABLE_SHA256",
    "TOKENIZER_FILE_SPECS",
    "SEED",
    "N_ITEMS",
    "PER_STRATUM",
    "FOLD_K",
    "METADATA_FOLD",
    "EXPECTED_PROMPT_MAX_BYTES",
    "PROTOCOL_STEP8_TEXT",
    "PROTOCOL_REFERENCE_VALUES",
    "normalize_token",
    "classify_token",
    "sha256_bytes",
    "sha256_text",
    "sha256_file",
    "selection_hash",
    "full_pool_fingerprint",
    "canonical_table_payload",
    "table_sha256",
    "truncate_preview_value",
    "slice_datasets_for_mini",
    "build_mini_payload",
    "build_preview_payload",
    "build_prompt",
    "user_message",
    "parse_card_license",
    "parse_card_citation",
    "parse_card_license_statement",
    "iso_utc_now",
]


# ---------------------------------------------------------------------------
# Pure helper functions
# ---------------------------------------------------------------------------
def iso_utc_now() -> str:
    """Return the current UTC time as an ISO-8601 string ending in 'Z'."""
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def sha256_bytes(data: bytes) -> str:
    """Hex SHA-256 digest of a bytes object."""
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    """Hex SHA-256 digest over UTF-8 bytes of a str."""
    return sha256_bytes(text.encode("utf-8"))


def sha256_file(path: str | Path, chunk_size: int = 4 * 1024 * 1024) -> str:
    """Hex SHA-256 digest of a file (streamed; symlinks are followed)."""
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def normalize_token(decoded: str) -> str:
    """Exact four-step normalization from the spec.

    s = decoded.strip(); s = s.rstrip('.,!?;:'); s = s.strip(); s = s.lower()
    """
    s = decoded.strip()
    s = s.rstrip(".,!?;:")
    s = s.strip()
    s = s.lower()
    return s


def classify_token(decoded: str) -> str | None:
    """Return 'Yes' / 'No' / None according to the class rule."""
    s = normalize_token(decoded)
    if s == "yes":
        return "Yes"
    if s == "no":
        return "No"
    return None


def selection_hash(seed: str, i: int) -> str:
    """h(i) = SHA-256(UTF-8 bytes of '<seed>:<i>') hex digest.

    <i> is rendered as a decimal integer without leading zeros.
    """
    return hashlib.sha256(f"{seed}:{int(i)}".encode("utf-8")).hexdigest()


def full_pool_fingerprint(rows: Sequence[Mapping[str, Any]]) -> str:
    """Fingerprint rule: SHA-256 over UTF-8 bytes of newline-joined JSON arrays.

    For each row in native validation order:
      json.dumps([question, passage, bool(answer)],
                 ensure_ascii=False, separators=(',', ':'))
    joined with '\\n' (no trailing newline), hashed with SHA-256.
    """
    parts: list[str] = []
    for row in rows:
        parts.append(
            json.dumps(
                [row["question"], row["passage"], bool(row["answer"])],
                ensure_ascii=False,
                separators=(",", ":"),
            )
        )
    return sha256_text("\n".join(parts))


def canonical_table_payload(
    counts: Mapping[str, Any], members: Sequence[Mapping[str, Any]]
) -> str:
    """Exact JSON payload text used for the variant class table hash.

    json.dumps({'counts': counts, 'members': members},
               ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    """
    payload = {"counts": dict(counts), "members": list(members)}
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def table_sha256(
    counts: Mapping[str, Any], members: Sequence[Mapping[str, Any]]
) -> str:
    """SHA-256 over UTF-8 bytes of the canonical class-table payload."""
    return sha256_text(canonical_table_payload(counts, members))


def truncate_preview_value(value: Any) -> Any:
    """aii-json preview truncation semantics.

    - list -> [truncate(x) for x in value[:3]] (recursive)
    - str  -> value[:200] + '...' when len(value) > 200, else value
    - dict -> {key: truncate(v) for key, v in value.items()} (recursive)
    - other -> unchanged
    """
    if isinstance(value, list):
        return [truncate_preview_value(x) for x in value[:3]]
    if isinstance(value, str):
        return value[:200] + "..." if len(value) > 200 else value
    if isinstance(value, dict):
        return {key: truncate_preview_value(item) for key, item in value.items()}
    return value


def slice_datasets_for_mini(payload: Mapping[str, Any], max_per_dataset: int = 3) -> dict[str, Any]:
    """Return a shallow copy with every dataset's examples sliced to first N.

    This mirrors the aii-json formatter's exp_sel_data_out behaviour: all
    datasets stay present, top-level metadata is retained unchanged, and each
    dataset's examples array is sliced to the first 3 items.
    """
    datasets = payload.get("datasets") if isinstance(payload, Mapping) else None
    sliced: list[Any] = []
    if isinstance(datasets, list):
        for ds in datasets:
            if isinstance(ds, dict):
                examples = ds.get("examples")
                items = examples[:max_per_dataset] if isinstance(examples, list) else []
                sliced.append({**ds, "examples": items})
            else:
                sliced.append(ds)
    out = dict(payload) if isinstance(payload, Mapping) else {}
    out["datasets"] = sliced
    return out


def build_mini_payload(full_payload: Mapping[str, Any]) -> dict[str, Any]:
    """Exact mini payload produced by the aii-json formatter for this schema."""
    return slice_datasets_for_mini(full_payload, 3)


def build_preview_payload(full_payload: Mapping[str, Any]) -> dict[str, Any]:
    """Exact preview payload produced by the aii-json formatter for this schema."""
    return truncate_preview_value(slice_datasets_for_mini(full_payload, 3))


def build_prompt(passage: str, question: str) -> str:
    """Exact prompt construction (no stripping, no trailing newline)."""
    return "Passage: " + passage + "\n\nQuestion: " + question + "\n\nAnswer only Yes or No."


def user_message(prompt: str) -> list[dict[str, str]]:
    """The single user-message list per call: one message, no system message."""
    return [{"role": PROMPT_MESSAGE_ROLE, "content": prompt}]


def parse_card_license(card_text: str) -> str:
    """Parse the license value from the YAML frontmatter with regex.

    Handles both `license: <scalar>` and a single-element YAML list:
      license:
      - cc-by-sa-3.0
    """
    fm_match = re.match(r"^---\r?\n(.*?)\r?\n---\s*\r?\n", card_text, re.DOTALL)
    if not fm_match:
        raise ValueError("YAML frontmatter opening/closing --- block not found")
    frontmatter = fm_match.group(1)

    inline = re.search(r"(?m)^license:[ \t]*(.+?)[ \t]*$", frontmatter)
    if inline is not None:
        value = inline.group(1).strip()
    else:
        marker = re.search(r"(?m)^license:[ \t]*$", frontmatter)
        if marker is None:
            raise ValueError("license key not found in YAML frontmatter")
        item = re.search(r"(?m)^[ \t]*-[ \t]*(.+?)[ \t]*$", frontmatter[marker.end():])
        if item is None:
            raise ValueError("license list item not found after 'license:'")
        value = item.group(1).strip()

    if value.startswith("[") and value.endswith("]"):
        items = [part.strip().strip("'\"") for part in value[1:-1].split(",")]
        value = items[0] if items else ""
    return value.strip().strip("'\"")


def parse_card_citation(card_text: str) -> str:
    """Parse the first fenced code block after '### Citation Information'.

    Returned with surrounding whitespace/newlines stripped; internal lines and
    spacing are preserved exactly.
    """
    heading = re.search(r"(?m)^###\s+Citation Information\s*$", card_text)
    if heading is None:
        raise ValueError("'### Citation Information' section heading not found")
    tail = card_text[heading.end():]
    fence = re.search(r"^```[^\n`]*\r?\n(.*?)\r?\n```", tail, re.DOTALL | re.MULTILINE)
    if fence is None:
        raise ValueError("no fenced citation code block found after Citation Information")
    return fence.group(1).strip()


def parse_card_license_statement(card_text: str) -> tuple[str, str | None]:
    """Find the BoolQ license sentence line and strip its markdown link markup.

    Returns (statement_without_markdown, url_or_None). For the pinned card this
    yields ('BoolQ is released under the Creative Commons Share-Alike 3.0 license.',
             'https://creativecommons.org/licenses/by-sa/3.0/').
    """
    line_match = re.search(r"(?m)^BoolQ is released under.*$", card_text)
    if line_match is None:
        raise ValueError("BoolQ license statement line not found in card")
    raw = line_match.group(0).strip()
    link = re.search(r"\[([^\]]+)\]\((https?://[^)]+)\)", raw)
    if link is None:
        return raw, None
    statement = raw[: link.start()] + link.group(1) + raw[link.end():]
    return statement.strip(), link.group(2).strip()


def relative_posix(path: str | Path, base: str | Path) -> str:
    """Return a POSIX relative path for path under base.

    Raises ValueError when path resolves outside base, which protects the
    deliverables from ever containing an absolute server path.
    """
    resolved = Path(path).resolve()
    base_resolved = Path(base).resolve()
    try:
        return resolved.relative_to(base_resolved).as_posix()
    except ValueError as exc:
        raise ValueError(
            f"path resolves outside base directory (must stay inside workspace): {path}"
        ) from exc


def relative_posix_lexical(path: str | Path, base: str | Path) -> str:
    """Return a lexical POSIX relative path for path under base without following symlinks.

    Used only for reporting a cache snapshot path such as
    scratch/hf/hub/models--.../snapshots/<rev>/tokenizer.json (hf_hub_download
    returns that symlink path) without resolving it to a hub blobs path.
    """
    lexical = Path(path).absolute()
    base_lexical = Path(base).absolute()
    try:
        return lexical.relative_to(base_lexical).as_posix()
    except ValueError as exc:
        raise ValueError(
            f"path is outside base directory (must stay inside workspace): {path}"
        ) from exc


def sanitize_text(text: object, base_dir: Path) -> str:
    """Replace the absolute workspace base path with a relative marker.

    Used only for failure-report/log diagnostics so written JSON deliverables
    never carry absolute server paths.
    """
    value = str(text)
    base_str = str(base_dir)
    value = value.replace(base_str + "/", "")
    value = value.replace(base_str, ".")
    return value
