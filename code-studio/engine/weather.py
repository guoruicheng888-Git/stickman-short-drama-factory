# -*- coding: utf-8 -*-
"""天气与动态粒子系统：浮尘、冷雨、倾盆暴雨、暴风雪、火星、2D冲击波环与碎块"""
import math
import random
import skia
from .core import W, H, resolve_color


class ParticleWorld:
    def __init__(self, seed=2026):
        rng = random.Random(seed)
        self._dust = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(18, 46), rng.uniform(1.5, 3.2))
                      for _ in range(42)]
        self._rain = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1450, 2150), rng.uniform(26, 48))
                      for _ in range(130)]
        self._snow = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(240, 560), rng.uniform(2.5, 6.5))
                      for _ in range(160)]
        self.sparks = []      # [x, y, vx, vy, age, max_age, rgb]
        self.shockwaves = []  # [x, y, r, max_r, age, max_age, rgb]

    def emit_sparks(self, x, y, count=12, rgb=(255, 70, 48), speed_range=(150, 580), seed_val=None):
        rng = random.Random(seed_val)
        for _ in range(count):
            ang = rng.uniform(-math.pi * 0.92, math.pi * 0.92)
            spd = rng.uniform(*speed_range)
            self.sparks.append([
                float(x), float(y),
                math.cos(ang) * spd, math.sin(ang) * spd - 120.0,
                0.0, rng.uniform(0.35, 0.85), rgb
            ])

    def emit_shockwave(self, x, y, max_r=170.0, max_age=0.38, rgb=(255, 90, 72)):
        self.shockwaves.append([float(x), float(y), 14.0, float(max_r), 0.0, float(max_age), rgb])

    def step(self, dt):
        next_sparks = []
        for sp in self.sparks:
            sp[4] += dt
            if sp[4] < sp[5]:
                sp[0] += sp[2] * dt
                sp[1] += sp[3] * dt
                sp[3] += 680.0 * dt
                next_sparks.append(sp)
        self.sparks = next_sparks

        next_sw = []
        for sw in self.shockwaves:
            sw[4] += dt
            if sw[4] < sw[5]:
                p = sw[4] / sw[5]
                sw[2] = 14.0 + (sw[3] - 14.0) * (1.0 - (1.0 - p) ** 2)
                next_sw.append(sw)
        self.shockwaves = next_sw

    def draw_particles(self, canvas):
        for sp in self.sparks:
            a = int(255 * (1.0 - sp[4] / sp[5]))
            rgb = sp[6]
            gp = skia.Paint(
                AntiAlias=True,
                BlendMode=skia.BlendMode.kPlus,
                Color=skia.Color(rgb[0], rgb[1], rgb[2], int(a * 0.35)),
            )
            p = skia.Paint(AntiAlias=True, Color=skia.Color(rgb[0], rgb[1], rgb[2], a))
            canvas.drawCircle(sp[0], sp[1], 7.5, gp)
            canvas.drawCircle(sp[0], sp[1], 3.2, p)

        for sw in self.shockwaves:
            a = int(230 * (1.0 - sw[4] / sw[5]))
            rgb = sw[6]
            gp = skia.Paint(
                AntiAlias=True,
                BlendMode=skia.BlendMode.kPlus,
                Style=skia.Paint.kStroke_Style,
                StrokeWidth=9.0,
                Color=skia.Color(rgb[0], rgb[1], rgb[2], int(a * 0.32)),
            )
            p = skia.Paint(
                AntiAlias=True,
                Style=skia.Paint.kStroke_Style,
                StrokeWidth=3.0,
                Color=skia.Color(rgb[0], rgb[1], rgb[2], a),
            )
            canvas.drawCircle(sw[0], sw[1], sw[2], gp)
            canvas.drawCircle(sw[0], sw[1], sw[2], p)

    def draw_weather(self, canvas, weather_type, t, area=(0, 0, W, H)):
        x0, y0, aw, ah = area
        if weather_type == "dust":
            p = skia.Paint(AntiAlias=True, Color=skia.Color(210, 215, 225, 65))
            for dx, dy, spd, sz in self._dust:
                px = x0 + (dx + t * spd * 0.4) % aw
                py = y0 + (dy - t * spd * 0.6) % ah
                canvas.drawCircle(px, py, sz, p)

        elif weather_type in ("rain", "heavy_rain"):
            heavy = (weather_type == "heavy_rain")
            cnt = 125 if heavy else 60
            alpha = 135 if heavy else 90
            p = skia.Paint(
                AntiAlias=True,
                Style=skia.Paint.kStroke_Style,
                StrokeWidth=2.3 if heavy else 1.8,
                Color=skia.Color(175, 192, 218, alpha),
            )
            for i in range(cnt):
                rx, ry, spd, rlen = self._rain[i]
                px = x0 + (rx - t * spd * 0.22) % aw
                py = y0 + (ry + t * spd) % ah
                canvas.drawLine(px, py, px - rlen * 0.22, py + rlen, p)

        elif weather_type == "blizzard":
            p = skia.Paint(AntiAlias=True, Color=skia.Color(232, 238, 248, 195))
            for fx, fy, spd, sz in self._snow:
                px = x0 + (fx - t * spd * 0.58) % aw
                py = y0 + (fy + t * spd) % ah
                canvas.drawCircle(px, py, sz, p)
