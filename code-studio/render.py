#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Skia 60fps 统一渲染 CLI 入口
用法：
  python code-studio/render.py code-studio/episodes/ --fps 60 --only-new
  python code-studio/render.py code-studio/episodes/v2_ep04_stolen_credit.json --fps 60
  python code-studio/render.py code-studio/episodes/v2_ep01_100_dollar_test.json --remux-audio --new-music
"""
import argparse
import io
import json
import re
import shutil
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

DEFAULT_ARCHIVE_DIR = STUDIO_DIR.parent / "成片库"


def _disable_windows_quick_edit():
    """禁用 Windows cmd 快速编辑模式，防止鼠标误点黑框时渲染进程被冻结"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            new_mode = (mode.value & ~0x0040) | 0x0080  # 清除 QUICK_EDIT，保留 EXTENDED_FLAGS
            kernel32.SetConsoleMode(handle, new_mode)
    except Exception:
        pass


def _slugify_title(title, fallback_stem):
    """将英文 title 清洗为全英文文件夹后缀(大写下划线)与视频名后缀(Title_Case下划线)"""
    raw = str(title or "").replace("$", " Dollar ")
    words = re.findall(r"[A-Za-z0-9]+", raw)
    if not words:
        words = re.findall(r"[A-Za-z0-9]+", str(fallback_stem)) or ["Episode"]
    upper_slug = "_".join(w.upper() for w in words)
    title_slug = "_".join(w if w.isdigit() else (w[0].upper() + w[1:].lower()) for w in words)
    return upper_slug, title_slug


def _find_existing_archive(archive_root, json_name):
    """扫描成片库现有子目录里的 .bat，若已关联该 json_name 则直接复用该文件夹与 MP4 文件名"""
    if not archive_root.is_dir():
        return None, None
    pat_json = re.compile(r'--json\s+"[^"]*[\\/]' + re.escape(json_name) + r'"', re.IGNORECASE)
    pat_mp4 = re.compile(r'--mp4\s+"%~dp0([^"]+\.mp4)"', re.IGNORECASE)
    for sub in sorted(archive_root.iterdir()):
        if not sub.is_dir():
            continue
        bat = sub / "点我1秒重抽卡点BGM.bat"
        if not bat.is_file():
            continue
        txt = bat.read_text(encoding="utf-8", errors="ignore")
        if pat_json.search(txt):
            m = pat_mp4.search(txt)
            if m:
                return sub, m.group(1)
            mp4s = list(sub.glob("*.mp4"))
            if mp4s:
                return sub, mp4s[0].name
    return None, None


def _next_archive_index(archive_root):
    max_idx = 0
    if archive_root.is_dir():
        for sub in archive_root.iterdir():
            if sub.is_dir():
                m = re.match(r"^(\d+)_", sub.name)
                if m:
                    max_idx = max(max_idx, int(m.group(1)))
    return max_idx + 1


def _extract_hook_and_ending(script):
    """提取开场钩子与结尾金句，用于自动生成基础运营包"""
    hook_txt, end_txt = "", ""
    if script.get("stage") == "director":
        shots = script.get("shots", [])
        if shots:
            for item in shots[0].get("overlays", []) + shots[0].get("bubbles", []):
                t = str(item.get("text", "")).strip()
                if t:
                    hook_txt = t
                    break
            for item in shots[-1].get("overlays", []) + shots[-1].get("bubbles", []):
                t = str(item.get("text", "")).strip()
                if t:
                    end_txt = t
                    break
    return hook_txt, end_txt


def _build_ops_pack_md(idx_str, title, mp4_name, stage, style, duration, size_mb, script):
    hook_txt, end_txt = _extract_hook_and_ending(script)
    clean_title = str(title or mp4_name).strip()
    display_title = clean_title.title() if clean_title.isupper() else clean_title
    t1 = f"{display_title}... Wait For The Twist"
    if len(t1) > 62:
        t1 = display_title[:62]
    t2 = f"{hook_txt.capitalize()} (Stickman Story)" if hook_txt else f"{display_title} (Dark Psychology)"
    if len(t2) > 64:
        t2 = t2[:64]
    t3 = f"Would You Do This? — {display_title}"
    if len(t3) > 64:
        t3 = f"{display_title} — Watch Till The End"[:64]

    hook_line = hook_txt if hook_txt else clean_title
    end_line = end_txt if end_txt else "Watch until the final second for the real twist."

    return f"""# {idx_str} · 《{clean_title}》YouTube 发布运营包

## 1. 视频档案
- **成片文件**：`{mp4_name}`（{size_mb:.2f} MB）
- **引擎与规格**：`{stage}` 自由分镜｜1080×1920（9:16 竖屏）｜60fps｜{duration:.1f} 秒
- **音频状态**：已内置 44.1kHz 立体声无版权 `{style}` V3 动态卡点 BGM + 同调联动电影音效，**PC 网页端 YouTube Studio 可直接上传发片，无需额外剪辑或配乐**（如需换歌可双击本文件夹内 `点我1秒重抽卡点BGM.bat`）。

---

## 2. 高点击英文标题（三选一，全部 ≤65 字符）
1. **（推荐）** `{t1}`（{len(t1)} 字符）
2. `{t2}`（{len(t2)} 字符）
3. `{t3}`（{len(t3)} 字符）

---

## 3. 发布页 Description（直接复制）
```text
{hook_line}
{end_line}

What would you actually do if you were in that room? Drop your honest answer below 👇

#shorts #stickman #animation #darkpsychology #storytime #plottwist
```

---

## 4. 精选 Hashtags（6 个）
`#shorts` `#stickman` `#animation` `#darkpsychology` `#storytime` `#plottwist`

---

## 5. 置顶评论（Pin Comment · 引导争议与复播）
```text
Honest question: did you see that twist coming from the very first 3 seconds, or did the ending catch you completely off guard? 👇
```

---

## 6. PC 网页端发布小贴士
- **黄金发布时段（北京时间）**：`20:00 – 22:00`（美东早高峰）或 `次日 06:00 – 09:00`（美东晚间黄金档）。
- **上传必做**：勾选「非面向儿童内容」，上线后立刻复制上面的置顶评论发出并 Pin 住。
"""


