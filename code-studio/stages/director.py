# -*- coding: utf-8 -*-
"""V2 自由分镜导演引擎（stage: "director"）：
支持多镜头自由硬切、全程手持微晃、动作定向冲击震屏、踩鼓点缩放、26 种动作与多元空间原语混搭
"""
import math
import skia
from engine.core import W, H, clamp, ease_in_out, ease_out_expo, lerp, rgb_tuple
from engine.rig import draw_stickman
from engine.weather import ParticleWorld
from engine.scene_draw import (
    _eval_kfs, draw_bg_base, draw_element, draw_speech_bubble, draw_overlay_text,
)


def _eval_actor_action(actions, t_local):
    if not actions:
        return "idle", 0.0
    for seg in actions:
        t0, t1, act = float(seg[0]), float(seg[1]), seg[2]
        if t0 <= t_local < t1:
            dur = max(1e-4, t1 - t0)
            u = (t_local - t0) / dur
            cyc_speed = float(seg[3]) if len(seg) >= 4 else None
            if act in ("walk", "run", "climb_stairs", "crawl", "push_heavy", "struggle_water", "cheer", "turn_away", "pry_lock"):
                hz = cyc_speed if cyc_speed else (2.4 if act in ("run", "struggle_water") else 1.7)
                return act, (t_local - t0) * hz
            return act, clamp(u)
    return actions[-1][2], 1.0


def prepare_director_events(script):
    """展开各镜头按 pace 倍速后的全局时间轴，汇总全部 SFX 与天气区间"""
    pace = clamp(float(script.get("pace", 1.0)), 0.6, 2.2)
    shots = script.get("shots", [])
    timeline = []
    sfx_events = []
    weather_spans = []

    cursor = 0.0
    for idx, sh in enumerate(shots):
        raw_dur = float(sh["duration"])
        eff_dur = raw_dur / pace
        t_start = cursor
        t_end = cursor + eff_dur
        timeline.append({
            "index": idx,
            "raw_dur": raw_dur,
            "eff_dur": eff_dur,
            "t_start": t_start,
            "t_end": t_end,
            "shot": sh,
        })
        for ev in sh.get("sfx", []):
            ev_copy = dict(ev)
            ev_copy["time"] = t_start + float(ev["time"]) / pace
            sfx_events.append(ev_copy)
        wtype = sh.get("weather", "none")
        if wtype and wtype != "none":
            weather_spans.append((t_start, t_end, wtype))
        cursor = t_end

    # 自动注入硬切/闪白切镜的微风扫频声（避免过于生硬）
    for item in timeline[1:]:
        trans = item["shot"].get("transition_in", "hard_cut")
        if trans in ("whip_zoom", "flash_white", "flash_red"):
            sfx_events.append({"time": item["t_start"], "kind": "whoosh", "amp": 0.45})

    return {
        "duration": cursor,
        "pace": pace,
        "timeline": timeline,
        "sfx_events": sfx_events,
        "weather_spans": weather_spans,
    }


