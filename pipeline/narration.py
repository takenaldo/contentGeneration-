"""
pipeline/narration.py
Stage 2: Generates spoken dialogue WAVs for every line in storyboard.json
using Gemini 3.8 Flash TTS (free tier), then updates scene timeline ranges
using (scene WAV duration + 3.0s tolerance).

Reads:  storyboard.json  (timeline[*].dialogue, characters)
Writes: outputs/narration/<scene_id>_line_<idx:02d>_<speaker>.wav
        storyboard.json  (updated duration_seconds, timecode_start, timecode_end)
Logs:   runs.jsonl
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import wave
from pathlib import Path
from typing import Dict, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types

from pipeline import utils as pipeline_utils
from pipeline.utils import load_storyboard, log_run, retry

ROOT = Path(__file__).parent.parent
STORYBOARD_PATH = ROOT / "storyboard.json"
OUT_DIR = ROOT / "outputs" / "narration"
CACHE_INDEX = OUT_DIR / ".cache.json"
TIMELINE_TOLERANCE_S = 1.0

load_dotenv(ROOT / ".env")

_TTS_MODEL = "gemini-3.8-flash-tts"
_VOICE_MAP: Dict[str, str] = {
    "menelik_ii": "Charon",
    "empress_taytu": "Kore",
    "count_antonelli": "Fenrir",
}


def _write_wav(audio_bytes: bytes, mime_type: str, out_path: Path) -> None:
    """Write Gemini TTS audio bytes (WAV or raw 16-bit PCM) to a WAV file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if audio_bytes[:4] == b"RIFF":
        out_path.write_bytes(audio_bytes)
        return

    rate_match = re.search(r"rate=(\d+)", mime_type or "")
    sample_rate = int(rate_match.group(1)) if rate_match else 24000
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_bytes)


def _get_wav_duration_seconds(wav_path: Path) -> float:
    """Return exact duration in seconds of a WAV file."""
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        if rate <= 0:
            raise ValueError(f"Invalid sample rate {rate} in {wav_path}")
        return frames / float(rate)


def _format_timecode(seconds: float) -> str:
    """Format seconds as MM:SS or MM:SS.d."""
    total = max(0.0, round(seconds, 1))
    minutes = int(total // 60)
    rem = total - (minutes * 60)
    if abs(rem - round(rem)) < 1e-6:
        return f"{minutes:02d}:{int(round(rem)):02d}"
    return f"{minutes:02d}:{rem:04.1f}"


def _build_style_instruction(speaker_name: str, delivery: str) -> Optional[str]:
    """Build non-spoken delivery guidance so only `line` is inside `contents`."""
    if delivery:
        return (
            f"You are voicing {speaker_name}. Perform the spoken text strictly with a "
            f"{delivery} delivery. Do not read stage directions or instructions aloud."
        )
    return (
        f"You are voicing {speaker_name}. Read only the provided spoken text naturally "
        f"without adding extra words."
    )


@retry(max_attempts=3, backoff_s=2.0)
def _call_gemini_tts(
    client: genai.Client,
    line_text: str,
    voice_name: str,
    style_instruction: Optional[str],
):
    speech_cfg = types.SpeechConfig(
        voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                voice_name=voice_name,
            )
        )
    )
    if style_instruction:
        try:
            return client.models.generate_content(
                model=_TTS_MODEL,
                contents=line_text,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    system_instruction=style_instruction,
                    speech_config=speech_cfg,
                ),
            )
        except Exception:
            # Fallback if a model/endpoint rejects system_instruction with AUDIO modality
            pass

    return client.models.generate_content(
        model=_TTS_MODEL,
        contents=line_text,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=speech_cfg,
        ),
    )


def _line_hash(speaker: str, voice: str, delivery: str, line: str) -> str:
    payload = f"{_TTS_MODEL}|{speaker}|{voice}|{delivery}|{line}".encode(
        "utf-8")
    return hashlib.sha1(payload).hexdigest()[:12]


