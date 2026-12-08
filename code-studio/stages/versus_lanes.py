# -*- coding: utf-8 -*-
"""舞台 1：versus_lanes（横向并排数值对决 + 精确千分位计数器 + 黑场切日 + 天气演变）"""
import math
import skia
from engine.core import W, H, clamp, lerp, draw_text_centered
from engine.rig import draw_stickman
from engine.props import draw_ground, draw_streetlamps, draw_iron_wall, draw_boulder
from engine.weather import ParticleWorld


def _eval_keyframes(kfs, t):
    if not kfs:
        return 0.0
    if t <= kfs[0][0]:
        return float(kfs[0][1])
    for i in range(len(kfs) - 1):
        t0, v0 = kfs[i]
        t1, v1 = kfs[i + 1]
        if t0 <= t <= t1:
            if t1 <= t0:
                return float(v1)
            return lerp(float(v0), float(v1), (t - t0) / (t1 - t0))
    return float(kfs[-1][1])


def _active_segment(segs, t, default=None):
    for s in segs:
        if s[0] <= t < s[1]:
            return s
    return default


def prepare_versus_events(script):
    """预计算所有出拳事件与天气/切日音频事件"""
    duration = float(script["duration"])
    phases = script["phases"]
    lanes = script["lanes"]
    cut_windows = []
    weather_spans = []
    sfx_events = []

    for p in phases:
        t0, t1 = float(p["start"]), float(p["end"])
        cut_d = float(p.get("cut_duration", 0.0))
        if cut_d > 0 and t0 > 0:
            cut_windows.append((t0, t0 + cut_d, p.get("title", "")))
            sfx_events.append({"time": t0, "kind": "boom", "amp": 0.85})
            weather_spans.append((t0 + cut_d, t1, p.get("weather", "dust")))
        else:
            weather_spans.append((t0, t1, p.get("weather", "dust")))

    lane_punches = {}
    for li, lane in enumerate(lanes):
        plist = []
        for seg in lane.get("actions", []):
            a0, a1, act = float(seg[0]), float(seg[1]), seg[2]
            if act in ("punch", "push_heavy"):
                cadence = float(seg[3]) if len(seg) > 3 else 0.44
                if act == "punch":
                    cur = a0 + cadence * 0.45
                    while cur < a1 - 0.05:
                        # 避开黑场切日段
                        if not any(ca <= cur < cb for ca, cb, _ in cut_windows):
                            plist.append((cur, cadence))
                            sfx_events.append({
                                "time": cur, "kind": "punch",
                                "amp": 0.95 if li == len(lanes) - 1 else 0.72
                            })
                        cur += cadence
        lane_punches[li] = plist

    for ev in script.get("extra_sfx", []):
        sfx_events.append(ev)

    return {
        "duration": duration,
        "cut_windows": cut_windows,
        "weather_spans": weather_spans,
        "sfx_events": sfx_events,
        "lane_punches": lane_punches,
    }


