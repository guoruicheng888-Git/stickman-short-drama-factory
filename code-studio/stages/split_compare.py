# -*- coding: utf-8 -*-
"""舞台 2：split_compare（上下 2 格或 4 格精准分屏同步对比，支撑人生分叉双结局与多格赛跑）"""
import skia
from engine.core import W, H, clamp, lerp, draw_text_centered
from engine.rig import draw_stickman
from engine.props import draw_ground, draw_closing_cage, draw_iron_wall, draw_stairs, draw_goal_sign, draw_streetlamps, draw_boulder
from engine.weather import ParticleWorld


def _eval_kfs(kfs, t):
    if not kfs:
        return 0.0
    if t <= kfs[0][0]:
        return float(kfs[0][1])
    for i in range(len(kfs) - 1):
        t0, v0 = kfs[i]
        t1, v1 = kfs[i + 1]
        if t0 <= t <= t1:
            return lerp(float(v0), float(v1), (t - t0) / max(1e-5, (t1 - t0)))
    return float(kfs[-1][1])


def prepare_split_events(script):
    duration = float(script["duration"])
    weather_spans = []
    for p in script.get("phases", []):
        weather_spans.append((float(p["start"]), float(p["end"]), p.get("weather", "dust")))
    sfx_events = list(script.get("sfx_events", []))
    return {"duration": duration, "weather_spans": weather_spans, "sfx_events": sfx_events}