def _save_storyboard(storyboard: dict) -> None:
    save_fn = getattr(pipeline_utils, "save_storyboard", None)
    if callable(save_fn):
        save_fn(storyboard)
    else:
        STORYBOARD_PATH.write_text(json.dumps(
            storyboard, indent=2), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    storyboard = load_storyboard()
    characters = {c["id"]: c for c in storyboard.get("characters", [])}

    cache: Dict[str, str] = (
        json.loads(CACHE_INDEX.read_text(encoding="utf-8"))
        if CACHE_INDEX.exists()
        else {}
    )

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    client = genai.Client(api_key=api_key) if api_key else None

    generated = 0
    cached = 0
    current_time_s = 0.0

    for scene in storyboard.get("timeline", []):
        sid = scene["scene_id"]
        scene_wav_durations = []

        for idx, line_obj in enumerate(scene.get("dialogue", [])):
            time.sleep(60)  # avoid Gemini TTS rate limit
            speaker_id = line_obj["speaker"]
            speaker_name = characters.get(
                speaker_id, {}).get("name", speaker_id)
            delivery = line_obj.get("delivery", "").strip()
            text = line_obj["line"]
            voice_name = (
                characters.get(speaker_id, {}).get("voice")
                or _VOICE_MAP.get(speaker_id, "Kore")
            )

            out_path = OUT_DIR / f"{sid}_line_{idx:02d}_{speaker_id}.wav"
            shot_id = f"{sid}_line_{idx:02d}"
            sig = _line_hash(speaker_id, voice_name, delivery, text)

            if out_path.exists() and cache.get(shot_id) == sig:
                cached += 1
                scene_wav_durations.append(_get_wav_duration_seconds(out_path))
                continue

            if client is None:
                raise RuntimeError(
                    "GEMINI_API_KEY is not set in .env or environment")

            style_instruction = _build_style_instruction(
                speaker_name, delivery)
            print(f"  🎙  {shot_id} ({speaker_name} / {voice_name})...")
            t0 = time.perf_counter()
            try:
                # Pass ONLY `text` (`line`) in `contents` so tone instructions are never spoken
                response = _call_gemini_tts(
                    client, text, voice_name, style_instruction)
                latency = time.perf_counter() - t0

                audio_bytes = None
                mime_type = ""
                for cand in response.candidates or []:
                    for part in cand.content.parts or []:
                        if getattr(part, "inline_data", None) and part.inline_data.data:
                            audio_bytes = part.inline_data.data
                            mime_type = part.inline_data.mime_type or ""
                            break
                    if audio_bytes:
                        break

                if not audio_bytes:
                    raise RuntimeError(
                        f"Gemini TTS returned no audio data for {shot_id}")

                _write_wav(audio_bytes, mime_type, out_path)
                cache[shot_id] = sig
                generated += 1
                scene_wav_durations.append(_get_wav_duration_seconds(out_path))
                log_run(
                    stage="narration",
                    model=_TTS_MODEL,
                    shot_id=shot_id,
                    params={"speaker": speaker_id,
                            "voice": voice_name, "delivery": delivery},
                    latency_s=latency,
                    status="ok",
                )
            except Exception as exc:
                latency = time.perf_counter() - t0
                log_run(
                    stage="narration",
                    model=_TTS_MODEL,
                    shot_id=shot_id,
                    params={"speaker": speaker_id,
                            "voice": voice_name, "delivery": delivery},
                    latency_s=latency,
                    status="error",
                    error=str(exc),
                )
                raise

        # Update scene timeline using generated/cached WAV length + 1.0s tolerance
        if scene_wav_durations:
            narration_s = sum(scene_wav_durations)
            scene_duration_s = round(narration_s + TIMELINE_TOLERANCE_S, 1)
        else:
            scene_duration_s = float(scene.get("duration_seconds", 0.0))

        start_s = round(current_time_s, 1)
        end_s = round(start_s + scene_duration_s, 1)

        scene["timecode_start"] = _format_timecode(start_s)
        scene["timecode_end"] = _format_timecode(end_s)
        scene["duration_seconds"] = (
            int(scene_duration_s) if scene_duration_s.is_integer(
            ) else scene_duration_s
        )
        current_time_s = end_s

    if "estimated_runtime_seconds" in storyboard.get("project", {}):
        total_s = round(current_time_s, 1)
        storyboard["project"]["estimated_runtime_seconds"] = (
            int(total_s) if total_s.is_integer() else total_s
        )

    _save_storyboard(storyboard)
    CACHE_INDEX.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    print(f"✓ Narration complete: {generated} generated, {cached} cached")


if __name__ == "__main__":
    main()
