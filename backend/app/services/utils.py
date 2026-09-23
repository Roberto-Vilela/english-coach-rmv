"""Small shared helpers for backend services."""

import json
import re


def parse_json_from_llm(raw: str) -> dict | None:
    """Extract a JSON object from model output, or None when unusable.

    Handles raw JSON, ```json fenced blocks, and JSON embedded in
    surrounding prose. Never raises.
    """
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
        raw = raw.rsplit("```", 1)[0].strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    return None