def render_split_scene(ctx, script, prep, fps):
    duration = prep["duration"]
    total_frames = int(round(duration * fps))
    panels = script["panels"]
    n_panels = len(panels)
    phases = script.get("phases", [])
    pw = ParticleWorld(seed=3030)

    top_margin = 235.0
    bot_margin = 215.0
    avail_h = H - top_margin - bot_margin
    panel_h = avail_h / n_panels

    for f_idx in range(total_frames):
        t = f_idx / fps

        def _build_split_bg(c):
            bg_p = skia.Paint(Color=skia.Color(8, 9, 14, 255))
            c.drawRect(skia.Rect.MakeWH(W, H), bg_p)
            for p_idx, pn in enumerate(panels):
                py0 = top_margin + p_idx * panel_h
                pgy = py0 + panel_h - 95.0
                prect = skia.Rect.MakeXYWH(0.0, py0, float(W), panel_h)
                c.save()
                c.clipRect(prect)
                bt = pn.get("bg_tint", [12, 13, 19])
                c.drawRect(prect, skia.Paint(Color=skia.Color(bt[0], bt[1], bt[2], 255)))
                if pn.get("streetlamp", False):
                    draw_streetlamps(c, pgy, [(840.0, pgy - 340.0, 260.0, 38)])
                draw_ground(c, W, pgy)
                c.restore()

        ctx.clear_cached(("split_bg", len(panels)), _build_split_bg)

        # 当前阶段标题
        cur_title = ""
        for p in phases:
            if float(p["start"]) <= t < float(p["end"]):
                cur_title = p.get("title", "")
                break
        for ov in script.get("title_overrides", []):
            if t >= float(ov["time"]):
                cur_title = ov["text"]

        # 逐格裁切绘制
        for pi, panel in enumerate(panels):
            y0 = top_margin + pi * panel_h
            gy = y0 + panel_h - 95.0
            rect = skia.Rect.MakeXYWH(0.0, y0, float(W), panel_h)

            ctx.canvas.save()
            ctx.canvas.clipRect(rect)

            # 道具绘制
            for pr in panel.get("props", []):
                ptype = pr["type"]
                px = float(pr.get("x", 650.0))
                if ptype == "closing_cage":
                    lock_r = _eval_kfs(pr.get("lock_keyframes", [[0, 0.0]]), t)
                    draw_closing_cage(ctx.canvas, px, gy, width=220.0, height=260.0, lock_ratio=lock_r, warm_lure=(lock_r < 0.45))
                elif ptype == "stairs":
                    draw_stairs(ctx.canvas, px, gy, steps=int(pr.get("steps", 6)), step_w=48.0, step_h=34.0)
                elif ptype == "boulder":
                    bx = _eval_kfs(pr.get("x_keyframes", [[0, px]]), t)
                    draw_boulder(ctx.canvas, bx, gy, radius=56.0)
                elif ptype == "goal_sign":
                    g_from = float(pr.get("show_from", 0.0))
                    if t >= g_from:
                        draw_goal_sign(ctx.canvas, ctx, px, gy - float(pr.get("dy", 0.0)), text=pr.get("text", "SUCCESS"), glow_strength=clamp((t - g_from) / 1.5))

            # 角色坐标与动作
            ax = _eval_kfs(panel.get("x_keyframes", [[0, 260.0]]), t)
            ay = gy - _eval_kfs(panel.get("y_keyframes", [[0, 0.0]]), t)
            act_name = "idle"
            act_phase = t
            for seg in panel.get("actions", []):
                if float(seg[0]) <= t < float(seg[1]):
                    act_name = seg[2]
                    act_phase = (t - float(seg[0])) * float(seg[3] if len(seg) > 3 else 1.4)
                    break

            col = (245, 246, 250)
            glow = None
            red_ratio = 0.0
            if t >= float(panel.get("gray_from", 999.0)):
                col = (105, 110, 122)
            elif t >= float(panel.get("gold_from", 999.0)):
                glow = (255, 212, 115)
            elif t >= float(panel.get("red_from", 999.0)):
                red_ratio = 0.7
                glow = (255, 58, 45)

            draw_stickman(
                ctx.canvas, ax, ay,
                action=act_name, phase=act_phase, scale=float(panel.get("scale", 0.92)),
                facing=int(panel.get("facing", 1)),
                color=col, glow_color=glow, red_ratio=red_ratio
            )

            # 格内天气（例如下格狂风暴雪，上格无雨沉闷）
            wtype = "none"
            for ws in panel.get("weather_spans", []):
                if float(ws[0]) <= t < float(ws[1]):
                    wtype = ws[2]
                    break
            if wtype != "none":
                pw.draw_weather(ctx.canvas, wtype, t, area=(0.0, y0, float(W), panel_h))

            # 格内标签、进度条与对白短句
            draw_text_centered(ctx.canvas, ctx, 190.0, y0 + 54.0, panel["label"], 36,
                               color=panel.get("label_color", "white"), bold=True,
                               glow_color=panel.get("label_color"), glow_sigma=6.0)

            if "progress_keyframes" in panel:
                prog = clamp(_eval_kfs(panel["progress_keyframes"], t))
                bar_x, bar_y, bar_w, bar_h = 560.0, y0 + 44.0, 440.0, 20.0
                bg_b = skia.Paint(AntiAlias=True, Color=skia.Color(35, 38, 48, 255))
                ctx.canvas.drawRoundRect(skia.Rect.MakeXYWH(bar_x, bar_y, bar_w, bar_h), 10, 10, bg_b)
                fill_c = "red" if panel.get("label_color") == "red" else "gold"
                from engine.core import resolve_color
                fg_b = skia.Paint(AntiAlias=True, Color=resolve_color(fill_c, 255))
                ctx.canvas.drawRoundRect(skia.Rect.MakeXYWH(bar_x, bar_y, max(16.0, bar_w * prog), bar_h), 10, 10, fg_b)

            for cap in panel.get("captions", []):
                if float(cap["start"]) <= t < float(cap["end"]):
                    draw_text_centered(ctx.canvas, ctx, W * 0.5, y0 + 132.0, cap["text"], 38,
                                       color=cap.get("color", "white"), bold=True, stroke_width=5.0)
                    break

            ctx.canvas.restore()

            # 格间纯白锐利分割线
            if pi > 0:
                sep = skia.Paint(AntiAlias=True, StrokeWidth=4.0, Style=skia.Paint.kStroke_Style, Color=skia.Color(235, 238, 245, 220))
                ctx.canvas.drawLine(0.0, y0, float(W), y0, sep)

        # 顶部总标题 & 底部钩子金句
        draw_text_centered(ctx.canvas, ctx, W * 0.5, 118.0, cur_title, 76, color="white", bold=True, glow_color="white", glow_sigma=10.0)
        for bs in script.get("bottom_texts", []):
            if float(bs["start"]) <= t < float(bs["end"]):
                draw_text_centered(ctx.canvas, ctx, W * 0.5, H - 108.0, bs["text"], 50,
                                   color=bs.get("color", "gold"), bold=True, glow_color=bs.get("color", "gold"), glow_sigma=10.0)
                break

        yield f_idx, t, ctx
