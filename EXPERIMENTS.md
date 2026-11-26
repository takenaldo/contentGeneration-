# EXPERIMENTS.md

Hypothesis → change → result entries grounded in [runs.jsonl](runs.jsonl).

---

## Experiment 1: Gemini SDK Migration (`google-generativeai` → `google-genai`)

**Date:** 2026-11-25
**Stage:** `smoke_test` / `narration`
**Hypothesis:** Migrating from the deprecated `google-generativeai` package to `google-genai` (`genai.Client`) with `models/gemini-3.5-flash-lite` will resolve the 404 model retirement error and support native `SpeechConfig` TTS.
**Change:** Replaced `google-generativeai` with `google-genai>=1.0` in `requirements.txt`, `smoke_test.py`, and `pipeline/narration.py`.
**Result:** Smoke test succeeded in 1.69s (`runs.jsonl` line 5) and `gemini-3.8-flash-tts` returned clean audio.
**Conclusion:** Keep `google-genai` across all Gemini stages.

---

## Experiment 2: Character-Dialogue TTS vs. API Rate Limits

**Date:** 2026-11-25 – 2026-11-26
**Stage:** `narration`
**Hypothesis:** Per-line character dialogue with inter-request pacing and SHA-1 caching can preserve the drama of multiple voices while avoiding avoidable Gemini free-tier quota failures.
**Change:** Added per-line cache hashing and pacing in `pipeline/narration.py`. The current `storyboard.json` uses three character voices: Charon for Menelik II, Kore for Empress Taytu, and Fenrir for Count Antonelli.
**Result:** Earlier runs hit `429 RESOURCE_EXHAUSTED` 8 times (`runs.jsonl`). Caching preserved completed WAVs (31 total ok calls, avg 7.32s), but a completely uncached dialogue run still requires enough quota for every line.
**Conclusion:** Character dialogue is the intended storytelling format; 60-second pacing and caching improve reliability but do not remove the Gemini free-tier quota constraint.

---

## Experiment 3: Structured Keyframe Prompt Assembly (`style_block` + `camera` + `characters`)

**Date:** 2026-11-25
**Stage:** `keyframes`
**Hypothesis:** Combining `project.visual_style`, scene `camera` framing, `visual_description`, and character `visual_notes` will keep lighting and costumes consistent across all 7 shots.
**Change:** Implemented `build_keyframe_prompt()` in `pipeline/keyframes.py` and ran `@cf/black-forest-labs/flux-1-schnell` (4 steps).
**Result:** All 7 keyframes (`SC01.png`–`SC07.png`) generated in 21.43s total (avg 3.06s/image, 0 errors).
**Conclusion:** Fast and reliable for visual iteration.

---

## Experiment 4: Music Generation via `facebook/musicgen-small` (HF Inference vs. Local CPU vs. Kaggle CUDA)

**Date:** 2026-11-25
**Stage:** `music`
**Hypothesis:** Using `facebook/musicgen-small` directly via `transformers` (with Kaggle GPU acceleration and FFmpeg looping) will reliably produce the two score tracks after HF Serverless Inference failed.
**Change:** Tested HF Inference API (failed with `403`/`400`), then ran `facebook/musicgen-small` locally on CPU and via `notebooks/music_kernel/musicgen_kaggle.ipynb` on Kaggle CUDA, passing `HF_TOKEN` for Hub downloads.
**Result:** Local CPU generated both tracks in ~333.5s each; Kaggle CUDA generated `MUS_01_TENSION` in 42.83s and `MUS_02_DEFIANCE` in 39.05s (`runs.jsonl` lines 33–34).
**Conclusion:** `facebook/musicgen-small` on Kaggle CUDA is ~8x faster than local CPU and avoids HF Inference endpoint errors but still slow to execute.

---

## Experiment 5: Wan 2.2 TI2V-5B on Kaggle T4 (Resolution & Memory Tuning)

