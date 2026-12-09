# -*- coding: utf-8 -*-
"""44.1kHz 真立体声多风格 BGM & 电影级 SFX 音频合成引擎 (v2.0)
支持：
1) 8 大差异化立体声内置 BGM 风格（带立体声声场扩展 + 大厅混响 + 反吸气 Drop + 可选 seed 变奏）：
   phonk / satire / tension / sad_piano / cyber_glitch / epic_braam / dark_trap / horror_drone
2) 32 种电影级分层立体声 SFX（自带微随机音高漂移与声像定位，彻底告别单调机械感）
3) assets/bgm/ 本地免版权 MP3/WAV 智能按 style 匹配或轮换混音（无缝兼容 PC 网页端 YouTube Studio）
"""
import hashlib
import math
import subprocess
import wave
from pathlib import Path
import numpy as np
from .composer import compose_dynamic_score, deterministic_seed_from_key

SR = 44100

VALID_BGM_STYLES = (
    "auto",
    "random",
    "procedural",
    "phonk",
    "satire",
    "tension",
    "sad_piano",
    "cyber_glitch",
    "epic_braam",
    "dark_trap",
    "horror_drone",
)

VALID_SFX_KINDS = (
    # 冲击重击
    "punch", "hit", "kick", "boom", "slam", "vine_boom", "braaam", "impact_metal",
    # 转场与蓄势
    "whoosh", "riser", "reverse_swell", "glitch", "record_scratch",
    # 破坏与危险
    "crack", "shatter", "break", "glass_break", "alarm", "zap", "tinnitus",
    # 博弈金钱与交互
    "button_click", "cash", "coin_shower", "countdown", "msg_ping", "shutter", "ding",
    # 剧情情绪与环境
    "pop", "heartbeat", "splash", "unlock", "cage_lock", "door_shut",
    "blade_draw", "church_bell", "footstep",
)


def _midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def _stereoize(mono, delay_ms=11.0, width=0.38):
    """通过微延迟+高频反相扩展立体声声场（返回 shape=(N, 2) float32）"""
    n = len(mono)
    d = max(1, int(SR * delay_ms / 1000.0))
    left = mono.copy()
    right = np.zeros_like(mono)
    if d < n:
        right[d:] = mono[:-d]
    # 添加微弱交叉差值营造环绕感
    diff = (left - right) * (width * 0.35)
    out = np.empty((n, 2), dtype=np.float32)
    out[:, 0] = left + diff
    out[:, 1] = right - diff
    return out


def _add_reverb(stereo, taps=((0.043, 0.24), (0.089, 0.16), (0.157, 0.10))):
    """3 抽头极速大厅混响（全 NumPy 切片加法，耗时 <25ms）"""
    n = stereo.shape[0]
    wet = np.zeros_like(stereo)
    for sec, gain in taps:
        d = int(SR * sec)
        if 0 < d < n:
            wet[d:, 0] += stereo[:-d, 1] * gain
            wet[d:, 1] += stereo[:-d, 0] * gain
    return stereo + wet


def _add_pan(buf_st, idx, mono_wave, pan=0.0):
    """按等功率声像将单声道采样叠加进立体声缓冲"""
    ds = len(mono_wave)
    if ds == 0 or idx >= buf_st.shape[0]:
        return
    if idx < 0:
        mono_wave = mono_wave[-idx:]
        idx = 0
        ds = len(mono_wave)
    end = min(buf_st.shape[0], idx + ds)
    seg = mono_wave[:end - idx]
    p = max(-1.0, min(1.0, float(pan)))
    ang = (p + 1.0) * (math.pi * 0.25)
    buf_st[idx:end, 0] += seg * math.cos(ang)
    buf_st[idx:end, 1] += seg * math.sin(ang)


def _pan_stereo_pair(buf_st, idx, st_wave, gain=1.0):
    ds = st_wave.shape[0]
    if ds == 0 or idx >= buf_st.shape[0]:
        return
    end = min(buf_st.shape[0], idx + ds)
    buf_st[idx:end] += st_wave[:end - idx] * gain


def _synth_cowbell(lt, freq):
    """Phonk 经典 FM 双频失谐金属牛铃"""
    w = (
        np.sin(2.0 * math.pi * freq * lt) * 0.65
        + np.sin(2.0 * math.pi * (freq * 1.483) * lt) * 0.45
    )
    return np.tanh(w * 2.2) * np.exp(-lt * 13.5)


def _synth_piano_note(lt, freq):
    """含泛音列与锤击瞬态的暗黑钢琴音色"""
    env1 = np.exp(-lt * 2.2)
    env2 = np.exp(-lt * 4.5)
    env3 = np.exp(-lt * 8.5)
    att = np.minimum(1.0, lt / 0.008)
    w = (
        np.sin(2.0 * math.pi * freq * lt) * 0.62 * env1
        + np.sin(2.0 * math.pi * (freq * 2.0) * lt) * 0.28 * env2
        + np.sin(2.0 * math.pi * (freq * 3.0) * lt) * 0.14 * env3
        + np.sin(2.0 * math.pi * (freq * 4.01) * lt) * 0.06 * env3
    )
    return w * att


def _synth_pizz(lt, freq):
    """短促弹性拨弦"""
    att = np.minimum(1.0, lt / 0.004)
    f_slide = freq * (1.0 + 0.03 * np.exp(-lt * 35.0))
    w = np.sin(2.0 * math.pi * f_slide * lt) + 0.4 * np.sin(4.0 * math.pi * f_slide * lt) * np.exp(-lt * 18.0)
    return w * att * np.exp(-lt * 11.0)


def _synth_arp_note(lt, freq, bright=1.0):
    """滤波锯齿电子琶音"""
    ph = (freq * lt) % 1.0
    saw = (2.0 * ph - 1.0) * 0.6 + np.sin(2.0 * math.pi * freq * lt) * 0.4
    env = np.minimum(1.0, lt / 0.006) * np.exp(-lt * (7.5 / max(0.4, bright)))
    return np.tanh(saw * (1.1 + 0.5 * bright)) * env


def _synth_braam(lt, freq):
    """好莱坞预告片巨型失谐低音铜管 Braaam"""
    att = np.minimum(1.0, lt / 0.08)
    dec = np.exp(-lt * 1.15)
    s = np.zeros_like(lt)
    for detune, amp in ((0.992, 0.35), (1.0, 0.50), (1.008, 0.35), (2.002, 0.25), (0.5, 0.45)):
        ph = (freq * detune * lt) % 1.0
        s += (2.0 * ph - 1.0) * amp
    return np.tanh(s * 1.4) * att * dec


def _add_pre_drop_swell(st, drop_time, noise):
    """在 Drop 前 0.45s 自动加入反吸气扫频蓄势"""
    if drop_time <= 0.6 or drop_time * SR >= st.shape[0]:
        return
    sw_len = int(0.45 * SR)
    i1 = int(drop_time * SR)
    i0 = max(0, i1 - sw_len)
    k = i1 - i0
    if k <= 10:
        return
    lt = np.arange(k, dtype=np.float32) / SR
    prog = lt / (k / SR)
    sw = np.convolve(noise[i0:i1], np.array([1.0, -0.65], dtype=np.float32), mode="same")
    sw = sw * (prog ** 2.2) * 0.22
    st[i0:i1, 0] += sw * 0.85
    st[i0:i1, 1] += sw * 1.15


