# -*- coding: utf-8 -*-
"""V2 多元空间元素、百人宏观矩阵、对话气泡与视觉冲击大字库"""
import math
import random
import skia
from .core import (
    W, H, clamp, lerp, ease_in_out, ease_out_expo, ease_out_back,
    resolve_color, rgb_tuple, draw_smooth_glow, draw_rounded_box,
    draw_text_centered, draw_capsule, draw_circle,
)


def _eval_kfs(kfs, t, default=0.0, mode="smooth"):
    if not kfs:
        return float(default)
    if t <= kfs[0][0]:
        return float(kfs[0][1])
    for i in range(len(kfs) - 1):
        t0, v0 = float(kfs[i][0]), float(kfs[i][1])
        t1, v1 = float(kfs[i + 1][0]), float(kfs[i + 1][1])
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-5, t1 - t0)
            if mode == "expo":
                u = ease_out_expo(u)
            elif mode == "linear":
                u = clamp(u)
            else:
                u = ease_in_out(u)
            return lerp(v0, v1, u)
    return float(kfs[-1][1])


def draw_bg_base(ctx, bg_style, t, beat_pulse=0.0):
    """全部底图走 clear_cached 真渐变缓存(0.4ms/帧)，动态元素仅叠加轻量纯矢量"""
    if bg_style == "spotlight":
        def _build(c):
            bg = skia.Paint(Shader=skia.GradientShader.MakeLinear(
                points=[(0.0, 0.0), (0.0, float(H))],
                colors=[skia.Color(8, 9, 14, 255), skia.Color(18, 20, 28, 255)],
            ))
            c.drawRect(skia.Rect.MakeWH(W, H), bg)
            cone = skia.Path()
            cone.moveTo(W * 0.5 - 40, -60)
            cone.lineTo(W * 0.5 + 40, -60)
            cone.lineTo(W * 0.5 + 430, H * 0.86)
            cone.lineTo(W * 0.5 - 430, H * 0.86)
            cone.close()
            cp = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kPlus, Shader=skia.GradientShader.MakeLinear(
                points=[(W * 0.5, 0.0), (W * 0.5, H * 0.86)],
                colors=[skia.Color(245, 232, 200, 68), skia.Color(245, 232, 200, 0)],
            ))
            c.drawPath(cone, cp)
            gp = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kPlus, Shader=skia.GradientShader.MakeRadial(
                center=(W * 0.5, 90.0), radius=280.0,
                colors=[skia.Color(245, 230, 195, 95), skia.Color(245, 230, 195, 0)],
            ))
            c.drawCircle(W * 0.5, 90.0, 280.0, gp)
        ctx.clear_cached(("v2_bg", "spotlight"), _build)

    elif bg_style == "grid_lab":
        def _build(c):
            bg = skia.Paint(Shader=skia.GradientShader.MakeLinear(
                points=[(0.0, 0.0), (0.0, float(H))],
                colors=[skia.Color(8, 9, 14, 255), skia.Color(18, 20, 28, 255)],
            ))
            c.drawRect(skia.Rect.MakeWH(W, H), bg)
            gp = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.5, Color=skia.Color(42, 48, 62, 70))
            for gx in range(0, W + 1, 90):
                c.drawLine(float(gx), 0.0, float(gx), float(H), gp)
            for gy in range(0, H + 1, 90):
                c.drawLine(0.0, float(gy), float(W), float(gy), gp)
            rg = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kPlus, Shader=skia.GradientShader.MakeRadial(
                center=(W * 0.5, H * 0.45), radius=420.0,
                colors=[skia.Color(130, 155, 210, 38), skia.Color(130, 155, 210, 0)],
            ))
            c.drawCircle(W * 0.5, H * 0.45, 420.0, rg)
        ctx.clear_cached(("v2_bg", "grid_lab"), _build)

    elif bg_style == "dark_night":
        def _build(c):
            bg = skia.Paint(Shader=skia.GradientShader.MakeLinear(
                points=[(0.0, 0.0), (0.0, float(H))],
                colors=[skia.Color(8, 9, 14, 255), skia.Color(18, 20, 28, 255)],
            ))
            c.drawRect(skia.Rect.MakeWH(W, H), bg)
            for cx, cy, rad, a in ((280.0, 760.0, 340.0, 48), (820.0, 810.0, 280.0, 34)):
                rg = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kPlus, Shader=skia.GradientShader.MakeRadial(
                    center=(cx, cy), radius=rad,
                    colors=[skia.Color(245, 232, 200, a), skia.Color(245, 232, 200, 0)],
                ))
                c.drawCircle(cx, cy, rad, rg)
        ctx.clear_cached(("v2_bg", "dark_night"), _build)

    elif bg_style == "alert_red":
        def _build_red(c):
            bg = skia.Paint(Shader=skia.GradientShader.MakeLinear(
                points=[(0.0, 0.0), (0.0, float(H))],
                colors=[skia.Color(30, 7, 11, 255), skia.Color(10, 5, 8, 255)],
            ))
            c.drawRect(skia.Rect.MakeWH(W, H), bg)
        ctx.clear_cached(("v2_bg", "alert_red"), _build_red)
        import numpy as np
        pulse = 0.5 + 0.5 * math.sin(t * 11.0)
        strength = 0.35 + 0.45 * pulse + 0.25 * beat_pulse
        lut = ctx._glow_cache.get("_alert_red_lut")
        if lut is None:
            grad = np.linspace(155.0, 0.0, 920, dtype=np.float32)[:, None]
            lut = np.broadcast_to(grad, (920, W)).copy()
            ctx._glow_cache["_alert_red_lut"] = lut
        add_r = (lut * strength).astype(np.uint8)
        roi = ctx._rgba_buf[:920, :, 0]
        np.add(roi, np.minimum(add_r, 255 - roi), out=roi)

    elif bg_style == "underwater":
        def _build(c):
            bg = skia.Paint(Shader=skia.GradientShader.MakeLinear(
                points=[(0.0, 0.0), (0.0, float(H))],
                colors=[skia.Color(6, 20, 38, 255), skia.Color(4, 10, 22, 255)],
            ))
            c.drawRect(skia.Rect.MakeWH(W, H), bg)
            top_g = skia.Paint(BlendMode=skia.BlendMode.kPlus, Shader=skia.GradientShader.MakeLinear(
                points=[(0.0, 0.0), (0.0, 520.0)],
                colors=[skia.Color(95, 190, 255, 58), skia.Color(40, 110, 180, 0)],
            ))
            c.drawRect(skia.Rect.MakeWH(W, 560.0), top_g)
        ctx.clear_cached(("v2_bg", "underwater"), _build)
        bp = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=2.5, Color=skia.Color(150, 220, 255, 110))
        rng = random.Random(303)
        canvas = ctx.canvas
        for _ in range(36):
            bx = rng.uniform(40, W - 40) + math.sin(t * 2.5 + rng.uniform(0, 6)) * 12.0
            by = (rng.uniform(0, H) - t * rng.uniform(130, 260)) % H
            br = rng.uniform(4.0, 12.0)
            canvas.drawCircle(bx, by, br, bp)

    elif bg_style == "abyss":
        ctx.clear_dark((5, 6, 10), (12, 13, 20))
    else:
        ctx.clear_dark((8, 9, 14), (18, 20, 28))


