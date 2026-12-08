# -*- coding: utf-8 -*-
"""舞台 3：story_stage（2D 横版动态跟拍 + 推拉微震 + 拉高俯视 + 多角色人性反转与互动回应）"""
import math
import skia
from engine.core import W, H, clamp, ease_in_out, lerp, draw_text_centered
from engine.rig import draw_stickman
from engine.props import (
    draw_ground, draw_streetlamps, draw_stairs, draw_energy_cube,
    draw_goal_sign, draw_block_with_label
)
from engine.weather import ParticleWorld


def _eval_smooth(kfs, t):
    if not kfs:
        return 0.0
    if t <= kfs[0][0]:
        return float(kfs[0][1])
    for i in range(len(kfs) - 1):
        t0, v0 = kfs[i]
        t1, v1 = kfs[i + 1]
        if t0 <= t <= t1:
            u = ease_in_out((t - t0) / max(1e-5, t1 - t0))
            return lerp(float(v0), float(v1), u)
    return float(kfs[-1][1])


def prepare_story_events(script):
    duration = float(script["duration"])
    weather_spans = [(float(w["start"]), float(w["end"]), w.get("type", "dust"))
                     for w in script.get("weather_spans", [])]
    sfx_events = list(script.get("sfx_events", []))
    return {"duration": duration, "weather_spans": weather_spans, "sfx_events": sfx_events}