def render_versus_scene(ctx, script, prep, fps):
    duration = prep["duration"]
    total_frames = int(round(duration * fps))
    dt = 1.0 / fps
    phases = script["phases"]
    lanes = script["lanes"]
    n_lanes = len(lanes)
    ground_y = float(script.get("ground_y", 1460.0))

    if n_lanes == 2:
        centers = [280.0, 740.0]
        lane_bounds = [(0.0, 540.0), (540.0, 1080.0)]
    elif n_lanes == 4:
        centers = [130.0, 390.0, 650.0, 910.0]
        lane_bounds = [(i * 270.0, (i + 1) * 270.0) for i in range(4)]
    else:
        centers = [195.0, 555.0, 915.0]
        lane_bounds = [(0.0, 380.0), (380.0, 760.0), (760.0, 1080.0)]

    pw = ParticleWorld(seed=2026)
    last_hit_idx = {li: -1 for li in range(n_lanes)}
    fired_extra = set()

    for f_idx in range(total_frames):
        t = f_idx / fps

        # 黑场切日帧
        cut_hit = None
        for ca, cb, clabel in prep["cut_windows"]:
            if ca <= t < cb:
                cut_hit = clabel
                break
        if cut_hit is not None:
            ctx.canvas.clear(skia.Color(5, 5, 8, 255))
            draw_text_centered(ctx.canvas, ctx, W * 0.5, H * 0.5, cut_hit, 98, color="white", bold=True, glow_color="white", glow_sigma=12)
            yield f_idx, t, ctx
            continue

        # 微震屏判定
        sx, sy = 0.0, 0.0
        for sh in script.get("shakes", []):
            if sh[0] <= t < sh[1]:
                amp = float(sh[2])
                sx = math.sin(f_idx * 1.9) * amp
                sy = math.cos(f_idx * 2.3) * amp
                break

        if sx == 0.0 and sy == 0.0:
            def _build_bg(c):
                p = skia.Paint(
                    Shader=skia.GradientShader.MakeLinear(
                        points=[(0.0, 0.0), (0.0, float(H))],
                        colors=[skia.Color(8, 9, 14, 255), skia.Color(18, 19, 27, 255)],
                    )
                )
                c.drawRect(skia.Rect.MakeWH(W, H), p)
                draw_streetlamps(c, ground_y)
                draw_ground(c, W, ground_y)
            ctx.clear_cached(("versus_bg", ground_y), _build_bg)
            ctx.canvas.save()
        else:
            ctx.clear_dark()
            ctx.canvas.save()
            ctx.canvas.translate(sx, sy)
            draw_streetlamps(ctx.canvas, ground_y)
            draw_ground(ctx.canvas, W, ground_y)

        # 触发新出拳的火花与冲击波
        flash_amt = [0.0] * n_lanes
        for li in range(n_lanes):
            plist = prep["lane_punches"][li]
            for idx, (t_hit, cad) in enumerate(plist):
                if 0.0 <= t - t_hit < 0.14:
                    flash_amt[li] = 1.0 - (t - t_hit) / 0.14
                if idx > last_hit_idx[li] and t >= t_hit:
                    last_hit_idx[li] = idx
                    wx = centers[li] + 76.0
                    wy = ground_y - 175.0
                    red_from = float(lanes[li].get("red_from", 999.0))
                    if t >= red_from:
                        pw.emit_sparks(wx, wy, count=12, rgb=(255, 72, 48), seed_val=f_idx * 17 + li)
                        pw.emit_shockwave(wx, wy, max_r=145.0, max_age=0.32, rgb=(255, 85, 68))
                    else:
                        pw.emit_sparks(wx, wy, count=5, rgb=(220, 225, 235), speed_range=(80, 240), seed_val=f_idx * 17 + li)

        # 特殊爆点事件（如断臂/破壁）
        for eidx, burst in enumerate(script.get("burst_events", [])):
            if eidx not in fired_extra and t >= float(burst["time"]):
                fired_extra.add(eidx)
                li = int(burst.get("lane", n_lanes - 1))
                bx = centers[li] + float(burst.get("dx", 45.0))
                by = ground_y - float(burst.get("dy", 165.0))
                pw.emit_sparks(bx, by, count=int(burst.get("count", 42)), rgb=tuple(burst.get("rgb", [255, 62, 40])), speed_range=(160, 760), seed_val=eidx + 888)
                pw.emit_shockwave(bx, by, max_r=220.0, max_age=0.45, rgb=tuple(burst.get("rgb", [255, 75, 50])))

        pw.step(dt)

        # 绘制各道道具与火柴人
        for li, lane in enumerate(lanes):
            cx = centers[li]
            wx = cx + 78.0
            clip_r = lane_bounds[li][1] - 14.0

            # 道具状态
            prop_type = lane.get("prop", "iron_wall")
            if prop_type == "iron_wall":
                dmg = _eval_keyframes(lane.get("damage_keyframes", [[0, 0]]), t)
                gold_beam_t = float(lane.get("gold_beam_from", 999.0))
                broken_t = float(lane.get("broken_wall_from", 999.0))
                red_cracks = t >= float(lane.get("red_from", 999.0))
                draw_iron_wall(
                    ctx.canvas, wx, ground_y,
                    damage=dmg, flash=flash_amt[li],
                    broken=(t >= broken_t),
                    break_dt=max(0.0, t - broken_t),
                    gold_beam=(t >= gold_beam_t),
                    red_cracks=red_cracks,
                    lane_clip_right=clip_r
                )
            elif prop_type == "boulder":
                draw_boulder(ctx.canvas, wx + 40, ground_y, radius=65.0)

            hide_t = float(lane.get("hide_from", 999.0))
            if t >= hide_t:
                continue

            # 当前动作与相位
            act_seg = _active_segment(lane.get("actions", []), t, [0, duration, "stand_tall"])
            act_name = act_seg[2]
            act_phase = 0.0
            if act_name == "punch":
                cad = float(act_seg[3]) if len(act_seg) > 3 else 0.44
                matched = False
                for t_hit, dur in prep["lane_punches"][li]:
                    ts_p = t_hit - dur * 0.46
                    if ts_p <= t <= ts_p + dur:
                        act_phase = (t - ts_p) / dur
                        matched = True
                        break
                if not matched:
                    act_phase = 0.0
            else:
                act_phase = (t - float(act_seg[0])) * 1.4

            # 颜色演变（正常纯白 / 退出灰暗 / 执念红光 / 暖金定格）
            gray_from = float(lane.get("gray_from", 999.0))
            red_from = float(lane.get("red_from", 999.0))
            gold_from = float(lane.get("gold_beam_from", 999.0))
            broken_arm_from = float(lane.get("broken_arm_from", 999.0))

            col = (245, 246, 250)
            glow = None
            red_ratio = 0.0
            if t >= gray_from:
                g_fade = clamp((t - gray_from) / 1.2)
                c_v = int(lerp(245, 92, g_fade))
                col = (c_v, c_v + 2, c_v + 8)
            elif t >= gold_from:
                glow = (255, 212, 118)
            elif t >= red_from:
                red_ratio = 0.55 if t < red_from + 10.0 else 1.0
                glow = (255, 52, 38)

            draw_stickman(
                ctx.canvas, cx, ground_y,
                action=act_name, phase=act_phase, scale=1.0, facing=1,
                color=col, glow_color=glow, red_ratio=red_ratio,
                broken_arm=(t >= broken_arm_from),
                extra={"reach": 72.0, "lean_extra": 6.0 if red_ratio > 0 else 0.0}
            )

        pw.draw_particles(ctx.canvas)

        # 天气层
        cur_phase = _active_segment([(float(p["start"]), float(p["end"]), p) for p in phases], t)
        wtype = cur_phase[2].get("weather", "dust") if cur_phase else "dust"
        pw.draw_weather(ctx.canvas, wtype, t)

        ctx.canvas.restore()

        # 顶部主标题 + 三列精准计数器（不受震屏影响保持 UI 稳定清晰）
        top_title = cur_phase[2].get("title", "") if cur_phase else ""
        is_final = False
        for end_t, q_txt in script.get("final_title_override", []):
            if t >= float(end_t):
                top_title = q_txt
                is_final = True
        draw_text_centered(ctx.canvas, ctx, W * 0.5, 165.0, top_title, 74 if is_final else 94,
                           color="white", bold=True, glow_color="white", glow_sigma=10.0)

        col_xs = [195.0, 540.0, 885.0] if n_lanes == 3 else ([270.0, 810.0] if n_lanes == 2 else [135.0, 405.0, 675.0, 945.0])
        for li, lane in enumerate(lanes):
            val = int(_eval_keyframes(lane.get("counter_keyframes", [[0, 0]]), t))
            c_name = lane.get("label_color", "white")
            if t >= float(lane.get("gray_from", 999.0)):
                c_name = "gray"
            elif t >= float(lane.get("gold_beam_from", 999.0)):
                c_name = "gold"
            draw_text_centered(ctx.canvas, ctx, col_xs[li], 325.0, lane["label"], 30, color=c_name, bold=True)
            draw_text_centered(ctx.canvas, ctx, col_xs[li], 392.0, f"{val:,}", 54, color=c_name, bold=True)

        # 底部独白字幕
        for sub in script.get("subtitles", []):
            if float(sub["start"]) <= t < float(sub["end"]):
                draw_text_centered(ctx.canvas, ctx, W * 0.5, 1690.0, sub["text"], 42,
                                   color=sub.get("color", "white"), bold=bool(sub.get("bold", False)),
                                   glow_color=sub.get("color") if sub.get("bold") else None)
                break

        yield f_idx, t, ctx