def _append_catalog_row(archive_root, idx_str, title, stage, style, duration, size_mb, folder_name, mp4_name):
    cat_path = archive_root / "00_成片总目录与排期建议.md"
    if not cat_path.is_file():
        return
    txt = cat_path.read_text(encoding="utf-8")
    rel_mp4 = f"./{folder_name}/{mp4_name}"
    if rel_mp4 in txt:
        return

    engine_tag = f"V2 自由分镜（`{style}` 立体声）" if stage == "director" else f"V1 {stage}（`{style}` 立体声）"
    new_row = (
        f"| **{idx_str}** | **《{title}》**<br>自动归档新剧集（`{style}`） | {engine_tag} | "
        f"{duration:.1f}s | {size_mb:.2f} MB | [{mp4_name}]({rel_mp4}) | [发布运营包.md](./{folder_name}/发布运营包.md) |"
    )

    lines = txt.splitlines()
    last_row_idx = -1
    row_count = 0
    for i, ln in enumerate(lines):
        if ln.startswith("| **") and "](./" in ln:
            last_row_idx = i
            row_count += 1
    if last_row_idx >= 0:
        lines.insert(last_row_idx + 1, new_row)
        total_n = row_count + 1
        updated = "\n".join(lines) + ("\n" if txt.endswith("\n") else "")
        updated = re.sub(r"（共 \d+ 条 60fps 正式成片）", f"（共 {total_n} 条 60fps 正式成片）", updated)
        cat_path.write_text(updated, encoding="utf-8")


def archive_to_library(json_path, out_mp4, script, duration, archive_root=DEFAULT_ARCHIVE_DIR):
    """将 60fps 成片自动归档至 成片库/ 并配套专属双击换歌脚本与运营包"""
    jp = Path(json_path).resolve()
    mp4_src = Path(out_mp4).resolve()
    archive_root = Path(archive_root).resolve()
    archive_root.mkdir(parents=True, exist_ok=True)

    title = str(script.get("title", jp.stem)).strip()
    stage = script.get("stage", "director")
    style = script.get("audio", {}).get("style", "auto")
    size_mb = mp4_src.stat().st_size / (1024 * 1024)

    target_dir, target_mp4_name = _find_existing_archive(archive_root, jp.name)
    if target_dir is None:
        idx = _next_archive_index(archive_root)
        idx_str = f"{idx:02d}"
        upper_slug, title_slug = _slugify_title(title, jp.stem)
        target_dir = archive_root / f"{idx_str}_{upper_slug}"
        target_mp4_name = f"{idx_str}_{title_slug}.mp4"
    else:
        m = re.match(r"^(\d+)_", target_dir.name)
        idx_str = m.group(1) if m else "00"

    target_dir.mkdir(parents=True, exist_ok=True)
    target_mp4 = target_dir / target_mp4_name
    shutil.copy2(mp4_src, target_mp4)

    bat_path = target_dir / "点我1秒重抽卡点BGM.bat"
    bat_content = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        f'python "%~dp0..\\..\\code-studio\\remux_tool.py" --json "%~dp0..\\..\\code-studio\\episodes\\{jp.name}" --mp4 "%~dp0{target_mp4_name}" %*\r\n'
        "if errorlevel 1 pause\r\n"
    )
    bat_path.write_bytes(bat_content.encode("utf-8"))

    ops_path = target_dir / "发布运营包.md"
    if not ops_path.is_file():
        ops_md = _build_ops_pack_md(idx_str, title, target_mp4_name, stage, style, duration, size_mb, script)
        ops_path.write_text(ops_md, encoding="utf-8")

    _append_catalog_row(archive_root, idx_str, title, stage, style, duration, size_mb, target_dir.name, target_mp4_name)
    print(f"    [已入库成片库] {target_dir.name}/{target_mp4_name} (含专属换歌开关 + 运营包)")
    return target_mp4


