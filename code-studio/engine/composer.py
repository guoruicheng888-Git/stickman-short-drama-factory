# -*- coding: utf-8 -*-
"""V3 无限程序化动态卡点作曲引擎 (Procedural Beat-Synced Score Engine)
特性：
1) 12 调性 x 5 种暗黑情绪音阶 x 8 套和弦进行 x 程序化动机生成 x 8 套乐器音色 x 6 套鼓组律动
2) 全自动剧情读谱 (Auto-Cue Director)：扫描镜头震屏/转场/爆破/水下/结局，自动安排停拍抽空、反向吸气与毫秒级爆发 Drop
3) 侧链抽吸压缩 (Sidechain Pumping)、手机扬声器低频谐波增强、水下低通暗化与立体声大厅混响
"""
import hashlib
import math
import numpy as np

SR = 44100

# 12 暗黑根音区间（D2=38 居中上下覆盖 C2..B2）
ROOT_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
ROOT_MIDIS = [36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47]

# 5 种极具辨识度的暗黑/情绪音阶
SCALES = {
    "aeolian":        [0, 2, 3, 5, 7, 8, 10],   # 自然小调（经典暗黑叙事）
    "phrygian":       [0, 1, 3, 5, 7, 8, 10],   # 弗里吉亚（异域极度压迫/暗杀感）
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],   # 和声小调（宿命/戏剧张力）
    "dorian":         [0, 2, 3, 5, 7, 9, 10],   # 多利亚（冷峻都市/黑色幽默）
    "minor_pent":     [0, 3, 5, 7, 10],         # 小调五声（硬核直给洗脑 Hook）
}

# 8 套 4 小节和弦级数偏移（以音阶内音索引或半音偏移为主）
PROGRESSIONS = [
    [0, 8, 5, 7],    # i - VI - iv - v（标准暗黑史诗）
    [0, 8, 10, 7],   # i - VI - VII - v（燃向递进）
    [0, 1, 0, 7],    # i - bII - i - v（极度悬疑惊悚）
    [0, 5, 8, 7],    # i - iv - VI - V（撕裂反转）
    [0, 3, 8, 10],   # i - III - VI - VII（孤独觉醒升华）
    [0, 7, 5, 3],    # i - v - iv - III（步步坠落/宿命）
    [0, 10, 8, 7],   # i - VII - VI - V（经典的安达卢西亚下行命运线）
    [0, 0, 5, 1],    # i - i - iv - bII（高压博弈对峙）
]

LEAD_TIMBRES = (
    "fm_cowbell",
    "concert_piano",
    "dark_bell",
    "plucked_strings",
    "synth_brass",
    "cyber_arp",
    "deep_cello",
    "choir_pad",
)

DRUM_GROOVES = (
    "trap_sync",
    "phonk_bounce",
    "industrial_4x4",
    "halftime_epic",
    "clock_heartbeat",
    "minimal_snap",
)

# 对旧 8 种风格标签的基因偏置，保持兼容且同标签不同 seed 每次仍然不重样！
STYLE_BIASES = {
    "phonk":        {"scales": ["phrygian", "minor_pent", "aeolian"], "timbres": ["fm_cowbell", "dark_bell"], "grooves": ["phonk_bounce", "trap_sync"], "bpm": (110, 128)},
    "satire":       {"scales": ["dorian", "harmonic_minor"], "timbres": ["plucked_strings", "dark_bell"], "grooves": ["minimal_snap", "phonk_bounce"], "bpm": (118, 134)},
    "tension":      {"scales": ["phrygian", "harmonic_minor"], "timbres": ["concert_piano", "dark_bell"], "grooves": ["clock_heartbeat", "minimal_snap"], "bpm": (116, 132)},
    "sad_piano":    {"scales": ["aeolian", "dorian"], "timbres": ["concert_piano", "deep_cello"], "grooves": ["halftime_epic", "minimal_snap"], "bpm": (78, 96)},
    "cyber_glitch": {"scales": ["phrygian", "minor_pent"], "timbres": ["cyber_arp", "fm_cowbell"], "grooves": ["industrial_4x4", "trap_sync"], "bpm": (126, 142)},
    "epic_braam":   {"scales": ["aeolian", "harmonic_minor"], "timbres": ["synth_brass", "choir_pad"], "grooves": ["halftime_epic", "industrial_4x4"], "bpm": (96, 118)},
    "dark_trap":    {"scales": ["minor_pent", "harmonic_minor"], "timbres": ["dark_bell", "concert_piano"], "grooves": ["trap_sync", "phonk_bounce"], "bpm": (124, 142)},
    "horror_drone": {"scales": ["phrygian", "harmonic_minor"], "timbres": ["deep_cello", "choir_pad"], "grooves": ["clock_heartbeat", "halftime_epic"], "bpm": (86, 104)},
}


