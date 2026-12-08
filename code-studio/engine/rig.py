# -*- coding: utf-8 -*-
"""12 关节点 2.5 头身圆角胶囊骨骼火柴人：支持 26 种流畅动作原语、极简微配件与身份头标"""
import math
import skia
from .core import (
    clamp, ease_in_out, ease_out_expo, lerp,
    draw_capsule, draw_circle, draw_rounded_box, resolve_color,
)


def draw_stickman(canvas, cx, gy, action="idle", phase=0.0, scale=1.0, facing=1,
                  color=(245, 246, 250), glow_color=None, red_ratio=0.0,
                  broken_arm=False, alpha=255, extra=None,
                  accessory=None, badge=None, badge_color="red", ctx=None):
    """
    统一火柴人绘制接口：
    action: idle | stand_tall | walk | run | punch | push_heavy | climb_stairs |
            give_block | kneel_pain | sit_quit | lie_down | point_mock |
            shield_stand | crawl | reach_up | brace_wall |
            kick | fly_back | press_button | push_down | struggle_water |
            cheer | hand_over | turn_away | look_down | pry_lock
    """
    extra = extra or {}
    if accessory is None:
        accessory = extra.get("accessory")
    if badge is None:
        badge = extra.get("badge")
        badge_color = extra.get("badge_color", badge_color)
    spin_deg = float(extra.get("spin", 0.0))

    s = float(scale)
    f = 1.0 if facing >= 0 else -1.0
    lw = 15.0 * s
    hr = 31.0 * s
    cyclic = ("walk", "run", "climb_stairs", "crawl", "push_heavy", "struggle_water", "cheer", "turn_away", "pry_lock")
    t = clamp(phase % 1.0) if action in cyclic else clamp(phase)

    # 默认标准站姿偏移（相对 cx, gy）
    hip = [0.0, -98.0 * s]
    sh = [0.0, -180.0 * s]
    head = [0.0, -218.0 * s]
    lk = [-22.0 * s * f, -48.0 * s]
    lf = [-26.0 * s * f, 0.0]
    rk = [22.0 * s * f, -48.0 * s]
    rf = [26.0 * s * f, 0.0]
    le = [-28.0 * s * f, -140.0 * s]
    lh = [-24.0 * s * f, -104.0 * s]
    re = [28.0 * s * f, -140.0 * s]
    rh = [24.0 * s * f, -104.0 * s]

    if action == "idle":
        bob = math.sin(phase * 2.0 * math.pi) * 3.0 * s
        sh[1] += bob
        head[1] += bob

    elif action == "stand_tall":
        bob = math.sin(phase * 2.0 * math.pi) * 2.0 * s
        sh = [2.0 * s * f, -184.0 * s + bob]
        head = [3.0 * s * f, -223.0 * s + bob]
        le = [-24.0 * s * f, -142.0 * s]
        lh = [-20.0 * s * f, -100.0 * s]
        re = [24.0 * s * f, -142.0 * s]
        rh = [20.0 * s * f, -100.0 * s]

    elif action == "walk":
        ang = t * 2.0 * math.pi
        swing = math.sin(ang)
        bob = abs(math.cos(ang)) * 6.0 * s
        hip = [0.0, -98.0 * s - bob]
        sh = [8.0 * s * f, -180.0 * s - bob]
        head = [10.0 * s * f, -218.0 * s - bob]
        lf = [-swing * 34.0 * s * f, max(0.0, -math.cos(ang)) * -12.0 * s]
        rf = [swing * 34.0 * s * f, max(0.0, math.cos(ang)) * -12.0 * s]
        lk = [(hip[0] + lf[0]) * 0.5 + 8.0 * s * f, -48.0 * s - bob * 0.5]
        rk = [(hip[0] + rf[0]) * 0.5 + 8.0 * s * f, -48.0 * s - bob * 0.5]
        lh = [sh[0] + swing * 28.0 * s * f, sh[1] + 58.0 * s]
        rh = [sh[0] - swing * 28.0 * s * f, sh[1] + 58.0 * s]
        le = [(sh[0] + lh[0]) * 0.5 - 6.0 * s * f, sh[1] + 32.0 * s]
        re = [(sh[0] + rh[0]) * 0.5 - 6.0 * s * f, sh[1] + 32.0 * s]

    elif action == "run":
        ang = t * 2.0 * math.pi
        swing = math.sin(ang)
        bob = abs(math.sin(ang)) * 11.0 * s
        hip = [6.0 * s * f, -94.0 * s - bob]
        sh = [28.0 * s * f, -170.0 * s - bob]
        head = [36.0 * s * f, -206.0 * s - bob]
        lf = [-swing * 56.0 * s * f, max(0.0, -math.cos(ang)) * -24.0 * s]
        rf = [swing * 56.0 * s * f, max(0.0, math.cos(ang)) * -24.0 * s]
        lk = [hip[0] + lf[0] * 0.55 + 16.0 * s * f, -48.0 * s - bob * 0.5]
        rk = [hip[0] + rf[0] * 0.55 + 16.0 * s * f, -48.0 * s - bob * 0.5]
        le = [sh[0] + swing * 32.0 * s * f, sh[1] + 24.0 * s]
        lh = [le[0] + 22.0 * s * f, le[1] - 12.0 * s]
        re = [sh[0] - swing * 32.0 * s * f, sh[1] + 24.0 * s]
        rh = [re[0] + 22.0 * s * f, re[1] - 12.0 * s]

    elif action == "punch":
        # 蓄力后仰 -> 爆发前冲挥拳 -> 顿帧 -> 回弹
        if t < 0.34:
            p = ease_in_out(t / 0.34)
            punch = -0.35 * p
        elif t < 0.56:
            p = ease_out_expo((t - 0.34) / 0.22)
            punch = -0.35 + 1.35 * p
        elif t < 0.69:
            punch = 1.0
        else:
            punch = 1.0 - ease_in_out((t - 0.69) / 0.31)
        reach = float((extra or {}).get("reach", 74.0)) * s
        lean_extra = float((extra or {}).get("lean_extra", 0.0)) * s
        lean = 10.0 * s + lean_extra + 22.0 * s * max(0.0, punch) - 10.0 * s * max(0.0, -punch)
        hip = [(-12.0 * s + lean * 0.35) * f, -95.0 * s]
        sh = [(-6.0 * s + lean) * f, -177.0 * s]
        head = [sh[0] + 6.0 * s * f, sh[1] - 37.0 * s]
        lk = [hip[0] - 26.0 * s * f, -46.0 * s]
        lf = [-46.0 * s * f, 0.0]
        rk = [hip[0] + 26.0 * s * f, -46.0 * s]
        rf = [24.0 * s * f, 0.0]
        if broken_arm:
            le = [sh[0] + (16.0 + 18.0 * max(0.0, punch)) * s * f, sh[1] + 8.0 * s]
            lh = [lerp(sh[0] + 22.0 * s * f, reach * f, clamp(punch)), sh[1] + 2.0 * s]
            re = [sh[0] + 13.0 * s * f, sh[1] + 22.0 * s]
            rh = [sh[0] + 17.0 * s * f, sh[1] + 30.0 * s]
        else:
            re = [lerp(sh[0] - 18.0 * s * f, (sh[0] + reach * f) * 0.5, clamp(punch + 0.3)), sh[1] + 6.0 * s]
            rh = [lerp(sh[0] - 22.0 * s * f, reach * f, clamp(punch)), sh[1] - 2.0 * s]
            le = [sh[0] - (28.0 + 10.0 * max(0.0, punch)) * s * f, sh[1] + 20.0 * s]
            lh = [sh[0] - (8.0 + 18.0 * max(0.0, punch)) * s * f, sh[1] + 38.0 * s]

    elif action == "push_heavy":
        strain = math.sin(t * 2.0 * math.pi) * 4.0 * s
        hip = [-14.0 * s * f, -84.0 * s]
        sh = [28.0 * s * f + strain, -152.0 * s]
        head = [sh[0] + 14.0 * s * f, sh[1] - 34.0 * s]
        lf = [-58.0 * s * f, 0.0]
        lk = [-26.0 * s * f, -42.0 * s]
        rf = [10.0 * s * f, 0.0]
        rk = [24.0 * s * f, -44.0 * s]
        le = [sh[0] + 26.0 * s * f, sh[1] + 8.0 * s]
        lh = [sh[0] + 54.0 * s * f, sh[1] - 2.0 * s]
        re = [sh[0] + 28.0 * s * f, sh[1] + 18.0 * s]
        rh = [sh[0] + 54.0 * s * f, sh[1] + 14.0 * s]

    elif action == "climb_stairs":
        ang = t * 2.0 * math.pi
        step_a = max(0.0, math.sin(ang))
        step_b = max(0.0, -math.sin(ang))
        hip = [0.0, -92.0 * s - step_a * 8.0 * s]
        sh = [24.0 * s * f, -166.0 * s - step_a * 8.0 * s]
        head = [sh[0] + 10.0 * s * f, sh[1] - 35.0 * s]
        lf = [-22.0 * s * f + step_b * 26.0 * s * f, -step_b * 26.0 * s]
        rf = [22.0 * s * f + step_a * 26.0 * s * f, -step_a * 26.0 * s]
        lk = [hip[0] + 14.0 * s * f, -48.0 * s - step_b * 18.0 * s]
        rk = [hip[0] + 22.0 * s * f, -48.0 * s - step_a * 18.0 * s]
        le = [sh[0] + 18.0 * s * f, sh[1] + 22.0 * s]
        lh = [le[0] + 20.0 * s * f, le[1] - 10.0 * s]
        re = [sh[0] - 12.0 * s * f, sh[1] + 26.0 * s]
        rh = [re[0] + 16.0 * s * f, re[1] + 10.0 * s]

    elif action == "give_block":
        ext = ease_in_out(min(1.0, t * 1.4))
        hip = [-4.0 * s * f, -98.0 * s]
        sh = [10.0 * s * f, -178.0 * s]
        head = [14.0 * s * f, -216.0 * s]
        re = [sh[0] + lerp(16.0, 34.0, ext) * s * f, sh[1] + 12.0 * s]
        rh = [sh[0] + lerp(28.0, 68.0, ext) * s * f, sh[1] + 6.0 * s]
        le = [sh[0] + lerp(14.0, 30.0, ext) * s * f, sh[1] + 22.0 * s]
        lh = [sh[0] + lerp(24.0, 64.0, ext) * s * f, sh[1] + 16.0 * s]

    elif action == "kneel_pain":
        trem = math.sin(phase * 36.0) * 3.0 * s
        hip = [-14.0 * s * f + trem, -56.0 * s]
        sh = [12.0 * s * f + trem, -126.0 * s]
        head = [28.0 * s * f + trem, -154.0 * s]
        lk = [8.0 * s * f, -4.0 * s]
        lf = [-42.0 * s * f, 0.0]
        rk = [24.0 * s * f, -22.0 * s]
        rf = [28.0 * s * f, 0.0]
        le = [sh[0] + 18.0 * s * f, -66.0 * s]
        lh = [sh[0] + 26.0 * s * f, -4.0 * s]
        re = [sh[0] + 28.0 * s * f, -66.0 * s]
        rh = [sh[0] + 38.0 * s * f, -4.0 * s]

    elif action == "sit_quit":
        hip = [-14.0 * s * f, -20.0 * s]
        sh = [-18.0 * s * f, -98.0 * s]
        head = [-10.0 * s * f, -134.0 * s]
        lk = [-52.0 * s * f, -8.0 * s]
        lf = [-10.0 * s * f, -6.0 * s]
        rk = [24.0 * s * f, -8.0 * s]
        rf = [-16.0 * s * f, -6.0 * s]
        le = [-38.0 * s * f, -52.0 * s]
        lh = [-18.0 * s * f, -22.0 * s]
        re = [4.0 * s * f, -52.0 * s]
        rh = [-8.0 * s * f, -22.0 * s]

    elif action == "lie_down":
        hip = [-48.0 * s * f, -14.0 * s]
        sh = [20.0 * s * f, -14.0 * s]
        head = [56.0 * s * f, -22.0 * s]
        lk = [-86.0 * s * f, -12.0 * s]
        lf = [-122.0 * s * f, -4.0 * s]
        rk = [-82.0 * s * f, -18.0 * s]
        rf = [-116.0 * s * f, -8.0 * s]
        le = [-4.0 * s * f, -16.0 * s]
        lh = [-32.0 * s * f, -12.0 * s]
        re = [14.0 * s * f, -28.0 * s]
        rh = [-14.0 * s * f, -18.0 * s]

    elif action == "point_mock":
        bob = math.sin(phase * 14.0) * 4.0 * s
        sh = [4.0 * s * f, -180.0 * s + bob]
        head = [6.0 * s * f, -218.0 * s + bob]
        re = [34.0 * s * f, -172.0 * s + bob]
        rh = [68.0 * s * f, -174.0 * s + bob]
        le = [-24.0 * s * f, -136.0 * s]
        lh = [-18.0 * s * f, -104.0 * s]

    elif action == "shield_stand":
        hip = [-6.0 * s * f, -94.0 * s]
        sh = [-4.0 * s * f, -172.0 * s]
        head = [2.0 * s * f, -208.0 * s]
        le = [-18.0 * s * f, -196.0 * s]
        lh = [8.0 * s * f, -212.0 * s]
        re = [24.0 * s * f, -194.0 * s]
        rh = [12.0 * s * f, -212.0 * s]

    elif action == "crawl":
        ang = t * 2.0 * math.pi
        pull = math.sin(ang) * 26.0 * s * f
        hip = [-42.0 * s * f, -38.0 * s]
        sh = [22.0 * s * f, -52.0 * s]
        head = [56.0 * s * f, -66.0 * s]
        lk = [-62.0 * s * f, -12.0 * s]
        lf = [-96.0 * s * f, 0.0]
        rk = [-46.0 * s * f, -20.0 * s]
        rf = [-78.0 * s * f, -2.0 * s]
        le = [sh[0] + 24.0 * s * f + pull * 0.5, -26.0 * s]
        lh = [sh[0] + 48.0 * s * f + pull, -2.0 * s]
        re = [sh[0] + 20.0 * s * f - pull * 0.5, -24.0 * s]
        rh = [sh[0] + 44.0 * s * f - pull, -2.0 * s]

    elif action == "reach_up":
        bob = math.sin(phase * 6.0) * 3.0 * s
        hip = [-8.0 * s * f, -76.0 * s]
        sh = [10.0 * s * f, -152.0 * s + bob]
        head = [18.0 * s * f, -188.0 * s + bob]
        lk = [-26.0 * s * f, -32.0 * s]
        lf = [-44.0 * s * f, 0.0]
        rk = [18.0 * s * f, -30.0 * s]
        rf = [24.0 * s * f, 0.0]
        le = [sh[0] + 20.0 * s * f, sh[1] - 32.0 * s]
        lh = [sh[0] + 34.0 * s * f, sh[1] - 66.0 * s]
        re = [sh[0] + 28.0 * s * f, sh[1] - 30.0 * s]
        rh = [sh[0] + 42.0 * s * f, sh[1] - 62.0 * s]

    elif action == "brace_wall":
        # 靠墙甩手痛甩（左道第 8 拳吃痛反应）
        shake = math.sin(phase * 24.0) * 6.0 * s
        hip = [-10.0 * s * f, -98.0 * s]
        sh = [-14.0 * s * f, -178.0 * s]
        head = [-6.0 * s * f, -213.0 * s]
        re = [8.0 * s * f, -146.0 * s]
        rh = [22.0 * s * f + shake, -132.0 * s]
        le = [-30.0 * s * f, -140.0 * s]
        lh = [-24.0 * s * f, -110.0 * s]

    elif action == "kick":
        # 飞踹踢人：后蓄力 -> 爆发高抬飞踹 -> 顿帧 -> 收腿
        if t < 0.28:
            p = ease_in_out(t / 0.28)
            k = -0.35 * p
        elif t < 0.50:
            p = ease_out_expo((t - 0.28) / 0.22)
            k = -0.35 + 1.35 * p
        elif t < 0.72:
            k = 1.0
        else:
            k = 1.0 - ease_in_out((t - 0.72) / 0.28)
        hip = [-14.0 * s * f * max(0.0, k), -94.0 * s]
        sh = [-34.0 * s * f * max(0.0, k), -174.0 * s]
        head = [sh[0] - 8.0 * s * f * max(0.0, k), sh[1] - 37.0 * s]
        lk = [hip[0] - 12.0 * s * f, -48.0 * s]
        lf = [-18.0 * s * f, 0.0]
        rk = [hip[0] + lerp(16.0, 56.0, max(0.0, k)) * s * f, lerp(-48.0, -98.0, max(0.0, k)) * s]
        rf = [hip[0] + lerp(24.0, 108.0, max(0.0, k)) * s * f, lerp(0.0, -104.0, max(0.0, k)) * s]
        le = [sh[0] - 34.0 * s * f, sh[1] + 24.0 * s]
        lh = [le[0] - 20.0 * s * f, le[1] + 18.0 * s]
        re = [sh[0] + 26.0 * s * f, sh[1] + 18.0 * s]
        rh = [re[0] + 22.0 * s * f, re[1] - 8.0 * s]

    elif action == "fly_back":
        # 被击飞/踹飞凌空后仰挥舞四肢（可配合 spin_deg）
        flail = math.sin(phase * 18.0) * 16.0 * s
        hip = [0.0, -90.0 * s]
        sh = [-36.0 * s * f, -162.0 * s]
        head = [-52.0 * s * f, -196.0 * s]
        lk = [26.0 * s * f, -58.0 * s + flail * 0.5]
        lf = [56.0 * s * f, -38.0 * s + flail]
        rk = [34.0 * s * f, -82.0 * s - flail * 0.5]
        rf = [66.0 * s * f, -66.0 * s - flail]
        le = [sh[0] + 24.0 * s * f, sh[1] - 26.0 * s + flail]
        lh = [le[0] + 28.0 * s * f, le[1] - 24.0 * s + flail]
        re = [sh[0] - 26.0 * s * f, sh[1] - 18.0 * s - flail]
        rh = [re[0] - 24.0 * s * f, re[1] - 26.0 * s - flail]

    elif action == "press_button":
        # 前倾单手高举后猛拍向下按按钮
        if t < 0.30:
            p = ease_in_out(t / 0.30)
            drop = -p  # 高举蓄力
        elif t < 0.55:
            p = ease_out_expo((t - 0.30) / 0.25)
            drop = -1.0 + 2.0 * p  # 猛砸
        elif t < 0.78:
            drop = 1.0
        else:
            drop = 1.0 - ease_in_out((t - 0.78) / 0.22) * 0.4
        hip = [6.0 * s * f, -92.0 * s]
        sh = [28.0 * s * f, -164.0 * s + max(0.0, drop) * 10.0 * s]
        head = [sh[0] + 12.0 * s * f, sh[1] - 35.0 * s]
        lf = [-28.0 * s * f, 0.0]
        rf = [36.0 * s * f, 0.0]
        lk = [-12.0 * s * f, -46.0 * s]
        rk = [24.0 * s * f, -46.0 * s]
        re = [sh[0] + 28.0 * s * f, sh[1] + lerp(-52.0, 26.0, (drop + 1.0) * 0.5) * s]
        rh = [sh[0] + 58.0 * s * f, sh[1] + lerp(-86.0, 52.0, (drop + 1.0) * 0.5) * s]
        le = [sh[0] - 24.0 * s * f, sh[1] + 26.0 * s]
        lh = [le[0] - 10.0 * s * f, le[1] + 28.0 * s]

    elif action == "push_down":
        # 双手向前下方死按，或 push_dir=="up" 时向上奋力托举
        push_dir = extra.get("push_dir", "down")
        strain = math.sin(phase * 26.0) * 4.0 * s
        if push_dir == "up":
            hip = [-6.0 * s * f, -88.0 * s]
            sh = [10.0 * s * f + strain * 0.5, -164.0 * s]
            head = [sh[0] + 4.0 * s * f, sh[1] - 38.0 * s]
            lf, rf = [-34.0 * s * f, 0.0], [32.0 * s * f, 0.0]
            lk, rk = [-18.0 * s * f, -44.0 * s], [20.0 * s * f, -44.0 * s]
            le = [sh[0] - 18.0 * s * f, sh[1] - 38.0 * s + strain]
            lh = [sh[0] - 8.0 * s * f, sh[1] - 78.0 * s + strain]
            re = [sh[0] + 24.0 * s * f, sh[1] - 38.0 * s + strain]
            rh = [sh[0] + 18.0 * s * f, sh[1] - 78.0 * s + strain]
        else:
            hip = [-10.0 * s * f, -92.0 * s]
            sh = [26.0 * s * f + strain, -158.0 * s]
            head = [sh[0] + 16.0 * s * f, sh[1] - 34.0 * s]
            lf, rf = [-40.0 * s * f, 0.0], [24.0 * s * f, 0.0]
            lk, rk = [-20.0 * s * f, -46.0 * s], [18.0 * s * f, -44.0 * s]
            le = [sh[0] + 22.0 * s * f, sh[1] + 28.0 * s]
            lh = [sh[0] + 52.0 * s * f, sh[1] + 56.0 * s + strain]
            re = [sh[0] + 30.0 * s * f, sh[1] + 22.0 * s]
            rh = [sh[0] + 58.0 * s * f, sh[1] + 48.0 * s - strain]

    elif action == "struggle_water":
        # 水中双臂高频乱划挣扎、头部起伏
        ang = t * 2.0 * math.pi
        bob = math.sin(ang * 2.0) * 9.0 * s
        wave = math.sin(ang) * 32.0 * s
        hip = [0.0, -82.0 * s + bob]
        sh = [-6.0 * s * f, -162.0 * s + bob]
        head = [-4.0 * s * f, -200.0 * s + bob]
        lf = [-28.0 * s * f, -10.0 * s + math.cos(ang) * 14.0 * s]
        rf = [26.0 * s * f, -12.0 * s - math.cos(ang) * 14.0 * s]
        lk = [-22.0 * s * f, -44.0 * s]
        rk = [22.0 * s * f, -44.0 * s]
        le = [sh[0] - 28.0 * s * f, sh[1] - 22.0 * s + wave * 0.5]
        lh = [le[0] - 18.0 * s * f, le[1] - 36.0 * s + wave]
        re = [sh[0] + 28.0 * s * f, sh[1] - 22.0 * s - wave * 0.5]
        rh = [re[0] + 18.0 * s * f, re[1] - 36.0 * s - wave]

    elif action == "cheer":
        # 双臂高举欢呼/讨好摇摆
        ang = t * 2.0 * math.pi
        hop = abs(math.sin(ang)) * 14.0 * s
        sway = math.cos(ang) * 8.0 * s
        hip = [sway * 0.4, -98.0 * s - hop]
        sh = [sway, -180.0 * s - hop]
        head = [sway * 1.1, -218.0 * s - hop]
        lf = [-28.0 * s * f, -hop * 0.4]
        rf = [28.0 * s * f, -hop * 0.4]
        lk = [-20.0 * s * f, -48.0 * s - hop * 0.6]
        rk = [20.0 * s * f, -48.0 * s - hop * 0.6]
        le = [sh[0] - 28.0 * s * f, sh[1] - 28.0 * s]
        lh = [sh[0] - 40.0 * s * f, sh[1] - 64.0 * s]
        re = [sh[0] + 28.0 * s * f, sh[1] - 28.0 * s]
        rh = [sh[0] + 40.0 * s * f, sh[1] - 64.0 * s]

    elif action == "hand_over":
        # 稳步单手向前递出物品（钞票/钥匙）
        ext = ease_in_out(min(1.0, t * 1.35))
        hip = [0.0, -98.0 * s]
        sh = [10.0 * s * f, -178.0 * s]
        head = [14.0 * s * f, -216.0 * s]
        re = [sh[0] + lerp(16.0, 40.0, ext) * s * f, sh[1] + 14.0 * s]
        rh = [sh[0] + lerp(28.0, 80.0, ext) * s * f, sh[1] + 2.0 * s]
        le = [sh[0] - 24.0 * s * f, sh[1] + 34.0 * s]
        lh = [sh[0] - 18.0 * s * f, sh[1] + 68.0 * s]

    elif action == "turn_away":
        # 冷漠耸肩低头插兜走开
        ang = t * 2.0 * math.pi
        swing = math.sin(ang)
        bob = abs(math.cos(ang)) * 5.0 * s
        hip = [0.0, -96.0 * s - bob]
        sh = [4.0 * s * f, -174.0 * s - bob]
        head = [10.0 * s * f, -210.0 * s - bob]
        lf = [-swing * 30.0 * s * f, max(0.0, -math.cos(ang)) * -10.0 * s]
        rf = [swing * 30.0 * s * f, max(0.0, math.cos(ang)) * -10.0 * s]
        lk = [(hip[0] + lf[0]) * 0.5 + 6.0 * s * f, -48.0 * s]
        rk = [(hip[0] + rf[0]) * 0.5 + 6.0 * s * f, -48.0 * s]
        le = [sh[0] - 18.0 * s * f, sh[1] + 36.0 * s]
        lh = [hip[0] - 8.0 * s * f, hip[1] + 6.0 * s]
        re = [sh[0] + 14.0 * s * f, sh[1] + 36.0 * s]
        rh = [hip[0] + 8.0 * s * f, hip[1] + 6.0 * s]

    elif action == "look_down":
        # 高处叉腰/背手低头俯视下方
        bob = math.sin(phase * 3.0) * 2.0 * s
        hip = [-2.0 * s * f, -98.0 * s]
        sh = [10.0 * s * f, -176.0 * s + bob]
        head = [22.0 * s * f, -209.0 * s + bob]
        le = [sh[0] - 26.0 * s * f, sh[1] + 28.0 * s]
        lh = [hip[0] - 14.0 * s * f, hip[1] - 4.0 * s]
        re = [sh[0] - 18.0 * s * f, sh[1] + 34.0 * s]
        rh = [hip[0] - 10.0 * s * f, hip[1] - 2.0 * s]

    elif action == "pry_lock":
        # 弯腰双手紧握下方用力撬锁发颤
        trem = math.sin(phase * 32.0) * 5.0 * s
        pull = math.sin(t * 2.0 * math.pi) * 8.0 * s
        hip = [-16.0 * s * f, -74.0 * s]
        sh = [20.0 * s * f + trem, -134.0 * s + pull * 0.4]
        head = [38.0 * s * f + trem, -164.0 * s + pull * 0.4]
        lf = [-34.0 * s * f, 0.0]
        rf = [26.0 * s * f, 0.0]
        lk = [-10.0 * s * f, -38.0 * s]
        rk = [24.0 * s * f, -38.0 * s]
        le = [sh[0] + 18.0 * s * f, sh[1] + 42.0 * s]
        lh = [sh[0] + 32.0 * s * f + trem, -22.0 * s]
        re = [sh[0] + 26.0 * s * f, sh[1] + 42.0 * s]
        rh = [sh[0] + 38.0 * s * f + trem, -18.0 * s]

    if abs(spin_deg) > 0.01:
        canvas.save()
        canvas.translate(float(cx), float(gy - 110.0 * s))
        canvas.rotate(spin_deg)
        canvas.translate(-float(cx), -float(gy - 110.0 * s))

    def pt(v):
        return (cx + v[0], gy + v[1])

    base_col = (int(color[0]), int(color[1]), int(color[2]), int(alpha))
    leg_col = base_col
    if red_ratio > 0.35 and action in ("kneel_pain", "crawl", "reach_up"):
        leg_col = (255, 62, 52, int(alpha))

    arm_col = (255, 65, 55, int(alpha)) if red_ratio > 0.25 else base_col

    # 绘制双腿与躯干
    draw_capsule(canvas, pt(hip), pt(lk), lw, leg_col, glow_color=glow_color if red_ratio > 0.5 else None, glow_sigma=9.0 * s)
    draw_capsule(canvas, pt(lk), pt(lf), lw, leg_col, glow_color=glow_color if red_ratio > 0.5 else None, glow_sigma=9.0 * s)
    draw_capsule(canvas, pt(hip), pt(rk), lw, leg_col, glow_color=glow_color if red_ratio > 0.5 else None, glow_sigma=9.0 * s)
    draw_capsule(canvas, pt(rk), pt(rf), lw, leg_col, glow_color=glow_color if red_ratio > 0.5 else None, glow_sigma=9.0 * s)
    draw_capsule(canvas, pt(hip), pt(sh), lw, base_col, glow_color=glow_color, glow_sigma=10.0 * s)

    # 左臂
    draw_capsule(canvas, pt(sh), pt(le), lw, arm_col if (broken_arm or red_ratio > 0.4) else base_col,
                 glow_color=glow_color if (broken_arm or red_ratio > 0.4) else None, glow_sigma=9.0 * s)
    draw_capsule(canvas, pt(le), pt(lh), lw, arm_col if (broken_arm or red_ratio > 0.4) else base_col,
                 glow_color=glow_color if (broken_arm or red_ratio > 0.4) else None, glow_sigma=9.0 * s)

    # 右臂（支持断臂残端红光）
    if broken_arm and action == "punch":
        draw_capsule(canvas, pt(sh), pt(rh), lw, (255, 55, 45, int(alpha)),
                     glow_color=(255, 45, 35), glow_sigma=11.0 * s)
    elif not broken_arm:
        draw_capsule(canvas, pt(sh), pt(re), lw, arm_col, glow_color=glow_color if red_ratio > 0.25 else None, glow_sigma=9.0 * s)
        draw_capsule(canvas, pt(re), pt(rh), lw, arm_col, glow_color=glow_color if red_ratio > 0.25 else None, glow_sigma=9.0 * s)
    else:
        draw_capsule(canvas, pt(sh), (pt(sh)[0] + 15.0 * s * f, pt(sh)[1] + 24.0 * s), lw,
                     (255, 55, 45, int(alpha)), glow_color=(255, 45, 35), glow_sigma=11.0 * s)

    # 纯圆无面大圆头
    hp = pt(head)
    draw_circle(canvas, hp[0], hp[1], hr, base_col, glow_color=glow_color, glow_sigma=11.0 * s)

    # 极简微配件（严格保持纯圆无面，仅加身份或道具符号）
    if accessory == "crown":
        cy_c = hp[1] - hr - 4.0 * s
        cw = 28.0 * s
        ch = 22.0 * s
        path = skia.Path()
        path.moveTo(hp[0] - cw * 0.5, cy_c)
        path.lineTo(hp[0] - cw * 0.55, cy_c - ch * 0.85)
        path.lineTo(hp[0] - cw * 0.2, cy_c - ch * 0.4)
        path.lineTo(hp[0], cy_c - ch * 1.1)
        path.lineTo(hp[0] + cw * 0.2, cy_c - ch * 0.4)
        path.lineTo(hp[0] + cw * 0.55, cy_c - ch * 0.85)
        path.lineTo(hp[0] + cw * 0.5, cy_c)
        path.close()
        cg = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kPlus, Color=skia.Color(255, 208, 102, int(alpha * 0.35)))
        cp = skia.Paint(AntiAlias=True, Color=skia.Color(255, 212, 106, int(alpha)))
        canvas.drawPath(path, cg)
        canvas.drawPath(path, cp)

    elif accessory == "tie":
        sp_pt = pt(sh)
        path = skia.Path()
        path.moveTo(sp_pt[0], sp_pt[1] + 6.0 * s)
        path.lineTo(sp_pt[0] - 6.0 * s, sp_pt[1] + 34.0 * s)
        path.lineTo(sp_pt[0], sp_pt[1] + 46.0 * s)
        path.lineTo(sp_pt[0] + 6.0 * s, sp_pt[1] + 34.0 * s)
        path.close()
        tp = skia.Paint(AntiAlias=True, Color=skia.Color(255, 55, 48, int(alpha)))
        canvas.drawPath(path, tp)

    elif accessory == "key":
        hand_p = pt(rh)
        kx = hand_p[0] + 10.0 * s * f
        ky = hand_p[1] - 4.0 * s
        draw_circle(canvas, kx, ky, 9.0 * s, (255, 214, 108, alpha), glow_color=(255, 205, 95), stroke=3.5 * s)
        draw_capsule(canvas, (kx + 9.0 * s * f, ky), (kx + 32.0 * s * f, ky), 4.0 * s, (255, 214, 108, alpha), glow_color=(255, 205, 95))
        draw_capsule(canvas, (kx + 24.0 * s * f, ky), (kx + 24.0 * s * f, ky + 9.0 * s), 3.5 * s, (255, 214, 108, alpha))
        draw_capsule(canvas, (kx + 31.0 * s * f, ky), (kx + 31.0 * s * f, ky + 9.0 * s), 3.5 * s, (255, 214, 108, alpha))

    elif accessory == "bill":
        hand_p = pt(rh)
        bx = hand_p[0] + 18.0 * s * f - 18.0 * s
        by = hand_p[1] - 14.0 * s
        draw_rounded_box(canvas, bx, by, 36.0 * s, 20.0 * s, 4.0 * s, (28, 86, 48, alpha), (120, 240, 155, alpha), 2.5 * s)

    elif accessory == "knife_back":
        sp_pt = pt(sh)
        bx = sp_pt[0] - 18.0 * s * f
        by = sp_pt[1] + 22.0 * s
        draw_capsule(canvas, (bx, by), (bx - 24.0 * s * f, by + 16.0 * s), 5.0 * s, (255, 52, 46, alpha), glow_color=(255, 40, 35))

    elif accessory == "halo":
        ring = skia.Paint(
            AntiAlias=True,
            Style=skia.Paint.kStroke_Style,
            StrokeWidth=4.5 * s,
            Color=skia.Color(245, 248, 255, int(alpha * 0.9)),
        )
        canvas.drawOval(skia.Rect.MakeXYWH(hp[0] - 24.0 * s, hp[1] - hr - 22.0 * s, 48.0 * s, 12.0 * s), ring)

    if abs(spin_deg) > 0.01:
        canvas.restore()

    # 头顶身份/金额数字短标（跟随人物平移但不跟旋转）
    if badge:
        tf = ctx.font(max(22, int(27 * s)), bold=True) if ctx is not None else skia.Font(skia.Typeface(), float(max(22, int(27 * s))))
        blob = skia.TextBlob(str(badge), tf)
        b_rect = blob.bounds()
        bw = b_rect.width() + 26.0 * s
        bh = 36.0 * s
        bx = hp[0] - bw * 0.5
        by = hp[1] - hr - (46.0 if accessory in ("crown", "halo") else 18.0) * s - bh
        draw_rounded_box(canvas, bx, by, bw, bh, 10.0 * s, (12, 13, 18, int(alpha * 0.88)), resolve_color(badge_color, alpha), 2.5 * s)
        tx = hp[0] - (b_rect.left() + b_rect.right()) * 0.5
        ty = by + bh * 0.5 - (b_rect.top() + b_rect.bottom()) * 0.5
        tp = skia.Paint(AntiAlias=True, Color=resolve_color(badge_color, alpha))
        canvas.drawTextBlob(blob, tx, ty, tp)
