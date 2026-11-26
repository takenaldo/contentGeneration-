# AI-Content Generation: The Heritage Short

A modular, step-by-step Python pipeline that turns [storyboard.json](storyboard.json) into a finished short film (*"The Treaty of Wuchale: A Line Drawn in Iron"*), exported in both **16:9** and **9:16** with character dialogue, generated keyframes, motion clips, score, subtitles, loudness normalisation, and an AI disclosure end card.

## Quick Start (One-Command Run)

```bash
# 1. Clone and enter the repo
git clone <repo-url> && cd contentGeneration

# 2. Prerequisites: Python 3.10+, FFmpeg/ffprobe, and network access

# 3. Create and activate the virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Configure API keys
cp .env.example .env
# Edit .env with GEMINI_API_KEY, CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN,
# and optionally HF_TOKEN, KAGGLE_USERNAME / KAGGLE_API_TOKEN for GPU notebooks

# 6. Run validation, dialogue, keyframes, shots, music, and assembly
python start.py
# (or: make film)
```

The command is intended to run from a clean clone. API credentials are optional for
fallback stages, but a full uncached run needs the relevant keys. The pipeline creates
`outputs/` artifacts and appends model measurements to `runs.jsonl`.

## Step-by-Step & Interactive Usage

```bash
# Pause between stages to inspect outputs or run external AI agents (Wan 2.2 / ACE-Step)
python start.py --interactive

# Run a single stage
python start.py --step validate
python start.py --step narration
python start.py --step keyframes
python start.py --step shots         # Default: FFmpeg Ken Burns
python start.py --step shots --wan   # Opt-in: Wan 2.2 (HF / Kaggle GPU)
python start.py --step music
python start.py --step assemble
python start.py --step assemble --cut radio       # Audio + slates + subtitles (fast pacing check)
python start.py --step assemble --cut near-final  # Available shots + slate fallback (review cut)

# Resume from a specific stage onward
python start.py --from shots

# Smoke-test configured model endpoints
python smoke_test.py
python smoke_test.py --all
```

## Pipeline Stages

| Stage | Script | Model / Tool | Output |
|-------|--------|--------------|--------|
| 1. Validate | `pipeline/validate.py` | `jsonschema` | Validates `storyboard.json` |
| 2. Narration | `pipeline/narration.py` | Gemini 3.8 Flash TTS | `outputs/narration/*.wav` |
| 3. Keyframes | `pipeline/keyframes.py` | Cloudflare FLUX.1 schnell | `outputs/keyframes/*.png` |
| 4. Shots | `pipeline/shots.py` | FFmpeg Ken Burns (default) / Wan 2.2 (`--wan`) | `outputs/shots/*.mp4` |
| 5. Music | `pipeline/music.py` | Meta MusicGen (`facebook/musicgen-small`) | `outputs/music/*.wav` |
| 6. Assemble | `pipeline/assemble.py` | FFmpeg (`drawtext`, `sidechaincompress`, `loudnorm`) | `outputs/film_16x9.mp4`, `outputs/film_9x16.mp4` |

## Key Practical Notes & Constraints

- **Dialogue-based narration:** `storyboard.json` represents the spoken story as scene dialogue across Menelik II, Empress Taytu, and Count Antonelli. `pipeline/narration.py` generates a separate TTS WAV for every dialogue line and assigns a character-specific prebuilt voice. Scene 1 (`SC01`) provides the opening historical epilogue text as an on-screen title.
- **Shots default to Ken Burns (`--wan` opt-in):** Running `Wan-AI/Wan2.2-TI2V-5B-Diffusers` on Kaggle T4 GPUs took ~7.2 minutes per shot (~50 minutes total for 7 shots at `512x288`, 33 frames). `pipeline/shots.py` now defaults to fast FFmpeg Ken Burns over keyframes, and only invokes Wan 2.2 when `--wan` (or `USE_WAN=1`) is set.
- **Hugging Face Inference vs. Hub:** Serverless HF Inference endpoints (`router.huggingface.co`) returned `403`/`400` errors for `musicgen-small` and `Wan2.2-TI2V-5B`; `HF_TOKEN` is used for authenticated Hub model downloads in Kaggle notebooks instead.

## Documentation & What It Costs

Built on free-tier APIs, Kaggle free GPU quota, and local CPU FFmpeg (`\$0.00` spent). See [COSTS.md](COSTS.md) for measured latencies and observed rate limits, [DESIGN.md](DESIGN.md) for storytelling intent, [ARCHITECTURE.md](ARCHITECTURE.md) for stage contracts, [EXPERIMENTS.md](EXPERIMENTS.md) for iterations, [FAILURES.md](FAILURES.md) for blockers, and [ETHICS.md](ETHICS.md) for licensing and historical likeness notes.