def draw_element(canvas, ctx, el, t_local, t_global, behind=True):
    """渲染各类空间环境与博弈控件，water_level/foreground 默认在人物之后渲染"""
    etype = el["type"]
    is_front = el.get("layer") == "front" or (etype == "water_level" and el.get("layer") != "back")
    if behind and is_front:
        return
    if (not behind) and (not is_front):
        return

    if t_local < float(el.get("show_from", 0.0)) or t_local >= float(el.get("hide_from", 999.0)):
        return

    if etype == "ground":
        gy = float(el.get("y", 1420.0))
        col = tuple(el.get("color", [7, 8, 12]))
        p = skia.Paint(Color=skia.Color(*col, 255))
        canvas.drawRect(skia.Rect.MakeXYWH(-800.0, gy, W + 2400.0, 1000.0), p)
        edge = skia.Paint(AntiAlias=True, StrokeWidth=3.5, Style=skia.Paint.kStroke_Style, Color=skia.Color(72, 78, 96, 255))
        canvas.drawLine(-800.0, gy, W + 1600.0, gy, edge)

    elif etype == "streetlamps":
        gy = float(el.get("y", 1420.0))
        xs = el.get("xs", [240.0, 860.0])
        for lx in xs:
            lx = float(lx)
            ly = gy - float(el.get("height", 510.0))
            draw_smooth_glow(canvas, ctx, lx, ly, 290.0, (245, 232, 200), alpha=78)
            pole = skia.Paint(AntiAlias=True, StrokeWidth=6.0, Style=skia.Paint.kStroke_Style, Color=skia.Color(26, 28, 36, 255))
            canvas.drawLine(lx, ly, lx, gy, pole)
            bulb = skia.Paint(AntiAlias=True, Color=skia.Color(248, 236, 208, 255))
            canvas.drawOval(skia.Rect.MakeXYWH(lx - 11, ly - 6, 22, 12), bulb)

    elif etype == "cliff":
        # 悬崖平台：支持 edge_x（右侧深渊），或 left_x（左侧深渊）
        gy = float(el.get("y", 1320.0))
        edge_x = float(el.get("edge_x", 640.0))
        side = el.get("abyss_side", "right")
        p = skia.Paint(Color=skia.Color(7, 8, 12, 255))
        ep = skia.Paint(AntiAlias=True, StrokeWidth=4.0, Style=skia.Paint.kStroke_Style, Color=skia.Color(86, 92, 112, 255))
        if side == "right":
            rect = skia.Rect.MakeXYWH(-800.0, gy, edge_x + 800.0, 1200.0)
            canvas.drawRect(rect, p)
            canvas.drawLine(-800.0, gy, edge_x, gy, ep)
            canvas.drawLine(edge_x, gy, edge_x, gy + 1200.0, ep)
        else:
            rect = skia.Rect.MakeXYWH(edge_x, gy, 2000.0, 1200.0)
            canvas.drawRect(rect, p)
            canvas.drawLine(edge_x, gy, edge_x + 2000.0, gy, ep)
            canvas.drawLine(edge_x, gy, edge_x, gy + 1200.0, ep)

    elif etype == "chamber":
        # 垂直密室：左右纯黑墙 + 底部地面 + 顶部带可开启活板门的天花板
        left_x = float(el.get("left_x", 150.0))
        right_x = float(el.get("right_x", 930.0))
        floor_y = float(el.get("floor_y", 1560.0))
        ceil_y = float(el.get("ceil_y", 460.0))
        hatch_open = _eval_kfs(el.get("hatch_keyframes", [[0, 0.0]]), t_local, 0.0, mode="expo")

        wall_p = skia.Paint(Color=skia.Color(6, 7, 10, 255))
        edge_p = skia.Paint(AntiAlias=True, StrokeWidth=4.0, Style=skia.Paint.kStroke_Style, Color=skia.Color(74, 80, 98, 255))
        # 左墙 / 右墙 / 底板
        canvas.drawRect(skia.Rect.MakeXYWH(-500.0, -400.0, left_x + 500.0, H + 1000.0), wall_p)
        canvas.drawRect(skia.Rect.MakeXYWH(right_x, -400.0, 1200.0, H + 1000.0), wall_p)
        canvas.drawRect(skia.Rect.MakeXYWH(-500.0, floor_y, W + 1500.0, 900.0), wall_p)
        canvas.drawLine(left_x, ceil_y, left_x, floor_y, edge_p)
        canvas.drawLine(right_x, ceil_y, right_x, floor_y, edge_p)
        canvas.drawLine(left_x, floor_y, right_x, floor_y, edge_p)

        # 顶部天花板与中央活板逃生门
        hx0, hx1 = (left_x + right_x) * 0.5 - 110.0, (left_x + right_x) * 0.5 + 110.0
        canvas.drawRect(skia.Rect.MakeXYWH(-500.0, -400.0, hx0 + 500.0, ceil_y + 400.0), wall_p)
        canvas.drawRect(skia.Rect.MakeXYWH(hx1, -400.0, 1200.0, ceil_y + 400.0), wall_p)
        canvas.drawLine(left_x, ceil_y, hx0, ceil_y, edge_p)
        canvas.drawLine(hx1, ceil_y, right_x, ceil_y, edge_p)

        # 活板门光柱与扇叶旋转（轻量单层梯形柔光，兼顾质感与速度）
        if hatch_open > 0.04:
            beam = skia.Path()
            beam.moveTo(hx0 + 8, ceil_y)
            beam.lineTo(hx1 - 8, ceil_y)
            beam.lineTo(hx1 + 75.0, floor_y)
            beam.lineTo(hx0 - 75.0, floor_y)
            beam.close()
            canvas.drawPath(beam, skia.Paint(Color=skia.Color(255, 244, 212, int(68 * hatch_open))))
            draw_smooth_glow(canvas, ctx, (hx0 + hx1) * 0.5, ceil_y, 230.0, (255, 240, 205), alpha=int(145 * hatch_open))

        # 门板（根据 hatch_open 上掀打开）
        ang = -hatch_open * 105.0
        canvas.save()
        canvas.translate(hx0, ceil_y)
        canvas.rotate(ang)
        door_col = skia.Color(255, 208, 102, 255) if hatch_open > 0.2 else skia.Color(255, 62, 52, 255)
        dp = skia.Paint(AntiAlias=True, StrokeWidth=10.0, Style=skia.Paint.kStroke_Style, Color=door_col)
        canvas.drawLine(0.0, 0.0, hx1 - hx0, 0.0, dp)
        canvas.restore()

    elif etype == "water_level":
        wy = _eval_kfs(el.get("y_keyframes", [[0, 1500.0]]), t_local, 1500.0, mode="linear")
        left_x = float(el.get("left_x", -400.0))
        right_x = float(el.get("right_x", W + 400.0))
        bottom_y = float(el.get("bottom_y", H + 600.0))
        w_w = right_x - left_x
        w_h = max(0.0, bottom_y - wy)
        if w_h <= 2.0:
            return

        # 极速 14px 波浪顶边 + NumPy 半透明深水体混合（零接缝 + 总耗时 <3ms）
        strip_bot = min(bottom_y, wy + 14.0)
        path = skia.Path()
        path.moveTo(left_x, strip_bot)
        path.lineTo(left_x, wy)
        steps = 22
        for i in range(steps + 1):
            px = left_x + w_w * (i / steps)
            wave = math.sin(px * 0.025 + t_global * 6.5) * 9.0 + math.cos(px * 0.048 - t_global * 4.2) * 5.0
            path.lineTo(px, wy + wave)
        path.lineTo(right_x, strip_bot)
        path.close()
        canvas.drawPath(path, skia.Paint(Color=skia.Color(18, 58, 104, 172)))

        if bottom_y > strip_bot:
            import numpy as np
            ctx.surface.flushAndSubmit()
            mat = canvas.getTotalMatrix()
            p_tl = mat.mapXY(left_x, strip_bot)
            p_br = mat.mapXY(right_x, bottom_y)
            x0_px = max(0, int(round(min(p_tl.fX, p_br.fX))))
            x1_px = min(W, int(round(max(p_tl.fX, p_br.fX))))
            y0_px = max(0, int(round(min(p_tl.fY, p_br.fY))) - 2)
            y1_px = min(H, int(round(max(p_tl.fY, p_br.fY))))
            if x1_px > x0_px and y1_px > y0_px:
                roi = ctx._rgba_buf[y0_px:y1_px, x0_px:x1_px, :3]
                roi[:, :, 0] = (roi[:, :, 0].astype(np.uint16) * 40 // 100).astype(np.uint8)
                roi[:, :, 1] = np.minimum(255, roi[:, :, 1].astype(np.uint16) * 60 // 100 + 34).astype(np.uint8)
                roi[:, :, 2] = np.minimum(255, roi[:, :, 2].astype(np.uint16) * 80 // 100 + 78).astype(np.uint8)

        # 水面高光波纹线
        line_path = skia.Path()
        for i in range(steps + 1):
            px = left_x + w_w * (i / steps)
            wave = math.sin(px * 0.025 + t_global * 6.5) * 9.0 + math.cos(px * 0.048 - t_global * 4.2) * 5.0
            if i == 0:
                line_path.moveTo(px, wy + wave)
            else:
                line_path.lineTo(px, wy + wave)
        lp = skia.Paint(
            AntiAlias=True,
            Style=skia.Paint.kStroke_Style,
            StrokeWidth=5.0,
            Color=skia.Color(135, 215, 255, 225),
        )
        canvas.drawPath(line_path, lp)

    elif etype == "ankle_trap":
        cx = float(el.get("x", 600.0))
        gy = float(el.get("y", 1560.0))
        open_p = _eval_kfs(el.get("open_keyframes", [[0, 0.0]]), t_local, 0.0, mode="expo")
        gap = open_p * 32.0
        jaw_col = (120, 128, 145) if open_p > 0.7 else (255, 58, 48)
        draw_rounded_box(canvas, cx - 36 - gap, gy - 32, 34, 30, 5, (18, 20, 26), jaw_col, 4.0)
        draw_rounded_box(canvas, cx + 2 + gap, gy - 32, 34, 30, 5, (18, 20, 26), jaw_col, 4.0)
        if open_p < 0.7:
            draw_smooth_glow(canvas, ctx, cx, gy - 16, 75.0, (255, 52, 42), alpha=85)

    elif etype == "big_button":
        cx = float(el.get("x", 540.0))
        gy = float(el.get("y", 1320.0))
        scale = float(el.get("scale", 1.0))
        # 检测是否刚被按下
        press_dep = 0.0
        pulse = 0.0
        for pt in el.get("press_times", []):
            dt = t_local - float(pt)
            if 0.0 <= dt < 0.35:
                press_dep = max(press_dep, math.sin(min(1.0, dt / 0.22) * math.pi))
                pulse = max(pulse, 1.0 - dt / 0.35)

        bw, bh = 210.0 * scale, 56.0 * scale
        draw_rounded_box(canvas, cx - bw * 0.5, gy - bh, bw, bh, 12.0 * scale, (22, 24, 32), (96, 102, 122), 4.0)
        cap_h = (42.0 - 24.0 * press_dep) * scale
        cap_w = 136.0 * scale
        draw_smooth_glow(canvas, ctx, cx, gy - bh - cap_h * 0.5, (185.0 + 130.0 * pulse) * scale, (255, 48, 42),
                         alpha=int(120 + 115 * pulse))
        draw_rounded_box(canvas, cx - cap_w * 0.5, gy - bh - cap_h, cap_w, cap_h + 6.0, 14.0 * scale,
                         (245, 46, 40), (255, 130, 115), 3.0)
        label = el.get("label", "$1M")
        if label:
            draw_text_centered(canvas, ctx, cx, gy - bh * 0.5, label, int(28 * scale), color="gold", bold=True)

    elif etype == "crowd_grid":
        # 百人宏观方阵（10x10 等）实时淘汰与爆红
        cx = float(el.get("cx", 540.0))
        cy = float(el.get("cy", 1080.0))
        cols = int(el.get("cols", 10))
        rows = int(el.get("rows", 10))
        sx = float(el.get("spacing_x", 84.0))
        sy = float(el.get("spacing_y", 72.0))
        total_n = cols * rows
        alive_f = _eval_kfs(el.get("alive_keyframes", [[0, total_n]]), t_local, float(total_n), mode="linear")
        alive_cnt = int(round(clamp(alive_f, 0, total_n)))

        rng = random.Random(int(el.get("seed", 888)))
        indices = list(range(total_n))
        rng.shuffle(indices)
        # 排在前面的依次阵亡
        dead_count = total_n - alive_cnt
        dead_set = set(indices[:dead_count])

        # 计算哪些人刚死（用于短暂红爆）
        prev_f = _eval_kfs(el.get("alive_keyframes", [[0, total_n]]), max(0.0, t_local - 0.35), float(total_n), mode="linear")
        prev_dead = total_n - int(round(clamp(prev_f, 0, total_n)))
        just_died = set(indices[prev_dead:dead_count])

        skip_center = bool(el.get("hole_center", True))
        x0 = cx - (cols - 1) * sx * 0.5
        y0 = cy - (rows - 1) * sy * 0.5
        wp = skia.Paint(AntiAlias=True, Color=skia.Color(245, 246, 250, 245))
        body_p = skia.Paint(AntiAlias=True, StrokeWidth=5.0, Style=skia.Paint.kStroke_Style,
                            StrokeCap=skia.Paint.kRound_Cap, Color=skia.Color(245, 246, 250, 235))
        dead_p = skia.Paint(AntiAlias=True, StrokeWidth=2.5, Style=skia.Paint.kStroke_Style, Color=skia.Color(150, 38, 38, 95))

        for idx in range(total_n):
            r = idx // cols
            c = idx % cols
            if skip_center and (rows // 2 - 1 <= r <= rows // 2) and (cols // 2 - 1 <= c <= cols // 2):
                continue
            px = x0 + c * sx
            py = y0 + r * sy
            if idx in just_died:
                draw_smooth_glow(canvas, ctx, px, py, 44.0, (255, 50, 42), alpha=170)
                draw_circle(canvas, px, py, 20.0, (255, 65, 52, 220), stroke=3.5)
            elif idx in dead_set:
                canvas.drawLine(px - 8, py - 8, px + 8, py + 8, dead_p)
                canvas.drawLine(px + 8, py - 8, px - 8, py + 8, dead_p)
            else:
                bob = math.sin(t_global * 4.5 + idx * 0.7) * 2.5
                canvas.drawCircle(px, py - 14.0 + bob, 9.5, wp)
                canvas.drawLine(px, py - 4.0 + bob, px, py + 16.0, body_p)

    elif etype == "bar_chart":
        # 实时数据看板（如 ALIVE vs PRESSES）
        bx = float(el.get("x", 90.0))
        by = float(el.get("y", 420.0))
        bw = float(el.get("w", 900.0))
        bh = float(el.get("h", 145.0))
        draw_rounded_box(canvas, bx, by, bw, bh, 18.0, (12, 14, 20, 225), (70, 76, 94, 255), 3.0)

        bars = el.get("bars", [])
        n_bars = max(1, len(bars))
        row_h = (bh - 28.0) / n_bars
        for bi, b in enumerate(bars):
            val = _eval_kfs(b.get("keyframes", [[0, 0]]), t_local, 0.0, mode="linear")
            max_v = max(1.0, float(b.get("max", 100.0)))
            ratio = clamp(val / max_v)
            col = b.get("color", "white")
            ry = by + 18.0 + bi * row_h
            lbl = str(b.get("label", "STAT"))
            draw_text_centered(canvas, ctx, bx + 115.0, ry + row_h * 0.42, lbl, 30, color="gray", bold=True)
            bar_x0 = bx + 230.0
            bar_max_w = bw - 410.0
            draw_rounded_box(canvas, bar_x0, ry + 10.0, bar_max_w, 26.0, 10.0, (26, 28, 36, 255))
            if ratio > 0.01:
                draw_rounded_box(canvas, bar_x0, ry + 10.0, max(16.0, bar_max_w * ratio), 26.0, 10.0, col)
            draw_text_centered(canvas, ctx, bx + bw - 95.0, ry + row_h * 0.42, f"{int(round(val)):,}", 36, color=col, bold=True)

    elif etype == "cash_pile":
        cx = float(el.get("x", 540.0))
        gy = float(el.get("y", 1320.0))
        cnt = int(round(_eval_kfs(el.get("count_keyframes", [[0, 12]]), t_local, 12.0, mode="linear")))
        rng = random.Random(int(el.get("seed", 515)))
        for i in range(max(0, min(140, cnt))):
            dx = rng.uniform(-340, 340)
            dy = -abs(rng.gauss(0, 18)) - (i // 18) * 9.0
            ang = rng.uniform(-24, 24)
            canvas.save()
            canvas.translate(cx + dx, gy + dy)
            canvas.rotate(ang)
            draw_rounded_box(canvas, -22, -10, 44, 20, 3, (24, 72, 42), (110, 232, 145), 2.0)
            canvas.restore()

    elif etype == "goal_sign":
        cx = float(el.get("x", 540.0))
        gy = float(el.get("y", 1320.0))
        txt = el.get("text", "SUCCESS")
        pole = skia.Paint(AntiAlias=True, StrokeWidth=9.0, Style=skia.Paint.kStroke_Style, Color=skia.Color(245, 205, 105, 255))
        canvas.drawLine(cx, gy, cx, gy - 175.0, pole)
        draw_smooth_glow(canvas, ctx, cx, gy - 175.0, 230.0, (255, 205, 95), alpha=125)
        draw_text_centered(canvas, ctx, cx, gy - 185.0, txt, 52, color="gold", bold=True, glow_color="gold")


def draw_speech_bubble(canvas, ctx, x, y, text, color="white", border_color="white", pop_t=1.0, alpha=255):
    """极简暗黑圆角短句气泡（带弹出弹性缩放 + 左右安全边钳制）"""
    if not text or alpha <= 0 or pop_t <= 0.0:
        return
    sc = ease_out_back(clamp(pop_t / 0.18))
    font = ctx.font(34, bold=True)
    blob = skia.TextBlob(str(text), font)
    b = blob.bounds()
    bw = max(120.0, b.width() + 48.0)
    bh = 62.0

    # 安全边距钳制，绝不裁切到屏幕外
    cx = clamp(float(x), bw * 0.5 + 32.0, W - bw * 0.5 - 32.0)
    cy = float(y)

    canvas.save()
    canvas.translate(cx, cy)
    canvas.scale(sc, sc)
    draw_rounded_box(canvas, -bw * 0.5, -bh, bw, bh, 16.0, (14, 15, 22, int(alpha * 0.94)), resolve_color(border_color, alpha), 3.5)

    # 底部小尖角
    tri = skia.Path()
    tri.moveTo(-12.0, -2.0)
    tri.lineTo(12.0, -2.0)
    tri.lineTo(0.0, 14.0)
    tri.close()
    tp = skia.Paint(AntiAlias=True, Color=resolve_color(border_color, alpha))
    canvas.drawPath(tri, tp)

    tx = -(b.left() + b.right()) * 0.5
    ty = -bh * 0.5 - (b.top() + b.bottom()) * 0.5
    fp = skia.Paint(AntiAlias=True, Color=resolve_color(color, alpha))
    canvas.drawTextBlob(blob, tx, ty, fp)
    canvas.restore()


def draw_overlay_text(canvas, ctx, item, t_local):
    """渲染屏幕空间的冲击大字（Hook砸落 / 红底警报条 / 印章暴击 / 冷峻结局）"""
    st = float(item.get("start", 0.0))
    ed = float(item.get("end", 99.0))
    if not (st <= t_local < ed):
        return

    dt = t_local - st
    fade_in = min(1.0, dt / 0.10)
    fade_out = min(1.0, (ed - t_local) / 0.16)
    alpha = int(255 * fade_in * fade_out)
    if alpha <= 0:
        return

    style = item.get("style", "hook_slam")
    text = str(item.get("text", ""))
    col = item.get("color", "white")
    cx = float(item.get("x", W * 0.5))
    cy = float(item.get("y", 270.0))
    size = int(item.get("size", 78))

    if style == "hook_slam":
        u = clamp(dt / 0.14)
        sc = lerp(1.65, 1.0, ease_out_expo(u))
        canvas.save()
        canvas.translate(cx, cy)
        canvas.scale(sc, sc)
        draw_text_centered(canvas, ctx, 0.0, 0.0, text, size, color=col, bold=True,
                           alpha=alpha, glow_color=col, stroke_width=8.0)
        canvas.restore()

    elif style == "alert_banner":
        u = clamp(dt / 0.12)
        sc = ease_out_back(u)
        bw = float(item.get("w", 940.0))
        bh = float(item.get("h", 108.0))
        bg_col = item.get("bg_color", (215, 32, 32, int(alpha * 0.94)))
        canvas.save()
        canvas.translate(cx, cy)
        canvas.scale(sc, sc)
        draw_rounded_box(canvas, -bw * 0.5, -bh * 0.5, bw, bh, 18.0, bg_col, (255, 195, 185, alpha), 3.5)
        draw_text_centered(canvas, ctx, 0.0, 0.0, text, size, color=col, bold=True, alpha=alpha, stroke_width=4.0)
        canvas.restore()

    elif style == "flash_stamp":
        u = clamp(dt / 0.10)
        sc = lerp(1.4, 1.0, ease_out_expo(u))
        tb = skia.TextBlob(text, ctx.font(size, bold=True))
        bw = max(460.0, tb.bounds().width() + 96.0)
        bh = max(108.0, size * 1.55)
        canvas.save()
        canvas.translate(cx, cy)
        canvas.rotate(float(item.get("angle", -3.0)))
        canvas.scale(sc, sc)
        draw_rounded_box(canvas, -bw * 0.5, -bh * 0.5, bw, bh, 12.0, (12, 12, 18, int(alpha * 0.90)), resolve_color(col, alpha), 5.0)
        draw_text_centered(canvas, ctx, 0.0, 0.0, text, size, color=col, bold=True, alpha=alpha, glow_color=col)
        canvas.restore()

    elif style == "cold_ending":
        fade_slow = min(1.0, dt / 0.45)
        a2 = int(255 * fade_slow * fade_out)
        lines = text.split("\n")
        for li, line in enumerate(lines):
            ly = cy + (li - (len(lines) - 1) * 0.5) * (size * 1.32)
            draw_text_centered(canvas, ctx, cx, ly, line.strip(), size, color=col, bold=True,
                               alpha=a2, glow_color=col, stroke_width=7.0)
    else:
        draw_text_centered(canvas, ctx, cx, cy, text, size, color=col, bold=True,
                           alpha=alpha, glow_color=col, stroke_width=6.0)
