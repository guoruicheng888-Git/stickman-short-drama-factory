#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""单视频专属 1 秒无损重抽 V3 卡点 BGM 交互式工具
由各成片文件夹内的「点我1秒重抽卡点BGM.bat」调用，仅修改对应的这一条 MP4 音轨，互不干扰。
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

STUDIO_DIR = Path(__file__).resolve().parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

import imageio_ffmpeg
from engine.audio import build_final_audio_wav
from engine.composer import extract_music_timeline
from stages.versus_lanes import prepare_versus_events
from stages.split_compare import prepare_split_events
from stages.story_stage import prepare_story_events
from stages.director import prepare_director_events

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def _disable_windows_quick_edit():
    """禁用 Windows cmd 快速编辑模式，防止鼠标误点黑框冻结换歌工具"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            new_mode = (mode.value & ~0x0040) | 0x0080
            kernel32.SetConsoleMode(handle, new_mode)
    except Exception:
        pass


def _prepare_by_stage(script):
    st = script["stage"]
    if st == "versus_lanes":
        return prepare_versus_events(script)
    if st == "split_compare":
        return prepare_split_events(script)
    if st == "story_stage":
        return prepare_story_events(script)
    if st == "director":
        return prepare_director_events(script)
    raise ValueError(f"未知 stage: {st}")


def remux_once(json_path, target_mp4, free_random=False):
    t0 = time.time()
    jp = Path(json_path).resolve()
    mp4_p = Path(target_mp4).resolve()
    script = json.loads(io.open(jp, encoding="utf-8-sig").read())
    stem = script.get("output_name", jp.stem)
    out_backup_mp4 = STUDIO_DIR / "output" / f"{stem}.mp4"

    video_src = mp4_p if mp4_p.is_file() else out_backup_mp4
    if not video_src.is_file():
        raise FileNotFoundError(f"未找到可用视频文件: {mp4_p} 或 {out_backup_mp4}")

    prep = _prepare_by_stage(script)
    duration = prep["duration"]
    music_tl = extract_music_timeline(script, prep)

    audio_cfg = dict(script.get("audio", {"bgm": "synth"}))
    if free_random:
        audio_cfg["style"] = "random"
        audio_cfg.pop("bpm", None)  # 跨风格放飞盲盒时连 BPM 一起随机重选

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    tmp_wav = mp4_p.with_name(f"_tmp_audio_{stem}.wav")
    tmp_mp4 = mp4_p.with_name(f"_tmp_remux_{stem}.mp4")

    info = build_final_audio_wav(
        duration, prep["sfx_events"], prep["weather_spans"],
        audio_cfg, tmp_wav, ffmpeg_exe, STUDIO_DIR,
        seed_key=stem, music_timeline=music_tl, force_random_seed=True
    )

    cmd = [
        ffmpeg_exe, "-y", "-loglevel", "error",
        "-i", str(video_src),
        "-i", str(tmp_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-ac", "2", "-b:a", "192k", "-shortest",
        str(tmp_mp4)
    ]
    subprocess.run(cmd, check=True)
    if tmp_wav.exists():
        tmp_wav.unlink()

    try:
        tmp_mp4.replace(mp4_p)
    except PermissionError:
        if tmp_mp4.exists():
            tmp_mp4.unlink()
        raise PermissionError(f"目标视频正在被播放器占用: {mp4_p.name}\n请先关闭播放器窗口，再按回车重试！")

    if out_backup_mp4.parent.is_dir() and out_backup_mp4.resolve() != mp4_p:
        try:
            shutil.copy2(mp4_p, out_backup_mp4)
        except Exception:
            pass

    elapsed = time.time() - t0
    size_mb = mp4_p.stat().st_size / (1024 * 1024)
    return {
        "seed": info.get("seed"),
        "summary": info.get("summary", ""),
        "free_random": free_random,
        "elapsed": elapsed,
        "size_mb": size_mb,
    }


def lock_seed_to_json(json_path, seed, free_random=False):
    jp = Path(json_path).resolve()
    data = json.loads(io.open(jp, encoding="utf-8-sig").read())
    audio = data.setdefault("audio", {"bgm": "synth"})
    audio["seed"] = int(seed)
    if free_random:
        audio["style"] = "auto"
        audio.pop("bpm", None)
    jp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    _disable_windows_quick_edit()
    ap = argparse.ArgumentParser(description="单视频专属 1 秒重抽 V3 卡点 BGM 工具")
    ap.add_argument("--json", required=True, help="对应剧本 JSON 路径")
    ap.add_argument("--mp4", required=True, help="当前文件夹内的目标 MP4 路径")
    ap.add_argument("--once", action="store_true", help="仅重抽一次直接退出")
    ap.add_argument("--free", action="store_true", help="跨风格完全随机大盲盒")
    args = ap.parse_args()

    jp = Path(args.json).resolve()
    mp4_p = Path(args.mp4).resolve()

    print("=" * 64)
    print(f"  火柴人短剧 · 单视频 1 秒专属换歌机")
    print(f"  当前视频 : {mp4_p.name}")
    print(f"  关联剧本 : {jp.name}")
    print("=" * 64)

    last_res = None
    try:
        last_res = remux_once(jp, mp4_p, free_random=args.free)
        print(f"  [完成] 耗时 {last_res['elapsed']:.2f}s | 体积 {last_res['size_mb']:.2f} MB")
    except Exception as e:
        print(f"  [失败] {e}")
        if args.once:
            return 1

    if args.once:
        return 0

    while True:
        print("\n----------------------------------------------------------------")
        print("  [直接回车]  保留本集情绪风格，1 秒再抽一首新歌")
        print("  [R + 回车]  跨风格放飞大盲盒（不限原风格/BPM 彻底随机抽）")
        print("  [P + 回车]  立刻打开当前视频试听（听完记得关掉播放器再抽下一首）")
        print("  [L + 回车]  锁定当前这首 seed 到剧本里（永久保存）")
        print("  [Q + 回车]  退出")
        print("----------------------------------------------------------------")
        try:
            choice = input("  请选择操作 > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            break

        if choice in ("q", "quit", "exit"):
            break
        elif choice == "p":
            if mp4_p.is_file():
                os.startfile(str(mp4_p))
                print(f"  已调用播放器打开 {mp4_p.name}。")
            else:
                print(f"  未找到文件: {mp4_p}")
        elif choice == "l":
            if last_res and last_res.get("seed") is not None:
                lock_seed_to_json(jp, last_res["seed"], free_random=last_res.get("free_random", False))
                print(f"  [已锁定] seed={last_res['seed']} 已写入 {jp.name}！")
            else:
                print("  当前未生成动态 seed，请先抽一首再锁定。")
        elif choice in ("", "r"):
            use_free = (choice == "r")
            try:
                last_res = remux_once(jp, mp4_p, free_random=use_free)
                print(f"  [完成] 耗时 {last_res['elapsed']:.2f}s | 体积 {last_res['size_mb']:.2f} MB")
            except Exception as e:
                print(f"  [提醒] {e}")
        else:
            print("  无效按键，请直接按回车，或输入 R / P / L / Q。")

    return 0


if __name__ == "__main__":
    sys.exit(main())
