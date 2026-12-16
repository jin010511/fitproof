#!/usr/bin/env python3
"""
Assemble the demo video from a recording made by tools/record_demo_video.py.

Input: a take directory with `raw/*.webm` and `marks.json` (from the recorder), plus one
narration mp3 per mark label (`n1`…`n8`).

What it does:
* cuts the dead time between the "Run the try-on" click and the result page (the live
  API takes ~20 s; the browser sits on the previous frame for all of it), shifting every
  later mark by the same amount;
* lays each narration line at its mark;
* encodes one 1920x1080 H.264 + AAC mp4, 30 fps, faststart, under the 3-minute cap.

    python3 tools/assemble_demo_video.py --take ../fitproof-video/take1 \
        --audio ../fitproof-video/audio --out ../fitproof-video/fitproof-demo-1080p.mp4
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess

LEAD_IN = 0.6          # seconds of still frame before the first narration
CLICK_KEEP = 1.2       # keep this much after the Run click
RESULT_KEEP = 0.8      # keep this much before the result page mark
NARRATION_OFFSET = 0.3 # the recorder's clock starts slightly after the video does


def run(cmd: list[str]) -> None:
    print(" ".join(cmd))
    subprocess.run(cmd, check=True)


def duration(path: pathlib.Path) -> float:
    out = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "csv=p=0", str(path),
        ],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return float(out)


def prepend(args) -> int:
    """Open an assembled video with a teaser clip cut out of it.

    Judges skim the first seconds: the teaser shows the try-on and the verdict before the
    story starts. The body's audio is delayed by the teaser's length, so nothing drifts.
    """
    source = pathlib.Path(args.prepend_from)
    out = pathlib.Path(args.out)
    work = source.parent / "build"
    work.mkdir(parents=True, exist_ok=True)
    if not args.prepend_audio:
        raise SystemExit("--prepend-audio is required with --prepend-from")

    body_duration = duration(source)
    length = args.prepend_length
    teaser = work / "teaser.mp4"
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{args.prepend_start:.3f}",
        "-t", f"{length:.3f}", "-i", str(source), "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-r", "30", str(teaser),
    ])

    joined = work / "with-teaser.mp4"
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(teaser), "-i", str(source),
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(joined),
    ])

    delay = int(length * 1000)
    teaser_audio = duration(pathlib.Path(args.prepend_audio))
    total = body_duration + length
    mixed = work / "with-teaser.m4a"
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=44100:cl=stereo",
        "-i", str(args.prepend_audio), "-i", str(source),
        "-filter_complex",
        (
            f"[1:a]adelay=300|300,aresample=44100[t];"
            f"[2:a]adelay={delay}|{delay},aresample=44100[b];"
            "[0:a][t][b]amix=inputs=3:normalize=0:duration=first[a]"
        ),
        "-map", "[a]", "-c:a", "aac", "-b:a", "192k", str(mixed),
    ])

    run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-i", str(mixed),
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", str(out),
    ])
    print(f"teaser {teaser_audio:.2f}s spoken, clip {length:.2f}s, body {body_duration:.2f}s")
    print(f"written {out} ({duration(out):.2f}s)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Assemble the FitProof demo video.")
    parser.add_argument("--take", required=True, help="take directory with raw/ and marks.json")
    parser.add_argument("--audio", required=True, help="directory of narration mp3s (n1.mp3 …)")
    parser.add_argument("--out", required=True, help="output .mp4")
    parser.add_argument(
        "--prepend-from",
        help="an already assembled mp4 to open with a teaser clip cut from it",
    )
    parser.add_argument("--prepend-start", type=float, default=0.0, help="teaser clip start (s)")
    parser.add_argument("--prepend-length", type=float, default=6.0, help="teaser clip length (s)")
    parser.add_argument("--prepend-audio", help="narration mp3 for the teaser")
    parser.add_argument("--keep-raw", action="store_true")
    args = parser.parse_args()

    if args.prepend_from:
        return prepend(args)

    take = pathlib.Path(args.take)
    audio_dir = pathlib.Path(args.audio)
    out = pathlib.Path(args.out)
    work = take / "build"
    work.mkdir(parents=True, exist_ok=True)

    marks = json.loads((take / "marks.json").read_text())
    by_label = {mark["label"]: float(mark["at"]) for mark in marks}
    raw = next((take / "raw").glob("*.webm"))
    raw_duration = duration(raw)

    click = by_label.get("click")
    result = by_label.get("n4")
    if click is None or result is None:
        parser.error("marks.json has no click/n4 marks")
    cut_start = click + CLICK_KEEP
    cut_end = result - RESULT_KEEP
    removed = max(cut_end - cut_start, 0.0)
    print(f"raw {raw_duration:.2f}s · cutting {removed:.2f}s ({cut_start:.2f} → {cut_end:.2f})")

    def shifted(at: float) -> float:
        return at if at < cut_start else at - removed

    final_duration = raw_duration - removed

    silent = work / "silent.mp4"
    video_filter = (
        f"[0:v]trim=0:{cut_start:.3f},setpts=PTS-STARTPTS[v0];"
        f"[0:v]trim={cut_end:.3f},setpts=PTS-STARTPTS[v1];"
        "[v0][v1]concat=n=2:v=1:a=0,fps=30,format=yuv420p[v]"
    )
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
        "-filter_complex", video_filter, "-map", "[v]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(silent),
    ])

    narration = []
    for label in ("n1", "n2", "n3", "n4", "n5", "n6", "n7", "n8"):
        path = audio_dir / f"{label}.mp3"
        if not path.exists():
            parser.error(f"missing narration {path}")
        start = max(shifted(by_label[label]) - NARRATION_OFFSET, LEAD_IN)
        narration.append((path, start, duration(path)))

    last_end = max(start + length for _, start, length in narration)
    final_duration = min(final_duration, max(last_end + 1.2, final_duration - 0.5))
    print(f"final duration {final_duration:.2f}s")

    inputs: list[str] = ["-f", "lavfi", "-t", f"{final_duration:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
    for path, _, _ in narration:
        inputs += ["-i", str(path)]

    chains = []
    mix_inputs = "[0:a]"
    for index, (_, start, _) in enumerate(narration, start=1):
        delay = int(start * 1000)
        chains.append(f"[{index}:a]adelay={delay}|{delay},aresample=44100[a{index}]")
        mix_inputs += f"[a{index}]"
    filter_complex = ";".join(chains) + f";{mix_inputs}amix=inputs={len(narration) + 1}:normalize=0:duration=first[a]"

    mixed = work / "audio.m4a"
    run([
        "ffmpeg", "-y", "-loglevel", "error", *inputs,
        "-filter_complex", filter_complex, "-map", "[a]",
        "-c:a", "aac", "-b:a", "192k", str(mixed),
    ])

    out.parent.mkdir(parents=True, exist_ok=True)
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(mixed),
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", str(out),
    ])

    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=codec_name,width,height,r_frame_rate",
            "-of", "json", str(out),
        ],
        check=True, capture_output=True, text=True,
    ).stdout
    print(probe)
    print(f"written {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
