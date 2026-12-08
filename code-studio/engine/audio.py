# -*- coding: utf-8 -*-
"""44.1kHz 双层 BGM & 同步 SFX 音频合成引擎
支持：
1) 内置 D 小调 112 BPM 暗黑 Phonk/808 Synth BGM（含 drop_time 前蓄势与爆发 Drop）
2) assets/bgm/ 本地免版权 MP3/WAV 自动对齐混音（无缝兼容 PC 网页端 YouTube Studio 发布）
3) 全部画面精准时间戳 SFX（重击/铁壁闷响/摩擦/切日重低音/锁笼/碎裂/雨雪风声）
"""
import math
import subprocess
import wave
from pathlib import Path
import numpy as np


SR = 44100


def _midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def synthesize_dark_phonk_bgm(duration, drop_time=11.4, bpm=112.0):
    """生成 44.1kHz 暗黑电子 Phonk 铺底（808 Bass + Kick + Snare + Hi-Hat + D小调暗黑 Pad）"""
    n = int(SR * duration)
    ts = np.arange(n, dtype=np.float32) / SR
    bgm = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(777)
    noise = rng.standard_normal(n).astype(np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0  # 八分音符步进

    # D 小调暗黑和弦进行：D2(38) -> Bb1(34) -> G1(31) -> A1(33)
    bass_notes = [38, 38, 34, 34, 31, 31, 33, 33]

    # 1. 暗黑氛围 Pad（全程压抑铺底，Drop 后更丰满）
    pad = np.zeros(n, dtype=np.float32)
    chord_len = beat_sec * 4.0
    for bar_idx in range(int(duration / chord_len) + 1):
        t0 = bar_idx * chord_len
        t1 = min(duration, t0 + chord_len)
        i0, i1 = int(t0 * SR), int(t1 * SR)
        if i1 <= i0:
            continue
        root = bass_notes[(bar_idx * 2) % len(bass_notes)] + 12  # D3/Bb2/G2/A2
        lt = ts[i0:i1] - t0
        f1 = _midi_to_hz(root)
        f2 = _midi_to_hz(root + 7)
        f3 = _midi_to_hz(root + 15)  # 小十度暗黑张力
        w = (
            np.sin(2.0 * math.pi * f1 * lt) * 0.50
            + np.sin(2.0 * math.pi * f2 * lt) * 0.30
            + np.sin(2.0 * math.pi * f3 * lt) * 0.20
        )
        env = np.minimum(1.0, lt / 0.15) * np.minimum(1.0, (t1 - ts[i0:i1]) / 0.15)
        pad[i0:i1] += w * env * 0.14

    bgm += pad

    # 2. 808 Kick + Snare + Hi-Hat + 饱和 808 Bass（Drop 前克制低通，Drop 后全力爆发）
    total_steps = int(duration / step_sec)
    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        in_drop = (t_st >= drop_time)
        # Drop 前 0.8s 留出短暂呼吸吸气蓄势
        if drop_time - 0.85 <= t_st < drop_time:
            continue

        bar_step = st % 8
        # Kick 在每拍 0, 3, 4, 6（Phonk 切分律动）
        if bar_step in (0, 3, 4) or (in_drop and bar_step == 6):
            k_len = min(int(0.28 * SR), n - idx)
            lt = np.arange(k_len, dtype=np.float32) / SR
            f_k = 135.0 * np.exp(-lt * 24.0) + 42.0
            kick = np.sin(2.0 * math.pi * f_k * lt) * np.exp(-lt * 10.5)
            gain = 0.42 if in_drop else 0.24
            bgm[idx:idx + k_len] += np.tanh(kick * 1.5) * gain

        # Snare / Clap 在 2 和 6 拍
        if in_drop and bar_step in (2, 6):
            s_len = min(int(0.16 * SR), n - idx)
            lt = np.arange(s_len, dtype=np.float32) / SR
            sn = (noise[idx:idx + s_len] * 0.7 + np.sin(2.0 * math.pi * 185.0 * lt) * 0.3) * np.exp(-lt * 22.0)
            bgm[idx:idx + s_len] += sn * 0.22

        # Hi-Hat 八分音符推进
        h_len = min(int(0.05 * SR), n - idx)
        lt = np.arange(h_len, dtype=np.float32) / SR
        hh = np.convolve(noise[idx:idx + h_len], np.array([1.0, -0.9], dtype=np.float32), mode="same") * np.exp(-lt * 70.0)
        bgm[idx:idx + h_len] += hh * (0.08 if in_drop else 0.03)

        # 808 Sub Bass 跟随和弦
        if in_drop and bar_step in (0, 3, 4):
            b_len = min(int(step_sec * 1.8 * SR), n - idx)
            lt = np.arange(b_len, dtype=np.float32) / SR
            note = bass_notes[(st // 8) % len(bass_notes)]
            sub = np.sin(2.0 * math.pi * _midi_to_hz(note) * lt) * np.exp(-lt * 3.5)
            bgm[idx:idx + b_len] += np.tanh(sub * 1.4) * 0.34

    return np.tanh(bgm * 0.9)


def synthesize_satire_bgm(duration, drop_time=8.0, bpm=124.0):
    """讽刺/黑色幽默弹性滑音 Bass + 反拍响指/拍手 + 紧促律动（适合社交/职场打脸）"""
    n = int(SR * duration)
    ts = np.arange(n, dtype=np.float32) / SR
    bgm = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(1204)
    noise = rng.standard_normal(n).astype(np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0
    # E 小调跳脱低音进行：E2(40)->G2(43)->F#2(42)->B1(35)
    bass_notes = [40, 40, 43, 42, 35, 35, 43, 42]
    total_steps = int(duration / step_sec)

    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        in_drop = (t_st >= drop_time)
        bar_step = st % 8

        # 干脆 Kick 在 0, 2, 4, 6（高潮翻身密集四拍）
        if bar_step in (0, 4) or (in_drop and bar_step in (2, 6)):
            k_len = min(int(0.20 * SR), n - idx)
            lt = np.arange(k_len, dtype=np.float32) / SR
            kick = np.sin(2.0 * math.pi * (145.0 * np.exp(-lt * 26.0) + 46.0) * lt) * np.exp(-lt * 13.0)
            bgm[idx:idx + k_len] += np.tanh(kick * 1.4) * (0.38 if in_drop else 0.25)

        # 反拍清脆 Snap / Clap（在 2, 6 拍）
        if bar_step in (2, 6):
            s_len = min(int(0.11 * SR), n - idx)
            lt = np.arange(s_len, dtype=np.float32) / SR
            snap = (noise[idx:idx + s_len] * 0.6 + np.sin(2.0 * math.pi * 1180.0 * lt) * 0.4) * np.exp(-lt * 34.0)
            bgm[idx:idx + s_len] += snap * (0.28 if in_drop else 0.18)

        # 弹性 808 Pluck Bass（在 0, 3, 5, 7）
        if bar_step in (0, 3, 5) or (in_drop and bar_step == 7):
            b_len = min(int(step_sec * 1.15 * SR), n - idx)
            lt = np.arange(b_len, dtype=np.float32) / SR
            f0 = _midi_to_hz(bass_notes[(st // 2) % len(bass_notes)])
            sub = (np.sin(2.0 * math.pi * f0 * lt) + 0.35 * np.sin(4.0 * math.pi * f0 * lt)) * np.exp(-lt * 5.2)
            bgm[idx:idx + b_len] += np.tanh(sub * 1.5) * (0.34 if in_drop else 0.22)

        # 紧凑 Hi-Hat
        h_len = min(int(0.04 * SR), n - idx)
        lt = np.arange(h_len, dtype=np.float32) / SR
        hh = np.convolve(noise[idx:idx + h_len], np.array([1.0, -0.92], dtype=np.float32), mode="same") * np.exp(-lt * 85.0)
        bgm[idx:idx + h_len] += hh * (0.09 if bar_step % 2 == 1 else 0.04)

    return np.tanh(bgm * 0.92)


def synthesize_tension_bgm(duration, drop_time=12.0, bpm=128.0):
    """悬疑博弈/密室反转心跳 BGM：双脉冲心跳 + 时钟滴答 + 上扬半音张力弦乐 + 高潮重鼓"""
    n = int(SR * duration)
    ts = np.arange(n, dtype=np.float32) / SR
    bgm = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(911)
    noise = rng.standard_normal(n).astype(np.float32)

    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0
    total_steps = int(duration / step_sec)

    # 低沉暗黑 Drone + 渐升张力音
    progress = ts / max(1.0, duration)
    drone = (
        np.sin(2.0 * math.pi * _midi_to_hz(36) * ts) * 0.14
        + np.sin(2.0 * math.pi * _midi_to_hz(37) * ts) * (0.04 + 0.09 * progress)  # 半音摩擦感
    )
    bgm += drone

    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        in_drop = (t_st >= drop_time)
        bar_step = st % 8

        # 精确时钟滴答（贯穿始终营造紧迫感）
        t_len = min(int(0.035 * SR), n - idx)
        lt = np.arange(t_len, dtype=np.float32) / SR
        freq_tick = 1850.0 if (st % 2 == 0) else 1420.0
        tick = np.sin(2.0 * math.pi * freq_tick * lt) * np.exp(-lt * 95.0)
        bgm[idx:idx + t_len] += tick * (0.12 if not in_drop else 0.08)

        # 心跳双脉冲（lub-dub）
        if bar_step in (0, 1, 4, 5):
            hb_len = min(int(0.22 * SR), n - idx)
            lt = np.arange(hb_len, dtype=np.float32) / SR
            amp_hb = 0.34 if bar_step in (0, 4) else 0.22
            hb = np.sin(2.0 * math.pi * (88.0 * np.exp(-lt * 16.0) + 38.0) * lt) * np.exp(-lt * 11.5)
            bgm[idx:idx + hb_len] += np.tanh(hb * 1.6) * amp_hb

        # Drop 后工业重击 Snare + 重低音冲击
        if in_drop and bar_step in (2, 6):
            s_len = min(int(0.18 * SR), n - idx)
            lt = np.arange(s_len, dtype=np.float32) / SR
            sn = (noise[idx:idx + s_len] * 0.8 + np.sin(2.0 * math.pi * 165.0 * lt) * 0.3) * np.exp(-lt * 18.0)
            bgm[idx:idx + s_len] += sn * 0.28

    return np.tanh(bgm * 0.92)


def synthesize_sfx_track(duration, sfx_events, weather_spans):
    """合成全部精准时间戳物理 SFX 与环境天气底噪"""
    n = int(SR * duration)
    sfx = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(2026)
    white = rng.standard_normal(n).astype(np.float32)
    pink = np.convolve(white, np.ones(14, dtype=np.float32) / 14.0, mode="same")
    rain_hiss = np.convolve(white, np.array([1.0, -0.72], dtype=np.float32), mode="same")

    # 1. 环境天气包络
    env_rain = np.zeros(n, dtype=np.float32)
    env_blizz = np.zeros(n, dtype=np.float32)
    ts = np.arange(n, dtype=np.float32) / SR
    for t0, t1, wtype in weather_spans:
        mask = (ts >= t0) & (ts < t1)
        if wtype == "rain":
            env_rain[mask] = 0.08
        elif wtype == "heavy_rain":
            env_rain[mask] = 0.17
        elif wtype == "blizzard":
            env_blizz[mask] = 0.20

    sfx += rain_hiss * env_rain + pink * env_blizz + pink * 0.02

    # 2. 离散事件音效
    for ev in sfx_events:
        kind = ev.get("kind", "punch")
        t0 = float(ev.get("time", 0.0))
        amp = float(ev.get("amp", 0.8))
        idx = int(t0 * SR)
        if idx < 0 or idx >= n:
            continue

        if kind in ("punch", "hit"):
            ds = min(int(0.16 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            thud = np.sin(2.0 * math.pi * (128.0 * np.exp(-lt * 22.0)) * lt) * np.exp(-lt * 25.0)
            clang = np.sin(2.0 * math.pi * 610.0 * lt) * np.exp(-lt * 46.0) * 0.22
            burst = white[idx:idx + ds] * np.exp(-lt * 55.0) * 0.30
            sfx[idx:idx + ds] += (thud * 0.55 + clang + burst) * amp

        elif kind in ("boom", "slam"):
            ds = min(int(0.85 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            boom = np.sin(2.0 * math.pi * (82.0 * np.exp(-lt * 3.8)) * lt) * np.exp(-lt * 3.2)
            sfx[idx:idx + ds] += boom * amp

        elif kind in ("crack", "shatter", "break"):
            ds = min(int(0.90 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            crash = (pink[idx:idx + ds] * 1.35 + np.sin(2.0 * math.pi * 65.0 * np.exp(-lt * 4.5) * lt)) * np.exp(-lt * 3.8)
            sfx[idx:idx + ds] += crash * amp

        elif kind in ("cage_lock", "door_shut"):
            ds = min(int(0.35 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            clank = (np.sin(2.0 * math.pi * 290.0 * lt) * 0.5 + np.sin(2.0 * math.pi * 510.0 * lt) * 0.3) * np.exp(-lt * 16.0)
            sfx[idx:idx + ds] += clank * amp

        elif kind == "footstep":
            ds = min(int(0.08 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            step_s = (pink[idx:idx + ds] * 0.8 + np.sin(2.0 * math.pi * 95.0 * lt) * 0.5) * np.exp(-lt * 45.0)
            sfx[idx:idx + ds] += step_s * amp * 0.45

        elif kind == "vine_boom":
            ds = min(int(1.05 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            sub = np.sin(2.0 * math.pi * (96.0 * np.exp(-lt * 5.5) + 34.0) * lt) * np.exp(-lt * 2.6)
            hit = pink[idx:idx + ds] * np.exp(-lt * 18.0) * 0.45
            sfx[idx:idx + ds] += np.tanh((sub * 0.95 + hit) * 1.4) * amp

        elif kind == "whoosh":
            ds = min(int(0.24 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            env = np.sin(math.pi * lt / max(1e-4, ds / SR))
            wh = np.convolve(white[idx:idx + ds], np.array([1.0, -0.6], dtype=np.float32), mode="same") * env
            sfx[idx:idx + ds] += wh * amp * 0.42

        elif kind == "pop":
            ds = min(int(0.09 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            pop_w = np.sin(2.0 * math.pi * (380.0 + 520.0 * lt * 10.0) * lt) * np.exp(-lt * 48.0)
            sfx[idx:idx + ds] += pop_w * amp * 0.55

        elif kind == "button_click":
            ds = min(int(0.14 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            clk = (np.sin(2.0 * math.pi * 920.0 * lt) * 0.5 + np.sin(2.0 * math.pi * 240.0 * lt) * 0.6) * np.exp(-lt * 34.0)
            sfx[idx:idx + ds] += clk * amp * 0.75

        elif kind == "alarm":
            ds = min(int(0.45 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            f_al = 740.0 + 220.0 * np.sin(2.0 * math.pi * 6.0 * lt)
            al = np.sin(2.0 * math.pi * f_al * lt) * np.exp(-lt * 3.5)
            sfx[idx:idx + ds] += np.tanh(al * 1.2) * amp * 0.38

        elif kind == "cash":
            ds = min(int(0.32 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            c1 = np.sin(2.0 * math.pi * 1568.0 * lt) * np.exp(-lt * 16.0)
            c2 = np.where(lt > 0.06, np.sin(2.0 * math.pi * 2093.0 * (lt - 0.06)) * np.exp(-(lt - 0.06) * 14.0), 0.0)
            sfx[idx:idx + ds] += (c1 + c2) * amp * 0.42

        elif kind == "kick":
            ds = min(int(0.28 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            k_hit = np.sin(2.0 * math.pi * (175.0 * np.exp(-lt * 18.0) + 42.0) * lt) * np.exp(-lt * 12.0)
            k_snap = white[idx:idx + ds] * np.exp(-lt * 38.0) * 0.55
            sfx[idx:idx + ds] += np.tanh((k_hit + k_snap) * 1.4) * amp

        elif kind == "splash":
            ds = min(int(0.65 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            sp = (pink[idx:idx + ds] * 1.2 + white[idx:idx + ds] * 0.5) * np.exp(-lt * 4.8)
            sfx[idx:idx + ds] += sp * amp * 0.65

        elif kind == "heartbeat":
            ds = min(int(0.45 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            b1 = np.sin(2.0 * math.pi * 62.0 * lt) * np.exp(-lt * 16.0)
            b2 = np.where(lt > 0.16, np.sin(2.0 * math.pi * 55.0 * (lt - 0.16)) * np.exp(-(lt - 0.16) * 14.0), 0.0) * 0.75
            sfx[idx:idx + ds] += np.tanh((b1 + b2) * 1.6) * amp

        elif kind == "unlock":
            ds = min(int(0.26 * SR), n - idx)
            lt = np.arange(ds, dtype=np.float32) / SR
            u1 = np.sin(2.0 * math.pi * 1320.0 * lt) * np.exp(-lt * 22.0)
            u2 = np.where(lt > 0.08, np.sin(2.0 * math.pi * 1980.0 * (lt - 0.08)) * np.exp(-(lt - 0.08) * 18.0), 0.0)
            sfx[idx:idx + ds] += (u1 + u2) * amp * 0.50

    return sfx


def resolve_bgm_file(bgm_cfg, studio_root):
    if not bgm_cfg or bgm_cfg in ("none", "synth"):
        return None
    bgm_dir = Path(studio_root) / "assets" / "bgm"
    if bgm_cfg == "auto":
        if bgm_dir.is_dir():
            files = sorted([p for p in bgm_dir.iterdir() if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg")])
            if files:
                return files[0]
        return None
    p = Path(bgm_cfg)
    if not p.is_absolute():
        p = Path(studio_root) / bgm_cfg
    return p if p.is_file() else None


def build_final_audio_wav(duration, sfx_events, weather_spans, audio_cfg, out_wav, ffmpeg_exe, studio_root):
    """生成最终单路或混音好的 44.1kHz WAV 供视频编码直接封装"""
    sfx_arr = synthesize_sfx_track(duration, sfx_events, weather_spans)
    bgm_mode = (audio_cfg or {}).get("bgm", "synth")
    bgm_vol = float((audio_cfg or {}).get("bgm_volume", 0.38))
    drop_time = float((audio_cfg or {}).get("drop_time", 10.5))
    bpm = float((audio_cfg or {}).get("bpm", 112.0))

    local_bgm = resolve_bgm_file(bgm_mode, studio_root)
    if local_bgm is None and bgm_mode in ("synth", "auto"):
        style = (audio_cfg or {}).get("style", "phonk")
        if style == "satire":
            bgm_arr = synthesize_satire_bgm(duration, drop_time=drop_time, bpm=bpm)
        elif style == "tension":
            bgm_arr = synthesize_tension_bgm(duration, drop_time=drop_time, bpm=bpm)
        else:
            bgm_arr = synthesize_dark_phonk_bgm(duration, drop_time=drop_time, bpm=bpm)
        mix = np.tanh(sfx_arr * 0.85 + bgm_arr * (bgm_vol * 1.45))
        _write_wav(out_wav, mix)
        return

    if local_bgm is None:
        # 纯净音效模式
        _write_wav(out_wav, np.tanh(sfx_arr * 0.92))
        return

    # 使用本地免版权 BGM 通过 FFmpeg amix 压混
    tmp_sfx = Path(out_wav).with_name("_tmp_sfx_only.wav")
    _write_wav(tmp_sfx, np.tanh(sfx_arr * 0.92))
    cmd = [
        ffmpeg_exe, "-y",
        "-i", str(tmp_sfx),
        "-stream_loop", "-1", "-i", str(local_bgm),
        "-filter_complex",
        f"[1:a]atrim=0:{duration:.2f},volume={bgm_vol:.2f}[bgm];[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[out]",
        "-map", "[out]", "-ar", str(SR), "-ac", "1", str(out_wav)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if tmp_sfx.exists():
        tmp_sfx.unlink()


def _write_wav(path, float_arr):
    pcm = (np.clip(float_arr, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
