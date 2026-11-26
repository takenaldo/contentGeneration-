# ARCHITECTURE.md

## Overview

`storyboard.json` is the single contract between all six pipeline stages. [start.py](start.py) orchestrates each stage in order (or individually via `--step` / `--from` / `--interactive`), reading from `storyboard.json`, writing artifacts to `outputs/`, and logging model calls to `runs.jsonl`.

## Stage Contracts

```
storyboard.json
      │
      ├─► 1. pipeline/validate.py   → validates against schema/storyboard.schema.json
      │
      ├─► 2. pipeline/narration.py  → outputs/narration/<scene_id>_line_<idx>_<speaker>.wav
      │                                (Gemini 3.8 Flash TTS, hash-cached)
      │
      ├─► 3. pipeline/keyframes.py  → outputs/keyframes/prompts.json
      │                                outputs/keyframes/<scene_id>.png
      │                                (Cloudflare Workers AI: flux-1-schnell)
      │
      ├─► 4. pipeline/shots.py      → outputs/shots/jobs.json
      │                                outputs/shots/<scene_id>.mp4
      │                                (FFmpeg Ken Burns by default; Wan 2.2 opt-in via --wan)
      │
      ├─► 5. pipeline/music.py      → outputs/music/cues.json
      │                                outputs/music/<track_id>.wav
      │                                (Meta MusicGen via HF transformers or temp fallback)
      │
      └─► 6. pipeline/assemble.py   → outputs/subtitles.srt
                                       outputs/film_16x9.mp4
                                       outputs/film_9x16.mp4
                                       (FFmpeg: concat, drawtext title, sidechaincompress
                                        ducking, SRT burn-in, -14 LUFS loudnorm, "Made with AI" end card)
```

## Caching

- **Narration (`pipeline/narration.py`):** Computes a SHA-1 hash of `(model, speaker, voice, delivery, line)` in `outputs/narration/.cache.json` and skips lines whose WAV already exists with a matching hash. Changing one line regenerates only that line.
- **Keyframes, Shots, Music:** Skip any scene/track whose output file already exists (`outputs/keyframes/<scene_id>.png`, `outputs/shots/<scene_id>.mp4`, `outputs/music/<track_id>.wav`). Delete a specific output file to regenerate only that asset.

## Failure Handling

- `@retry(max_attempts=3, backoff_s=2.0)` in `pipeline/utils.py` retries transient API/network errors.
- `shots.py` defaults to FFmpeg Ken Burns (`zoompan`) over keyframes (or dark slate) for fast local runs; pass `--wan` (or `USE_WAN=1`) to run HF Inference / Kaggle `Wan2.2-TI2V-5B-Diffusers` GPU notebook with automatic fallback to Ken Burns.
- `music.py` tries HF Inference API → Kaggle `musicgen-small` GPU notebook → local `facebook/musicgen-small` (`transformers`) → silent temp WAVs if dependencies are missing.
- All blockers and resolutions are documented in [FAILURES.md](FAILURES.md).

## Clean-Clone Reproducibility

1. Python 3.10+, FFmpeg, and `ffprobe` must be available.
2. Copy `.env.example` to `.env`; `.env` and `.kaggle/` are excluded by `.gitignore`.
3. Install `requirements.txt`.
4. Run `python start.py` for the complete stage sequence or a selected stage with
   `python start.py --step <name>`.
5. Use `--cut radio` or `--cut near-final` for review cuts and `--wan` for opt-in Wan
   motion generation.

Fallback behavior is intentional: missing keyframes become prompts/slates, missing
shots become Ken Burns or slates, and missing music may become silent temp WAVs.
This makes assembly possible after partial generation, while logs distinguish cached
successes, provider success, and fallback behavior.

## Secrets & Logging

- Secrets (`GEMINI_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `HF_TOKEN`, `KAGGLE_USERNAME`, `KAGGLE_API_TOKEN`) live in `.env` (git-ignored) and are loaded via `python-dotenv`. `HF_TOKEN` is used for authenticated Hugging Face Hub model weight downloads in Kaggle notebooks.
- Every API/model call appends one JSON line to [runs.jsonl](runs.jsonl) via `log_run()`.
