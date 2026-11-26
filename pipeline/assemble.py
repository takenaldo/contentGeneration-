"""
pipeline/assemble.py
Stage 6: Syncs video shots, narration, and music score using FFmpeg.

Reads:
  - storyboard.json
  - outputs/shots/<scene_id>.mp4 (for final/near-final cuts)
  - outputs/narration/<scene_id>_line_<idx:02d>_<speaker>.wav
  - outputs/music/<track_id>.wav
Writes:
  - outputs/subtitles.srt
  - outputs/film_16x9.mp4 & outputs/film_9x16.mp4 (default: final cut)
  - outputs/radio_cut_16x9.mp4 & outputs/radio_cut_9x16.mp4 (--cut radio)
  - outputs/near_final_16x9.mp4 & outputs/near_final_9x16.mp4 (--cut near-final)
"""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from pipeline.utils import load_storyboard

ROOT = Path(__file__).parent.parent
OUT_DIR = ROOT / "outputs"
SHOTS_DIR = OUT_DIR / "shots"
NARRATION_DIR = OUT_DIR / "narration"
MUSIC_DIR = OUT_DIR / "music"


def _parse_tc(tc: str) -> float:
    parts = [float(p) for p in tc.strip().split(":")]
    if len(parts) == 2:
        return parts[0] * 60.0 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600.0 + parts[1] * 60.0 + parts[2]
    raise ValueError(f"Unsupported timecode: {tc}")


def _media_duration(path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def _fmt_srt_ts(ms: int) -> str:
    s, ms_rem = divmod(max(0, ms), 1000)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms_rem:03d}"


def _has_ffmpeg_filter(name: str) -> bool:
    res = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
    return f" {name} " in res.stdout


def _escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace(",", "\\,")
        .replace("'", "\\'")
    )


