"""Pinned deterministic reference constants transcribed from the finished pinned dataset artifact.

The transcribed values come from the published `full_data_out.json` of artifact
`art_rkd7nUXicD3K` (artifact_id `dataset_iter2_dir2_1`), whose SHA-256 equals the
recorded pinned value `45366ece939ee1506c33adf138e374122fd14d905b0a7f370623ebaece3c882f`
(135,733 bytes). They are the P1 constants that the regenerated build compares against
byte-by-byte. No server path appears in this file; constants are embedded so the build
does not read another workspace at run time.
"""

PINNED_ARTIFACT = {
    "artifact_id": "dataset_iter2_dir2_1",
    "episode_label": "art_rkd7nUXicD3K",
    "full_data_out_sha256": "45366ece939ee1506c33adf138e374122fd14d905b0a7f370623ebaece3c882f",
    "full_data_out_size_bytes": 135733,
    "validation_report_sha256": "c192ce7b2274efc691955d4a07e8a30c9441a72144fbe2072e15dac54320b224",
    "validation_report_size_bytes": 30046,
}

SEED = "boolq-offlabel-30"
N_ITEMS = 30
PER_STRATUM = 15
FOLD_K = 1

PINNED_ROWS = [
    {'row_id': 17, 'item_id': '17', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 13, 'selection_hash': '01f76a335ffab2002decba41b3f170b54cb83f1bd2ef602b1abbf30931c79f38', 'prompt_sha256': '26a5761aaeff4b98a2b03024f1e64ad4c336e3a0d27f46a95f1e0ecc4016d4da', 'prompt_bytes': 372},
    {'row_id': 20, 'item_id': '20', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 4, 'selection_hash': '01217c586178a43a51bbc4ac3334fac4cdc3affe0a0f81d9992c8a36d3f8a5ce', 'prompt_sha256': 'e15d4ccf0c04bb44b810e8c94c2425827ae87d6bd4c6f69e18342df2d8716deb', 'prompt_bytes': 763},
    {'row_id': 85, 'item_id': '85', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 8, 'selection_hash': '015a6fc1434fb8dbaf44b0b8eab1bc02564ec61fa207af38cd0a6ae613bad4cf', 'prompt_sha256': 'fc0da2e632be155a593f4ea3afa3330b069fc9f4a4a2e132b999c031b6ead5c9', 'prompt_bytes': 1068},
    {'row_id': 90, 'item_id': '90', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 6, 'selection_hash': '012ad20b7f6e7c612242e9b79f14978319e5218148282434bc69d89ee6ac56b7', 'prompt_sha256': 'a96063ab4b5381759c0945930bc5f910470e30608dbae61a993914bc01c691ec', 'prompt_bytes': 500},
    {'row_id': 104, 'item_id': '104', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 3, 'selection_hash': '00d42813ddc955124ef812e81e47d6a7f9590f09c1dc5434e5ca92ecbe19d47f', 'prompt_sha256': '6d97d82706a07f557f688a4ed0bfb34ad391de1e739296d7df0b304393446548', 'prompt_bytes': 1263},
    {'row_id': 175, 'item_id': '175', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 7, 'selection_hash': '012f19752aa8eb41eb20e00f294d1d646ffebbbcbe7047ac02a0152a17184472', 'prompt_sha256': 'bbf7862448e13bab167ee46fdb2c2cfb001c74b7d0a2636314f56a0b09d31e52', 'prompt_bytes': 376},
    {'row_id': 373, 'item_id': '373', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 14, 'selection_hash': '02f6e8f25070d94c83000bfbd2d285e7bbec1912746d7e2f8847151a9d7f5344', 'prompt_sha256': '1553f31b297d35f141a6fa32470280bfbe8086e79c9a2402bf8d934778764634', 'prompt_bytes': 355},
    {'row_id': 444, 'item_id': '444', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 2, 'selection_hash': '00d41d8a86cce1173d50accdb062ed0e33f15b4bf5e3fdd01d85b0a82cc4c7ae', 'prompt_sha256': 'f017a3ebc762ef97aa9d48f6f94f51d20f6060d62461e53c2a2bd6238aaf8ce4', 'prompt_bytes': 1235},
    {'row_id': 490, 'item_id': '490', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 10, 'selection_hash': '01dfc11dbbe79101e51e18ba170d1b4ece6c36c10a1d81423195c239a07fa934', 'prompt_sha256': 'af792ca81fd2637613e7ba92fa661e2d619c9b150a4ca4f27daa95c7f855f880', 'prompt_bytes': 417},
    {'row_id': 638, 'item_id': '638', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 3, 'selection_hash': '00ea0efa5dde2dd65098c74a1a30f587b6910b43b4f25eeb7b52befd1ddaaad4', 'prompt_sha256': '884716ba91e8f9fa8a0d2319c588077dada28c8cfabbdbdcb883b3ffbbba5505', 'prompt_bytes': 1000},
    {'row_id': 730, 'item_id': '730', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 8, 'selection_hash': '01aa1ff357d3ed720a538067e567645acae3f24c3b13f914e8f6aeff4e953d64', 'prompt_sha256': '1774bf028acfffb51e10b75dc541af055c1476a466010ba8a1644a3554df7ffd', 'prompt_bytes': 684},
    {'row_id': 794, 'item_id': '794', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 5, 'selection_hash': '014a983386415799cdf4cd43e9deb8772ed1d3fc62c20f2d51d2edce23b84151', 'prompt_sha256': 'bd02cc5d20159167a62d4b5e1d4ae36eac40912285bef33fa0c7e259c93b2d07', 'prompt_bytes': 341},
    {'row_id': 897, 'item_id': '897', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 7, 'selection_hash': '01763a36bfcdb60930d85b0dae2dc274a824d7d433425da1fa18d334b391ff5e', 'prompt_sha256': '2e566984df38a1130aff0c88a315f5001b46f46cfd1f4b6b86384d20a2f6d79a', 'prompt_bytes': 641},
    {'row_id': 901, 'item_id': '901', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 4, 'selection_hash': '00fef83ad4fa36e4db3c7bac81645f7c7d8cc310aef637164ca4cc1733a03005', 'prompt_sha256': '616cd752b8b52bff6911bafb5dc4dc6811b1a3dd09d996a75b3068f560b38022', 'prompt_bytes': 1094},
    {'row_id': 993, 'item_id': '993', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 1, 'selection_hash': '008294aa684c6494101f6febc5ff226af5adbbabe5f2edb51c36f23d9b7fe15f', 'prompt_sha256': '3b6d2f8925bc44b4393fc03a4c919a9a8be42f8302097528b02467a0991286a5', 'prompt_bytes': 1221},
    {'row_id': 1007, 'item_id': '1007', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 10, 'selection_hash': '01ab519d5a1924055d2d2b86cd1c5c05064d649c0bacf1c782b42dfa8921d0a9', 'prompt_sha256': '0412369418105c2c1be385f7c678dcc1fe4b43df0f783a3e27ab0dd1e1ab9987', 'prompt_bytes': 255},
    {'row_id': 1199, 'item_id': '1199', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 11, 'selection_hash': '01c12869a3e61f9cca85dc35f90b1d619619a0ff7c1b594f97ddcb61e834f3ff', 'prompt_sha256': 'f9b10fd0b77310b3d256e1c803cce1bf1f835b44f487f32660087b0c81b478b3', 'prompt_bytes': 1250},
    {'row_id': 1262, 'item_id': '1262', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 14, 'selection_hash': '02097dbbd447f68ef6a9954f44b6fe700aa5afc474c30c298407e4a0cccf438c', 'prompt_sha256': 'd7f6c68250d3d6d22768de12cb17211c6dd48d9db25a6f678a5ee2bab22b0857', 'prompt_bytes': 506},
    {'row_id': 1349, 'item_id': '1349', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 0, 'selection_hash': '00191f8517608312486de901d63c8c3bd5c8d1e8ad01bfd68d9c23ab209e8dab', 'prompt_sha256': '170b13eaee4ec590e40a8ee286b5de28ed90139cf6217bd928cfcd9a45722739', 'prompt_bytes': 1078},
    {'row_id': 1853, 'item_id': '1853', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 11, 'selection_hash': '021d43fbef0e5ad581987bd68706a8490fa0937d412a6899db141dadb0d9efbb', 'prompt_sha256': '72cb1efdfe64ea8e6b8f4fa2eecf30da4cf0a21a97b0285f8cb0cefbd9b301dd', 'prompt_bytes': 332},
    {'row_id': 1950, 'item_id': '1950', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 6, 'selection_hash': '01731997aa44931c9160b2a659cd065c451513e6da98c4ecc68bfbb0fc2f9740', 'prompt_sha256': '94ff427086397b1dfbe82c7cb49efa3637be263a677077845b033a706d8a0b1a', 'prompt_bytes': 471},
    {'row_id': 2294, 'item_id': '2294', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 5, 'selection_hash': '010cec4dc9324cccde35480f1a1d18ea2616c20df70c88091354b7f7dddd177a', 'prompt_sha256': '28672387c9b3a8a3ca5095b3d777d753bae7cef9f48e6d576f14ca873f01593b', 'prompt_bytes': 666},
    {'row_id': 2298, 'item_id': '2298', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 9, 'selection_hash': '017df57fcb386fc0342d9ead6c747c29fccb6dcc5c7a65f56d4e9a02c8de0154', 'prompt_sha256': '7046f891d5aba737f2a42fe330d7d8dd5788baf3e417d6a5bed38207da952fb5', 'prompt_bytes': 412},
    {'row_id': 2440, 'item_id': '2440', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 12, 'selection_hash': '02a5115bd01bb24f4e2067cda68925b8befba3e3ec6609afebe04ffba9f386e4', 'prompt_sha256': 'f60e5f87b39cfdb50577d01999b05a93edb5458afd96471829b08ed77030c894', 'prompt_bytes': 678},
    {'row_id': 2561, 'item_id': '2561', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 13, 'selection_hash': '02c1133c763ebc5539373ac0c5bf22176898faa03e04083f5e4b6a2aa1510ae4', 'prompt_sha256': '8e9bc7b42facf3ec8fa07fe93179f269c3931fa99b9d24408b658ce626ba9fe4', 'prompt_bytes': 378},
    {'row_id': 2761, 'item_id': '2761', 'gold_answer_bool': True, 'gold_label': 'Yes', 'stratum': 'Yes', 'selection_rank': 12, 'selection_hash': '01f7608f00e7c8e1f9217d9d310e9702e3d892b5dc0423d55947a6544c9549bf', 'prompt_sha256': 'e062391ef53b5072be0685ccb9e4047cf796d27db2d4b93cf31746d0c1cb8620', 'prompt_bytes': 427},
    {'row_id': 3072, 'item_id': '3072', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 2, 'selection_hash': '00c42eab11c033d80cbbe3b56ae10f017d3190815bc9329ba8efe38c13406a01', 'prompt_sha256': '986f2657a8716876b5fda60928a800eaa15a674db153a0d5d66ea7648a10b2ba', 'prompt_bytes': 599},
    {'row_id': 3188, 'item_id': '3188', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 9, 'selection_hash': '01bdf53f55f077cddb16eecc22c1409b4edc16741e1d0bf63a022df1bcbee2d8', 'prompt_sha256': '5af14f1cf1784bbe77c283b8097d566e9ab49679583f0b1140a7626cc54b86e4', 'prompt_bytes': 415},
    {'row_id': 3191, 'item_id': '3191', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 0, 'selection_hash': '0034cb04abf1bdefc91a2f640c12470561e1041533c43908003af981fb6424e3', 'prompt_sha256': '84f0c77a58c9057b122aa979662ca294752c972432b0aa7fe35d96de49d0cd61', 'prompt_bytes': 526},
    {'row_id': 3235, 'item_id': '3235', 'gold_answer_bool': False, 'gold_label': 'No', 'stratum': 'No', 'selection_rank': 1, 'selection_hash': '0071f484b52bc9721a68d348975b2711c842e643623fa696c74d32fc50112b3f', 'prompt_sha256': '3786306c551ec9efb093976e75f5a43c8c65f6dd951cd25973c4cdfad13c89f7', 'prompt_bytes': 377},
]