def render_director_scene(ctx, script, prep, fps):
    duration = prep["duration"]
    pace = prep["pace"]
    timeline = prep["timeline"]
    total_frames = int(round(duration * fps))
    dt = 1.0 / fps

    bpm = float(script.get("audio", {}).get("bpm", 120.0))
    beat_sec = 60.0 / max(40.0, bpm)
    global_handheld = float(script.get("handheld", 0.36))
    global_beat_zoom = float(script.get("beat_zoom", 0.026))

    pw = ParticleWorld(seed=2027)
    fired_bursts = set()
    cur_shot_idx = -1

    for f_idx in range(total_frames):
        t_global = f_idx / fps

        # 定位当前镜头
        entry = timeline[-1]
        for item in timeline:
            if item["t_start"] <= t_global < item["t_end"]:
                entry = item
                break

        s_idx = entry["index"]
        sh = entry["shot"]
        if s_idx != cur_shot_idx:
            # 切镜重置离散粒子避免跨场景串场
            pw.sparks.clear()
            pw.shockwaves.clear()
            cur_shot_idx = s_idx

        # 换算到该镜头内部的原始剧本时间 t_local（0 .. raw_dur）
        t_in_eff = t_global - entry["t_start"]
        t_local = clamp(t_in_eff * pace, 0.0, entry["raw_dur"])

        # 1. 鼓点脉冲与粒子步进
        beat_phase = (t_global % beat_sec) / beat_sec
        beat_pulse = math.exp(-beat_phase * 9.5)
        bg_style = sh.get("bg_style", "dark_night")
        draw_bg_base(ctx, bg_style, t_global, beat_pulse=beat_pulse)

        for bi, b in enumerate(sh.get("bursts", [])):
            key = (s_idx, bi)
            if key not in fired_bursts and t_local >= float(b["time"]):
                fired_bursts.add(key)
                pw.emit_sparks(b["x"], b["y"], count=int(b.get("count", 18)),
                               rgb=tuple(b.get("rgb", [255, 70, 52])), seed_val=s_idx * 100 + bi)
                pw.emit_shockwave(b["x"], b["y"], max_r=float(b.get("max_r", 195.0)),
                                  rgb=tuple(b.get("rgb", [255, 255, 255])))
        pw.step(dt * pace)

        # 2. 相机计算：基础位 + 手持晃动 + 冲击弹簧震屏 + 转场冲镜 + 鼓点缩放
        cam = sh.get("camera", {})
        cam_x = _eval_kfs(cam.get("x"), t_local, W * 0.5)
        cam_y = _eval_kfs(cam.get("y"), t_local, H * 0.5)
        cam_z = _eval_kfs(cam.get("zoom"), t_local, 1.05)

        hh = float(sh.get("handheld", global_handheld))
        hh_x = (math.sin(t_global * 3.17) * 9.0 + math.sin(t_global * 7.43) * 5.0) * hh
        hh_y = (math.cos(t_global * 2.61) * 10.0 + math.cos(t_global * 6.19) * 4.0) * hh
        hh_rot = (math.sin(t_global * 2.13) * 0.85 + math.cos(t_global * 5.07) * 0.38) * hh

        # 动作冲击震屏 + 同步 Punch-Zoom
        sh_x, sh_y, sh_rot, punch_z = 0.0, 0.0, 0.0, 0.0
        for shk in sh.get("shakes", []):
            st0 = float(shk[0])
            amp = float(shk[1])
            sdur = float(shk[2]) if len(shk) >= 3 else 0.35
            if st0 <= t_local < st0 + sdur:
                u = (t_local - st0) / max(1e-4, sdur)
                decay = (1.0 - u) ** 1.8
                sh_x += math.sin(f_idx * 2.7) * amp * decay
                sh_y += math.cos(f_idx * 3.3) * amp * decay
                sh_rot += math.sin(f_idx * 2.1) * (amp * 0.06) * decay
                punch_z += 0.055 * decay

        # 转场进镜效果（前 0.14s 有效时间）
        trans = sh.get("transition_in", "hard_cut")
        trans_z = 0.0
        if t_in_eff < 0.14:
            tu = 1.0 - ease_out_expo(t_in_eff / 0.14)
            if trans == "whip_zoom":
                trans_z = 0.24 * tu
            elif trans == "zoom_out_hit":
                trans_z = 0.32 * tu

        bz = float(sh.get("beat_zoom", global_beat_zoom)) * beat_pulse
        # 保底缩放 >= 1.03，保证手持摇晃时绝不露黑边
        total_zoom = max(0.88, cam_z + punch_z + trans_z + bz)

        canvas = ctx.canvas
        canvas.save()
        canvas.translate(W * 0.5 + hh_x + sh_x, H * 0.5 + hh_y + sh_y)
        canvas.rotate(hh_rot + sh_rot)
        canvas.scale(total_zoom, total_zoom)
        canvas.translate(-cam_x, -cam_y)

        # 3. 后景元素（地面/悬崖/密室/百人矩阵/按钮/看板）
        elements = sh.get("elements", [])
        for el in elements:
            draw_element(canvas, ctx, el, t_local, t_global, behind=True)

        # 4. 演员层
        for act in sh.get("actors", []):
            if t_local < float(act.get("show_from", 0.0)) or t_local >= float(act.get("hide_from", 999.0)):
                continue
            ax = _eval_kfs(act.get("x_keyframes"), t_local, act.get("x", 540.0), mode=act.get("x_mode", "smooth"))
            ay = _eval_kfs(act.get("y_keyframes"), t_local, act.get("y", 1420.0), mode=act.get("y_mode", "smooth"))
            sc = _eval_kfs(act.get("scale_keyframes"), t_local, act.get("scale", 1.0))
            red_r = _eval_kfs(act.get("red_keyframes"), t_local, act.get("red_ratio", 0.0))
            alpha = int(_eval_kfs(act.get("alpha_keyframes"), t_local, act.get("alpha", 255)))
            spin = _eval_kfs(act.get("spin_keyframes"), t_local, act.get("spin", 0.0), mode="linear")
            facing = int(act.get("facing", 1))
            for fseg in act.get("facing_spans", []):
                if float(fseg[0]) <= t_local < float(fseg[1]):
                    facing = int(fseg[2])
                    break

            pose, phase = _eval_actor_action(act.get("actions", []), t_local)
            col = act.get("color", "white")
            for cseg in act.get("color_spans", []):
                if float(cseg[0]) <= t_local < float(cseg[1]):
                    col = cseg[2]
                    break

            acc = act.get("accessory")
            for aseg in act.get("accessory_spans", []):
                if float(aseg[0]) <= t_local < float(aseg[1]):
                    acc = aseg[2]
                    break

            badge = act.get("badge")
            badge_col = act.get("badge_color", "red")
            for bseg in act.get("badge_spans", []):
                if float(bseg[0]) <= t_local < float(bseg[1]):
                    badge = bseg[2]
                    if len(bseg) >= 4:
                        badge_col = bseg[3]
                    break

            extra = dict(act.get("extra", {}))
            if abs(spin) > 0.01:
                extra["spin"] = spin

            draw_stickman(
                canvas, ax, ay,
                action=pose, phase=phase, scale=sc, facing=facing,
                color=rgb_tuple(col),
                glow_color=act.get("glow_color"),
                red_ratio=red_r,
                broken_arm=bool(act.get("broken_arm", False)),
                alpha=alpha,
                extra=extra,
                accessory=acc,
                badge=badge,
                badge_color=badge_col,
                ctx=ctx,
            )

        # 5. 前景元素（水体淹没层等）与物理粒子
        for el in elements:
            draw_element(canvas, ctx, el, t_local, t_global, behind=False)
        pw.draw_particles(canvas)

        # 6. 世界空间极简对话气泡
        for bb in sh.get("bubbles", []):
            bst = float(bb.get("start", 0.0))
            bed = float(bb.get("end", 99.0))
            if bst <= t_local < bed:
                dt_b = t_local - bst
                fade = min(1.0, (bed - t_local) / 0.14)
                draw_speech_bubble(
                    canvas, ctx,
                    float(bb["x"]), float(bb["y"]),
                    bb["text"],
                    color=bb.get("color", "white"),
                    border_color=bb.get("border_color", bb.get("color", "white")),
                    pop_t=dt_b,
                    alpha=int(255 * fade),
                )

        canvas.restore()

        # 7. 天气叠加（屏幕空间）
        wtype = sh.get("weather", "none")
        if wtype and wtype != "none":
            pw.draw_weather(canvas, wtype, t_global)

        # 8. 屏幕空间冲击大字与 Hook
        for ov in sh.get("overlays", []):
            draw_overlay_text(canvas, ctx, ov, t_local)

        # 9. 转场闪白 / 闪红冲击闪光（0.13s 极短强刺激）
        if t_in_eff < 0.13 and trans in ("flash_white", "flash_red"):
            fa = int(215 * (1.0 - t_in_eff / 0.13))
            fc = skia.Color(255, 255, 255, fa) if trans == "flash_white" else skia.Color(255, 42, 36, fa)
            canvas.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Color=fc))

        yield f_idx, t_global, ctx
