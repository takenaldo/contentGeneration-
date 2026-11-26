# COSTS.md

Measured latency and GPU/CPU time per stage from [runs.jsonl](runs.jsonl), with free-tier limits observed during development.

| Stage | Model / Tool | Successful Calls | Avg Latency | Total Time | Compute | List-Price Equiv. |
|-------|-------------|------------------|-------------|------------|---------|-------------------|
| Smoke test | `models/gemini-3.5-flash-lite` | 2 | 1.73 s | 3.45 s | API (Free tier) | ~\$0.00 |
| Narration | `gemini-3.8-flash-tts` | 31 | 7.32 s | 226.77 s | API (Free tier) | ~\$0.00 |
| Keyframes | `@cf/black-forest-labs/flux-1-schnell` | 7 | 3.06 s | 21.43 s | API (Free tier) | ~\$0.00 |
| Shots (GPU) | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` | 7 | 430.28 s | 3,011.99 s (~50.2 min) | Kaggle T4 GPU | \$0.00 (Free quota) |
| Music (CPU + Kaggle CUDA) | `facebook/musicgen-small` | 4 (2 CPU, 2 CUDA) | 187.22 s overall (333.50 s CPU / 40.94 s CUDA) | 748.88 s | Local CPU / Kaggle GPU | \$0.00 |
| Assembly | FFmpeg (local CPU, 16:9 + 9:16) | 1 | 35.94 s | 35.94 s | Local CPU | \$0.00 |

**Observed Free-Tier & Platform Limits (2026-11-25 – 2026-11-26):**
- **Gemini API (`gemini-3.8-flash-tts`):** Strict **3 requests/minute (RPM)** and **10 requests/day (RPD)** on the free tier (`429 RESOURCE_EXHAUSTED` hit 8 times in `runs.jsonl`). Because the storyboard is dialogue-based, each character line is a separate TTS request; repeated uncached lines can exhaust quota quickly. The pipeline uses 60-second pacing between requests and SHA-1 caching to reduce repeated calls.
- **Hugging Face Inference API (`router.huggingface.co`):** Returned `403 Forbidden` (read-only token) and `400 Bad Request` on `facebook/musicgen-small` (3 errors) and `Wan-AI/Wan2.2-TI2V-5B` (8 errors). `HF_TOKEN` is used for authenticated Hub model downloads instead.
- **Kaggle T4 GPU (`Wan2.2-TI2V-5B-Diffusers`):** ~7.2 minutes per shot at `512x288`, 33 frames, 20 steps (~50.2 minutes for 7 shots). Higher resolutions (`832x480`, 81 frames) hit `OutOfMemoryError` on 15 GB T4 VRAM.
- **Cloudflare Workers AI (`@cf/black-forest-labs/flux-1-schnell`):** 7 keyframes generated in 21.43s total with zero rate-limit errors.
- **Local Machine:** CPU-only (no NVIDIA GPU); FFmpeg 4.4.2.

## Frontier and Alternative Comparison

| Option | Result | Evidence |
|--------|--------|----------|
| Gemini Flash TTS vs. one-narrator consolidation | Character dialogue gives stronger dramatic distinction but adds API requests and rate-limit risk | `runs.jsonl` includes narration latency and 429 failures |
| Hugging Face Inference vs. Kaggle GPU | HF serverless returned 403/400; Kaggle Hub downloads and CUDA execution worked | Music and shot entries in `runs.jsonl` |
| Cloudflare FLUX.1 Schnell vs. manual/external keyframes | Cloudflare produced 7 keyframes in 21.43s | 7 successful keyframe log entries |
| Wan 2.2 vs. FFmpeg Ken Burns | Wan was more generative but ~50 GPU minutes; Ken Burns is fast and deterministic | Kaggle logs and assembly timing |

No commercial frontier-model quote or live pricing was available for ElevenLabs, Runway,
OpenAI video, or an equivalent hosted TTS service. The `$0.00` values above describe
observed free-tier/Kaggle use, not a claim that commercial services have identical
quality or cost.
