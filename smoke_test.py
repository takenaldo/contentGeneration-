"""
smoke_test.py
Smoke tests for the AI-Content Generation pipeline model endpoints.

Checks all configured endpoints and logs each result to runs.jsonl:
  1. Gemini Text        (models/gemini-3.5-flash-lite via GEMINI_API_KEY)
  2. Cloudflare FLUX.1  (@cf/black-forest-labs/flux-1-schnell via CLOUDFLARE_*)
  3. Hugging Face Hub   (whoami via HF_TOKEN)
  4. Kaggle API         (authenticate via KAGGLE_* / .kaggle/)

Optional flags (avoid burning tight quotas on every run):
  --tts                 Also test Gemini TTS (gemini-3.8-flash-tts; 10 RPD free limit)
  --hf-inference        Also test HF Inference endpoints (musicgen-small & Wan2.2-TI2V-5B)
  --all                 Run all optional endpoint tests too
  --strict              Exit non-zero if any configured endpoint fails

Usage:
    source .venv/bin/activate
    python smoke_test.py
    python smoke_test.py --all
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Callable, List, Tuple

import httpx
from dotenv import load_dotenv

from pipeline.utils import log_run

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

STAGE = "smoke_test"


def _run_check(name: str, model: str, fn: Callable[[], str], params: dict | None = None) -> Tuple[str, str, float, str]:
    t0 = time.perf_counter()
    try:
        detail = fn()
        latency = time.perf_counter() - t0
        log_run(stage=STAGE, model=model, params=params or {}, latency_s=latency, status="ok")
        print(f"  ✓ {name} ({latency:.2f}s): {detail}")
        return name, "ok", latency, detail
    except Exception as exc:
        latency = time.perf_counter() - t0
        err = str(exc)
        log_run(stage=STAGE, model=model, params=params or {}, latency_s=latency, status="error", error=err)
        print(f"  ✗ {name} ({latency:.2f}s): {err}")
        return name, "error", latency, err


def test_gemini_text(api_key: str) -> str:
    from google import genai
    model = "models/gemini-3.5-flash-lite"
    prompt = "Reply with exactly one sentence: confirm that the Heritage Short pipeline can reach you."
    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(model=model, contents=prompt)
    return (resp.text or "").strip()[:120]


def test_gemini_tts(api_key: str) -> str:
    from google import genai
    from google.genai import types
    model = "gemini-3.8-flash-tts"
    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(
        model=model,
        contents="Testing Heritage Short narration.",
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Charon")
                )
            ),
        ),
    )
    for cand in resp.candidates or []:
        for part in cand.content.parts or []:
            if getattr(part, "inline_data", None) and part.inline_data.data:
                return f"received {len(part.inline_data.data)} audio bytes"
    raise RuntimeError("No audio data returned")


def test_cloudflare_flux(account_id: str, api_token: str) -> str:
    model = "@cf/black-forest-labs/flux-1-schnell"
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    resp = httpx.post(
        url,
        headers={"Authorization": f"Bearer {api_token}"},
        json={"prompt": "minimal golden sunbeam over dark stone, 16:9", "steps": 1},
        timeout=60.0,
    )
    resp.raise_for_status()
    return f"HTTP {resp.status_code} ({len(resp.content)} bytes)"


def test_hf_whoami(hf_token: str) -> str:
    resp = httpx.get(
        "https://huggingface.co/api/whoami-v2",
        headers={"Authorization": f"Bearer {hf_token}"},
        timeout=20.0,
    )
    resp.raise_for_status()
    data = resp.json()
    return f"authenticated as {data.get('name', 'unknown')}"


def test_hf_inference(model_id: str, hf_token: str, payload: dict) -> str:
    url = f"https://router.huggingface.co/hf-inference/models/{model_id}"
    resp = httpx.post(
        url,
        headers={"Authorization": f"Bearer {hf_token}"},
        json=payload,
        timeout=60.0,
    )
    resp.raise_for_status()
    return f"HTTP {resp.status_code} ({len(resp.content)} bytes)"


def test_kaggle_auth() -> str:
    os.environ.setdefault("KAGGLE_CONFIG_DIR", str(ROOT / ".kaggle"))
    if os.getenv("KAGGLE_API_TOKEN") and not os.getenv("KAGGLE_KEY"):
        os.environ["KAGGLE_KEY"] = os.environ["KAGGLE_API_TOKEN"].strip()
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    username = os.getenv("KAGGLE_USERNAME", "").strip() or api.get_config_value("username") or "authenticated"
    return f"authenticated ({username})"


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke test configured Heritage Short model endpoints.")
    parser.add_argument("--tts", action="store_true", help="Also test Gemini TTS (uses 1 of 10 daily free requests)")
    parser.add_argument("--hf-inference", action="store_true", help="Also test HF Inference endpoints (musicgen-small, Wan2.2)")
    parser.add_argument("--all", action="store_true", help="Run all optional endpoint tests")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any configured endpoint fails")
    args = parser.parse_args()

    run_tts = args.tts or args.all
    run_hf_inf = args.hf_inference or args.all

    print("─" * 64)
    print("  Heritage Short — Endpoint Smoke Tests")
    print("─" * 64)

    results: List[Tuple[str, str, float, str]] = []

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        results.append(_run_check(
            "Gemini Text", "models/gemini-3.5-flash-lite",
            lambda: test_gemini_text(gemini_key),
        ))
        if run_tts:
            results.append(_run_check(
                "Gemini TTS", "gemini-3.8-flash-tts",
                lambda: test_gemini_tts(gemini_key),
            ))
        else:
            print("  ↷ Gemini TTS skipped (pass --tts or --all to test; 10 RPD free limit)")
    else:
        print("  ↷ Gemini skipped (GEMINI_API_KEY not set)")

    cf_account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    cf_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if cf_account and cf_token:
        results.append(_run_check(
            "Cloudflare FLUX.1", "@cf/black-forest-labs/flux-1-schnell",
            lambda: test_cloudflare_flux(cf_account, cf_token),
        ))
    else:
        print("  ↷ Cloudflare FLUX.1 skipped (CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN not set)")

    hf_token = os.getenv("HF_TOKEN", "").strip()
    if hf_token:
        results.append(_run_check(
            "Hugging Face Hub", "huggingface.co/api/whoami-v2",
            lambda: test_hf_whoami(hf_token),
        ))
        if run_hf_inf:
            results.append(_run_check(
                "HF Inference MusicGen", "facebook/musicgen-small (hf-inference)",
                lambda: test_hf_inference("facebook/musicgen-small", hf_token, {"inputs": "quiet cello drone"}),
            ))
            results.append(_run_check(
                "HF Inference Wan 2.2", "Wan-AI/Wan2.2-TI2V-5B (hf-inference)",
                lambda: test_hf_inference("Wan-AI/Wan2.2-TI2V-5B", hf_token, {"inputs": "test"}),
            ))
        else:
            print("  ↷ HF Inference endpoints skipped (pass --hf-inference or --all to test)")
    else:
        print("  ↷ Hugging Face skipped (HF_TOKEN not set)")

    has_kaggle = bool(
        os.getenv("KAGGLE_API_TOKEN", "").strip()
        or (os.getenv("KAGGLE_USERNAME", "").strip() and os.getenv("KAGGLE_KEY", "").strip())
        or (ROOT / ".kaggle" / "kaggle.json").exists()
        or (ROOT / ".kaggle" / "access_token").exists()
        or (Path.home() / ".kaggle" / "kaggle.json").exists()
    )
    if has_kaggle:
        results.append(_run_check(
            "Kaggle API", "kaggle-api",
            test_kaggle_auth,
        ))
    else:
        print("  ↷ Kaggle API skipped (no Kaggle credentials found)")

    print("─" * 64)
    ok_count = sum(1 for r in results if r[1] == "ok")
    err_count = sum(1 for r in results if r[1] == "error")
    print(f"  Summary: {ok_count} ok, {err_count} failed (logged to runs.jsonl)")
    print("─" * 64)

    if args.strict and err_count > 0:
        sys.exit(1)
    if not results:
        sys.exit("No configured endpoints found in .env")


if __name__ == "__main__":
    main()