def _build_and_render(
    storyboard: Dict[str, Any],
    aspect_ratio: str,
    final_output: Path,
    cut: str = "final",
) -> None:
    project = storyboard["project"]
    width, height = (1280, 720) if aspect_ratio == "16:9" else (720, 1280)
    scenes = storyboard["timeline"]
    film_dur = sum(float(s["duration_seconds"]) for s in scenes)
    endcard_dur = 2.5
    total_dur = film_dur + endcard_dur

    inputs: List[str] = []
    filter_parts: List[str] = []

    def add_input(path: Path) -> int:
        if not path.exists() or path.stat().st_size == 0:
            raise RuntimeError(f"Missing or empty media file: {path}")
        idx = len(inputs) // 2
        inputs.extend(["-i", str(path)])
        return idx

    # 1. Video track (scenes + 2.5s AI end card)
    has_drawtext = _has_ffmpeg_filter("drawtext")
    video_streams: List[str] = []
    for scene in scenes:
        sid = scene["scene_id"]
        dur = float(scene["duration_seconds"])
        lbl = f"v_{sid}"
        shot_path = SHOTS_DIR / f"{sid}.mp4"

        if cut == "radio" or (cut == "near-final" and not shot_path.exists()):
            beat = scene.get("beat", "")
            slate_label = _escape_drawtext(f"{sid} — {beat}".strip(" —"))
            chain = f"color=c=0x111318:s={width}x{height}:r=24:d={dur}"
            if has_drawtext:
                chain += (
                    f",drawtext=text='{slate_label}':fontcolor=0x9aa4b2:fontsize=28:"
                    f"x=(w-text_w)/2:y=h*0.18"
                )
        else:
            v_idx = add_input(shot_path)
            chain = (
                f"[{v_idx}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},setsar=1,fps=24,trim=duration={dur},setpts=PTS-STARTPTS"
            )

        title_text = (scene.get("on_screen_text") or "").strip()
        if title_text and has_drawtext and len(title_text) <= 40:
            esc = _escape_drawtext(title_text)
            title_size = max(48, int(height * 0.1))
            chain += (
                f",drawtext=text='{esc}':fontcolor=white:fontsize={title_size}:"
                f"shadowcolor=black@0.85:shadowx=3:shadowy=3:"
                f"box=1:boxcolor=black@0.35:boxborderw=18:"
                f"x=(w-text_w)/2:y=(h-text_h)/2"
            )
        filter_parts.append(f"{chain}[{lbl}]")
        video_streams.append(f"[{lbl}]")

    if has_drawtext:
        filter_parts.append(
            f"color=c=black:s={width}x{height}:r=24:d={endcard_dur},"
            f"drawtext=text='Made with AI':fontcolor=white:fontsize=36:x=(w-text_w)/2:y=(h-text_h)/2[v_end]"
        )
    else:
        filter_parts.append(f"color=c=black:s={width}x{height}:r=24:d={endcard_dur}[v_end]")
    video_streams.append("[v_end]")

    filter_parts.append(f"{''.join(video_streams)}concat=n={len(video_streams)}:v=1:a=0[v_raw]")

    # 2. Dialogue / narration track + SRT entries
    dialogue_delayed: List[str] = []
    srt_entries: List[Tuple[int, int, str]] = []

    for scene in scenes:
        sid = scene["scene_id"]
        scene_start_ms = int(_parse_tc(scene["timecode_start"]) * 1000)
        cursor_ms = scene_start_ms + 400

        for idx, line_obj in enumerate(scene.get("dialogue", [])):
            speaker = line_obj["speaker"]
            d_path = NARRATION_DIR / f"{sid}_line_{idx:02d}_{speaker}.wav"
            if not d_path.exists():
                continue
            d_idx = add_input(d_path)
            dur_s = _media_duration(d_path)
            dur_ms = int(dur_s * 1000)
            lbl = f"dl_{sid}_{idx}"
            filter_parts.append(
                f"[{d_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
                f"adelay={cursor_ms}:all=1[{lbl}]"
            )
            dialogue_delayed.append(f"[{lbl}]")
            srt_entries.append((cursor_ms, cursor_ms + dur_ms, line_obj["line"]))
            cursor_ms += dur_ms + 350

    srt_path = OUT_DIR / "subtitles.srt"
    with srt_path.open("w", encoding="utf-8") as fh:
        for i, (start_ms, end_ms, text) in enumerate(srt_entries, 1):
            fh.write(f"{i}\n{_fmt_srt_ts(start_ms)} --> {_fmt_srt_ts(end_ms)}\n{text}\n\n")

    if dialogue_delayed:
        filter_parts.append(
            f"{''.join(dialogue_delayed)}amix=inputs={len(dialogue_delayed)}:duration=longest:normalize=0,"
            f"apad=whole_dur={total_dur},atrim=duration={total_dur}[voice_bus]"
        )
    else:
        filter_parts.append(f"anullsrc=r=44100:cl=stereo:d={total_dur}[voice_bus]")

    # 3. Music score track
    score_tracks = project.get("audio_score", {}).get("tracks", [])
    music_delayed: List[str] = []
    for i, trk in enumerate(score_tracks):
        tid = trk["track_id"]
        m_path = MUSIC_DIR / f"{tid}.wav"
        if not m_path.exists():
            continue
        m_idx = add_input(m_path)
        start_s = _parse_tc(trk["timecode_start"])
        end_s = _parse_tc(trk["timecode_end"])
        trk_dur = max(1.0, end_s - start_s)
        fade_in = float(trk.get("fade_in_sec", 1.0))
        fade_out = float(trk.get("fade_out_sec", 1.0))
        delay_ms = int(start_s * 1000)
        lbl = f"mus_{i}"
        filter_parts.append(
            f"[{m_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"atrim=duration={trk_dur},afade=t=in:st=0:d={fade_in},"
            f"afade=t=out:st={max(0.0, trk_dur - fade_out)}:d={fade_out},"
            f"adelay={delay_ms}:all=1,apad=whole_dur={total_dur},atrim=duration={total_dur}[{lbl}]"
        )
        music_delayed.append(f"[{lbl}]")

    if music_delayed:
        filter_parts.append(
            f"{''.join(music_delayed)}amix=inputs={len(music_delayed)}:duration=longest:normalize=0,"
            f"volume=0.45[music_bus]"
        )
    else:
        filter_parts.append(f"anullsrc=r=44100:cl=stereo:d={total_dur}[music_bus]")

    # 4. Duck music under voice (sidechaincompress) + loudnorm (-14 LUFS)
    filter_parts.append(
        "[voice_bus]aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[voice_sc][voice_mix]"
    )
    filter_parts.append(
        "[music_bus]aformat=sample_rates=44100:channel_layouts=stereo[music_fmt]"
    )
    filter_parts.append(
        "[music_fmt][voice_sc]sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500[music_ducked]"
    )
    filter_parts.append(
        "[music_ducked][voice_mix]amix=inputs=2:duration=first:normalize=0,"
        "loudnorm=I=-14:TP=-1:LRA=11[a_master]"
    )

    # 5. Burn subtitles if libass/subtitles filter is available and SRT is non-empty
    if srt_entries and _has_ffmpeg_filter("subtitles"):
        escaped_srt = str(srt_path).replace("\\", "/").replace(":", "\\:")
        filter_parts.append(f"[v_raw]subtitles='{escaped_srt}'[v_master]")
    else:
        filter_parts.append("[v_raw]null[v_master]")

    script_path = OUT_DIR / f"timeline_{aspect_ratio.replace(':', 'x')}.ffscript"
    script_path.write_text(";\n".join(filter_parts), encoding="utf-8")

    preset = "medium" if cut == "final" else "veryfast"
    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex_script", str(script_path),
        "-map", "[v_master]",
        "-map", "[a_master]",
        "-c:v", "libx264", "-crf", "20", "-preset", preset, "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-t", str(total_dur),
        str(final_output),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({aspect_ratio}):\n{proc.stderr[-2000:]}")


def main(cut: str | None = None) -> None:
    if cut is None:
        cut = os.getenv("ASSEMBLY_CUT", "final").strip().lower() or "final"
    if cut not in ("final", "radio", "near-final"):
        raise ValueError(f"Unsupported cut '{cut}'. Expected: final, radio, near-final")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    storyboard = load_storyboard()

    prefix = {"final": "film", "radio": "radio_cut", "near-final": "near_final"}[cut]
    outputs = []
    for ratio, suffix in [("16:9", "16x9"), ("9:16", "9x16")]:
        out_mp4 = OUT_DIR / f"{prefix}_{suffix}.mp4"
        print(f"  🎬 Rendering {cut} cut ({ratio}) → {out_mp4.relative_to(ROOT)} ...")
        _build_and_render(storyboard, ratio, out_mp4, cut=cut)
        outputs.append(str(out_mp4.relative_to(ROOT)))

    print(f"✓ Assembly complete ({cut} cut): {' & '.join(outputs)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Assemble final, radio, or near-final cut via FFmpeg.")
    parser.add_argument(
        "--cut",
        choices=["final", "radio", "near-final"],
        default=None,
        help="Cut type: 'radio' (slates + audio/subtitles), 'near-final' (shots with slate fallback), or 'final' (default)",
    )
    args = parser.parse_args()
    main(cut=args.cut)
