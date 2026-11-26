"""
pipeline/validate.py
Stage 1: Validates storyboard.json against schema/storyboard.schema.json.
Exits with code 1 if validation fails.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).parent.parent
STORYBOARD = ROOT / "storyboard.json"
SCHEMA = ROOT / "schema" / "storyboard.schema.json"


def main() -> None:
    storyboard = json.loads(STORYBOARD.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(instance=storyboard, schema=schema)
    scenes = storyboard.get("timeline", [])
    title = storyboard.get("project", {}).get("title", "Untitled")
    print(f"✓ storyboard.json is valid — '{title}' ({len(scenes)} scenes)")


if __name__ == "__main__":
    try:
        main()
    except jsonschema.ValidationError as exc:
        print(f"✗ Validation error: {exc.message}", file=sys.stderr)
        sys.exit(1)