def _midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def _stereoize(mono, delay_ms=11.0, width=0.40):
    n = len(mono)
    d = max(1, int(SR * delay_ms / 1000.0))
    left = mono.copy()
    right = np.zeros_like(mono)
    if d < n:
        right[d:] = mono[:-d]
    diff = (left - right) * (width * 0.35)
    out = np.empty((n, 2), dtype=np.float32)
    out[:, 0] = left + diff
    out[:, 1] = right - diff
    return out


def _add_reverb(stereo, taps=((0.043, 0.22), (0.089, 0.15), (0.163, 0.09))):
    n = stereo.shape[0]
    wet = np.zeros_like(stereo)
    for sec, gain in taps:
        d = int(SR * sec)
        if 0 < d < n:
            wet[d:, 0] += stereo[:-d, 1] * gain
            wet[d:, 1] += stereo[:-d, 0] * gain
    return stereo + wet


def _add_pan(buf_st, idx, mono_wave, pan=0.0):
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


def _render_lead_note(lt, freq, timbre, dur_scale=1.0):
    att = np.minimum(1.0, lt / 0.006)
    if timbre == "fm_cowbell":
        w = np.sin(2.0 * math.pi * freq * lt) * 0.62 + np.sin(2.0 * math.pi * (freq * 1.483) * lt) * 0.45
        return np.tanh(w * 2.1) * att * np.exp(-lt * (12.0 / dur_scale))
    elif timbre == "concert_piano":
        w = (
            np.sin(2.0 * math.pi * freq * lt) * 0.60 * np.exp(-lt * (2.3 / dur_scale))
            + np.sin(2.0 * math.pi * (freq * 2.0) * lt) * 0.28 * np.exp(-lt * (4.8 / dur_scale))
            + np.sin(2.0 * math.pi * (freq * 3.0) * lt) * 0.14 * np.exp(-lt * 8.5)
        )
        return w * att
    elif timbre == "dark_bell":
        w = np.sin(2.0 * math.pi * freq * lt) + 0.36 * np.sin(2.0 * math.pi * (freq * 2.756) * lt) * np.exp(-lt * 13.0)
        return w * att * np.exp(-lt * (5.0 / dur_scale))
    elif timbre == "plucked_strings":
        f_sl = freq * (1.0 + 0.025 * np.exp(-lt * 32.0))
        w = np.sin(2.0 * math.pi * f_sl * lt) + 0.42 * np.sin(4.0 * math.pi * f_sl * lt) * np.exp(-lt * 16.0)
        return w * att * np.exp(-lt * (9.5 / dur_scale))
    elif timbre == "synth_brass":
        s = np.zeros_like(lt)
        for dt_r, a in ((0.994, 0.36), (1.0, 0.48), (1.006, 0.36), (2.002, 0.22)):
            s += (2.0 * ((freq * dt_r * lt) % 1.0) - 1.0) * a
        return np.tanh(s * 1.35) * np.minimum(1.0, lt / 0.045) * np.exp(-lt * (2.6 / dur_scale))
    elif timbre == "cyber_arp":
        ph = (freq * lt) % 1.0
        saw = (2.0 * ph - 1.0) * 0.58 + np.sin(2.0 * math.pi * freq * lt) * 0.42
        return np.tanh(saw * 1.45) * att * np.exp(-lt * (8.5 / dur_scale))
    elif timbre == "deep_cello":
        vib = 1.0 + 0.004 * np.sin(2.0 * math.pi * 5.2 * lt)
        w = np.sin(2.0 * math.pi * freq * vib * lt) * 0.65 + np.sin(2.0 * math.pi * (freq * 2.0) * lt) * 0.28
        return w * np.minimum(1.0, lt / 0.09) * np.exp(-lt * (2.1 / dur_scale))
    else:  # choir_pad
        vib1 = 1.0 + 0.003 * np.sin(2.0 * math.pi * 4.2 * lt)
        vib2 = 0.996 + 0.003 * np.cos(2.0 * math.pi * 3.8 * lt)
        w = (
            np.sin(2.0 * math.pi * freq * vib1 * lt) * 0.52
            + np.sin(2.0 * math.pi * freq * vib2 * lt) * 0.48
            + np.sin(2.0 * math.pi * freq * 1.5 * lt) * 0.16
        )
        return w * np.minimum(1.0, lt / 0.14) * np.exp(-lt * (1.8 / dur_scale))