PINNED_SELECTED_IDS = [r["row_id"] for r in PINNED_ROWS]
PINNED_YES_IDS = [r["row_id"] for r in PINNED_ROWS if r["stratum"] == "Yes"]
PINNED_NO_IDS = [r["row_id"] for r in PINNED_ROWS if r["stratum"] == "No"]

PINNED_CLASS_COUNTS = {"Yes": 6, "No": 6}
PINNED_TABLE_SHA256 = "50b55c97cf96dda6c4d527b17f37bba9a9b54f6fd53579f0aa923c832664f645"
PINNED_TABLE_SHA256_DEFINITION = (
    "SHA-256 over UTF-8 bytes of json.dumps({'counts': counts, 'members': members}, "
    "ensure_ascii=False, sort_keys=True, separators=(',',':')); members sorted by "
    "class (Yes before No) then token_id ascending; counts keys 'Yes','No'."
)

PINNED_VARIANT_MEMBERS = [
    {'token_id': 13059, 'decoded': 'yes', 'normalized': 'yes', 'class': 'Yes'},
    {'token_id': 13830, 'decoded': ' Yes', 'normalized': 'yes', 'class': 'Yes'},
    {'token_id': 14842, 'decoded': ' yes', 'normalized': 'yes', 'class': 'Yes'},
    {'token_id': 16860, 'decoded': 'Yes', 'normalized': 'yes', 'class': 'Yes'},
    {'token_id': 51935, 'decoded': 'YES', 'normalized': 'yes', 'class': 'Yes'},
    {'token_id': 57445, 'decoded': ' YES', 'normalized': 'yes', 'class': 'Yes'},
    {'token_id': 1836, 'decoded': ' no', 'normalized': 'no', 'class': 'No'},
    {'token_id': 2649, 'decoded': 'no', 'normalized': 'no', 'class': 'No'},
    {'token_id': 3501, 'decoded': ' No', 'normalized': 'no', 'class': 'No'},
    {'token_id': 4753, 'decoded': 'No', 'normalized': 'no', 'class': 'No'},
    {'token_id': 14089, 'decoded': ' NO', 'normalized': 'no', 'class': 'No'},
    {'token_id': 16071, 'decoded': 'NO', 'normalized': 'no', 'class': 'No'},
]

