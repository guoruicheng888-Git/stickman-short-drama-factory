# -*- coding: utf-8 -*-
"""2D 暗黑极简几何道具库：铁壁、巨岩、双门、铁笼、长阶、能量块、路标与路灯"""
import random
import skia
from .core import clamp, draw_radial_glow, draw_text_centered, resolve_color


def draw_streetlamps(canvas, ground_y, lamps=None):
    if lamps is None:
        lamps = [(360.0, ground_y - 540.0, 310.0, 46), (745.0, ground_y - 495.0, 260.0, 32)]
    for lx, ly, rad, strength in lamps:
        draw_radial_glow(canvas, lx, ly, rad, (245, 232, 200), alpha=strength)
        pole = skia.Paint(AntiAlias=True, StrokeWidth=5.0, Style=skia.Paint.kStroke_Style, Color=skia.Color(24, 26, 34, 255))
        canvas.drawLine(float(lx), float(ly), float(lx), float(ground_y), pole)
        bulb = skia.Paint(AntiAlias=True, Color=skia.Color(245, 234, 205, 255))
        canvas.drawOval(skia.Rect.MakeXYWH(lx - 9, ly - 5, 18, 10), bulb)


def draw_ground(canvas, width, ground_y, color=(7, 8, 11)):
    paint = skia.Paint(Color=skia.Color(*color, 255))
    canvas.drawRect(skia.Rect.MakeXYWH(-400, ground_y, width + 1800, 620), paint)
    line = skia.Paint(AntiAlias=True, StrokeWidth=3.0, Style=skia.Paint.kStroke_Style, Color=skia.Color(66, 70, 84, 255))
    canvas.drawLine(-400.0, float(ground_y), float(width + 1400), float(ground_y), line)


def draw_iron_wall(canvas, wall_x, ground_y, damage=0.0, flash=0.0, broken=False,
                   gold_beam=False, red_cracks=False, break_dt=0.0, lane_clip_right=None):
    wall_w = 56.0
    wall_h = 340.0
    top_y = ground_y - wall_h

    if broken:
        rng = random.Random(999)
        for _ in range(28):
            bx = wall_x + rng.uniform(0, wall_w) + rng.uniform(70, 360) * break_dt
            by = top_y + rng.uniform(0, wall_h) - rng.uniform(80, 320) * break_dt + 540.0 * break_dt * break_dt
            sz = rng.uniform(9, 22)
            p = skia.Paint(AntiAlias=True, Color=skia.Color(24, 26, 34, 255))
            canvas.drawRect(skia.Rect.MakeXYWH(bx, by, sz, sz), p)
        return

    if gold_beam:
        # 稳步凿穿铁壁，倾泻暖金光柱（严格限制在本赛道右侧，绝不扫到邻道！）
        fill = skia.Paint(Color=skia.Color(18, 20, 26, 255))
        edge = skia.Paint(Style=skia.Paint.kStroke_Style, StrokeWidth=3.0, Color=skia.Color(82, 88, 102, 255))
        top_rect = skia.Rect.MakeXYWH(wall_x, top_y, wall_w, 72)
        bot_rect = skia.Rect.MakeXYWH(wall_x, ground_y - 44, wall_w, 44)
        canvas.drawRect(top_rect, fill)
        canvas.drawRect(top_rect, edge)
        canvas.drawRect(bot_rect, fill)
        canvas.drawRect(bot_rect, edge)

        max_x = lane_clip_right if lane_clip_right is not None else (wall_x + 150.0)
        beam_end = min(max_x, wall_x + 145.0)
        path = skia.Path()
        path.moveTo(wall_x + 6, top_y + 72)
        path.lineTo(beam_end, top_y + 20)
        path.lineTo(beam_end, ground_y)
        path.lineTo(wall_x + 6, ground_y - 44)
        path.close()
        bp = skia.Paint(
            AntiAlias=True,
            BlendMode=skia.BlendMode.kPlus,
            Shader=skia.GradientShader.MakeLinear(
                points=[(wall_x, top_y + 180), (beam_end, top_y + 180)],
                colors=[skia.Color(255, 210, 110, 175), skia.Color(255, 195, 85, 0)],
            ),
        )
        canvas.drawPath(path, bp)
        core = skia.Paint(AntiAlias=True, Color=skia.Color(255, 232, 168, 230))
        canvas.drawRect(skia.Rect.MakeXYWH(wall_x + 4, top_y + 74, 8, wall_h - 118), core)
        return

    fill = skia.Paint(Color=skia.Color(20, 22, 28, 255))
    if red_cracks:
        ec = (125 + int(130 * flash), 48 + int(60 * flash), 48)
    else:
        ec = (78 + int(145 * flash), 84 + int(125 * flash), 96 + int(110 * flash))
    edge = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=3.0, Color=skia.Color(*ec, 255))
    rect = skia.Rect.MakeXYWH(wall_x, top_y, wall_w, wall_h)
    canvas.drawRect(rect, fill)
    canvas.drawRect(rect, edge)

    if damage > 0.05:
        if not red_cracks:
            depth = clamp(damage) * 44.0
            notch = skia.Paint(Color=skia.Color(8, 9, 12, 255))
            canvas.drawRect(skia.Rect.MakeXYWH(wall_x, top_y + 92, depth, 126), notch)
            if damage > 0.65:
                gp = skia.Paint(AntiAlias=True, StrokeWidth=4.0, Style=skia.Paint.kStroke_Style,
                                Color=skia.Color(245, 195, 92, 255))
                canvas.drawLine(wall_x + depth, top_y + 100, wall_x + depth, top_y + 210, gp)
        else:
            cp = skia.Paint(AntiAlias=True, StrokeWidth=4.5, Style=skia.Paint.kStroke_Style,
                            Color=skia.Color(255, 62, 46, 255))
            path = skia.Path()
            path.moveTo(wall_x, top_y + 146)
            path.lineTo(wall_x + 18, top_y + 132)
            path.lineTo(wall_x + 30, top_y + 162)
            path.lineTo(wall_x + 46, top_y + 148)
            if damage > 0.65:
                path.lineTo(wall_x + 56, top_y + 180)
            canvas.drawPath(path, cp)


