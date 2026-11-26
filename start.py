"""
start.py
Step-by-step orchestrator for the Heritage Short film pipeline.

Connects modular stages in order, allowing external AI agents/tools
(Gemini TTS, Cloudflare FLUX, Kaggle Wan 2.2, ACE-Step 1.5) to produce
assets step-by-step before syncing everything with FFmpeg in the final step.

Usage:
    python start.py                  # Run all steps in order
    python start.py --interactive    # Pause after each step to inspect/run external agents
    python start.py --step narration # Run only one specific step
    python start.py --from shots     # Resume from a specific step onward
"""

from __future__ import annotations

import argparse
import importlib
import os
import sys
import time
from typing import List, Tuple

STEPS: List[Tuple[str, str, str]] = [
    ("validate",  "pipeline.validate",  "Validate storyboard.json against schema"),
    ("narration", "pipeline.narration", "Generate dialogue WAVs via Gemini TTS"),
    ("keyframes", "pipeline.keyframes", "Generate/export keyframe prompts & PNGs"),
    ("shots",     "pipeline.shots",     "Resolve Wan 2.2 MP4s or Ken Burns fallbacks"),
    ("music",     "pipeline.music",     "Resolve ACE-Step WAVs or temp score tracks"),
    ("assemble",  "pipeline.assemble",
     "Sync audio/video/subtitles & export MP4s via FFmpeg"),
]


def run_step(name: str, module_path: str, desc: str) -> None:
    print(f"\n{'═' * 64}")
    print(f"  STEP: {name.upper()} — {desc}")
    print(f"{'═' * 64}")
    t0 = time.perf_counter()
    mod = importlib.import_module(module_path)
    mod.main()
    print(f"  ⏱  Finished {name} in {time.perf_counter() - t0:.2f}s")


def main() -> None:
    step_names = [s[0] for s in STEPS]
    parser = argparse.ArgumentParser(
        description="Run the Heritage Short film pipeline step by step.")
    parser.add_argument("--step", choices=step_names,
                        help="Run a single step only")
    parser.add_argument("--from", dest="start_from",
                        choices=step_names, help="Start from this step onward")
    parser.add_argument("--interactive", "-i", action="store_true",
                        help="Pause for confirmation between steps")
    parser.add_argument("--wan", action="store_true",
                        help="Use Wan 2.2 (HF/Kaggle) for shots instead of Ken Burns")
    parser.add_argument("--cut", choices=["final", "radio", "near-final"], default="final",
                        help="Assembly cut type (default: final)")
    args = parser.parse_args()

    if args.wan:
        os.environ["USE_WAN"] = "1"
    os.environ["ASSEMBLY_CUT"] = args.cut

    if args.step:
        selected = [s for s in STEPS if s[0] == args.step]
    elif args.start_from:
        idx = step_names.index(args.start_from)
        selected = STEPS[idx:]
    else:
        selected = STEPS

    for i, (name, mod_path, desc) in enumerate(selected):
        try:
            run_step(name, mod_path, desc)
        except SystemExit as exc:
            if exc.code not in (0, None):
                sys.exit(exc.code)
        except Exception as exc:
            print(f"\n✗ Step '{name}' failed: {exc}", file=sys.stderr)
            sys.exit(1)

        if args.interactive and i < len(selected) - 1:
            next_name = selected[i + 1][0]
            ans = input(
                f"\nContinue to next step '{next_name}'? [Y/n] ").strip().lower()
            if ans in ("n", "no", "q", "quit"):
                print(
                    "Stopped by user. Resume later with: python start.py --from", next_name)
                return

    print(f"\n{'═' * 64}")
    print("  Pipeline finished! Check outputs/film_16x9.mp4 & outputs/film_9x16.mp4")
    print(f"{'═' * 64}")


if __name__ == "__main__":
    main()