PINNED_YES_TOKEN_IDS = [13059, 13830, 14842, 16860, 51935, 57445]
PINNED_NO_TOKEN_IDS = [1836, 2649, 3501, 4753, 14089, 16071]
PINNED_DECODED_YES = ["yes", " Yes", " yes", "Yes", "YES", " YES"]
PINNED_DECODED_NO = [" no", "no", " No", "No", " NO", "NO"]

PINNED_TOKENIZER_REPO = "mistralai/Mistral-Nemo-Instruct-2407"
PINNED_TOKENIZER_REVISION = "04d8a90549d23fc6bd7f642064003592df51e9b3"
EXPECTED_VOCAB_SIZE = 131072
EXPECTED_IDS_ENUMERATED = 131072
EXPECTED_ID_MIN = 0
EXPECTED_ID_MAX = 131071
EXPECTED_TOKENIZER_LEN = 131072
EXPECTED_SPECIAL_IDS_COUNT = 1000
EXPECTED_SPECIAL_IDS_MIN = 0
EXPECTED_SPECIAL_IDS_MAX = 999
EXPECTED_GET_VOCAB_ENTRIES = 130044
EXPECTED_TOKENIZER_CLASS = "MistralCommonBackend"
EXPECTED_BACKEND = "mistral_common"
EXPECTED_BACKEND_TOKENIZER_CLASS = "MistralTokenizer"
EXPECTED_BACKEND_TOKENIZER_VERSION = "v3"
EXPECTED_TEKKENIZER_CLASS = "Tekkenizer"
EXPECTED_TEKKENIZER_VERSION = "v3"

