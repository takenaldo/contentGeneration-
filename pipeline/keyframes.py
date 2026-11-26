"""
pipeline/keyframes.py
Stage 3: Generates one still keyframe PNG per scene.

- Exports `outputs/keyframes/prompts.json` for external image agents/tools.
- If CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are set in .env, calls
  Cloudflare Workers AI (FLUX.1 schnell) to generate missing keyframes.
- Skips any scene that already has `outputs/keyframes/<scene_id>.png`.

Reads:  storyboard.json
Writes: outputs/keyframes/<scene_id>.png, outputs/keyframes/prompts.json
Logs:   runs.jsonl
"""

from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path
from typing import Any, Dict

import httpx
from dotenv import load_dotenv

from pipeline.utils import load_storyboard, log_run, retry

ROOT = Path(__file__).parent.parent
OUT_DIR = ROOT / "outputs" / "keyframes"

load_dotenv(ROOT / ".env")

_CF_MODEL = "@cf/black-forest-labs/flux-1-schnell"


def build_keyframe_prompt(scene: Dict[str, Any], project: Dict[str, Any], characters: Dict[str, Dict[str, Any]]) -> str:
    present = [d["speaker"] for d in scene.get("dialogue", [])]
    char_notes = "; ".join(
        f"{characters[cid]['name']}: {characters[cid].get('visual_notes', '')}"
        for cid in dict.fromkeys(present)
        if cid in characters
    )
    cam = scene.get("camera", {})
    parts = [
        project.get("visual_style", ""),
        f"{cam.get('shot_type', '')}, {cam.get('angle', '')}".strip(", "),
        scene.get("visual_description", ""),
        f"Characters: {char_notes}" if char_notes else "",
    ]
    return ". ".join(p for p in parts if p).strip()


@retry(max_attempts=3, backoff_s=2.0)
def _call_cloudflare_flux(account_id: str, api_token: str, prompt: str) -> bytes:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{_CF_MODEL}"
    headers = {"Authorization": f"Bearer {api_token}"}
    resp = httpx.post(url, headers=headers, json={"prompt": prompt, "steps": 4}, timeout=120.0)
    resp.raise_for_status()
    content_type = resp.headers.get("content-type", "")
    if "application/json" in content_type:
        data = resp.json()
        b64 = data.get("result", {}).get("image")
        if not b64:
            raise RuntimeError(f"Cloudflare response missing image: {data}")
        return base64.b64decode(b64)
    return resp.content


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    storyboard = load_storyboard()
    project = storyboard.get("project", {})
    characters = {c["id"]: c for c in storyboard.get("characters", [])}

    cf_account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    cf_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    has_cf = bool(cf_account and cf_token)

    prompts_manifest = []
    generated = 0
    skipped = 0
    pending = 0

    for scene in storyboard.get("timeline", []):
        sid = scene["scene_id"]
        prompt = build_keyframe_prompt(scene, project, characters)
        out_path = OUT_DIR / f"{sid}.png"

        prompts_manifest.append({
            "scene_id": sid,
            "beat": scene.get("beat", ""),
            "prompt": prompt,
            "output_path": str(out_path.relative_to(ROOT)),
        })

        if out_path.exists():
            skipped += 1
            continue

        if not has_cf:
            pending += 1
            continue

        print(f"  🖼  {sid} ({_CF_MODEL})...")
        t0 = time.perf_counter()
        try:
            img_bytes = _call_cloudflare_flux(cf_account, cf_token, prompt)
            latency = time.perf_counter() - t0
            out_path.write_bytes(img_bytes)
            generated += 1
            log_run(
                stage="keyframes",
                model=_CF_MODEL,
                shot_id=sid,
                params={"prompt": prompt, "steps": 4},
                latency_s=latency,
                status="ok",
            )
        except Exception as exc:
            latency = time.perf_counter() - t0
            log_run(
                stage="keyframes",
                model=_CF_MODEL,
                shot_id=sid,
                params={"prompt": prompt, "steps": 4},
                latency_s=latency,
                status="error",
                error=str(exc),
            )
            raise

    (OUT_DIR / "prompts.json").write_text(json.dumps(prompts_manifest, indent=2), encoding="utf-8")
    if pending:
        print(
            f"✓ Keyframes: {generated} generated, {skipped} existing, {pending} awaiting external tool/agent.\n"
            f"  → Prompts exported to outputs/keyframes/prompts.json (or add CLOUDFLARE_* keys to .env)"
        )
    else:
        print(f"✓ Keyframes complete: {generated} generated, {skipped} cached")


if __name__ == "__main__":
    main()
