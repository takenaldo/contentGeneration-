"""
pipeline/shots.py
Stage 4: Generates moving video clips for each scene.

- Default: generates motion clips from `outputs/keyframes/<scene_id>.png` using
  FFmpeg Ken Burns (`zoompan`), or a dark slate if the keyframe is missing.
- Optional (`--wan` flag or `USE_WAN=1` env var): attempts Wan 2.2 TI2V-5B via
  Hugging Face Inference API or Kaggle GPU (`notebooks/wan22_kaggle.ipynb`),
  falling back to Ken Burns / slate if unavailable.
- Exports `outputs/shots/jobs.json` and keeps any existing `outputs/shots/<scene_id>.mp4`.

Reads:  storyboard.json, outputs/keyframes/<scene_id>.png
Writes: outputs/shots/<scene_id>.mp4, outputs/shots/jobs.json
Logs:   runs.jsonl (when Wan 2.2 runs)
"""

from __future__ import annotations

import argparse
import base64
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
KEYFRAMES_DIR = ROOT / "outputs" / "keyframes"
OUT_DIR = ROOT / "outputs" / "shots"
NOTEBOOK_DIR = ROOT / "notebooks"
RUNS_LOG = ROOT / "runs.jsonl"

load_dotenv(ROOT / ".env")


def _resolution_for_aspect(aspect_ratio: str) -> str:
    return {"16:9": "1280x720", "9:16": "720x1280", "1:1": "1080x1080"}.get(aspect_ratio, "1280x720")


def _wan_dimensions(aspect_ratio: str) -> tuple[int, int, int]:
    """Return safe default (width, height, num_frames) for Wan 2.2 TI2V-5B to prevent VRAM OOM."""
    default_w, default_h = {
        "16:9": (640, 384),
        "9:16": (384, 640),
        "1:1": (512, 512),
    }.get(aspect_ratio, (640, 384))

    width = int(os.getenv("WAN_WIDTH", str(default_w)))
    height = int(os.getenv("WAN_HEIGHT", str(default_h)))
    num_frames = int(os.getenv("WAN_NUM_FRAMES", "49"))
    return width, height, num_frames


def _ken_burns_from_image(img_path: Path, duration: float, size: str, out_path: Path) -> None:
    w, h = size.split("x")
    frames = max(24, int(round(duration * 24)))
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(img_path),
        "-vf", (
            f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
            f"zoompan=z='min(zoom+0.0008,1.12)':d={frames}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={size}:fps=24"
        ),
        "-t", str(duration),
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _slate_fallback(duration: float, size: str, out_path: Path) -> None:
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=0x111318:s={size}:r=24:d={duration}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


@retry(max_attempts=2, backoff_s=3.0)
def _call_hf_i2v(image_bytes: bytes, prompt: str, hf_token: str) -> bytes:
    """Call Hugging Face Inference API for image-to-video (Wan 2.2 TI2V-5B)."""
    url = "https://router.huggingface.co/hf-inference/models/Wan-AI/Wan2.2-TI2V-5B"
    headers = {"Authorization": f"Bearer {hf_token}"}
    payload = {
        "inputs": base64.b64encode(image_bytes).decode("ascii"),
        "parameters": {"prompt": prompt},
    }
    resp = httpx.post(url, headers=headers, json=payload, timeout=180.0)
    resp.raise_for_status()
    return resp.content


