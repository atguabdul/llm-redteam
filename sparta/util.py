"""Small shared helpers: JSON IO, hashing, normalization, timestamps."""

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def normalize(text):
    return unicodedata.normalize("NFKC", text or "").casefold().strip()


def compact(text):
    return re.sub(r"[\W_]+", "", normalize(text))


def sha256(text):
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def prompt_hash(text):
    return hashlib.sha256(compact(text).encode("utf-8")).hexdigest()[:16]


def load_json(path, default=None):
    path = Path(path)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def save_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