def _finalize_bgm(st, duration):
    n = st.shape[0]
    fade = min(n, int(0.9 * SR))
    if fade > 0:
        st[n - fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    return np.tanh(st * 0.92).astype(np.float32)


def synthesize_dark_phonk_bgm(duration, drop_time=11.4, bpm=114.0, seed=777):
    """1) phonk: 808 Cowbell 金属主旋律 + 饱和 808 Sub 滑音 + 三连音 Hi-Hat + 暗黑 Pad"""
    n = int(SR * duration)
    ts = np.arange(n, dtype=np.float32) / SR
    st_buf = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n).astype(np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0
    bass_notes = [38, 38, 34, 34, 31, 31, 33, 33]  # D2 -> Bb1 -> G1 -> A1
    cowbell_riff = [62, 65, 62, 67, 65, 62, 69, 65] if seed % 2 == 1 else [62, 64, 65, 69, 65, 64, 62, 57]

    # Pad 铺底
    pad_mono = np.zeros(n, dtype=np.float32)
    chord_len = beat_sec * 4.0
    for bar_idx in range(int(duration / chord_len) + 1):
        t0 = bar_idx * chord_len
        t1 = min(duration, t0 + chord_len)
        i0, i1 = int(t0 * SR), int(t1 * SR)
        if i1 <= i0:
            continue
        root = bass_notes[(bar_idx * 2) % len(bass_notes)] + 12
        lt = ts[i0:i1] - t0
        w = np.sin(2.0 * math.pi * _midi_to_hz(root) * lt) * 0.55 + np.sin(2.0 * math.pi * _midi_to_hz(root + 7) * lt) * 0.30
        env = np.minimum(1.0, lt / 0.15) * np.minimum(1.0, (t1 - ts[i0:i1]) / 0.15)
        pad_mono[i0:i1] += w * env * 0.11
    st_buf += _stereoize(pad_mono, delay_ms=14.0, width=0.5)

    total_steps = int(duration / step_sec)
    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        in_drop = (t_st >= drop_time)
        if drop_time - 0.55 <= t_st < drop_time:
            continue
        bs = st % 8

        # 808 Cowbell 主旋律 Riff（Drop 后全场起飞，Drop 前半音量预告）
        if bs in (0, 2, 3, 5, 6):
            c_len = min(int(0.24 * SR), n - idx)
            lt = np.arange(c_len, dtype=np.float32) / SR
            cb = _synth_cowbell(lt, _midi_to_hz(cowbell_riff[bs]))
            _add_pan(st_buf, idx, cb * (0.20 if in_drop else 0.08), pan=0.25 if bs % 2 == 0 else -0.25)

        if bs in (0, 3, 4) or (in_drop and bs == 6):
            k_len = min(int(0.28 * SR), n - idx)
            lt = np.arange(k_len, dtype=np.float32) / SR
            kick = np.sin(2.0 * math.pi * (142.0 * np.exp(-lt * 24.0) + 42.0) * lt) * np.exp(-lt * 10.5)
            _add_pan(st_buf, idx, np.tanh(kick * 1.6) * (0.42 if in_drop else 0.25), pan=0.0)

        if in_drop and bs in (2, 6):
            s_len = min(int(0.16 * SR), n - idx)
            lt = np.arange(s_len, dtype=np.float32) / SR
            sn = (noise[idx:idx + s_len] * 0.72 + np.sin(2.0 * math.pi * 190.0 * lt) * 0.3) * np.exp(-lt * 22.0)
            _add_pan(st_buf, idx, sn * 0.24, pan=-0.12)

        # Trap Roll Hi-Hat
        roll_cnt = 2 if (in_drop and bs == 7) else 1
        for rk in range(roll_cnt):
            r_idx = idx + int(rk * step_sec * 0.5 * SR)
            if r_idx >= n:
                break
            h_len = min(int(0.045 * SR), n - r_idx)
            lt = np.arange(h_len, dtype=np.float32) / SR
            hh = np.convolve(noise[r_idx:r_idx + h_len], np.array([1.0, -0.92], dtype=np.float32), mode="same") * np.exp(-lt * 75.0)
            _add_pan(st_buf, r_idx, hh * (0.09 if in_drop else 0.035), pan=0.35 if bs % 2 else -0.35)

        if in_drop and bs in (0, 3, 4):
            b_len = min(int(step_sec * 1.8 * SR), n - idx)
            lt = np.arange(b_len, dtype=np.float32) / SR
            note = bass_notes[(st // 8) % len(bass_notes)]
            sub = np.sin(2.0 * math.pi * _midi_to_hz(note) * lt) * np.exp(-lt * 3.4)
            _add_pan(st_buf, idx, np.tanh(sub * 1.45) * 0.34, pan=0.0)

    _add_pre_drop_swell(st_buf, drop_time, noise)
    return _finalize_bgm(_add_reverb(st_buf), duration)


def synthesize_satire_bgm(duration, drop_time=8.0, bpm=124.0, seed=1204):
    """2) satire: Pizzicato 俏皮拨弦低音 + 反拍清脆响指/木鱼 + Marimba 嘲讽点缀"""
    n = int(SR * duration)
    st_buf = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n).astype(np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0
    bass_notes = [40, 40, 43, 42, 35, 35, 43, 42]
    marimba_riff = [64, 67, 71, 67, 66, 64, 63, 64]
    total_steps = int(duration / step_sec)

    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        in_drop = (t_st >= drop_time)
        bs = st % 8

        # Pizzicato 弹性拨弦低音
        if bs in (0, 2, 3, 5, 7):
            b_len = min(int(0.24 * SR), n - idx)
            lt = np.arange(b_len, dtype=np.float32) / SR
            f0 = _midi_to_hz(bass_notes[(st // 2) % len(bass_notes)] + 12)
            pz = _synth_pizz(lt, f0)
            _add_pan(st_buf, idx, pz * (0.28 if in_drop else 0.20), pan=-0.18 if bs % 2 else 0.18)

        # Marimba 俏皮跳音主奏（高潮打脸翻身段加入）
        if bs in (1, 3, 4, 6) and (in_drop or bs in (1, 4)):
            m_len = min(int(0.16 * SR), n - idx)
            lt = np.arange(m_len, dtype=np.float32) / SR
            fm = _midi_to_hz(marimba_riff[bs])
            mar = np.sin(2.0 * math.pi * fm * lt) * np.exp(-lt * 16.0)
            _add_pan(st_buf, idx, mar * (0.19 if in_drop else 0.09), pan=0.45 if bs % 2 else -0.45)

        if bs in (0, 4) or (in_drop and bs in (2, 6)):
            k_len = min(int(0.18 * SR), n - idx)
            lt = np.arange(k_len, dtype=np.float32) / SR
            kick = np.sin(2.0 * math.pi * (150.0 * np.exp(-lt * 26.0) + 46.0) * lt) * np.exp(-lt * 13.0)
            _add_pan(st_buf, idx, np.tanh(kick * 1.4) * (0.36 if in_drop else 0.24), pan=0.0)

        # 清脆反拍 Snap + 木鱼
        if bs in (2, 6):
            s_len = min(int(0.10 * SR), n - idx)
            lt = np.arange(s_len, dtype=np.float32) / SR
            snap = (noise[idx:idx + s_len] * 0.55 + np.sin(2.0 * math.pi * 1240.0 * lt) * 0.45) * np.exp(-lt * 34.0)
            _add_pan(st_buf, idx, snap * (0.28 if in_drop else 0.18), pan=0.22)

        h_len = min(int(0.035 * SR), n - idx)
        lt = np.arange(h_len, dtype=np.float32) / SR
        hh = np.convolve(noise[idx:idx + h_len], np.array([1.0, -0.92], dtype=np.float32), mode="same") * np.exp(-lt * 85.0)
        _add_pan(st_buf, idx, hh * 0.07, pan=-0.35)

    _add_pre_drop_swell(st_buf, drop_time, noise)
    return _finalize_bgm(_add_reverb(st_buf, taps=((0.038, 0.18), (0.077, 0.11))), duration)


def synthesize_tension_bgm(duration, drop_time=12.0, bpm=128.0, seed=911):
    """3) tension: 双脉冲心跳 + 双音时钟滴答 + 冰冷高音钢琴单音 + 半音张力 Drone"""
    n = int(SR * duration)
    ts = np.arange(n, dtype=np.float32) / SR
    st_buf = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n).astype(np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0
    total_steps = int(duration / step_sec)

    progress = ts / max(1.0, duration)
    drone = (
        np.sin(2.0 * math.pi * _midi_to_hz(36) * ts) * 0.13
        + np.sin(2.0 * math.pi * _midi_to_hz(37) * ts) * (0.03 + 0.09 * progress)
    )
    st_buf += _stereoize(drone, delay_ms=15.0, width=0.45)

    piano_top = [72, 75, 74, 71]
    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        in_drop = (t_st >= drop_time)
        bs = st % 8

        # 立体声左右乒乓秒表滴答
        t_len = min(int(0.035 * SR), n - idx)
        lt = np.arange(t_len, dtype=np.float32) / SR
        freq_tick = 1920.0 if (st % 2 == 0) else 1460.0
        tick = np.sin(2.0 * math.pi * freq_tick * lt) * np.exp(-lt * 95.0)
        _add_pan(st_buf, idx, tick * (0.12 if not in_drop else 0.08), pan=-0.38 if st % 2 == 0 else 0.38)

        # 冰冷高音悬疑钢琴单音
        if bs in (0, 6):
            p_len = min(int(0.85 * SR), n - idx)
            lt = np.arange(p_len, dtype=np.float32) / SR
            pn = _synth_piano_note(lt, _midi_to_hz(piano_top[(st // 4) % len(piano_top)]))
            _add_pan(st_buf, idx, pn * 0.16, pan=0.28)

        if bs in (0, 1, 4, 5):
            hb_len = min(int(0.22 * SR), n - idx)
            lt = np.arange(hb_len, dtype=np.float32) / SR
            amp_hb = 0.35 if bs in (0, 4) else 0.22
            hb = np.sin(2.0 * math.pi * (88.0 * np.exp(-lt * 16.0) + 38.0) * lt) * np.exp(-lt * 11.5)
            _add_pan(st_buf, idx, np.tanh(hb * 1.6) * amp_hb, pan=0.0)

        if in_drop and bs in (2, 6):
            s_len = min(int(0.18 * SR), n - idx)
            lt = np.arange(s_len, dtype=np.float32) / SR
            sn = (noise[idx:idx + s_len] * 0.8 + np.sin(2.0 * math.pi * 165.0 * lt) * 0.3) * np.exp(-lt * 18.0)
            _add_pan(st_buf, idx, sn * 0.28, pan=-0.1)

    _add_pre_drop_swell(st_buf, drop_time, noise)
    return _finalize_bgm(_add_reverb(st_buf), duration)


def synthesize_sad_piano_bgm(duration, drop_time=18.0, bpm=84.0, seed=520):
    """4) sad_piano: 大厅暗黑钢琴分解和弦 + 温暖大提琴长音（孤独觉醒/泪目反转）"""
    n = int(SR * duration)
    ts = np.arange(n, dtype=np.float32) / SR
    st_buf = np.zeros((n, 2), dtype=np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0  # 八分音符分解
    # A 小调泪目进行：Am(57,60,64,69) -> F(53,57,60,65) -> C(48,55,60,64) -> G(55,59,62,67)
    chords = [
        [57, 64, 60, 69, 64, 60, 67, 64],
        [53, 60, 57, 65, 60, 57, 64, 60],
        [48, 55, 60, 64, 60, 55, 64, 60],
        [55, 62, 59, 67, 62, 59, 64, 62],
    ]
    cello_roots = [45, 41, 36, 43]  # A2, F2, C2, G2

    # 温暖大提琴长音
    bar_len = step_sec * 8.0
    cello = np.zeros(n, dtype=np.float32)
    for bi in range(int(duration / bar_len) + 1):
        t0 = bi * bar_len
        t1 = min(duration, t0 + bar_len)
        i0, i1 = int(t0 * SR), int(t1 * SR)
        if i1 <= i0:
            continue
        lt = ts[i0:i1] - t0
        f = _midi_to_hz(cello_roots[bi % len(cello_roots)])
        vib = 1.0 + 0.003 * np.sin(2.0 * math.pi * 4.8 * lt)
        w = np.sin(2.0 * math.pi * f * vib * lt) * 0.6 + np.sin(2.0 * math.pi * (f * 2.0) * lt) * 0.25
        env = np.minimum(1.0, lt / 0.35) * np.minimum(1.0, (t1 - ts[i0:i1]) / 0.25)
        gain = 0.22 if t0 >= drop_time else 0.13
        cello[i0:i1] += w * env * gain
    st_buf += _stereoize(cello, delay_ms=16.0, width=0.45)

    # 钢琴琶音 + Drop 后高八度双音升华
    total_steps = int(duration / step_sec)
    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        bar_i = (st // 8) % len(chords)
        bs = st % 8
        in_drop = (t_st >= drop_time)
        p_len = min(int(1.6 * SR), n - idx)
        lt = np.arange(p_len, dtype=np.float32) / SR
        note = chords[bar_i][bs]
        pn = _synth_piano_note(lt, _midi_to_hz(note))
        _add_pan(st_buf, idx, pn * (0.26 if in_drop else 0.21), pan=(bs - 3.5) * 0.15)
        if in_drop and bs in (0, 4):
            pn_hi = _synth_piano_note(lt, _midi_to_hz(note + 12))
            _add_pan(st_buf, idx, pn_hi * 0.16, pan=-0.25)
            # 轻缓电影低音大鼓垫起情绪
            d_len = min(int(0.45 * SR), n - idx)
            dlt = np.arange(d_len, dtype=np.float32) / SR
            drum = np.sin(2.0 * math.pi * (75.0 * np.exp(-dlt * 10.0) + 38.0) * dlt) * np.exp(-dlt * 5.0)
            _add_pan(st_buf, idx, drum * 0.25, pan=0.0)

    return _finalize_bgm(_add_reverb(st_buf, taps=((0.061, 0.30), (0.127, 0.20), (0.211, 0.12))), duration)


def synthesize_cyber_glitch_bgm(duration, drop_time=12.0, bpm=132.0, seed=2077):
    """5) cyber_glitch: 16分音符电子锯齿琶音 + 工业电子底鼓 + Acid 扫描低音（百人实验/博弈）"""
    n = int(SR * duration)
    st_buf = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n).astype(np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 4.0  # 16分音符高速电子驱动
    arp_seq = [48, 55, 51, 55, 60, 55, 58, 55, 48, 55, 51, 63, 60, 58, 55, 51]
    total_steps = int(duration / step_sec)

    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        in_drop = (t_st >= drop_time)
        s16 = st % 16

        # 高速滤波电子琶音
        a_len = min(int(step_sec * 1.4 * SR), n - idx)
        lt = np.arange(a_len, dtype=np.float32) / SR
        bright = 1.4 if in_drop else 0.75
        arp = _synth_arp_note(lt, _midi_to_hz(arp_seq[s16]), bright=bright)
        _add_pan(st_buf, idx, arp * (0.18 if in_drop else 0.12), pan=math.sin(st * 0.6) * 0.55)

        # 工业四拍底鼓
        if s16 % 4 == 0:
            k_len = min(int(0.18 * SR), n - idx)
            klt = np.arange(k_len, dtype=np.float32) / SR
            kick = np.sin(2.0 * math.pi * (165.0 * np.exp(-klt * 32.0) + 46.0) * klt) * np.exp(-klt * 14.0)
            _add_pan(st_buf, idx, np.tanh(kick * 1.6) * (0.38 if in_drop else 0.26), pan=0.0)

        # 反拍 Glitch 金属 Clap
        if in_drop and s16 in (4, 12):
            c_len = min(int(0.12 * SR), n - idx)
            clt = np.arange(c_len, dtype=np.float32) / SR
            cl = (noise[idx:idx + c_len] * 0.75 + np.sin(2.0 * math.pi * 880.0 * clt) * 0.3) * np.exp(-clt * 28.0)
            _add_pan(st_buf, idx, cl * 0.26, pan=0.25)

        # Acid Bass 在重拍
        if in_drop and s16 in (0, 3, 6, 8, 11, 14):
            b_len = min(int(step_sec * 1.5 * SR), n - idx)
            blt = np.arange(b_len, dtype=np.float32) / SR
            sub = _synth_arp_note(blt, _midi_to_hz(36 if (st // 32) % 2 == 0 else 39), bright=1.2)
            _add_pan(st_buf, idx, sub * 0.30, pan=0.0)

    _add_pre_drop_swell(st_buf, drop_time, noise)
    return _finalize_bgm(_add_reverb(st_buf, taps=((0.033, 0.16), (0.067, 0.10))), duration)


def synthesize_epic_braam_bgm(duration, drop_time=12.0, bpm=108.0, seed=300):
    """6) epic_braam: 好莱坞铜管 Braaam + 战鼓 Taiko + 急促弦乐连弓（命运抉择/硬核坚持）"""
    n = int(SR * duration)
    st_buf = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n).astype(np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0
    roots = [38, 34, 36, 33]  # D2, Bb1, C2, A1
    total_steps = int(duration / step_sec)

    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        in_drop = (t_st >= drop_time)
        bs = st % 8
        bar_i = (st // 8) % len(roots)
        root = roots[bar_i]

        # 每小节首拍巨型低音铜管 Braaam
        if bs == 0:
            br_len = min(int(beat_sec * 3.4 * SR), n - idx)
            lt = np.arange(br_len, dtype=np.float32) / SR
            br = _synth_braam(lt, _midi_to_hz(root))
            _add_pan(st_buf, idx, br * (0.28 if in_drop else 0.16), pan=0.0)

        # 急促弦乐 Spiccato 八分连弓
        sp_len = min(int(step_sec * 0.85 * SR), n - idx)
        slt = np.arange(sp_len, dtype=np.float32) / SR
        sp_note = root + 24 + (7 if bs % 2 else 0)
        sp_w = _synth_arp_note(slt, _midi_to_hz(sp_note), bright=0.9 if in_drop else 0.5)
        _add_pan(st_buf, idx, sp_w * (0.14 if in_drop else 0.08), pan=-0.35 if bs % 2 else 0.35)

        # 史诗 Taiko 战鼓重击
        if bs in (0, 3, 4, 6) or (in_drop and bs == 7):
            t_len = min(int(0.32 * SR), n - idx)
            tlt = np.arange(t_len, dtype=np.float32) / SR
            taiko = (
                np.sin(2.0 * math.pi * (105.0 * np.exp(-tlt * 16.0) + 40.0) * tlt) * 0.75
                + noise[idx:idx + t_len] * np.exp(-tlt * 24.0) * 0.35
            ) * np.exp(-tlt * 7.5)
            _add_pan(st_buf, idx, np.tanh(taiko * 1.4) * (0.40 if in_drop else 0.25), pan=0.15 if bs == 3 else 0.0)

    _add_pre_drop_swell(st_buf, drop_time, noise)
    return _finalize_bgm(_add_reverb(st_buf, taps=((0.067, 0.26), (0.141, 0.18), (0.233, 0.11))), duration)


def synthesize_dark_trap_bgm(duration, drop_time=10.0, bpm=136.0, seed=808):
    """7) dark_trap: 冰冷音乐盒/铃铛主旋律 + 滑音 808 + 高速 Hi-Hat Roll（冷酷都市/职场人性）"""
    n = int(SR * duration)
    st_buf = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n).astype(np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0
    bell_mel = [72, 76, 79, 75, 72, 74, 72, 68]  # C5 暗黑铃音
    bass_notes = [36, 36, 32, 31]
    total_steps = int(duration / step_sec)

    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        in_drop = (t_st >= drop_time)
        bs = st % 8

        # 冰冷暗黑铃铛主旋律
        if bs in (0, 1, 2, 4, 6):
            bl_len = min(int(0.45 * SR), n - idx)
            lt = np.arange(bl_len, dtype=np.float32) / SR
            fb = _midi_to_hz(bell_mel[bs])
            bell = (np.sin(2.0 * math.pi * fb * lt) + 0.35 * np.sin(2.0 * math.pi * fb * 2.756 * lt) * np.exp(-lt * 14.0)) * np.exp(-lt * 5.2)
            _add_pan(st_buf, idx, bell * 0.18, pan=0.32 if bs % 2 else -0.32)

        if bs in (0, 5) or (in_drop and bs == 3):
            k_len = min(int(0.32 * SR), n - idx)
            lt = np.arange(k_len, dtype=np.float32) / SR
            f0 = _midi_to_hz(bass_notes[(st // 8) % len(bass_notes)])
            sub = np.sin(2.0 * math.pi * (95.0 * np.exp(-lt * 22.0) + f0) * lt) * np.exp(-lt * 5.5)
            _add_pan(st_buf, idx, np.tanh(sub * 1.5) * (0.42 if in_drop else 0.26), pan=0.0)

        if in_drop and bs == 4:
            s_len = min(int(0.14 * SR), n - idx)
            lt = np.arange(s_len, dtype=np.float32) / SR
            rim = (noise[idx:idx + s_len] * 0.65 + np.sin(2.0 * math.pi * 420.0 * lt) * 0.4) * np.exp(-lt * 28.0)
            _add_pan(st_buf, idx, rim * 0.25, pan=-0.15)

        roll = 3 if (in_drop and bs in (3, 7)) else 1
        for rj in range(roll):
            r_idx = idx + int(rj * step_sec / roll * SR)
            if r_idx >= n:
                break
            h_len = min(int(0.035 * SR), n - r_idx)
            lt = np.arange(h_len, dtype=np.float32) / SR
            hh = np.convolve(noise[r_idx:r_idx + h_len], np.array([1.0, -0.92], dtype=np.float32), mode="same") * np.exp(-lt * 88.0)
            _add_pan(st_buf, r_idx, hh * (0.09 if in_drop else 0.04), pan=0.4 if rj % 2 else -0.4)

    _add_pre_drop_swell(st_buf, drop_time, noise)
    return _finalize_bgm(_add_reverb(st_buf), duration)


def synthesize_horror_drone_bgm(duration, drop_time=15.0, bpm=96.0, seed=666):
    """8) horror_drone: 深渊水下低通共鸣 + 金属滴水回声 + 微颤不协和弦乐 + 突袭重低音"""
    n = int(SR * duration)
    ts = np.arange(n, dtype=np.float32) / SR
    st_buf = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(seed)

    # 缓慢涌动深渊双 Drone
    lfo = 0.6 + 0.4 * np.sin(2.0 * math.pi * 0.22 * ts)
    dr = (
        np.sin(2.0 * math.pi * _midi_to_hz(33) * ts) * 0.20
        + np.sin(2.0 * math.pi * (_midi_to_hz(33) * 1.06 + 1.2 * np.sin(ts * 1.7)) * ts) * 0.14 * lfo
    )
    st_buf += _stereoize(dr, delay_ms=19.0, width=0.6)

    # 随机金属滴水 Ping（带混响空间感）
    t_cur = 0.7
    while t_cur < duration - 0.5:
        idx = int(t_cur * SR)
        d_len = min(int(0.42 * SR), n - idx)
        if d_len > 10:
            lt = np.arange(d_len, dtype=np.float32) / SR
            f_drop = rng.uniform(920.0, 1780.0)
            ping = np.sin(2.0 * math.pi * (f_drop + 260.0 * lt) * lt) * np.exp(-lt * 14.0)
            _add_pan(st_buf, idx, ping * 0.12, pan=rng.uniform(-0.75, 0.75))
        t_cur += rng.uniform(1.3, 2.6)

    # 压迫重拍低音脉冲（Drop 后明显加重）
    beat_sec = 60.0 / bpm
    for b_i in range(int(duration / beat_sec)):
        t0 = b_i * beat_sec
        idx = int(t0 * SR)
        if idx >= n or b_i % 2 != 0:
            continue
        in_drop = (t0 >= drop_time)
        k_len = min(int(0.40 * SR), n - idx)
        lt = np.arange(k_len, dtype=np.float32) / SR
        thump = np.sin(2.0 * math.pi * (64.0 * np.exp(-lt * 9.0) + 32.0) * lt) * np.exp(-lt * 6.0)
        _add_pan(st_buf, idx, np.tanh(thump * 1.5) * (0.34 if in_drop else 0.19), pan=0.0)

    return _finalize_bgm(_add_reverb(st_buf, taps=((0.071, 0.32), (0.149, 0.22), (0.251, 0.14))), duration)


BGM_SYNTH_MAP = {
    "phonk": synthesize_dark_phonk_bgm,
    "satire": synthesize_satire_bgm,
    "tension": synthesize_tension_bgm,
    "sad_piano": synthesize_sad_piano_bgm,
    "cyber_glitch": synthesize_cyber_glitch_bgm,
    "epic_braam": synthesize_epic_braam_bgm,
    "dark_trap": synthesize_dark_trap_bgm,
    "horror_drone": synthesize_horror_drone_bgm,
}

SFX_KITS = ("cinematic_heavy", "cyber_digital", "organic_foley", "dark_metallic")


def _scale_hz(genome, degree=0, oct_shift=0):
    """按当前随机 BGM 的调性与音阶换算和谐音高，使全片 SFX 与 BGM 同调共振"""
    if genome and "root_midi" in genome and "scale" in genome:
        root = int(genome["root_midi"])
        sc = genome["scale"]
    else:
        root = 38  # 默认 D2
        sc = [0, 2, 3, 5, 7, 8, 10]
    semi = sc[degree % len(sc)] + 12 * (degree // len(sc))
    return _midi_to_hz(root + semi + 12 * int(oct_shift))


def synthesize_sfx_track(duration, sfx_events, weather_spans, seed=2026, genome=None):
    """兼容接口：返回 (N, 2) 立体声 SFX 数组"""
    st_sfx, _ = synthesize_sfx_track_with_kit(duration, sfx_events, weather_spans, seed=seed, genome=genome)
    return st_sfx


def synthesize_sfx_track_with_kit(duration, sfx_events, weather_spans, seed=2026, genome=None):
    """合成同调性联动 + 4 大声色套件随机切换的 32 种立体声电影级 SFX"""
    n = int(SR * duration)
    st_sfx = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng((int(seed) ^ 0x5F3759DF) & 0xFFFFFFFF)
    sfx_kit = SFX_KITS[int(rng.integers(0, len(SFX_KITS)))]
    whoosh_dir = 1.0 if rng.random() > 0.5 else -1.0

    white = rng.standard_normal(n).astype(np.float32)
    pink = np.convolve(white, np.ones(14, dtype=np.float32) / 14.0, mode="same")
    rain_hiss = np.convolve(white, np.array([1.0, -0.72], dtype=np.float32), mode="same")

    # 1. 立体声环境天气底噪
    env_rain = np.zeros(n, dtype=np.float32)
    env_blizz = np.zeros(n, dtype=np.float32)
    ts = np.arange(n, dtype=np.float32) / SR
    for t0, t1, wtype in weather_spans:
        mask = (ts >= t0) & (ts < t1)
        if wtype == "rain":
            env_rain[mask] = 0.075
        elif wtype == "heavy_rain":
            env_rain[mask] = 0.16
        elif wtype == "blizzard":
            env_blizz[mask] = 0.19

    weather_mono = rain_hiss * env_rain + pink * env_blizz + pink * 0.015
    st_sfx += _stereoize(weather_mono, delay_ms=13.0, width=0.55)

    # 当前调性基础频率（让带音高的音效随每次 BGM 自动变调！）
    f_root_low = _scale_hz(genome, 0, oct_shift=0)      # C2-B2 (40-62Hz)
    f_root_mid = _scale_hz(genome, 0, oct_shift=2)      # C4-B4 (260-495Hz)
    f_fifth_hi = _scale_hz(genome, 4, oct_shift=3)      # 五度高音
    f_root_hi1 = _scale_hz(genome, 0, oct_shift=4)      # 主音高八度
    f_third_hi = _scale_hz(genome, 2, oct_shift=4)      # 三度高音
    f_oct_top  = _scale_hz(genome, 0, oct_shift=5)      # 极高八度

    # 2. 离散事件 SFX（随 sfx_kit 切换波形/谐波/混响纹理 + 调性锁音 + ±6% 随机抖动）
    for ev in sfx_events:
        kind = ev.get("kind", "punch")
        t0 = float(ev.get("time", 0.0))
        amp = float(ev.get("amp", 0.85))
        pan = float(ev.get("pan", rng.uniform(-0.22, 0.22)))
        pj = float(rng.uniform(0.94, 1.06))
        idx = int(t0 * SR)
        if idx < 0 or idx >= n:
            continue

        if kind in ("punch", "hit"):
            ds = min(int(0.19 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            if sfx_kit == "cyber_digital":
                w = np.tanh((np.sin(2.0 * math.pi * (165.0 * pj * np.exp(-lt * 26.0)) * lt) + white[idx:idx + ds] * 0.55) * 2.2) * np.exp(-lt * 24.0)
            elif sfx_kit == "dark_metallic":
                w = (np.sin(2.0 * math.pi * (135.0 * pj * np.exp(-lt * 20.0)) * lt) * 0.55 + np.sin(2.0 * math.pi * f_root_mid * 2.3 * lt) * np.exp(-lt * 18.0) * 0.35 + pink[idx:idx + ds] * np.exp(-lt * 35.0) * 0.35)
            elif sfx_kit == "organic_foley":
                w = (np.sin(2.0 * math.pi * (112.0 * pj * np.exp(-lt * 28.0)) * lt) * 0.72 + pink[idx:idx + ds] * np.exp(-lt * 48.0) * 0.45)
            else:  # cinematic_heavy
                w = (np.sin(2.0 * math.pi * (128.0 * pj * np.exp(-lt * 18.0) + 36.0) * lt) * 0.7 + white[idx:idx + ds] * np.exp(-lt * 45.0) * 0.35) * np.exp(-lt * 15.0)
            _add_pan(st_sfx, idx, w * amp, pan=pan)

        elif kind == "kick":
            ds = min(int(0.32 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_start = 210.0 if sfx_kit == "cyber_digital" else (160.0 if sfx_kit == "organic_foley" else 185.0)
            k_hit = np.sin(2.0 * math.pi * (f_start * pj * np.exp(-lt * 18.0) + 40.0) * lt) * np.exp(-lt * 11.0)
            k_snap = white[idx:idx + ds] * np.exp(-lt * (28.0 if sfx_kit == "cinematic_heavy" else 42.0)) * 0.58
            metal = (np.sin(2.0 * math.pi * f_root_mid * 1.48 * lt) * np.exp(-lt * 24.0) * 0.30) if sfx_kit == "dark_metallic" else 0.0
            _add_pan(st_sfx, idx, np.tanh((k_hit + k_snap + metal) * 1.45) * amp, pan=pan)

        elif kind in ("boom", "slam"):
            ds = min(int(0.95 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            boom = np.sin(2.0 * math.pi * (max(44.0, f_root_low * 1.8) * pj * np.exp(-lt * 3.8) + 28.0) * lt) * np.exp(-lt * 3.0)
            if sfx_kit == "dark_metallic":
                boom += np.sin(2.0 * math.pi * f_root_mid * lt) * np.exp(-lt * 7.0) * 0.22
            elif sfx_kit == "cyber_digital":
                boom = np.tanh(boom * 1.9) * 0.85
            _add_pan(st_sfx, idx, boom * amp, pan=0.0)

        elif kind == "vine_boom":
            ds = min(int(1.15 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            sub = np.sin(2.0 * math.pi * (f_root_low * 2.2 * pj * np.exp(-lt * 5.2) + 34.0) * lt) * np.exp(-lt * 2.4)
            hit = pink[idx:idx + ds] * np.exp(-lt * (14.0 if sfx_kit == "cinematic_heavy" else 22.0)) * 0.45
            if sfx_kit == "dark_metallic":
                hit += np.sin(2.0 * math.pi * f_root_mid * 1.414 * lt) * np.exp(-lt * 9.0) * 0.25
            pair = _stereoize(np.tanh((sub * 0.95 + hit) * 1.45) * amp, delay_ms=9.0, width=0.40)
            if sfx_kit in ("cinematic_heavy", "dark_metallic"):
                pair = _add_reverb(pair, taps=((0.051, 0.22), (0.109, 0.12)))
            _pan_stereo_pair(st_sfx, idx, pair)

        elif kind == "braaam":
            ds = min(int(1.55 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_br = f_root_low * (1.5 if sfx_kit == "dark_metallic" else 1.0)
            br = _synth_braam(lt, f_br) * 0.56
            if sfx_kit == "cyber_digital":
                br = np.tanh(br * 1.7 + np.sin(2.0 * math.pi * f_br * 3.0 * lt) * np.exp(-lt * 2.0) * 0.2)
            _pan_stereo_pair(st_sfx, idx, _add_reverb(_stereoize(br * amp, delay_ms=15.0, width=0.58)))

        elif kind == "impact_metal":
            ds = min(int(0.90 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            m_ratios = (1.0, 2.38, 4.07) if sfx_kit != "organic_foley" else (1.0, 1.5, 2.0)
            m = (
                np.sin(2.0 * math.pi * f_root_mid * m_ratios[0] * pj * lt) * np.exp(-lt * 6.0) * 0.45
                + np.sin(2.0 * math.pi * f_root_mid * m_ratios[1] * pj * lt) * np.exp(-lt * 8.5) * 0.34
                + np.sin(2.0 * math.pi * f_root_mid * m_ratios[2] * pj * lt) * np.exp(-lt * 13.0) * 0.25
                + pink[idx:idx + ds] * np.exp(-lt * 26.0) * 0.45
            )
            _pan_stereo_pair(st_sfx, idx, _add_reverb(_stereoize(np.tanh(m * 1.3) * amp * 0.75, delay_ms=11.0, width=0.45)))

        elif kind == "whoosh":
            ds = min(int(0.28 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            env = np.sin(math.pi * lt / max(1e-4, ds / SR))
            if sfx_kit == "cyber_digital":
                wh = np.sin(2.0 * math.pi * (f_root_mid * (1.0 + 2.5 * lt / max(1e-4, ds / SR))) * lt) * 0.28 + white[idx:idx + ds] * 0.55
            else:
                wh = np.convolve(white[idx:idx + ds], np.array([1.0, -0.62], dtype=np.float32), mode="same")
            wh *= env
            st_wh = np.empty((ds, 2), dtype=np.float32)
            ramp_a = np.linspace(1.0, 0.45, ds, dtype=np.float32)
            ramp_b = np.linspace(0.45, 1.0, ds, dtype=np.float32)
            st_wh[:, 0] = wh * (ramp_a if whoosh_dir > 0 else ramp_b)
            st_wh[:, 1] = wh * (ramp_b if whoosh_dir > 0 else ramp_a)
            _pan_stereo_pair(st_sfx, idx, st_wh * amp * 0.46)

        elif kind == "riser":
            ds = min(int(1.80 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            prog = lt / max(1e-4, ds / SR)
            freq_r = (f_root_mid * 0.5) * (2.0 ** (2.6 * prog))
            if sfx_kit == "cyber_digital":
                osc = (2.0 * ((freq_r * lt) % 1.0) - 1.0) * 0.35 + white[idx:idx + ds] * 0.50
            elif sfx_kit == "dark_metallic":
                osc = np.sin(2.0 * math.pi * freq_r * lt) * 0.40 + np.sin(2.0 * math.pi * freq_r * 1.498 * lt) * 0.25 + pink[idx:idx + ds] * 0.45
            else:
                osc = np.sin(2.0 * math.pi * freq_r * lt * 0.5) * 0.35 + pink[idx:idx + ds] * 0.65
            _pan_stereo_pair(st_sfx, idx, _stereoize(osc * (prog ** 2.3) * amp * 0.52, delay_ms=13.0, width=0.55))

        elif kind == "reverse_swell":
            ds = min(int(0.75 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            prog = lt / max(1e-4, ds / SR)
            chord_w = np.sin(2.0 * math.pi * f_root_mid * lt) * 0.35 + np.sin(2.0 * math.pi * f_fifth_hi * 0.5 * lt) * 0.25
            tone = (chord_w + white[idx:idx + ds] * 0.45) * (prog ** 3.4)
            _pan_stereo_pair(st_sfx, idx, _add_reverb(_stereoize(tone * amp * 0.55, delay_ms=11.0, width=0.50)))

        elif kind == "glitch":
            ds = min(int(0.24 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            rate = 62.0 if sfx_kit == "cyber_digital" else 42.0
            slices = np.floor(lt * rate)
            fq = f_root_mid + ((slices * 233.0) % 1450.0)
            gl = np.sign(np.sin(2.0 * math.pi * fq * lt)) * 0.38 + white[idx:idx + ds] * 0.35
            _add_pan(st_sfx, idx, gl * np.exp(-lt * 8.0) * amp * 0.60, pan=rng.uniform(-0.65, 0.65))

        elif kind == "record_scratch":
            ds = min(int(0.32 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_sc = (f_fifth_hi * 0.9) * np.exp(-lt * 10.5) + 190.0 * np.sin(lt * (68.0 if sfx_kit == "cyber_digital" else 52.0))
            sc = np.tanh(np.sin(2.0 * math.pi * np.abs(f_sc) * lt) * 2.5) * np.exp(-lt * 7.5)
            _add_pan(st_sfx, idx, sc * amp * 0.66, pan=-0.25 if whoosh_dir > 0 else 0.25)

        elif kind in ("crack", "shatter", "break"):
            ds = min(int(0.90 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            crash = (pink[idx:idx + ds] * 1.35 + np.sin(2.0 * math.pi * (f_root_low * 1.5) * pj * np.exp(-lt * 4.5) * lt)) * np.exp(-lt * 3.8)
            _pan_stereo_pair(st_sfx, idx, _stereoize(crash * amp, delay_ms=10.0, width=0.50))

        elif kind == "glass_break":
            ds = min(int(0.72 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            g = white[idx:idx + ds] * np.exp(-lt * 12.0) * 0.55
            for s_i in range(7):
                t_off = int(rng.uniform(0.0, 0.18) * ds)
                klen = ds - t_off
                if klen > 20:
                    slt = np.arange(klen, dtype=np.float32) / SR
                    fc_g = _scale_hz(genome, s_i, oct_shift=4) * rng.uniform(1.8, 3.2)
                    g[t_off:] += np.sin(2.0 * math.pi * fc_g * slt) * np.exp(-slt * 22.0) * 0.25
            _pan_stereo_pair(st_sfx, idx, _add_reverb(_stereoize(g * amp * 0.72, delay_ms=14.0, width=0.6)))

        elif kind == "alarm":
            ds = min(int(0.48 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            lfo_spd = 9.0 if sfx_kit == "cyber_digital" else 6.0
            f_al = f_fifth_hi * 0.75 + 220.0 * np.sin(2.0 * math.pi * lfo_spd * lt)
            al = (np.sign(np.sin(2.0 * math.pi * f_al * lt)) * 0.35 if sfx_kit == "cyber_digital" else np.sin(2.0 * math.pi * f_al * lt)) * np.exp(-lt * 3.4)
            _add_pan(st_sfx, idx, np.tanh(al * 1.3) * amp * 0.38, pan=pan)

        elif kind == "zap":
            ds = min(int(0.20 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            z = np.sin(2.0 * math.pi * (f_root_hi1 * 1.1 * pj * np.exp(-lt * 22.0) + 120.0) * lt) * np.exp(-lt * 16.0)
            bz = white[idx:idx + ds] * np.sin(2.0 * math.pi * 120.0 * lt) * np.exp(-lt * 18.0) * 0.5
            _add_pan(st_sfx, idx, np.tanh((z + bz) * 1.4) * amp * 0.65, pan=pan)

        elif kind == "tinnitus":
            ds = min(int(1.40 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            env = np.minimum(1.0, lt / 0.12) * np.exp(-lt * 1.9)
            f_tin = f_oct_top * (1.5 if f_oct_top < 2400.0 else 1.0)
            tin = np.sin(2.0 * math.pi * f_tin * lt) * env * 0.22
            _pan_stereo_pair(st_sfx, idx, _stereoize(tin * amp, delay_ms=6.0, width=0.35))

        elif kind == "button_click":
            ds = min(int(0.14 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            if sfx_kit == "cyber_digital":
                clk = (np.sign(np.sin(2.0 * math.pi * f_fifth_hi * lt)) * 0.4 + np.sin(2.0 * math.pi * f_root_mid * lt) * 0.5) * np.exp(-lt * 36.0)
            else:
                clk = (np.sin(2.0 * math.pi * f_fifth_hi * pj * lt) * 0.5 + np.sin(2.0 * math.pi * f_root_mid * 0.7 * pj * lt) * 0.6) * np.exp(-lt * 32.0)
            _add_pan(st_sfx, idx, clk * amp * 0.75, pan=pan)

        elif kind == "cash":
            ds = min(int(0.36 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f1 = f_root_hi1 * 1.0
            f2 = f_fifth_hi * 2.0 if f_fifth_hi < 1400.0 else f_fifth_hi
            c1 = np.sin(2.0 * math.pi * f1 * pj * lt) * np.exp(-lt * 15.0)
            c2 = np.where(lt > 0.06, np.sin(2.0 * math.pi * f2 * pj * (lt - 0.06)) * np.exp(-(lt - 0.06) * 13.0), 0.0)
            if sfx_kit == "dark_metallic":
                c1 += np.sin(2.0 * math.pi * f1 * 2.756 * lt) * np.exp(-lt * 22.0) * 0.3
            _add_pan(st_sfx, idx, (c1 + c2) * amp * 0.44, pan=pan)

        elif kind == "coin_shower":
            ds = min(int(0.78 * SR), n - idx)
            for ci in range(8):
                off = int((ci * 0.07 + rng.uniform(0.0, 0.03)) * SR)
                if off >= ds:
                    continue
                clen = ds - off
                clt = np.arange(clen, dtype=np.float32) / SR
                fc = _scale_hz(genome, ci, oct_shift=4)
                while fc < 1600.0:
                    fc *= 2.0
                coin = np.sin(2.0 * math.pi * fc * pj * clt) * np.exp(-clt * 17.0) * 0.25
                _add_pan(st_sfx, idx + off, coin * amp, pan=rng.uniform(-0.65, 0.65))

        elif kind == "countdown":
            ds = min(int(0.18 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_cd = f_fifth_hi
            cd = (np.sin(2.0 * math.pi * f_cd * lt) * 0.7 + np.sin(2.0 * math.pi * f_cd * 2.0 * lt) * 0.3) * np.exp(-lt * 20.0)
            _add_pan(st_sfx, idx, cd * amp * 0.48, pan=0.0)

        elif kind == "msg_ping":
            ds = min(int(0.26 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f1 = f_root_hi1
            f2 = f_third_hi * 2.0 if f_third_hi < f1 else f_third_hi
            if sfx_kit == "organic_foley":
                p_wave = (np.sin(2.0 * math.pi * f1 * 0.75 * lt) + 0.3 * np.sin(2.0 * math.pi * f2 * 0.75 * (lt - 0.05))) * np.exp(-lt * 24.0)
            else:
                p1 = np.sin(2.0 * math.pi * f1 * pj * lt) * np.exp(-lt * 26.0)
                p2 = np.where(lt > 0.055, np.sin(2.0 * math.pi * f2 * pj * (lt - 0.055)) * np.exp(-(lt - 0.055) * 18.0), 0.0)
                p_wave = p1 + p2
            _add_pan(st_sfx, idx, p_wave * amp * 0.42, pan=pan)

        elif kind == "shutter":
            ds = min(int(0.12 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            s1 = white[idx:idx + ds] * np.exp(-lt * 95.0) * 0.65
            s2 = np.where(lt > 0.045, white[idx:idx + ds] * np.exp(-(lt - 0.045) * 85.0) * 0.55, 0.0)
            _add_pan(st_sfx, idx, (s1 + s2) * amp * 0.65, pan=pan)

        elif kind == "ding":
            ds = min(int(1.05 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_dg = f_root_hi1
            dg = (np.sin(2.0 * math.pi * f_dg * lt) * 0.65 + np.sin(2.0 * math.pi * (f_dg * 2.0) * lt) * 0.28 + np.sin(2.0 * math.pi * (f_dg * 3.0) * lt) * 0.12) * np.exp(-lt * 3.2)
            _pan_stereo_pair(st_sfx, idx, _add_reverb(_stereoize(dg * amp * 0.44, delay_ms=12.0, width=0.5)))

        elif kind == "pop":
            ds = min(int(0.11 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_pop = f_root_mid * pj
            if sfx_kit == "organic_foley":
                pop_w = np.sin(2.0 * math.pi * (f_pop * 0.85 * np.exp(-lt * 16.0)) * lt) * np.exp(-lt * 38.0)
            elif sfx_kit == "cyber_digital":
                pop_w = np.sin(2.0 * math.pi * f_pop * 1.8 * lt) * np.exp(-lt * 46.0)
            else:
                pop_w = np.sin(2.0 * math.pi * (f_pop + 460.0 * lt * 10.0) * lt) * np.exp(-lt * 44.0)
            _add_pan(st_sfx, idx, pop_w * amp * 0.56, pan=pan)

        elif kind == "heartbeat":
            ds = min(int(0.45 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            b1 = np.sin(2.0 * math.pi * max(42.0, f_root_low * 1.1) * lt) * np.exp(-lt * 16.0)
            b2 = np.where(lt > 0.16, np.sin(2.0 * math.pi * max(38.0, f_root_low * 0.95) * (lt - 0.16)) * np.exp(-(lt - 0.16) * 14.0), 0.0) * 0.75
            _add_pan(st_sfx, idx, np.tanh((b1 + b2) * 1.6) * amp, pan=0.0)

        elif kind == "splash":
            ds = min(int(0.65 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            sp = (pink[idx:idx + ds] * 1.2 + white[idx:idx + ds] * 0.5) * np.exp(-lt * 4.8)
            _pan_stereo_pair(st_sfx, idx, _stereoize(sp * amp * 0.62, delay_ms=13.0, width=0.5))

        elif kind == "unlock":
            ds = min(int(0.28 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_u1 = f_root_hi1
            f_u2 = f_fifth_hi * 2.0 if f_fifth_hi < f_u1 else f_fifth_hi
            u1 = np.sin(2.0 * math.pi * f_u1 * pj * lt) * np.exp(-lt * 22.0)
            u2 = np.where(lt > 0.08, np.sin(2.0 * math.pi * f_u2 * pj * (lt - 0.08)) * np.exp(-(lt - 0.08) * 18.0), 0.0)
            _add_pan(st_sfx, idx, (u1 + u2) * amp * 0.52, pan=pan)

        elif kind in ("cage_lock", "door_shut"):
            ds = min(int(0.36 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            clank = (np.sin(2.0 * math.pi * f_root_mid * 0.85 * pj * lt) * 0.5 + np.sin(2.0 * math.pi * f_fifth_hi * 0.6 * pj * lt) * 0.35 + pink[idx:idx + ds] * np.exp(-lt * 32.0) * 0.3) * np.exp(-lt * 15.0)
            _add_pan(st_sfx, idx, clank * amp, pan=pan)

        elif kind == "blade_draw":
            ds = min(int(0.38 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_sw = f_root_hi1 * 1.4 + 2200.0 * (lt / max(1e-4, ds / SR))
            bd = (np.sin(2.0 * math.pi * f_sw * lt) * 0.45 + white[idx:idx + ds] * 0.35) * np.exp(-lt * 7.5)
            _add_pan(st_sfx, idx, bd * amp * 0.52, pan=pan)

        elif kind == "church_bell":
            ds = min(int(2.40 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_bell = _scale_hz(genome, 0, oct_shift=1) * pj  # 锁死当前主调 1 倍高八度钟声！
            decay_s = 0.9 if sfx_kit == "cinematic_heavy" else 1.25
            bell = (
                np.sin(2.0 * math.pi * f_bell * lt) * np.exp(-lt * decay_s) * 0.55
                + np.sin(2.0 * math.pi * (f_bell * 2.0) * lt) * np.exp(-lt * 1.6) * 0.32
                + np.sin(2.0 * math.pi * (f_bell * 2.4) * lt) * np.exp(-lt * 2.2) * 0.25
                + np.sin(2.0 * math.pi * (f_bell * 4.02) * lt) * np.exp(-lt * 3.8) * 0.16
            )
            _pan_stereo_pair(st_sfx, idx, _add_reverb(_stereoize(bell * amp * 0.60, delay_ms=17.0, width=0.58)))

        elif kind == "footstep":
            ds = min(int(0.08 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            step_s = (pink[idx:idx + ds] * 0.8 + np.sin(2.0 * math.pi * 95.0 * pj * lt) * 0.5) * np.exp(-lt * 45.0)
            _add_pan(st_sfx, idx, step_s * amp * 0.45, pan=pan)

    return st_sfx, sfx_kit


def resolve_bgm_file(bgm_cfg, studio_root, style="phonk", seed_key=""):
    if not bgm_cfg or bgm_cfg in ("none", "synth"):
        return None
    bgm_dir = Path(studio_root) / "assets" / "bgm"
    if bgm_cfg == "auto":
        if bgm_dir.is_dir():
            files = sorted([p for p in bgm_dir.iterdir() if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg")])
            if files:
                # 1. 优先匹配文件名中包含当前 style 关键词的曲目
                style_matches = [p for p in files if style.lower() in p.stem.lower()]
                if style_matches:
                    h = int(hashlib.md5(str(seed_key).encode("utf-8")).hexdigest(), 16)
                    return style_matches[h % len(style_matches)]
                # 2. 否则按剧本名哈希自动轮换，避免所有视频永远只配第一首歌
                h = int(hashlib.md5(f"{style}:{seed_key}".encode("utf-8")).hexdigest(), 16)
                return files[h % len(files)]
        return None
    p = Path(bgm_cfg)
    if not p.is_absolute():
        p = Path(studio_root) / bgm_cfg
    return p if p.is_file() else None


def build_final_audio_wav(duration, sfx_events, weather_spans, audio_cfg, out_wav, ffmpeg_exe, studio_root,
                          seed_key="", music_timeline=None, force_random_seed=False):
    """生成 44.1kHz 真立体声混音 WAV（先谱写动态 BGM 调性与基因，再同步生成同调联动 SFX 套件）"""
    cfg = audio_cfg or {}
    bgm_mode = cfg.get("bgm", "synth")
    bgm_vol = float(cfg.get("bgm_volume", 0.38))
    drop_time = float(cfg.get("drop_time", 10.5))
    bpm = cfg.get("bpm")
    style = cfg.get("style", "auto")

    # 解析随机作曲种子（--new-music 或 seed=="random" 时随机新曲，否则按片名哈希保证各集天然不重样）
    raw_seed = cfg.get("seed")
    if force_random_seed or str(raw_seed).lower() == "random" or str(style).lower() == "random":
        seed_val = int(np.random.default_rng().integers(10000, 9999999))
    elif raw_seed is not None:
        seed_val = int(raw_seed)
    else:
        seed_val = deterministic_seed_from_key(f"{style}:{seed_key}")

    local_bgm = resolve_bgm_file(bgm_mode, studio_root, style=style, seed_key=seed_key)
    if local_bgm is None and bgm_mode in ("synth", "auto"):
        tl = music_timeline or {
            "sections": [(0.0, min(3.2, drop_time), "hook"), (min(3.2, drop_time), drop_time, "build"), (drop_time, max(drop_time + 1.0, duration - 4.0), "climax"), (max(drop_time + 1.0, duration - 4.0), duration, "outro")],
            "hit_points": [(drop_time, 1.0)],
            "cut_windows": [(max(0.0, drop_time - 0.28), drop_time)] if drop_time > 0.8 else [],
        }
        bgm_st, genome = compose_dynamic_score(
            duration, tl, seed=seed_val, style_hint=style, bpm=float(bpm) if bpm is not None else None
        )
        sfx_st, sfx_kit = synthesize_sfx_track_with_kit(duration, sfx_events, weather_spans, seed=seed_val, genome=genome)
        print(f"    [动态作曲] {genome['summary']}", flush=True)
        print(f"    [联动音效] kit={sfx_kit} | 同调锁音={genome['root_name']} {genome['scale_name']}", flush=True)
        # 在 SFX 强烈撞击时平滑压低 BGM 32% 突出打击质感 (Sidechain Ducking)
        sfx_env = np.max(np.abs(sfx_st), axis=1)
        duck = np.clip(1.0 - sfx_env * 0.45, 0.58, 1.0).astype(np.float32)
        mix = np.tanh(sfx_st * 0.88 + bgm_st * (duck[:, None] * bgm_vol * 1.48))
        _write_wav(out_wav, mix)
        return {"seed": seed_val, "summary": genome["summary"], "style": style, "sfx_kit": sfx_kit}

    sfx_st, sfx_kit = synthesize_sfx_track_with_kit(duration, sfx_events, weather_spans, seed=seed_val, genome=None)
    if local_bgm is None:
        _write_wav(out_wav, np.tanh(sfx_st * 0.92))
        return {"seed": None, "summary": "SFX Only", "style": "none", "sfx_kit": sfx_kit}

    # 使用本地免版权 BGM 通过 FFmpeg sidechain/amix 压混
    tmp_sfx = Path(out_wav).with_name("_tmp_sfx_only.wav")
    _write_wav(tmp_sfx, np.tanh(sfx_st * 0.92))
    cmd = [
        ffmpeg_exe, "-y",
        "-i", str(tmp_sfx),
        "-stream_loop", "-1", "-i", str(local_bgm),
        "-filter_complex",
        f"[1:a]atrim=0:{duration:.2f},volume={bgm_vol:.2f}[bgm];[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[out]",
        "-map", "[out]", "-ar", str(SR), "-ac", "2", str(out_wav)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if tmp_sfx.exists():
        tmp_sfx.unlink()
    return {"seed": None, "summary": f"Local BGM: {local_bgm.name}", "style": style, "sfx_kit": sfx_kit}


def _write_wav(path, float_arr):
    if float_arr.ndim == 1:
        float_arr = np.column_stack((float_arr, float_arr))
    pcm = (np.clip(float_arr, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