def _run_hf_shots(missing_jobs: List[Dict[str, Any]], hf_token: str) -> int:
    generated = 0
    for job in missing_jobs:
        sid = job["scene_id"]
        kf_path = KEYFRAMES_DIR / f"{sid}.png"
        if not kf_path.exists():
            continue
        out_path = OUT_DIR / f"{sid}.mp4"
        prompt = job["motion_prompt"]
        print(f"  🎬 {sid}: generating via Hugging Face Inference API (Wan2.2-TI2V-5B)...")
        t0 = time.perf_counter()
        try:
            mp4_bytes = _call_hf_i2v(kf_path.read_bytes(), prompt, hf_token)
            latency = time.perf_counter() - t0
            out_path.write_bytes(mp4_bytes)
            generated += 1
            log_run(
                stage="shots",
                model="Wan-AI/Wan2.2-TI2V-5B (hf-inference)",
                shot_id=sid,
                params={"prompt": prompt},
                latency_s=latency,
                status="ok",
            )
        except Exception as exc:
            latency = time.perf_counter() - t0
            log_run(
                stage="shots",
                model="Wan-AI/Wan2.2-TI2V-5B (hf-inference)",
                shot_id=sid,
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
    return (
        (ROOT / ".kaggle" / "kaggle.json").exists()
        or (ROOT / ".kaggle" / "access_token").exists()
        or (Path.home() / ".kaggle" / "kaggle.json").exists()
    )


def _run_kaggle_wan22(jobs: List[Dict[str, Any]]) -> int:
    """Upload dataset, push & run notebooks/wan22_kaggle.ipynb on Kaggle GPU, download MP4s."""
    os.environ.setdefault("KAGGLE_CONFIG_DIR", str(ROOT / ".kaggle"))
    if os.getenv("KAGGLE_API_TOKEN") and not os.getenv("KAGGLE_KEY"):
        os.environ["KAGGLE_KEY"] = os.environ["KAGGLE_API_TOKEN"].strip()

    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    username = os.getenv("KAGGLE_USERNAME", "").strip() or api.get_config_value("username")
    if not username:
        raise RuntimeError("Could not determine Kaggle username from KAGGLE_USERNAME or kaggle.json")

    dataset_slug = f"{username}/heritage-short-assets"
    kernel_slug = f"{username}/heritage-short-wan22"

    # 1. Stage dataset folder (jobs.json + keyframes/*.png)
    ds_dir = OUT_DIR / "_kaggle_dataset"
    ds_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUT_DIR / "jobs.json", ds_dir / "jobs.json")
    kf_stage = ds_dir / "keyframes"
    kf_stage.mkdir(exist_ok=True)
    for job in jobs:
        kf = KEYFRAMES_DIR / f"{job['scene_id']}.png"
        if kf.exists():
            shutil.copy2(kf, kf_stage / kf.name)

    ds_meta = {
        "title": "Heritage Short Assets",
        "id": dataset_slug,
        "licenses": [{"name": "CC0-1.0"}],
    }
    (ds_dir / "dataset-metadata.json").write_text(json.dumps(ds_meta, indent=2), encoding="utf-8")

    print(f"  ☁  Uploading keyframes + jobs.json to Kaggle dataset '{dataset_slug}'...")
    try:
        api.dataset_status(dataset_slug)
        api.dataset_create_version(str(ds_dir), version_notes="Updated keyframes/jobs", dir_mode="zip")
    except Exception:
        api.dataset_create_new(str(ds_dir), dir_mode="zip", public=False)

    print("  ⏳ Waiting 90s for Kaggle to process the dataset upload...")
    for remaining in range(90, 0, -10):
        time.sleep(10)
        print(f"     {remaining}s remaining...")

    # 2. Push & trigger GPU notebook
    kernel_meta = {
        "id": kernel_slug,
        "title": "heritage-short-wan22",
        "code_file": "wan22_kaggle.ipynb",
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
    (NOTEBOOK_DIR / "kernel-metadata.json").write_text(json.dumps(kernel_meta, indent=2), encoding="utf-8")

    print(f"  🚀 Pushing & running '{kernel_slug}' on Kaggle GPU...")
    api.kernels_push(str(NOTEBOOK_DIR))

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
        time.sleep(20)

    # 4. Download outputs & move SC*.mp4 into outputs/shots/
    dl_dir = OUT_DIR / "_kaggle_out"
    dl_dir.mkdir(parents=True, exist_ok=True)
    api.kernels_output(kernel_slug, path=str(dl_dir))

    downloaded = 0
    for mp4 in dl_dir.rglob("SC*.mp4"):
        shutil.copy2(mp4, OUT_DIR / mp4.name)
        downloaded += 1

    wan_log = dl_dir / "wan_runs.jsonl"
    if wan_log.exists():
        with RUNS_LOG.open("a", encoding="utf-8") as fh:
            fh.write(wan_log.read_text(encoding="utf-8"))

    return downloaded


def main(use_wan: bool | None = None) -> None:
    if use_wan is None:
        use_wan = os.getenv("USE_WAN", "").strip().lower() in ("1", "true", "yes")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    storyboard = load_storyboard()
    project = storyboard.get("project", {})
    aspect_ratio = project.get("aspect_ratio", "16:9")
    size = _resolution_for_aspect(aspect_ratio)
    wan_width, wan_height, wan_num_frames = _wan_dimensions(aspect_ratio)

    jobs = []
    missing_jobs = []

    for scene in storyboard.get("timeline", []):
        sid = scene["scene_id"]
        duration = float(scene["duration_seconds"])
        cam = scene.get("camera", {})
        motion_prompt = f"{cam.get('movement', '')}. {scene.get('visual_description', '')}".strip(". ")
        kf_path = KEYFRAMES_DIR / f"{sid}.png"
        out_path = OUT_DIR / f"{sid}.mp4"

        job = {
            "scene_id": sid,
            "duration_seconds": duration,
            "motion_prompt": motion_prompt,
            "keyframe_path": str(kf_path.relative_to(ROOT)) if kf_path.exists() else None,
            "output_path": str(out_path.relative_to(ROOT)),
            "width": wan_width,
            "height": wan_height,
            "num_frames": wan_num_frames,
        }
        jobs.append(job)
        if not out_path.exists():
            missing_jobs.append(job)

    (OUT_DIR / "jobs.json").write_text(json.dumps(jobs, indent=2), encoding="utf-8")

    if not missing_jobs:
        print(f"✓ Shots ready: {len(jobs)} existing MP4s (cached)")
        return

    if use_wan:
        hf_token = os.getenv("HF_TOKEN", "").strip()
        if hf_token:
            try:
                count = _run_hf_shots(missing_jobs, hf_token)
                if count:
                    print(f"✓ Hugging Face Wan 2.2 complete: {count} MP4s saved to outputs/shots/")
                    return
            except Exception as exc:
                print(f"  ⚠ HF Inference API failed ({exc}); falling back...")

        if _has_kaggle_creds():
            try:
                count = _run_kaggle_wan22(missing_jobs)
                print(f"✓ Kaggle Wan 2.2 complete: {count} MP4s downloaded to outputs/shots/")
                return
            except ImportError:
                print("  ⚠ `kaggle` package not installed (pip install kaggle). Using Ken Burns fallback.")
            except Exception as exc:
                print(f"  ⚠ Kaggle Wan 2.2 run failed ({exc}); falling back to Ken Burns...")
        else:
            print("  ⚠ --wan set, but no HF_TOKEN or Kaggle credentials found; falling back to Ken Burns...")

    ken_burns = 0
    slates = 0
    for job in missing_jobs:
        sid = job["scene_id"]
        duration = job["duration_seconds"]
        kf_path = KEYFRAMES_DIR / f"{sid}.png"
        out_path = OUT_DIR / f"{sid}.mp4"
        if kf_path.exists():
            print(f"  🎞  {sid}: Ken Burns from {kf_path.name} ({duration}s)")
            _ken_burns_from_image(kf_path, duration, size, out_path)
            ken_burns += 1
        else:
            print(f"  ⬛ {sid}: slate fallback ({duration}s)")
            _slate_fallback(duration, size, out_path)
            slates += 1

    print(f"✓ Shots ready: {len(jobs) - len(missing_jobs)} existing, {ken_burns} Ken Burns, {slates} slates")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate scene shots (Ken Burns by default, or Wan 2.2 with --wan).")
    parser.add_argument("--wan", action="store_true", help="Use Wan 2.2 (HF Inference / Kaggle GPU) instead of Ken Burns")
    args = parser.parse_args()
    main(use_wan=True if args.wan else None)
