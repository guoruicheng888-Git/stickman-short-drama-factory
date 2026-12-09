#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""JSON 剧本自动校验器（轻量模型出稿必过门禁）
用法：
  python code-studio/validate_script.py code-studio/episodes/
  python code-studio/validate_script.py code-studio/episodes/ep01_versus_iron_wall.json
"""
import io
import json
import sys
from pathlib import Path

STUDIO_DIR = Path(__file__).resolve().parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from engine.audio import VALID_BGM_STYLES, VALID_SFX_KINDS

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

VALID_STAGES = {"versus_lanes", "split_compare", "story_stage", "director"}
VALID_MUSIC_CUES = {"auto", "hook", "build", "climax", "drop", "calm", "submerged", "silence", "outro"}
VALID_ACTIONS = {
    "idle", "stand_tall", "walk", "run", "punch", "push_heavy", "climb_stairs",
    "give_block", "kneel_pain", "sit_quit", "lie_down", "point_mock",
    "shield_stand", "crawl", "reach_up", "brace_wall",
    "kick", "fly_back", "press_button", "push_down", "struggle_water",
    "cheer", "hand_over", "turn_away", "look_down", "pry_lock"
}
STRONG_HOOK_ACTIONS = {"kick", "fly_back", "press_button", "push_down", "struggle_water", "punch", "run", "pry_lock"}
STRONG_HOOK_ELEMENTS = {"crowd_grid", "water_level", "big_button", "cliff", "ankle_trap"}


def validate_json_file(path):
    errs = []
    warns = []
    p = Path(path)
    try:
        data = json.loads(io.open(p, encoding="utf-8-sig").read())
    except Exception as e:
        return [f"JSON 解析失败: {e}"], []

    stage = data.get("stage")
    if stage not in VALID_STAGES:
        errs.append(f"stage 必须为 {sorted(VALID_STAGES)} 之一，当前: {stage}")

    if stage == "director":
        pace = float(data.get("pace", 1.0))
        if not (0.6 <= pace <= 2.2):
            errs.append(f"pace 应在 0.6–2.2 之间，当前: {pace}")
        shots = data.get("shots", [])
        if len(shots) < 4:
            errs.append(f"director 至少需要 4 个分镜镜头，当前: {len(shots)}")
        dur = sum(float(s.get("duration", 0.0)) for s in shots) / max(0.1, pace)
        if dur < 28.0 or dur > 62.0:
            errs.append(f"director 有效总时长应在 28.0–62.0 秒之间，当前: {dur:.1f}s")
    else:
        dur = float(data.get("duration", 0))
        if dur < 15.0 or dur > 65.0:
            errs.append(f"duration 应在 15.0–65.0 秒之间，当前: {dur}")

    if not data.get("title"):
        errs.append("缺少 title")

    # 校验 audio 配置与 BGM 风格
    audio = data.get("audio", {})
    bgm = audio.get("bgm", "synth")
    if bgm not in ("synth", "auto", "none") and not str(bgm).endswith((".mp3", ".wav", ".m4a", ".ogg")):
        warns.append(f"audio.bgm={bgm} 非内置模式或常见音频后缀")
    style = audio.get("style", "auto")
    if style not in VALID_BGM_STYLES:
        errs.append(f"audio.style 必须为 {VALID_BGM_STYLES} 之一，当前: {style}")
    seed = audio.get("seed")
    if seed is not None and str(seed).lower() != "random":
        try:
            int(seed)
        except (TypeError, ValueError):
            errs.append(f"audio.seed 必须为整数或 'random'，当前: {seed}")

    if stage == "versus_lanes":
        lanes = data.get("lanes", [])
        if not (2 <= len(lanes) <= 4):
            errs.append(f"versus_lanes 仅支持 2–4 条赛道，当前: {len(lanes)}")
        if not data.get("phases"):
            errs.append("versus_lanes 缺少 phases 阶段列表")
        for li, ln in enumerate(lanes):
            kfs = ln.get("counter_keyframes", [])
            prev_t, prev_v = -1.0, -1e9
            for t, v in kfs:
                if t < prev_t:
                    errs.append(f"第 {li+1} 道 counter_keyframes 时间非递增: {t}")
                if v < prev_v:
                    errs.append(f"第 {li+1} 道 counter_keyframes 数值倒退: {v} < {prev_v}")
                prev_t, prev_v = t, v
            for seg in ln.get("actions", []):
                if seg[2] not in VALID_ACTIONS:
                    errs.append(f"第 {li+1} 道存在未知动作原语: {seg[2]}")
        for ev in data.get("extra_sfx", []):
            if ev.get("kind", "punch") not in VALID_SFX_KINDS:
                errs.append(f"extra_sfx 存在未知音效 kind: {ev.get('kind')}")

    elif stage == "split_compare":
        panels = data.get("panels", [])
        if len(panels) not in (2, 4):
            errs.append(f"split_compare 仅支持 2 或 4 个分屏，当前: {len(panels)}")
        for pi, pn in enumerate(panels):
            if not pn.get("label"):
                errs.append(f"分屏 {pi+1} 缺少 label")
            for seg in pn.get("actions", []):
                if seg[2] not in VALID_ACTIONS:
                    errs.append(f"分屏 {pi+1} 存在未知动作原语: {seg[2]}")
        for ev in data.get("sfx_events", []):
            if ev.get("kind", "punch") not in VALID_SFX_KINDS:
                errs.append(f"sfx_events 存在未知音效 kind: {ev.get('kind')}")

    elif stage == "story_stage":
        actors = data.get("actors", [])
        if not actors:
            errs.append("story_stage 至少需要 1 个角色")
        for ai, act in enumerate(actors):
            for seg in act.get("actions", []):
                if seg[2] not in VALID_ACTIONS:
                    errs.append(f"角色 {ai+1} 存在未知动作原语: {seg[2]}")
        for wt in data.get("world_texts", []):
            if len(wt.get("text", "")) > 34:
                warns.append(f"气泡文案偏长可能溢出: {wt.get('text')}")
        for ev in data.get("sfx_events", []):
            if ev.get("kind", "punch") not in VALID_SFX_KINDS:
                errs.append(f"sfx_events 存在未知音效 kind: {ev.get('kind')}")

    elif stage == "director":
        pace = float(data.get("pace", 1.0))
        shots = data.get("shots", [])
        cursor = 0.0
        hook_has_text = False
        hook_has_visual = False
        sfx_kinds_used = set()

        for si, sh in enumerate(shots):
            cue = sh.get("music_cue", "auto")
            if cue not in VALID_MUSIC_CUES:
                errs.append(f"第 {si+1} 镜存在未知 music_cue: {cue}")
            raw_d = float(sh.get("duration", 0.0))
            eff_d = raw_d / max(0.1, pace)
            if eff_d > 7.0:
                errs.append(f"第 {si+1} 镜有效时长 {eff_d:.1f}s > 7.0s，节奏偏慢请拆镜或加速")
            elif eff_d > 5.5:
                warns.append(f"第 {si+1} 镜有效时长 {eff_d:.1f}s 偏长（建议 ≤5.5s 保持快切张力）")

            t_start = cursor
            t_end = cursor + eff_d
            cursor = t_end
            in_first_3s = (t_start < 3.0)

            if in_first_3s:
                if sh.get("overlays") or sh.get("bubbles"):
                    hook_has_text = True
                if sh.get("shakes") or sh.get("transition_in", "hard_cut") in ("flash_red", "flash_white", "whip_zoom", "zoom_out_hit"):
                    hook_has_visual = True
                for el in sh.get("elements", []):
                    if el.get("type") in STRONG_HOOK_ELEMENTS:
                        hook_has_visual = True

            for ai, act in enumerate(sh.get("actors", [])):
                for seg in act.get("actions", []):
                    if seg[2] not in VALID_ACTIONS:
                        errs.append(f"第 {si+1} 镜角色 {ai+1} 存在未知动作原语: {seg[2]}")
                    if in_first_3s and seg[2] in STRONG_HOOK_ACTIONS:
                        hook_has_visual = True

            for bb in sh.get("bubbles", []):
                if len(bb.get("text", "")) > 28:
                    warns.append(f"第 {si+1} 镜气泡文案偏长可能遮挡: {bb.get('text')}")

            for ev in sh.get("sfx", []):
                skind = ev.get("kind", "punch")
                if skind not in VALID_SFX_KINDS:
                    errs.append(f"第 {si+1} 镜存在未知音效 kind: {skind}")
                else:
                    sfx_kinds_used.add(skind)

        if shots:
            if not hook_has_text:
                errs.append("前 3 秒强制 Hook 门禁未通过：前 3 秒必须出现冲击大字（overlays）或对话气泡（bubbles）")
            if not hook_has_visual:
                errs.append("前 3 秒强制 Hook 门禁未通过：前 3 秒必须出现震屏/强动作/闪切/博弈或水位强视觉事件")
            if len(sfx_kinds_used) < 3:
                warns.append(f"全片不同 SFX 音效仅 {len(sfx_kinds_used)} 种，建议丰富搭配至少 3–6 种以增强差异化")

    return errs, warns


def main():
    if len(sys.argv) < 2:
        print("用法: python code-studio/validate_script.py <json文件或目录>")
        return 2
    target = Path(sys.argv[1])
    files = sorted(target.glob("*.json")) if target.is_dir() else [target]
    if not files:
        print(f"未找到 JSON 文件: {target}")
        return 2

    any_fail = False
    for f in files:
        errs, warns = validate_json_file(f)
        status = "PASS" if not errs else "FAIL"
        if errs:
            any_fail = True
        print(f"[{status}] {f.name} (ERR={len(errs)}, WARN={len(warns)})")
        for e in errs:
            print(f"   - [ERR]  {e}")
        for w in warns:
            print(f"   - [WARN] {w}")
    return 1 if any_fail else 0


if __name__ == "__main__":
    sys.exit(main())
