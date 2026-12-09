#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Skia 60fps 统一渲染 CLI 入口
用法：
  python code-studio/render.py code-studio/episodes/ep01_versus_iron_wall.json --fps 60 --preview
  python code-studio/render.py code-studio/episodes/ --fps 60 --preview
"""
import argparse
import io
import json
import subprocess
import sys
import time
from pathlib import Path

STUDIO_DIR = Path(__file__).resolve().parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

import imageio_ffmpeg
from engine.core import SkiaContext, W, H
from engine.audio import build_final_audio_wav
from engine.composer import extract_music_timeline
from stages.versus_lanes import prepare_versus_events, render_versus_scene
from stages.split_compare import prepare_split_events, render_split_scene
from stages.story_stage import prepare_story_events, render_story_scene
from stages.director import prepare_director_events, render_director_scene
from validate_script import validate_json_file

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def render_episode(json_path, fps=60, save_preview=False, remux_audio=False, new_music=False):
    t_start = time.time()
    p = Path(json_path)
    errs, warns = validate_json_file(p)
    if errs:
        raise RuntimeError(f"{p.name} 校验未通过: {errs}")

    script = json.loads(io.open(p, encoding="utf-8-sig").read())
    stage = script["stage"]
    out_dir = STUDIO_DIR / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = script.get("output_name", p.stem)
    out_mp4 = out_dir / f"{stem}.mp4"
    tmp_wav = out_dir / f"_tmp_{stem}.wav"
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    if stage == "versus_lanes":
        prep = prepare_versus_events(script)
        gen_fn = render_versus_scene
    elif stage == "split_compare":
        prep = prepare_split_events(script)
        gen_fn = render_split_scene
    elif stage == "story_stage":
        prep = prepare_story_events(script)
        gen_fn = render_story_scene
    elif stage == "director":
        prep = prepare_director_events(script)
        gen_fn = render_director_scene
    else:
        raise ValueError(f"未知 stage: {stage}")

    duration = prep["duration"]
    music_tl = extract_music_timeline(script, prep)

    # 1. 合成 44.1kHz 真立体声自动卡点音频轨
    build_final_audio_wav(
        duration, prep["sfx_events"], prep["weather_spans"],
        script.get("audio", {"bgm": "synth"}), tmp_wav, ffmpeg_exe, STUDIO_DIR,
        seed_key=stem, music_timeline=music_tl, force_random_seed=new_music
    )

    # 若指定 --remux-audio 且原 MP4 已存在，秒级无损替换立体声音轨
    if remux_audio and out_mp4.is_file():
        tmp_mp4 = out_dir / f"_remux_{stem}.mp4"
        cmd = [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-i", str(out_mp4),
            "-i", str(tmp_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-ac", "2", "-b:a", "192k", "-shortest",
            str(tmp_mp4)
        ]
        subprocess.run(cmd, check=True)
        if tmp_wav.exists():
            tmp_wav.unlink()
        tmp_mp4.replace(out_mp4)
        elapsed = time.time() - t_start
        size_mb = out_mp4.stat().st_size / (1024 * 1024)
        style_name = script.get("audio", {}).get("style", "phonk")
        print(f"    [换音轨完成] {out_mp4.name} (style={style_name}) | 体积: {size_mb:.2f} MB | 耗时: {elapsed:.2f}s")
        return out_mp4

    total_frames = int(round(duration * fps))
    print(f"\n==> 开始渲染 [{stage}] {p.name} -> {out_mp4.name} ({duration:.1f}s @ {fps}fps, {total_frames}帧)")

    # 2. 启动 FFmpeg RGBA 管道
    cmd = [
        ffmpeg_exe, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgba",
        "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        "-i", str(tmp_wav),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ac", "2", "-b:a", "192k", "-shortest",
        str(out_mp4)
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    ctx = SkiaContext(W, H)

    preview_idxs = {}
    if save_preview:
        ratios = (0.04, 0.28, 0.52, 0.76, 0.95) if stage == "director" else (0.12, 0.36, 0.66, 0.94)
        for pi, ratio in enumerate(ratios, 1):
            preview_idxs[min(total_frames - 1, int(total_frames * ratio))] = out_dir / f"{stem}_preview_{pi}.png"

    for f_idx, _t, frame_ctx in gen_fn(ctx, script, prep, fps):
        proc.stdin.write(frame_ctx.to_rgba_bytes())
        if f_idx in preview_idxs:
            frame_ctx.save_png(preview_idxs[f_idx])
        if (f_idx + 1) % 300 == 0 or f_idx + 1 == total_frames:
            print(f"    进度: {f_idx + 1}/{total_frames} 帧 ({time.time() - t_start:.1f}s)", flush=True)

    proc.stdin.close()
    ret = proc.wait()
    if tmp_wav.exists():
        tmp_wav.unlink()
    if ret != 0:
        raise RuntimeError(f"FFmpeg 编码失败，退出码 {ret}")

    elapsed = time.time() - t_start
    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"    [完成] {out_mp4.name} | 体积: {size_mb:.2f} MB | 耗时: {elapsed:.1f}s")
    return out_mp4


def main():
    ap = argparse.ArgumentParser(description="Skia 60fps 火柴人短剧代码工厂渲染器")
    ap.add_argument("target", help="JSON 剧本文件或包含多个 JSON 的目录")
    ap.add_argument("--fps", type=int, default=60, help="输出帧率（默认 60）")
    ap.add_argument("--preview", action="store_true", help="同时保存 4 张关键帧 PNG 供质检")
    ap.add_argument("--remux-audio", action="store_true", help="无损替换已存在 MP4 的立体声 BGM 与 SFX 音轨（1 秒出片）")
    ap.add_argument("--new-music", action="store_true", help="强制随机重新谱曲并卡点（盲盒抽新歌）")
    args = ap.parse_args()

    target = Path(args.target)
    files = sorted(target.glob("*.json")) if target.is_dir() else [target]
    if not files:
        print(f"未找到任何 JSON 剧本: {target}")
        return 2

    for f in files:
        render_episode(f, fps=args.fps, save_preview=args.preview, remux_audio=args.remux_audio, new_music=args.new_music)
    return 0


if __name__ == "__main__":
    sys.exit(main())