def draw_boulder(canvas, cx, gy, radius=68.0, color=(26, 28, 36), edge_color=(96, 102, 118)):
    r = float(radius)
    p = skia.Paint(AntiAlias=True, Color=skia.Color(*color, 255))
    ep = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=3.0, Color=skia.Color(*edge_color, 255))
    canvas.drawCircle(float(cx), float(gy - r), r, p)
    canvas.drawCircle(float(cx), float(gy - r), r, ep)


def draw_closing_cage(canvas, cx, gy, width=210.0, height=270.0, lock_ratio=0.0, warm_lure=True):
    """舒适大门随时间合拢成黑铁牢笼"""
    x0 = cx - width * 0.5
    y0 = gy - height
    rect = skia.Rect.MakeXYWH(x0, y0, width, height)
    if warm_lure and lock_ratio < 0.7:
        a = int(130 * (1.0 - lock_ratio))
        draw_radial_glow(canvas, cx, gy - height * 0.5, width * 0.85, (255, 110, 90), alpha=a)

    bg = skia.Paint(Color=skia.Color(14, 15, 20, 220))
    canvas.drawRect(rect, bg)
    frame_col = (255, 78, 66) if lock_ratio < 0.35 else (95, 100, 114)
    ep = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=5.0, Color=skia.Color(*frame_col, 255))
    canvas.drawRect(rect, ep)

    # 铁栅栏从顶部向下压合
    if lock_ratio > 0.05:
        bar_h = height * clamp(lock_ratio)
        bp = skia.Paint(AntiAlias=True, StrokeWidth=7.0, Style=skia.Paint.kStroke_Style, Color=skia.Color(62, 66, 78, 255))
        for i in range(1, 5):
            bx = x0 + width * (i / 5.0)
            canvas.drawLine(bx, y0, bx, y0 + bar_h, bp)
        # 横锁杆
        if lock_ratio > 0.85:
            canvas.drawLine(x0, y0 + height * 0.5, x0 + width, y0 + height * 0.5, bp)


def draw_stairs(canvas, start_x, base_y, steps=10, step_w=54.0, step_h=44.0):
    path = skia.Path()
    path.moveTo(start_x, base_y)
    cx, cy = float(start_x), float(base_y)
    for _ in range(steps):
        cy -= step_h
        path.lineTo(cx, cy)
        cx += step_w
        path.lineTo(cx, cy)
    path.lineTo(cx + 900.0, cy)
    path.lineTo(cx + 900.0, base_y + 400.0)
    path.lineTo(start_x, base_y + 400.0)
    path.close()
    p = skia.Paint(AntiAlias=True, Color=skia.Color(12, 13, 18, 255))
    canvas.drawPath(path, p)
    ep = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=3.0, Color=skia.Color(54, 58, 70, 255))
    canvas.drawPath(path, ep)
    return (cx, cy)


def draw_energy_cube(canvas, cx, cy, size=24.0, color="white", glow_color="white"):
    hs = size * 0.5
    gp = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kPlus, Color=resolve_color(glow_color, 72))
    canvas.drawRect(skia.Rect.MakeXYWH(cx - hs * 1.6, cy - hs * 1.6, size * 1.6, size * 1.6), gp)
    p = skia.Paint(AntiAlias=True, Color=resolve_color(color, 255))
    canvas.drawRect(skia.Rect.MakeXYWH(cx - hs, cy - hs, size, size), p)


def draw_goal_sign(canvas, ctx, cx, gy, text="SUCCESS", glow_strength=1.0):
    pole = skia.Paint(AntiAlias=True, StrokeWidth=9.0, Style=skia.Paint.kStroke_Style, Color=skia.Color(245, 205, 105, 255))
    canvas.drawLine(cx, gy, cx, gy - 175.0, pole)
    draw_radial_glow(canvas, cx, gy - 175.0, 230.0 * glow_strength, (255, 205, 95), alpha=int(120 * glow_strength))
    draw_text_centered(canvas, ctx, cx, gy - 185.0, text, 54, color="gold", bold=True,
                       glow_color="gold", glow_sigma=14.0)


def draw_block_with_label(canvas, ctx, cx, gy, w, h, text, text_color="red", border_color=(95, 45, 45)):
    rect = skia.Rect.MakeXYWH(cx - w * 0.5, gy - h, w, h)
    fp = skia.Paint(AntiAlias=True, Color=skia.Color(15, 16, 22, 255))
    ep = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=3.5, Color=skia.Color(*border_color, 255))
    canvas.drawRect(rect, fp)
    canvas.drawRect(rect, ep)
    if text:
        sz = max(24, min(46, int(w / max(4, len(text)) * 1.45)))
        draw_text_centered(canvas, ctx, cx, gy - h * 0.5, text, sz, color=text_color, bold=True,
                           glow_color=text_color, glow_sigma=8.0)
