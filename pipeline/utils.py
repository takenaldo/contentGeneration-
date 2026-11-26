"""
pipeline/utils.py
Shared helpers used across pipeline stages.

  - load_storyboard(): load and return storyboard.json
  - log_run(): append one JSON line to runs.jsonl
  - cache_path(): compute a deterministic output path from inputs
  - retry(): exponential-backoff retry decorator
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent.parent
RUNS_LOG = ROOT / "runs.jsonl"
STORYBOARD = ROOT / "storyboard.json"


def load_storyboard() -> dict:
    """Load and return storyboard.json as a dict."""
    return json.loads(STORYBOARD.read_text())


def log_run(
    stage: str,
    model: str,
    *,
    shot_id: str = "",
    params: dict | None = None,
    seed: int | None = None,
    latency_s: float,
    cost_usd: float = 0.0,
    status: str = "ok",
    error: str = "",
) -> None:
    """Append one structured log line to runs.jsonl."""
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "model": model,
        "shot_id": shot_id,
        "seed": seed,
        "params": params or {},
        "latency_s": round(latency_s, 3),
        "cost_usd": cost_usd,
        "status": status,
        "error": error,
    }
    with RUNS_LOG.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")


def cache_path(stage: str, shot_id: str, ext: str, **inputs: Any) -> Path:
    """
    Return a deterministic output path whose filename encodes a hash of *inputs*.
    If that file already exists the stage can skip regeneration.
    """
    blob = json.dumps(inputs, sort_keys=True).encode()
    h = hashlib.sha1(blob).hexdigest()[:8]
    out_dir = ROOT / "outputs" / stage
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir / f"{shot_id}_{h}{ext}"


def retry(max_attempts: int = 3, backoff_s: float = 2.0):
    """Decorator: retry *max_attempts* times with exponential back-off."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except Exception as exc:
                    if attempt == max_attempts:
                        raise
                    wait = backoff_s ** attempt
                    print(f"  ↺ attempt {attempt} failed ({exc}); retrying in {wait:.1f}s")
                    time.sleep(wait)
        return wrapper
    return decorator