PINNED_TOKENIZER_FILES = [
    {'filename': 'tekken.json', 'size_bytes': 14801223, 'sha256': 'eccd1665d2e477697c33cb7f0daa6f6dfefc57a0a6bceb66d4be52952f827516', 'used_by_loader': True},
    {'filename': 'tokenizer.json', 'size_bytes': 9264445, 'sha256': 'e11c71726323d33da7b8d6f6f269f1988931c0a52b7122bcdd8c05042974e0db', 'used_by_loader': False},
    {'filename': 'tokenizer_config.json', 'size_bytes': 181297, 'sha256': '67f3aeef765b7d78012a081dba98efd4900cd2bac24eac182296841c7e2aef2a', 'used_by_loader': False},
    {'filename': 'special_tokens_map.json', 'size_bytes': 414, 'sha256': '6fa06efa2785e450051989a6f8fb4416b10149ded485ddd3f127a40734f5cfd0', 'used_by_loader': False},
    {'filename': 'vocab.json', 'size_bytes': 2472536, 'sha256': '8572e8853a6b2f2d830de4afa15d43c49257d367abf3c5fd2f6f7687bcd8f63d', 'used_by_loader': False},
    {'filename': 'merges.txt', 'size_bytes': 3127378, 'sha256': '4e4d41c64d2ed2e26713ae7af7c958b07df532a6f4498dffa9a2cf7f4c6c0aa6', 'used_by_loader': False},
]

