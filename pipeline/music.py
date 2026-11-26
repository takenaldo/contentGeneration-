"""
pipeline/music.py
Stage 5: Generates score tracks for the film.

- Exports `outputs/music/cues.json`.
- Keeps any existing `outputs/music/<track_id>.wav` (delete old files to regenerate).
- If Kaggle credentials are configured (`KAGGLE_API_TOKEN` or `KAGGLE_USERNAME`+`KAGGLE_KEY`
  in .env, or `.kaggle/`), runs `notebooks/music_kernel/musicgen_kaggle.ipynb`
  programmatically on Kaggle GPU and downloads `<track_id>.wav` into `outputs/music/`.
- Otherwise falls back to local MusicGen (`transformers`) or silent temp WAVs.

Reads:  storyboard.json  (project.audio_score)
Writes: outputs/music/<track_id>.wav, outputs/music/cues.json
Logs:   runs.jsonl
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List

import httpx
from dotenv import load_dotenv

from pipeline.utils import load_storyboard, log_run, retry

ROOT = Path(__file__).parent.parent
OUT_DIR = ROOT / "outputs" / "music"
KERNEL_DIR = ROOT / "notebooks" / "music_kernel"
RUNS_LOG = ROOT / "runs.jsonl"

load_dotenv(ROOT / ".env")
os.environ.setdefault("KAGGLE_CONFIG_DIR", str(ROOT / ".kaggle"))


def _parse_tc(tc: str) -> float:
    parts = [float(p) for p in tc.strip().split(":")]
    if len(parts) == 2:
        return parts[0] * 60.0 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600.0 + parts[1] * 60.0 + parts[2]
    raise ValueError(f"Unsupported timecode: {tc}")


def _silent_track(duration: float, out_path: Path) -> None:
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={duration}",
        "-c:a", "pcm_s16le",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


@retry(max_attempts=3, backoff_s=3.0)
def _call_hf_musicgen(prompt: str, hf_token: str) -> bytes:
    """Call Hugging Face Inference API for facebook/musicgen-small."""
    url = "https://router.huggingface.co/hf-inference/models/facebook/musicgen-small"
    headers = {"Authorization": f"Bearer {hf_token}"}
    resp = httpx.post(url, headers=headers, json={"inputs": prompt}, timeout=120.0)
    resp.raise_for_status()
    return resp.content


def _extend_to_duration(src_audio: Path, duration: float, out_path: Path) -> None:
    """Loop/trim *src_audio* with FFmpeg so it matches *duration* cleanly at 44.1kHz stereo."""
    cmd = [
        "ffmpeg", "-y",
        "-stream_loop", "-1", "-i", str(src_audio),
        "-t", str(duration),
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _run_hf_musicgen(missing: List[Dict[str, Any]], hf_token: str) -> int:
    generated = 0
    for cue in missing:
        tid = cue["track_id"]
        duration = cue["duration_seconds"]
        prompt = cue["caption"]
        out_path = OUT_DIR / f"{tid}.wav"
        print(f"  🎵 {tid}: generating via Hugging Face Inference API (musicgen-small)...")
        t0 = time.perf_counter()
        try:
            audio_bytes = _call_hf_musicgen(prompt, hf_token)
            latency = time.perf_counter() - t0
            raw_path = OUT_DIR / f"{tid}_raw.audio"
            raw_path.write_bytes(audio_bytes)
            _extend_to_duration(raw_path, duration, out_path)
            raw_path.unlink(missing_ok=True)
            generated += 1
            log_run(
                stage="music",
                model="facebook/musicgen-small (hf-inference)",
                shot_id=tid,
                params={"prompt": prompt},
                latency_s=latency,
                status="ok",
            )
        except Exception as exc:
            latency = time.perf_counter() - t0
            log_run(
                stage="music",
                model="facebook/musicgen-small (hf-inference)",
                shot_id=tid,
                params={"prompt": prompt},
                latency_s=latency,
                status="error",
                error=str(exc),
            )
            raise
    return generated


def _has_kaggle_creds() -> bool:
    if os.getenv("KAGGLE_API_TOKEN", "").strip():
        return True
    if os.getenv("KAGGLE_USERNAME", "").strip() and os.getenv("KAGGLE_KEY", "").strip():
        return True
    return (ROOT / ".kaggle" / "kaggle.json").exists() or (Path.home() / ".kaggle" / "kaggle.json").exists()


def _run_kaggle_musicgen() -> int:
    """Upload cues.json, push & run musicgen_kaggle.ipynb on Kaggle GPU, download WAVs."""
    if os.getenv("KAGGLE_API_TOKEN") and not os.getenv("KAGGLE_KEY"):
        os.environ["KAGGLE_KEY"] = os.environ["KAGGLE_API_TOKEN"].strip()

    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    username = (
        os.getenv("KAGGLE_USERNAME", "").strip()
        or api.get_config_value("username")
    )
    if not username:
        # Try fetching current user via API if using KAGGLE_API_TOKEN only
        raise RuntimeError(
            "Set KAGGLE_USERNAME in .env alongside KAGGLE_API_TOKEN so dataset/kernel slugs can be built."
        )

    dataset_slug = f"{username}/heritage-short-music-cues"
    kernel_slug = f"{username}/heritage-short-musicgen"

    # 1. Stage dataset
    ds_dir = OUT_DIR / "_kaggle_dataset"
    ds_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUT_DIR / "cues.json", ds_dir / "cues.json")
    ds_meta = {
        "title": "Heritage Short Music Cues",
        "id": dataset_slug,
        "licenses": [{"name": "CC0-1.0"}],
    }
    (ds_dir / "dataset-metadata.json").write_text(json.dumps(ds_meta, indent=2), encoding="utf-8")

    print(f"  ☁  Uploading cues.json to Kaggle dataset '{dataset_slug}'...")
    try:
        api.dataset_status(dataset_slug)
        api.dataset_create_version(str(ds_dir), version_notes="Updated music cues", dir_mode="zip")
    except Exception:
        api.dataset_create_new(str(ds_dir), dir_mode="zip", public=False)

    # 2. Push & trigger GPU notebook
    kernel_meta = {
        "id": kernel_slug,
        "title": "heritage-short-musicgen",
        "code_file": "musicgen_kaggle.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": True,
        "dataset_sources": [dataset_slug],
        "competition_sources": [],
        "kernel_sources": [],
        "model_sources": [],
    }
    (KERNEL_DIR / "kernel-metadata.json").write_text(json.dumps(kernel_meta, indent=2), encoding="utf-8")

    print(f"  🚀 Pushing & running '{kernel_slug}' on Kaggle GPU...")
    api.kernels_push(str(KERNEL_DIR))

    # 3. Poll until complete
    while True:
        status_resp = api.kernels_status(kernel_slug)
        status = getattr(status_resp, "status", None) or str(status_resp)
        status_lower = str(status).lower()
        print(f"     Kaggle kernel status: {status}")
        if "complete" in status_lower:
            break
        if "error" in status_lower or "cancel" in status_lower:
            raise RuntimeError(f"Kaggle kernel failed with status: {status}")
        time.sleep(15)

    # 4. Download outputs & move WAVs into outputs/music/
    dl_dir = OUT_DIR / "_kaggle_out"
    dl_dir.mkdir(parents=True, exist_ok=True)
    api.kernels_output(kernel_slug, path=str(dl_dir))

    downloaded = 0
    for wav in dl_dir.rglob("*.wav"):
        if wav.name.endswith("_raw.wav"):
            continue
        shutil.copy2(wav, OUT_DIR / wav.name)
        downloaded += 1

    music_log = dl_dir / "music_runs.jsonl"
    if music_log.exists():
        with RUNS_LOG.open("a", encoding="utf-8") as fh:
            fh.write(music_log.read_text(encoding="utf-8"))

    return downloaded


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    storyboard = load_storyboard()
    score = storyboard.get("project", {}).get("audio_score", {})
    bpm = score.get("master_bpm", 68)
    key = score.get("key_signature", "")

    cues: List[Dict[str, Any]] = []
    missing: List[Dict[str, Any]] = []

    for trk in score.get("tracks", []):
        tid = trk["track_id"]
        start_s = _parse_tc(trk["timecode_start"])
        end_s = _parse_tc(trk["timecode_end"])
        duration = max(1.0, end_s - start_s)
        out_path = OUT_DIR / f"{tid}.wav"

        instrumentation = ", ".join(trk.get("instrumentation", []))
        prompt = f"{instrumentation}, {bpm} BPM, {key}, instrumental film score, cinematic".strip(", ")

        cue = {
            "track_id": tid,
            "name": trk.get("name", tid),
            "duration_seconds": duration,
            "bpm": bpm,
            "key": key,
            "instrumental": True,
            "caption": prompt,
            "output_path": str(out_path.relative_to(ROOT)),
        }
        cues.append(cue)
        if not out_path.exists():
            missing.append(cue)

    (OUT_DIR / "cues.json").write_text(json.dumps(cues, indent=2), encoding="utf-8")

    if not missing:
        print(f"✓ Music ready: {len(cues)} existing WAVs (cached)")
        return

    hf_token = os.getenv("HF_TOKEN", "").strip()
    if hf_token:
        try:
            count = _run_hf_musicgen(missing, hf_token)
            print(f"✓ Hugging Face MusicGen complete: {count} WAVs saved to outputs/music/")
            return
        except Exception as exc:
            print(f"  ⚠ HF Inference API failed ({exc}); falling back...")

    if _has_kaggle_creds():
        count = _run_kaggle_musicgen()
        print(f"✓ Kaggle MusicGen complete: {count} WAVs downloaded to outputs/music/")
        return

    for cue in missing:
        _silent_track(cue["duration_seconds"], OUT_DIR / f"{cue['track_id']}.wav")
    print(f"✓ Music temp fallbacks created ({len(missing)}). Set KAGGLE_API_TOKEN & KAGGLE_USERNAME in .env for Kaggle GPU.")


if __name__ == "__main__":
    main()