def extract_music_timeline(script, prep):
    """自动扫描任意舞台剧本的时间轴、镜头氛围、震屏/爆破事件，生成精准卡点乐谱结构"""
    stage = script.get("stage", "director")
    duration = float(prep.get("duration", script.get("duration", 45.0)))
    sections = []
    hit_points = []
    cut_windows = []

    if stage == "director":
        pace = float(prep.get("pace", script.get("pace", 1.0)))
        timeline = prep.get("timeline", [])
        n_shots = len(timeline)
        for item in timeline:
            idx = item["index"]
            t0 = float(item["t_start"])
            t1 = float(item["t_end"])
            sh = item["shot"]
            cue = sh.get("music_cue", "auto")
            bg = sh.get("bg_style", "dark_night")
            shakes = sh.get("shakes", [])
            bursts = sh.get("bursts", [])
            trans = sh.get("transition_in", "hard_cut")

            max_amp = max([float(sk[1]) for sk in shakes], default=0.0)
            has_climax = (max_amp >= 20.0) or bool(bursts) or trans in ("flash_red", "flash_white")

            # 收集精确震屏卡点与爆破卡点
            for sk in shakes:
                t_hit = t0 + float(sk[0]) / pace
                amp = float(sk[1])
                strength = min(1.3, max(0.5, amp / 24.0))
                hit_points.append((t_hit, strength))
                if amp >= 22.0 and t_hit > 0.6:
                    cut_windows.append((max(0.0, t_hit - 0.26), t_hit))
            for br in bursts:
                t_hit = t0 + float(br["time"]) / pace
                hit_points.append((t_hit, 1.05))
                if t_hit > 0.8:
                    cut_windows.append((max(0.0, t_hit - 0.26), t_hit))

            if cue != "auto":
                mode = "climax" if cue == "drop" else cue
            elif idx == 0 and t0 < 3.0:
                mode = "hook"
            elif bg == "underwater":
                mode = "submerged"
            elif idx == n_shots - 1 and not shakes:
                mode = "outro"
            elif has_climax:
                mode = "climax"
            else:
                mode = "build"
            sections.append((t0, t1, mode))
    else:
        # V1 三大舞台自动读谱
        drop_t = float(script.get("audio", {}).get("drop_time", duration * 0.26))
        sections.append((0.0, min(3.2, drop_t), "hook"))
        if drop_t > 3.2:
            sections.append((3.2, drop_t, "build"))
        outro_t = max(drop_t + 2.0, duration - 4.2)
        sections.append((drop_t, outro_t, "climax"))
        sections.append((outro_t, duration, "outro"))
        hit_points.append((drop_t, 1.1))
        if drop_t > 1.0:
            cut_windows.append((drop_t - 0.30, drop_t))

        for sk in script.get("shakes", []):
            t_hit = float(sk[0])
            amp = float(sk[2]) if len(sk) >= 3 else 10.0
            hit_points.append((t_hit, min(1.2, max(0.5, amp / 12.0))))
            if amp >= 11.0 and t_hit > 1.0:
                cut_windows.append((t_hit - 0.24, t_hit))
        for b in script.get("burst_events", script.get("bursts", [])):
            t_hit = float(b["time"])
            hit_points.append((t_hit, 1.15))
            if t_hit > 1.0:
                cut_windows.append((t_hit - 0.26, t_hit))

    # 合并去重接近的停拍抽空窗口和冲击点
    hit_points.sort(key=lambda x: x[0])
    merged_hits = []
    for th, st in hit_points:
        if not merged_hits or th - merged_hits[-1][0] > 0.35:
            merged_hits.append([th, st])
        else:
            merged_hits[-1][1] = max(merged_hits[-1][1], st)

    cut_windows.sort(key=lambda x: x[0])
    merged_cuts = []
    for c0, c1 in cut_windows:
        if not merged_cuts or c0 > merged_cuts[-1][1] + 0.15:
            merged_cuts.append([c0, c1])
        else:
            merged_cuts[-1][1] = max(merged_cuts[-1][1], c1)

    return {
        "sections": sections or [(0.0, duration, "build")],
        "hit_points": [(float(a), float(b)) for a, b in merged_hits],
        "cut_windows": [(float(a), float(b)) for a, b in merged_cuts],
    }


