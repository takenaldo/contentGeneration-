# FAILURES.md

Real blockers encountered during development, what was tried, and how each was resolved.

---

## Failure 1: Retired Gemini Model (`gemini-2.0-flash-lite` 404)

**Date:** 2026-11-25
**Stage:** `smoke_test`
**What broke:** Calling `gemini-2.0-flash-lite` returned `404 This model models/gemini-2.0-flash-lite is no longer available`. Also, `google-generativeai` was deprecated in favor of `google-genai`.
**What I tried:** Tested `models/gemini-3.5-flash-lite ` (trailing space caused a `400` error), then stripped the model name and migrated `smoke_test.py` and `requirements.txt` to `google-genai`.
**What fixed it / workaround:** Using `google-genai` (`genai.Client`) with `models/gemini-3.5-flash-lite` succeeded in 1.69s (`runs.jsonl` line 5).

---

## Failure 2: Gemini Free-Tier Quotas & Fast Subscription Exhaustion (3 RPM & 10 RPD)

**Date:** 2026-11-25 – 2026-11-26
**Stage:** `narration` (`gemini-3.8-flash-tts`)
**What broke:** Finding free, high-quality TTS models was difficult, and Gemini TTS free-tier limits ran out very quickly — hitting `429 RESOURCE_EXHAUSTED` 8 times in `runs.jsonl` on both **3 requests/minute (RPM)** and **10 requests/day (RPD)**. Multi-character dialogue with retries easily burned through the entire daily quota before finishing all scenes.
**What I tried:** Added `time.sleep(30)` between TTS calls, `@retry(max_attempts=3, backoff_s=2.0)`, and SHA-1 content-hash caching (`outputs/narration/.cache.json`).
**What fixed it / workaround:** Caching prevents re-spending quota on unchanged lines. Dialogue remains character-based, with separate WAV files for each line across Menelik II, Empress Taytu, and Count Antonelli, and the 60-second pacing plus cache reduces repeated requests. Quota limits remain a constraint for a full uncached run.

---

## Failure 3: Hugging Face Inference API Failures (`403` / `400`)

**Date:** 2026-11-25
**Stage:** `music` & `shots`
**What broke:** Attempted to use Hugging Face Inference API (`router.huggingface.co/hf-inference`) with `HF_TOKEN` for `facebook/musicgen-small` and `Wan-AI/Wan2.2-TI2V-5B`. A read-only token returned `403 Forbidden`, and an updated fine-grained token returned `400 Bad Request` (3 errors on `musicgen-small`, 8 errors on `Wan2.2-TI2V-5B` in `runs.jsonl`).
**What I tried:** Created a fine-grained token with inference permissions and tested both endpoints with `httpx` retries.
**What fixed it / workaround:** Stopped relying on serverless HF Inference for audio/video generation. Used `HF_TOKEN` strictly for authenticated Hugging Face Hub model weight downloads inside Kaggle notebooks, and ran `facebook/musicgen-small` directly via `transformers` (CPU locally, CUDA on Kaggle).

---

## Failure 4: Kaggle `Wan2.2-TI2V-5B` Slowness, OOM, and Experimentation Friction

**Date:** 2026-11-25 – 2026-11-26
**Stage:** `shots` (`Wan-AI/Wan2.2-TI2V-5B-Diffusers` on Kaggle T4)
**What broke:** Running Wan 2.2 on Kaggle was slow and difficult to iterate on:
1. Kaggle's dataset upload needed a ~90s indexing delay before `/kaggle/input` mounted (`FileNotFoundError: jobs.json not found`).
2. `pip install imageio[ffmpeg]` triggered a `decorator 5.3.1` vs `moviepy 1.0.3` conflict warning.
3. Generating at `832x480` (81 frames) crashed with CUDA `OutOfMemoryError` on 15 GB T4 VRAM.
4. Even after fitting in memory, each shot took ~417–509s (~7.2 min), totaling **50.2 minutes** for 7 shots.
**What I tried:** Switched `glob` to `rglob`, added a 90s dataset wait in `pipeline/shots.py`, removed `imageio[ffmpeg]` from the notebook pip cell, enabled `enable_sequential_cpu_offload()` + VAE tiling/slicing, and capped resolution to `512x288`, 33 frames, 20 steps.
**What fixed it / workaround:** All 7 shots (`SC01`–`SC07`) completed cleanly on Kaggle T4 (`runs.jsonl` lines 43–49), while FFmpeg Ken Burns (`zoompan`) remains the fast local fallback in `pipeline/shots.py` for rapid offline experimentation.

---

## Failure 5: ACE-Step 1.5 Unavailable on CPU → Pivoted to `facebook/musicgen-small`

**Date:** 2026-11-25
**Stage:** `music`
**What broke:** Local machine is CPU-only, making ACE-Step 1.5 impractical locally, and generated music needed to span 72s (`MUS_01_TENSION`) and 63s (`MUS_02_DEFIANCE`).
**What I tried:** Tested `facebook/musicgen-small` locally on CPU (~333s/track) and on Kaggle CUDA (~41s/track).
**What fixed it / workaround:** Successfully generated both `MUS_01_TENSION.wav` and `MUS_02_DEFIANCE.wav` using `facebook/musicgen-small`, extended cleanly to exact cue durations with FFmpeg `stream_loop`.

---

## Failure 6: FFmpeg `sidechaincompress` Filtergraph Error

**Date:** 2026-11-25
**Stage:** `assemble`
**What broke:** FFmpeg failed with `Stream specifier 'voice_bus' ... matches no streams` and `Parsed_sidechaincompress: No channel layout for input 1`.
**What I tried:** Inspected the generated `outputs/timeline_16x9.ffscript`. `[voice_bus]` was referenced twice, and `anullsrc` lacked an explicit `aformat` before `sidechaincompress`.
**What fixed it / workaround:** Added `aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[voice_sc][voice_mix]` in `pipeline/assemble.py` so `[voice_bus]` is explicitly formatted and split cleanly.

---

## Failure 7: Character Face and Costume Consistency

**Date:** 2026-11-25 – 2026-11-26
**Stage:** `keyframes` / `shots`
**What broke:** Reviewer feedback reported that the room lighting was too dominant and synthetic faces were not sufficiently close to identifiable historical likenesses.
**What I tried:** Prompts combine `project.visual_style`, camera settings, scene descriptions, and character `visual_notes`; existing keyframes are cached and prompts are exported for external review.
**What fixed it / workaround:** The stage was re-run with specific likeness and costume notes. Full archival identity could not be guaranteed, so the ethics text labels the output as artistic interpretation.

---

## Failure 8: Ambiguous and Incorrect Historical/Linguistic Wording

**Date:** 2026-11-26
**Stage:** `validate` / `narration`
**What broke:** The storyboard had a duplicated language field, a malformed Amharic/Italian paraphrase in SC03, and questionable date wording.
**What I tried:** Reviewed scene text and separated structural validation from semantic historical review.
**What fixed it / workaround:** The malformed line was identified and retained as a flagged issue because no verified translation source was present. Schema validation cannot prove historical accuracy; it requires manual evidence review before release.

---

## Failure 9: Existing Assets Can Hide Broken Caches

**Date:** 2026-11-26
**Stage:** `narration` / `keyframes` / `shots` / `music`
**What broke:** Output existence alone can make a rerun look successful even when an old asset does not match the latest storyboard or intended provider.
**What I tried:** Narration uses a content hash; keyframes, shots, and music currently skip only by output existence.
**What fixed it / workaround:** Narration reliably regenerates changed lines. Other stages require deleting the relevant output file to force regeneration; successful generation is documented by `runs.jsonl`.