PINNED_PACKAGE_VERSIONS = {'transformers': '5.27.1', 'tokenizers': '0.23.3', 'mistral_common': '1.13.1', 'huggingface_hub': '2.9.0', 'datasets': '5.2.0', 'pyarrow': '27.0.0'}

DATASET_REPO = "google/boolq"
DATASET_CONFIG = "default"
DATASET_SPLIT = "validation"
DATASET_REVISION = "35b264d03638db9f4ce671b711558bf7ff0f80d5"
DATASET_PARQUET_FILE = "data/validation-00000-of-00001.parquet"
DATASET_PARQUET_SIZE_BYTES = 1257630
DATASET_PARQUET_SHA256 = "52355d11524b4b874a9b9dcc278feb10f672d52c4f4eff9872e695ede59820f8"
DATASET_CARD_FILE = "README.md"
DATASET_CARD_SIZE_BYTES = 6570
DATASET_CARD_SHA256 = "07447668f46c7c1e62e24b650ea2a73f1ab34f2b3759b1587c7b7a81b4bf1cf4"
DATASET_LICENSE = "cc-by-sa-3.0"
DATASET_CITATION = "Clark et al. 2019, BoolQ: Exploring the Surprising Difficulty of Natural Yes/No Questions (NAACL)"
DATASET_ROWS_TOTAL = 3270
DATASET_GOLD_YES = 2033
DATASET_GOLD_NO = 1237
DATASET_PASSAGE_MIN_CHARS = 38
DATASET_PASSAGE_MAX_CHARS = 4781
DATASET_QUESTION_MAX_CHARS = 100
DATASET_FULL_POOL_FINGERPRINT = "61376c13b712121b6f271468e0725681060885b3d7c6b7dc6da62b434e214524"

PROMPT_TEMPLATE = "Passage: <passage>\n\nQuestion: <question>\n\nAnswer only Yes or No."
EXPECTED_PROMPT_MAX_BYTES = 1263

MODEL = "mistralai/mistral-nemo"
MAX_TOKENS = 16
TEMPERATURE = 1.0
TOP_P = 1.0
TOP_LOGPROBS = 20
PROVIDER_PIN = {"only": ["parasail"], "order": ["parasail"], "allow_fallbacks": False}
MANIFEST_KEYS = ["id", "messages", "model", "max_tokens", "temperature", "top_p", "logprobs", "top_logprobs", "provider"]