**Date:** 2026-11-25 – 2026-11-26
**Stage:** `shots`
**Hypothesis:** Enabling `enable_sequential_cpu_offload()`, VAE tiling/slicing, and capping output to `512x288` / 33 frames / 20 steps will prevent T4 `OutOfMemoryError` and generate real motion clips.
**Change:** Updated `notebooks/wan22_kaggle.ipynb` with memory optimizations and `rglob` dataset discovery, plus a 90s upload wait in `pipeline/shots.py`.
**Result:** Initial `832x480` (81 frames) run crashed with `OutOfMemoryError`. At `512x288` (33 frames), all 7 shots completed in 3,011.99s (~50.2 min total, avg 430.28s/shot).
**Conclusion:** Real AI motion works on free Kaggle T4, but ~7.2 min/shot makes experimentation slow; keep FFmpeg Ken Burns fallback for quick local assembly tests.

---

## Experiment 6: FFmpeg Audio Ducking (`sidechaincompress`) + `-14 LUFS` Normalisation

**Date:** 2026-11-25
**Stage:** `assemble`
**Hypothesis:** Ducking music under narration with `sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500` and normalising to `-14 LUFS` will keep narration clear without manual volume keyframing.
**Change:** Built the FFmpeg filtergraph in `pipeline/assemble.py` with `asplit=2` on `voice_bus` and `loudnorm=I=-14:TP=-1:LRA=11`.
**Result:** Rendered both `outputs/film_16x9.mp4` and `outputs/film_9x16.mp4` in 35.94s total.
**Conclusion:** Clean automated mix.

---

## Experiment 7: Character-Specific TTS Voice Mapping

**Date:** 2026-11-26
**Stage:** `narration`
**Hypothesis:** Mapping Menelik II to Charon, Taytu to Kore, and Antonelli to Fenrir will improve dialogue comprehension compared with one narrator.
**Change:** Added `_VOICE_MAP` and character lookup logic in `pipeline/narration.py`.
**Result:** The pipeline produces separate WAV files for every line, and `runs.jsonl` records speaker and voice parameters.
**Conclusion:** Voice differentiation is reproducible, but listener preference still requires a completed audience test.

---

## Experiment 8: Cloudflare FLUX vs. External Keyframe Service

**Date:** 2026-11-25
**Stage:** `keyframes`
**Hypothesis:** Four-step FLUX.1 Schnell generation is fast enough to create all seven scene anchors without a manual external agent.
**Change:** Added optional Cloudflare API generation; otherwise exports `prompts.json`.
**Result:** 7 successful keyframes in 21.43s, with no model errors logged.
**Conclusion:** Cloudflare is practical for fast drafts, while exported prompts keep the stage usable without credentials.

---

## Experiment 9: Ken Burns vs. Wan 2.2 Motion

**Date:** 2026-11-25 – 2026-11-26
**Stage:** `shots`
**Hypothesis:** Wan 2.2 may create more convincing motion, but FFmpeg Ken Burns is a faster review-cut fallback.
**Change:** Added `--wan`, Kaggle/Hugging Face routes, and Ken Burns/slate fallbacks.
**Result:** Wan 2.2 cost ~50.2 GPU minutes for 7 shots, averaging 430.28s each; FFmpeg assembly remained approximately 35.94s for both aspect ratios.
**Conclusion:** Wan 2.2 provides stronger potential motion but is too slow for rapid iteration; Ken Burns is retained as the default.

---

## Experiment 10: 16:9 vs. 9:16 Assembly

**Date:** 2026-11-25
**Stage:** `assemble`
**Hypothesis:** Rendering both aspect ratios from the same storyboard and filtergraph will expose fewer timing and subtitle regressions than maintaining separate cuts.
**Change:** `pipeline/assemble.py` renders 16:9 and 9:16 with shared scenes, narration, music, loudness, and subtitle logic.
**Result:** Both film outputs were rendered in the measured 35.94s assembly run.
**Conclusion:** Shared assembly logic is more maintainable, but safe text placement still needs manual 9:16 visual review.
