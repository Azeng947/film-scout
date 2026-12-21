"""Local film evidence tools. Python 3.10+. No uploads.
Adapted parse_srt / shot_pieces: Copyright (c) 2026 PiteChen.
MIT terms in ../references/video-recap-LICENSE.txt.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

_SRT_TIME_RE = re.compile(
    r"(?:(\d{1,2}):)?(\d{2}):(\d{2})(?:[,.](\d{1,3}))?\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})(?:[,.](\d{1,3}))?"
)

def _parse_ts(h: str | None, m: str, s: str, ms: str | None) -> float:
    ms_val = int(ms.ljust(3, "0")) if ms else 0
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + ms_val / 1000.0


def parse_srt(path: str | Path) -> list[dict[str, Any]]:
    """Parse an SRT or WebVTT file into `[{"start", "end", "text"}]`."""
    raw = Path(path).read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
    lines = [line.strip() for line in raw.splitlines()]
    is_vtt = bool(lines and lines[0].upper().startswith("WEBVTT"))
    ts_hits = [(idx, m) for idx, line in enumerate(lines) if (m := _SRT_TIME_RE.search(line))]
    cues: list[dict[str, Any]] = []
    for pos, (ts_idx, match) in enumerate(ts_hits):
        start, end = _parse_ts(*match.groups()[:4]), _parse_ts(*match.groups()[4:])
        stop = ts_hits[pos + 1][0] if pos + 1 < len(ts_hits) else len(lines)
        body: list[str] = []
        broke = False
        last_idx = -1
        for idx in range(ts_idx + 1, stop):
            line = lines[idx]
            if is_vtt and not lines[idx - 1] and line.split(" ", 1)[0] in {"NOTE", "STYLE", "REGION"}:
                broke = True
                break
            if line:
                body.append(line)
                last_idx = idx
        has_next = pos + 1 < len(ts_hits)
        vtt_cue_id = is_vtt and last_idx == stop - 1 and last_idx >= 2 and not lines[last_idx - 1]
        if has_next and not broke and body and ((body[-1].isdigit() and last_idx > 0 and not lines[last_idx - 1]) or vtt_cue_id):
            body.pop()
        text = "\n".join(body).strip()
        if text and end > start:
            cues.append({"start": round(start, 4), "end": round(end, 4), "text": text})
    return cues


def shot_pieces(cuts: Sequence[float], duration: float, window: tuple[float, float], split_s: float = 3.0) -> list[dict[str, Any]]:
    """Shots between probe cuts that overlap `window`, trim long shots, preserve quick cuts."""
    if split_s <= 0:
        raise ValueError("--split must be positive")
    edges = [0.0, *[float(c) for c in cuts if 0 < float(c) < duration], duration]
    pieces: list[dict[str, Any]] = []
    for a, b in zip(edges, edges[1:]):
        pad = min(0.08, (b - a) * 0.1)
        x, y = max(window[0], a + pad), min(window[1], b - pad)
        if y < window[0] or x > window[1] or y - x <= 0:
            continue
        k = max(1, math.ceil((y - x) / split_s))
        for i in range(k):
            px, py = x + (y - x) * i / k, x + (y - x) * (i + 1) / k
            pieces.append({"n": len(pieces), "in": round(px, 3), "out": round(py, 3), "len": round(py - px, 2), "shot": [round(x, 3), round(y, 3)]})
    return pieces



def ff(args, video, start, length, output):
    proc = subprocess.run([args.ffmpeg, "-nostdin", "-hide_banner", "-nostats",
                           "-ss", f"{start:.6f}", "-t", f"{length:.6f}", "-i", str(video),
                           "-an", "-sn", *output], capture_output=True, check=False)
    log = proc.stderr.decode("utf-8", errors="replace")
    if proc.returncode:
        raise ValueError(log[-1200:])
    return log


def scan(args, result):
    video = args.video.resolve(strict=True)
    duration = args.end - args.start
    # Always select the first frame as a read check. It may follow a non-frame-aligned seek.
    log = ff(args, video, args.start, duration,
             ["-vf", f"scale=256:-2,select='eq(n,0)+gt(scene,{args.threshold})',showinfo",
              "-fps_mode", "vfr", "-f", "null", "-"])
    times = [float(x) for x in re.findall(r"pts_time:\s*([-0-9.e+]+)", log)]
    if not times:
        raise ValueError("窗口内没有画面，请检查时间范围或 FFmpeg 日志")
    length = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", log)
    if length:
        h, m, sec = map(float, length.groups())
        if args.end > h * 3600 + m * 60 + sec + 0.01:
            raise ValueError("窗口超过可见片长，请缩短 --end")
    else:
        result["warning"] = "未获片长，窗口终点须人工复核"
    cuts = sorted({t for t in times[1:] if 0 < t < duration})
    pieces = shot_pieces(cuts, duration, (0, duration), args.step)
    result["source"] = video.name
    result["cuts"] = [round(t + args.start, 3) for t in cuts]
    result["windows"] = []
    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=False)
    for i, piece in enumerate(pieces):
        start, end = piece["in"] + args.start, piece["out"] + args.start
        mid = round((start + end) / 2, 3)
        row = dict(start=round(start, 3), end=round(end, 3), sample=mid)
        if args.frames and i < args.limit:
            target = args.frames.resolve() / f"{i+1:03d}_{mid:.3f}.jpg"
            ff(args, video, mid, 1, ["-n", "-vf", "scale=480:-2", "-frames:v", "1", "-q:v", "3", str(target)])
            if not target.is_file():
                raise ValueError(f"无法在 {mid} 秒抽帧，请检查窗口是否超出片长")
            row["frame"] = target.name
        result["windows"].append(row)
    result["frames_written"] = sum("frame" in w for w in result["windows"])


def main():
    p = argparse.ArgumentParser(description="读取字幕，或用 FFmpeg 找指定区间的镜头变化和复核帧。所有时间以秒计。")
    p.add_argument("--subs", type=Path)
    p.add_argument("--video", type=Path)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--end", type=float)
    p.add_argument("--keyword", action="append", default=[])
    p.add_argument("--ffmpeg", default="ffmpeg")
    p.add_argument("--frames", type=Path, help="新建的抽帧目录")
    p.add_argument("--step", type=float, default=3)
    p.add_argument("--limit", type=int, default=16)
    p.add_argument("--threshold", type=float, default=0.3)
    args = p.parse_args()
    if not (args.subs or args.video):
        p.error("请提供 --subs 或 --video")
    if args.video and args.end is None:
        p.error("视频扫描需要 --end，请使用不超过片长的秒数")
    if (not 0 <= args.start < math.inf or not 0.1 <= args.step < math.inf or args.limit < 1
            or not 0 < args.threshold < 1 or (args.end is not None and not args.start < args.end < math.inf)):
        p.error("请检查范围、步长、阈值和帧数")
    if (args.frames and not args.video) or (args.keyword and not args.subs):
        p.error("抽帧需要视频，关键词需要字幕")
    result = dict(start=args.start, end=args.end)
    if args.subs:
        cues = parse_srt(args.subs)
        if not cues:
            p.error("没有解析到有效 SRT/VTT 字幕")
        result["subtitle_count"] = len(cues)
        result["cues"] = [c for c in cues if c["end"] > args.start
                          and (args.end is None or c["start"] < args.end)
                          and (not args.keyword or any(k.casefold() in c["text"].casefold() for k in args.keyword))]
    if args.video:
        scan(args, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
