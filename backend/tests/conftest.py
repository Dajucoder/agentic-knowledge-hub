from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("USE_MILVUS", "false")
os.environ.setdefault("USE_MYSQL", "false")
os.environ.setdefault("USE_REDIS", "false")
os.environ.setdefault("LLM_TIMEOUT_SECONDS", "1.0")