def render_story_scene(ctx, script, prep, fps):
    duration = prep["duration"]
    total_frames = int(round(duration * fps))
    dt = 1.0 / fps
    ground_y = float(script.get("ground_y", 1400.0))
    pw = ParticleWorld(seed=4040)
    fired_bursts = set()

    cam_x_kfs = script.get("camera", {}).get("x", [[0, 540]])
    cam_y_kfs = script.get("camera", {}).get("y", [[0, 960]])
    cam_z_kfs = script.get("camera", {}).get("zoom", [[0, 1.0]])

    for f_idx in range(total_frames):
        t = f_idx / fps
        ctx.clear_dark()

        cam_x = _eval_smooth(cam_x_kfs, t)
        cam_y = _eval_smooth(cam_y_kfs, t)
        zoom = _eval_smooth(cam_z_kfs, t)

        sx, sy = 0.0, 0.0
        for sh in script.get("shakes", []):
            if sh[0] <= t < sh[1]:
                amp = float(sh[2])
                sx = math.sin(f_idx * 2.1) * amp
                sy = math.cos(f_idx * 2.5) * amp
                break

        for bi, b in enumerate(script.get("bursts", [])):
            if bi not in fired_bursts and t >= float(b["time"]):
                fired_bursts.add(bi)
                pw.emit_sparks(b["x"], b["y"], count=int(b.get("count", 18)), rgb=tuple(b.get("rgb", [255, 72, 56])), seed_val=bi + 101)
                pw.emit_shockwave(b["x"], b["y"], max_r=float(b.get("max_r", 190.0)), rgb=tuple(b.get("rgb", [255, 255, 255])))
        pw.step(dt)

        # 世界坐标变换
        ctx.canvas.save()
        ctx.canvas.translate(W * 0.5 + sx, H * 0.5 + sy)
        ctx.canvas.scale(zoom, zoom)
        ctx.canvas.translate(-cam_x, -cam_y)

        # 路灯与地面（简明快速绘制）
        lamps = [(float(lx), ground_y - 520.0, 220.0, 36) for lx in script.get("lamp_xs", [300, 1200, 2200])]
        draw_streetlamps(ctx.canvas, ground_y, lamps)
        draw_ground(ctx.canvas, 2800.0, ground_y)

        # 场景几何道具
        for pr in script.get("props", []):
            if t < float(pr.get("show_from", 0.0)) or t >= float(pr.get("hide_from", 999.0)):
                continue
            ptype = pr["type"]
            px = float(pr.get("x", 0.0))
            py = float(pr.get("y", ground_y))
            if ptype == "stairs":
                draw_stairs(ctx.canvas, px, py, steps=int(pr.get("steps", 10)),
                            step_w=float(pr.get("step_w", 54.0)), step_h=float(pr.get("step_h", 44.0)))
            elif ptype == "block":
                draw_block_with_label(ctx.canvas, ctx, px, py, float(pr.get("w", 180.0)), float(pr.get("h", 180.0)),
                                      pr.get("text", ""), text_color=pr.get("color", "red"))
            elif ptype == "energy_cube":
                cx_k = pr.get("x_keyframes")
                cy_k = pr.get("y_keyframes")
                ex = _eval_smooth(cx_k, t) if cx_k else px
                ey = _eval_smooth(cy_k, t) if cy_k else py
                draw_energy_cube(ctx.canvas, ex, ey, size=float(pr.get("size", 26.0)),
                                 color=pr.get("color", "white"), glow_color=pr.get("color", "white"))
            elif ptype == "goal_sign":
                draw_goal_sign(ctx.canvas, ctx, px, py, text=pr.get("text", "SUCCESS"), glow_strength=1.1)

        # 角色渲染
        for act in script.get("actors", []):
            if t < float(act.get("show_from", 0.0)) or t >= float(act.get("hide_from", 999.0)):
                continue
            ax = _eval_smooth(act.get("x_keyframes", [[0, 300]]), t)
            ay = _eval_smooth(act.get("y_keyframes", [[0, ground_y]]), t)
            action = "idle"
            phase = t
            for seg in act.get("actions", []):
                if float(seg[0]) <= t < float(seg[1]):
                    action = seg[2]
                    phase = (t - float(seg[0])) * float(seg[3] if len(seg) > 3 else 1.5)
                    break

            col = tuple(act.get("color", [245, 246, 250]))
            glow = None
            red_ratio = 0.0
            if t >= float(act.get("gold_from", 999.0)):
                glow = (255, 212, 115)
            elif t >= float(act.get("red_from", 999.0)):
                red_ratio = 0.65
                glow = (255, 58, 45)

            draw_stickman(
                ctx.canvas, ax, ay,
                action=action, phase=phase,
                scale=float(act.get("scale", 1.0)),
                facing=int(act.get("facing", 1)),
                color=col, glow_color=glow, red_ratio=red_ratio
            )

            # 角色边界光环（用于“立起边界”名场面）
            if t >= float(act.get("shield_from", 999.0)) and t < float(act.get("shield_until", 999.0)):
                for sw_m, a in ((10.0, 75), (4.5, 220)):
                    sp = skia.Paint(
                        AntiAlias=True, BlendMode=skia.BlendMode.kPlus,
                        Style=skia.Paint.kStroke_Style, StrokeWidth=sw_m,
                        Color=skia.Color(255, 212, 115, a),
                    )
                    ctx.canvas.drawCircle(ax, ay - 125.0, 145.0, sp)

        pw.draw_particles(ctx.canvas)

        # 世界内挑衅/回应短句气泡
        for pop in script.get("world_texts", []):
            if float(pop["start"]) <= t < float(pop["end"]):
                draw_text_centered(ctx.canvas, ctx, float(pop["x"]), float(pop["y"]), pop["text"],
                                   int(pop.get("size", 46)), color=pop.get("color", "red"),
                                   bold=True, glow_color=pop.get("color", "red"), glow_sigma=8.0, stroke_width=5.0)

        ctx.canvas.restore()

        # 屏幕空间天气与顶部/底部标题
        wtype = "dust"
        for ws in prep["weather_spans"]:
            if ws[0] <= t < ws[1]:
                wtype = ws[2]
                break
        pw.draw_weather(ctx.canvas, wtype, t)

        for tt in script.get("screen_texts", []):
            if float(tt["start"]) <= t < float(tt["end"]):
                draw_text_centered(ctx.canvas, ctx, W * float(tt.get("nx", 0.5)), H * float(tt.get("ny", 0.14)),
                                   tt["text"], int(tt.get("size", 62)), color=tt.get("color", "white"),
                                   bold=True, glow_color=tt.get("color", "white"), glow_sigma=10.0)

        yield f_idx, t, ctx
