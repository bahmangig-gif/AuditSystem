"""Safe persistence helpers for user-controlled page layouts."""
from __future__ import annotations

import json
from pathlib import Path

SCHEMA_VERSION = 1


def normalize_layout(value, known_keys):
    """Validate an untrusted layout and retain only currently known widget keys."""
    known = list(dict.fromkeys(str(key) for key in known_keys))
    if not isinstance(value, dict):
        return {"version": SCHEMA_VERSION, "order": known, "hidden": []}
    raw_order = value.get("order", [])
    raw_hidden = value.get("hidden", [])
    order = []
    if isinstance(raw_order, list):
        for key in raw_order:
            if isinstance(key, str) and key in known and key not in order:
                order.append(key)
    order.extend(key for key in known if key not in order)
    hidden = [key for key in raw_hidden if isinstance(key, str) and key in known] if isinstance(raw_hidden, list) else []
    return {"version": SCHEMA_VERSION, "order": order, "hidden": hidden}


def load_layouts(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    if not isinstance(data, dict) or data.get("version") != SCHEMA_VERSION:
        return {}
    pages = data.get("pages", {})
    return pages if isinstance(pages, dict) else {}


def save_layouts(path, pages):
    """Atomically persist page layouts; never partially overwrite the prior file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": SCHEMA_VERSION, "pages": pages if isinstance(pages, dict) else {}}
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