def generate_music_genome(seed, style_hint="auto", user_bpm=None):
    """按随机种子从乐理基因池现场生成一套唯一专属的主题与编曲基因"""
    rng = np.random.default_rng(int(seed) & 0xFFFFFFFF)
    bias = STYLE_BIASES.get(str(style_hint).lower())

    root_idx = int(rng.integers(0, len(ROOT_MIDIS)))
    root_midi = ROOT_MIDIS[root_idx]
    root_name = ROOT_NAMES[root_idx]

    scale_name = str(rng.choice(bias["scales"])) if bias else str(rng.choice(list(SCALES.keys())))
    scale = SCALES[scale_name]
    progression = PROGRESSIONS[int(rng.integers(0, len(PROGRESSIONS)))]

    timbre = str(rng.choice(bias["timbres"])) if bias else str(rng.choice(LEAD_TIMBRES))
    groove = str(rng.choice(bias["grooves"])) if bias else str(rng.choice(DRUM_GROOVES))
    pad_timbre = "deep_cello" if timbre in ("concert_piano", "plucked_strings") else "choir_pad"

    if user_bpm is not None:
        bpm = float(user_bpm)
    elif bias:
        bpm = float(rng.integers(bias["bpm"][0], bias["bpm"][1] + 1))
    else:
        bpm = float(rng.integers(94, 138))

    # 基于音阶生成 2 组 8 步好听主题动机 (每步为 None 或相对和弦主音的音阶步进 + 八度)
    def _make_motif(density):
        motif = []
        cur_deg = 0
        for step_i in range(8):
            if step_i == 0:
                motif.append((0, 24))  # 首拍稳落主和弦八度
            elif rng.random() > density:
                motif.append(None)     # 留白呼吸感，绝不乱堆音符
            else:
                jump = int(rng.choice([-2, -1, 0, 1, 2, 3]))
                cur_deg = max(-2, min(len(scale) + 2, cur_deg + jump))
                semi = scale[cur_deg % len(scale)] + (12 * (cur_deg // len(scale)))
                motif.append((semi, 24))
        return motif

    motif_a = _make_motif(float(rng.uniform(0.55, 0.80)))
    motif_b = _make_motif(float(rng.uniform(0.65, 0.90)))

    summary = f"seed={seed} | {root_name} {scale_name} | {int(bpm)}BPM | lead={timbre} | groove={groove}"
    return {
        "seed": int(seed),
        "root_midi": root_midi,
        "root_name": root_name,
        "scale_name": scale_name,
        "scale": scale,
        "progression": progression,
        "timbre": timbre,
        "pad_timbre": pad_timbre,
        "groove": groove,
        "bpm": bpm,
        "motif_a": motif_a,
        "motif_b": motif_b,
        "summary": summary,
    }


def _section_at(sections, t):
    for t0, t1, mode in sections:
        if t0 <= t < t1:
            return mode
    return sections[-1][2] if sections else "build"


def compose_dynamic_score(duration, timeline_info, seed=777, style_hint="auto", bpm=None):
    """44.1kHz 真立体声动态卡点编曲与混音合成（耗时 <1.5s）"""
    genome = generate_music_genome(seed, style_hint=style_hint, user_bpm=bpm)
    n = int(SR * duration)
    ts = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(genome["seed"] ^ 0xA5A5)
    noise = rng.standard_normal(n).astype(np.float32)

    sections = timeline_info.get("sections", [(0.0, duration, "build")])
    hit_points = timeline_info.get("hit_points", [])
    cut_windows = timeline_info.get("cut_windows", [])

    beat_sec = 60.0 / genome["bpm"]
    step_sec = beat_sec / 2.0  # 八分音符步进
    bar_len = step_sec * 8.0
    total_steps = int(duration / step_sec) + 1

    pad_st = np.zeros((n, 2), dtype=np.float32)
    bass_st = np.zeros((n, 2), dtype=np.float32)
    lead_st = np.zeros((n, 2), dtype=np.float32)
    drum_st = np.zeros((n, 2), dtype=np.float32)
    kick_times = []

    # 1. Pad 暗黑氛围和弦铺底（按 4 小节和弦进行）
    prog = genome["progression"]
    root_m = genome["root_midi"]
    for bar_i in range(int(duration / bar_len) + 1):
        t0 = bar_i * bar_len
        t1 = min(duration, t0 + bar_len)
        i0, i1 = int(t0 * SR), int(t1 * SR)
        if i1 <= i0:
            continue
        chord_root = root_m + prog[bar_i % len(prog)] + 12
        lt = ts[i0:i1] - t0
        # 三和弦（根音 + 小三度/音阶三度 + 纯五度）
        third = genome["scale"][2 % len(genome["scale"])]
        w = (
            _render_lead_note(lt, _midi_to_hz(chord_root), genome["pad_timbre"], dur_scale=3.0) * 0.45
            + _render_lead_note(lt, _midi_to_hz(chord_root + third), genome["pad_timbre"], dur_scale=3.0) * 0.25
            + _render_lead_note(lt, _midi_to_hz(chord_root + 7), genome["pad_timbre"], dur_scale=3.0) * 0.25
        )
        env = np.minimum(1.0, lt / 0.18) * np.minimum(1.0, (t1 - ts[i0:i1]) / 0.18)
        pad_st[i0:i1] += _stereoize(w * env * 0.24, delay_ms=14.0, width=0.55)

    # 2. 按八分音符步进编曲：Bass + 主题旋律 + 鼓组
    groove = genome["groove"]
    for st in range(total_steps):
        t_st = st * step_sec
        idx = int(t_st * SR)
        if idx >= n:
            break
        mode = _section_at(sections, t_st)
        if mode == "silence":
            continue
        if any(c0 <= t_st < c1 for c0, c1 in cut_windows):
            continue

        bar_i = st // 8
        bs = st % 8
        chord_off = prog[bar_i % len(prog)]
        cur_root = root_m + chord_off

        is_intense = mode in ("hook", "climax")
        is_calm = mode in ("calm", "outro")

        # (A) 主奏主题动机（奇偶小节交替 A/B 动机保持新鲜但记忆点稳固）
        motif = genome["motif_a"] if (bar_i % 2 == 0) else genome["motif_b"]
        note_spec = motif[bs]
        if note_spec is not None and not (mode == "outro" and bs > 4):
            semi_off, oct_up = note_spec
            m_len = min(int(step_sec * 2.6 * SR), n - idx)
            lt = np.arange(m_len, dtype=np.float32) / SR
            f_note = _midi_to_hz(cur_root + semi_off + oct_up)
            lead_w = _render_lead_note(lt, f_note, genome["timbre"], dur_scale=1.25 if is_intense else 1.0)
            gain_l = 0.25 if is_intense else (0.14 if is_calm else 0.19)
            _add_pan(lead_st, idx, lead_w * gain_l, pan=math.sin(st * 0.55) * 0.35)
            # 高潮自动八度叠奏拉高燃感
            if is_intense and bs in (0, 3, 6):
                lead_hi = _render_lead_note(lt, f_note * 2.0, genome["timbre"], dur_scale=0.9)
                _add_pan(lead_st, idx, lead_hi * 0.11, pan=-math.sin(st * 0.55) * 0.45)

        # (B) 手机外放也能听清的饱和 808 Sub Bass（含 2 次泛音谐波）
        play_bass = (not is_calm) and (
            (bs in (0, 3, 4))
            or (groove == "industrial_4x4" and bs in (0, 2, 4, 6))
            or (is_intense and bs == 6)
        )
        if play_bass:
            b_len = min(int(step_sec * 1.75 * SR), n - idx)
            lt = np.arange(b_len, dtype=np.float32) / SR
            fb = _midi_to_hz(cur_root)
            sub = np.sin(2.0 * math.pi * fb * lt) * 0.80 + np.sin(4.0 * math.pi * fb * lt) * 0.28
            sub = np.tanh(sub * 1.55) * np.exp(-lt * 3.4) * np.minimum(1.0, lt / 0.008)
            _add_pan(bass_st, idx, sub * (0.34 if is_intense else 0.23), pan=0.0)

        # (C) 6 套鼓组律动（outro/calm 自动撤鼓留白）
        if is_calm:
            continue

        kick_hit = False
        snare_hit = False
        if groove == "phonk_bounce":
            kick_hit = bs in (0, 3, 4) or (is_intense and bs == 6)
            snare_hit = bs in (2, 6)
        elif groove == "trap_sync":
            kick_hit = bs in (0, 5) or (is_intense and bs == 3)
            snare_hit = bs == 4
        elif groove == "industrial_4x4":
            kick_hit = bs in (0, 2, 4, 6)
            snare_hit = bs in (2, 6) and is_intense
        elif groove == "halftime_epic":
            kick_hit = bs in (0, 3) or (is_intense and bs == 6)
            snare_hit = bs == 4
        elif groove == "clock_heartbeat":
            kick_hit = bs in (0, 1, 4, 5)
            snare_hit = bs in (2, 6) and is_intense
        else:  # minimal_snap
            kick_hit = bs in (0, 4)
            snare_hit = bs in (2, 6)

        if kick_hit:
            kick_times.append(t_st)
            k_len = min(int(0.24 * SR), n - idx)
            lt = np.arange(k_len, dtype=np.float32) / SR
            fk = 152.0 * np.exp(-lt * 26.0) + 42.0
            kick = np.sin(2.0 * math.pi * fk * lt) * np.exp(-lt * 11.5)
            _add_pan(drum_st, idx, np.tanh(kick * 1.65) * (0.42 if is_intense else 0.30), pan=0.0)

        if snare_hit:
            s_len = min(int(0.14 * SR), n - idx)
            lt = np.arange(s_len, dtype=np.float32) / SR
            snap_tone = np.sin(2.0 * math.pi * (980.0 if groove == "minimal_snap" else 190.0) * lt) * 0.35
            sn = (noise[idx:idx + s_len] * 0.72 + snap_tone) * np.exp(-lt * 24.0)
            _add_pan(drum_st, idx, sn * (0.27 if is_intense else 0.18), pan=0.14)

        # 秒表滴答 / Hi-Hat 滚奏
        if groove == "clock_heartbeat":
            t_len = min(int(0.032 * SR), n - idx)
            lt = np.arange(t_len, dtype=np.float32) / SR
            tick = np.sin(2.0 * math.pi * (1900.0 if st % 2 == 0 else 1440.0) * lt) * np.exp(-lt * 95.0)
            _add_pan(drum_st, idx, tick * 0.11, pan=-0.38 if st % 2 else 0.38)
        else:
            rolls = 2 if (is_intense and bs in (3, 7)) else 1
            for rj in range(rolls):
                r_idx = idx + int(rj * step_sec * 0.5 * SR)
                if r_idx >= n:
                    break
                h_len = min(int(0.04 * SR), n - r_idx)
                lt = np.arange(h_len, dtype=np.float32) / SR
                hh = np.convolve(noise[r_idx:r_idx + h_len], np.array([1.0, -0.92], dtype=np.float32), mode="same") * np.exp(-lt * 80.0)
                _add_pan(drum_st, r_idx, hh * (0.09 if is_intense else 0.045), pan=0.38 if bs % 2 else -0.38)

    # 3. 剧情精确卡点：在停拍窗口加反向吸气，并在精确 hit_points 毫秒处砸下爆发 Drop
    for c0, c1 in cut_windows:
        i0, i1 = max(0, int(c0 * SR)), min(n, int(c1 * SR))
        if i1 - i0 > 20:
            lt = np.arange(i1 - i0, dtype=np.float32) / SR
            prog_c = lt / max(1e-4, (i1 - i0) / SR)
            sw = np.convolve(noise[i0:i1], np.array([1.0, -0.65], dtype=np.float32), mode="same") * (prog_c ** 2.6) * 0.24
            lead_st[i0:i1, 0] += sw * 0.8
            lead_st[i0:i1, 1] += sw * 1.2

    for t_hit, strength in hit_points:
        idx = int(t_hit * SR)
        if 0 <= idx < n:
            kick_times.append(t_hit)
            # 强力卡点 Sub-Drop + 高潮主音八度炸裂
            d_len = min(int(0.65 * SR), n - idx)
            lt = np.arange(d_len, dtype=np.float32) / SR
            sub_drop = np.sin(2.0 * math.pi * (120.0 * np.exp(-lt * 9.0) + 36.0) * lt) * np.exp(-lt * 4.5)
            crash = np.convolve(noise[idx:idx + d_len], np.array([1.0, -0.5], dtype=np.float32), mode="same") * np.exp(-lt * 7.5) * 0.25
            _add_pan(drum_st, idx, np.tanh((sub_drop * 0.75 + crash) * 1.3) * min(0.55, 0.36 * strength), pan=0.0)
            bar_i = int(t_hit / max(0.1, bar_len))
            f_hit = _midi_to_hz(root_m + prog[bar_i % len(prog)] + 24)
            stinger = _render_lead_note(lt, f_hit, "synth_brass", dur_scale=1.1)
            lead_st[idx:idx + d_len] += _stereoize(stinger * min(0.28, 0.20 * strength), delay_ms=12.0, width=0.5)

    # 4. Sidechain 侧链抽吸压缩（Pad 与 Bass 随 Kick 呼吸避让）
    duck_env = np.ones(n, dtype=np.float32)
    dk_len = int(0.22 * SR)
    dk_curve = 1.0 - 0.52 * np.exp(-np.arange(dk_len, dtype=np.float32) / (0.095 * SR))
    for kt in kick_times:
        k_idx = int(kt * SR)
        if 0 <= k_idx < n:
            k_end = min(n, k_idx + dk_len)
            duck_env[k_idx:k_end] = np.minimum(duck_env[k_idx:k_end], dk_curve[:k_end - k_idx])

    pad_st *= duck_env[:, None]
    bass_st *= duck_env[:, None]

    # 5. 水下/蓄势段低通暗化（仅 submerged 段）
    mix_st = pad_st + bass_st + lead_st + drum_st
    lpf_kernel = np.ones(18, dtype=np.float32) / 18.0
    for t0, t1, mode in sections:
        if mode == "submerged":
            i0, i1 = max(0, int(t0 * SR)), min(n, int(t1 * SR))
            if i1 - i0 > 40:
                mix_st[i0:i1, 0] = np.convolve(mix_st[i0:i1, 0], lpf_kernel, mode="same") * 0.82
                mix_st[i0:i1, 1] = np.convolve(mix_st[i0:i1, 1], lpf_kernel, mode="same") * 0.82

    # 6. 立体声大厅混响 + 柔和结尾淡出 + 母带软限幅
    mix_st = _add_reverb(mix_st)
    fade = min(n, int(0.95 * SR))
    if fade > 0:
        mix_st[n - fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]

    return np.tanh(mix_st * 0.92).astype(np.float32), genome


def deterministic_seed_from_key(key_str):
    return int(hashlib.md5(str(key_str).encode("utf-8")).hexdigest()[:8], 16)
