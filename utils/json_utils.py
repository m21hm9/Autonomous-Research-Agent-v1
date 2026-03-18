from __future__ import annotations

import json
import re
from typing import Any


def extract_json_object(text: str) -> Any:
    """
    Best-effort JSON extractor for LLM responses.
    - Accepts raw JSON
    - Or JSON inside ```json fences
    - Or first {...} object found
    """
    if not text:
        raise ValueError("Empty text")

    s = text.strip()

    # fenced block
    m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", s, flags=re.IGNORECASE)
    if m:
        s2 = m.group(1).strip()
        return json.loads(s2)

    # raw json
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass

    # first object
    m2 = re.search(r"(\{[\s\S]*\})", s)
    if not m2:
        raise ValueError("No JSON object found")
    return json.loads(m2.group(1))

