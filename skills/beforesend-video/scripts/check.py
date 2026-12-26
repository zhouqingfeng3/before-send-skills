"""Inspect SRT timings and/or scan a local MP4/MOV with FFmpeg. No speech recognition."""

import argparse
import json
import math
import re
import subprocess
import unicodedata
from pathlib import Path

STAMP = r"(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})"


def ms(fields):
    h, m, s, f = map(int, fields)
    return ((h * 60 + m) * 60 + s) * 1000 + f


def subtitles(path, duration, issues):
    raw = path.read_text(encoding="utf-8-sig").strip()
    latest = previous = -1
    seen = set()
    last_index = -1
    blocks = re.split(r"\n(?:[ \t]*\n)+", raw)
    for i, block in enumerate(blocks, 1):
        lines = block.splitlines()
        if lines and lines[0].strip().isdecimal():
            index = int(lines.pop(0).strip())
            if index in seen:
                issues.append(
                    {"kind": "duplicate_index", "block": i, "index": str(index)}
                )
            elif index < last_index:
                issues.append(
                    {"kind": "reversed_index", "block": i, "index": str(index)}
                )
            last_index = index
            seen.add(index)
        match = (
            re.fullmatch(STAMP + r"\s*-->\s*" + STAMP, lines[0].strip())
            if lines
            else None
        )
        if not match or any(
            re.match(STAMP + r"\s*-->", line.strip()) for line in lines[1:]
        ):
            issues.append({"kind": "malformed", "block": i})
            continue
        start, end = ms(match.groups()[:4]), ms(match.groups()[4:])

        def add(kind, i=i, start=start, end=end):
            issues.append({"kind": kind, "block": i, "start_ms": start, "end_ms": end})

        content = re.sub(
            r"</?(?:b|i|u|font)(?:\s+[^>]*)?>",
            "",
            "".join(lines[1:]),
            flags=re.IGNORECASE,
        )
        if not any(
            not c.isspace() and unicodedata.category(c) not in {"Cf", "Cc"}
            for c in content
        ):
            add("empty_caption")
        if end <= start:
            add("nonpositive_duration")
        if start < previous:
            add("out_of_order")
        elif start < latest:
            add("overlap")
        if duration is not None and end > round(duration * 1000):
            add("past_end")
        previous = start
        latest = max(latest, end)
    return len(blocks)


def scan(path, issues):
    if not path.is_file() or path.suffix.lower() not in {".mov", ".mp4"}:
        raise ValueError("Use a local MP4 or MOV")
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-nostats",
        "-xerror",
        "-protocol_whitelist",
        "file",
        "-f",
        "mov",
        "-i",
        str(path.resolve()),
        "-map",
        "0:V:0",
        "-map",
        "0:a:0?",
        "-vf",
        # At EOF blackdetect measures to the final frame PTS, excluding its duration.
        # Clone once to include the last frame for constant-rate input.
        "tpad=stop=1:stop_mode=clone,blackdetect=d=0.5:pix_th=0.1",
        "-af",
        "silencedetect=n=-50dB:d=1",
        "-f",
        "null",
        "-",
    ]
    try:
        result = subprocess.run(
            cmd,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            timeout=600,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("FFmpeg timed out after 600s")
    if result.returncode:
        raise RuntimeError(
            f"FFmpeg failed to decode ({result.returncode}). Verify local file, video track and filters."
        )
    log = result.stderr
    mapping = log.partition("Stream mapping:")[2].partition("Output #")[0]
    if not re.search(r"-> #\d+:\d+ .* -> (?:pcm_|.*audio)", mapping):
        issues.append({"kind": "check_audio_track"})
    for line in log.splitlines():
        if re.match(r"\[(?:Parsed_)?(?:blackdetect|silencedetect)[^]]*\]", line):
            times = {
                k: float(v)
                for k, v in re.findall(
                    r"((?:black|silence)_(?:start|end|duration)):\s*([-+0-9.eE]+)", line
                )
            }
            if times:
                issues.append({"kind": "inspect_interval", "seconds": times})
    return "first video and first available audio"


def check():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--srt", type=Path)
    p.add_argument(
        "--duration",
        type=float,
        help="Exact duration in seconds for checking caption end times",
    )
    p.add_argument("--media", type=Path)
    a = p.parse_args()
    if not a.media and not a.srt:
        p.error("Provide --srt or --media")
    if a.duration is not None and (
        not a.srt or not math.isfinite(a.duration) or not 0 < a.duration < 1e9
    ):
        p.error("Use a positive duration with --srt")
    issues = []
    report = {"issues": issues}
    if a.srt:
        report["blocks"] = subtitles(a.srt, a.duration, issues)
        report["duration_s"] = a.duration
    if a.media:
        try:
            report["scan"] = scan(a.media, issues)
        except (ValueError, OSError, RuntimeError) as exc:
            if not a.srt:
                raise
            issues.append({"kind": "media_unchecked", "reason": str(exc)})
            report["error"] = str(exc)
    return report


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    try:
        report = check()
    except (ValueError, OSError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        sys.exit(2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if "error" in report:
        sys.exit(2)
    sys.exit(1 if report["issues"] else 0)