def _is_up_to_date(json_path, out_mp4):
    """当输出 MP4 存在、体积有效且修改时间不早于 JSON 剧本时，视为已是最新"""
    if not (out_mp4.is_file() and out_mp4.stat().st_size > 10240):
        return False
    return out_mp4.stat().st_mtime >= json_path.stat().st_mtime - 0.5


def render_episode(json_path, fps=60, save_preview=False, remux_audio=False, new_music=False,
                   only_new=False, do_archive=None, archive_dir=DEFAULT_ARCHIVE_DIR):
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

    if only_new and not remux_audio:
        if _is_up_to_date(p, out_mp4):
            print(f"    [跳过最新] {p.name} -> output/{out_mp4.name} 已是最新")
            return None
        if out_mp4.is_file() and out_mp4.stat().st_size > 10240:
            print(f"    [检测到剧本已更新，将自动重渲染] {p.name}")

    if do_archive is None:
        do_archive = (fps >= 60)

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
        arch_root = Path(archive_dir)
        existing_dir, _ = _find_existing_archive(arch_root, p.name)
        if existing_dir is not None or do_archive:
            archive_to_library(p, out_mp4, script, duration, archive_root=arch_root)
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
    if do_archive:
        archive_to_library(p, out_mp4, script, duration, archive_root=Path(archive_dir))
    return out_mp4


def _inspect_dry_run(json_path, only_new=False):
    p = Path(json_path)
    errs, _warns = validate_json_file(p)
    if errs:
        raise RuntimeError(f"{p.name} 校验未通过: {errs}")
    script = json.loads(io.open(p, encoding="utf-8-sig").read())
    stem = script.get("output_name", p.stem)
    out_mp4 = STUDIO_DIR / "output" / f"{stem}.mp4"
    exists = out_mp4.is_file() and out_mp4.stat().st_size > 10240
    if only_new and _is_up_to_date(p, out_mp4):
        print(f"    [跳过最新] {p.name} -> output/{out_mp4.name}")
        return False
    tag = "待重渲染(剧本已更新)" if exists else "待渲染(新集)"
    print(f"    [{tag}] {p.name} -> output/{out_mp4.name} | title={script.get('title', '')}")
    return True


def main():
    _disable_windows_quick_edit()
    ap = argparse.ArgumentParser(description="Skia 60fps 火柴人短剧代码工厂渲染器")
    ap.add_argument("target", help="JSON 剧本文件或包含多个 JSON 的目录")
    ap.add_argument("--fps", type=int, default=60, help="输出帧率（默认 60）")
    ap.add_argument("--preview", action="store_true", help="同时保存 4 张关键帧 PNG 供质检")
    ap.add_argument("--remux-audio", action="store_true", help="无损替换已存在 MP4 的立体声 BGM 与 SFX 音轨（1 秒出片）")
    ap.add_argument("--new-music", action="store_true", help="强制随机重新谱曲并卡点（盲盒抽新歌）")
    ap.add_argument("--only-new", action="store_true", help="跳过 output/ 中已是最新（MP4 存在且晚于 JSON）的视频，自动渲染新写或刚修改过的剧本")
    ap.add_argument("--dry-run", action="store_true", help="仅列出待渲染与将跳过的剧本清单，不执行真实渲染")
    arch_grp = ap.add_mutually_exclusive_group()
    arch_grp.add_argument("--archive", dest="archive", action="store_true", default=None, help="强制归档至 成片库/（60fps 默认开启）")
    arch_grp.add_argument("--no-archive", dest="archive", action="store_false", help="仅输出到 output/，不归档至 成片库/")
    ap.add_argument("--archive-dir", default=str(DEFAULT_ARCHIVE_DIR), help="自定义归档目录（默认项目根目录下 成片库/）")
    args = ap.parse_args()

    target = Path(args.target)
    files = sorted(target.glob("*.json")) if target.is_dir() else [target]
    if not files:
        print(f"未找到任何 JSON 剧本: {target}")
        return 2

    if args.dry_run:
        todo_cnt, skip_cnt = 0, 0
        print(f"==> [预览清单] 目标: {target} (fps={args.fps}, only_new={args.only_new})")
        for f in files:
            if _inspect_dry_run(f, only_new=args.only_new):
                todo_cnt += 1
            else:
                skip_cnt += 1
        print(f"==> 预览汇总：待处理 {todo_cnt} 集，将跳过已有 {skip_cnt} 集")
        return 0

    rendered_cnt, skipped_cnt = 0, 0
    for f in files:
        res = render_episode(
            f,
            fps=args.fps,
            save_preview=args.preview,
            remux_audio=args.remux_audio,
            new_music=args.new_music,
            only_new=args.only_new,
            do_archive=args.archive,
            archive_dir=args.archive_dir,
        )
        if res is None:
            skipped_cnt += 1
        else:
            rendered_cnt += 1
    if len(files) > 1 or args.only_new:
        print(f"\n==> 批量结束：新渲染 {rendered_cnt} 集，跳过已有 {skipped_cnt} 集")
    return 0


if __name__ == "__main__":
    sys.exit(main())
