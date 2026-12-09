# 轻量模型专用 · V2 自由分镜导演 JSON 出稿指南（省 5 倍 Pro 额度量产手册）

> 日常产出新视频时，请直接用轻量模型读取本指南，只输出一份纯 JSON 剧本保存到 `code-studio/episodes/`，本地 0 AI 额度即可导出 60fps 快节奏高清 MP4（导出即可直接上传 PC 网页端 YouTube Studio，无需剪映后期变速）。
> **严禁修改 `engine/` 或 `stages/` 代码**（只有新增底层动作或道具时才切换强模型迭代引擎）。

---

## 一、三步出稿与本地 60fps 出片命令

1. **生成 JSON 剧本**：保存到 `code-studio/episodes/v2_epXX_<英文名>.json`（优先使用 `stage: "director"`，时长随剧情自然落在 **30–60 秒**）。
2. **自动校验**（必须输出 `[PASS]`，且过前 3 秒强制 Hook 门禁）：
   ```powershell
   python code-studio/validate_script.py code-studio/episodes/v2_epXX_<英文名>.json
   ```
3. **60fps 增量渲染输出 MP4（0 AI 额度消耗，自动跳过已渲染旧集并归档入 `成片库/`）**：
   ```powershell
   python code-studio/render.py code-studio/episodes/ --fps 60 --only-new
   ```
   *(单集渲染或指定预览：`python code-studio/render.py code-studio/episodes/v2_epXX_<英文名>.json --fps 60 --preview`)*

---

## 二、V2 主力舞台：`stage: "director"`（自由多镜 + 全程动态晃动）

### 顶层必填字段
- `stage`: `"director"`
- `title`: 全大写英文片名
- `pace`: 全局倍速开关（推荐 `1.10`–`1.30`，无需后期拉剪映变速！实际总时长 = `sum(shot.duration) / pace`，必须在 `28.0–62.0` 秒内）
- `handheld`: 手持呼吸微晃强度（推荐 `0.35`–`0.55`）
- `beat_zoom`: 踩鼓点微缩放脉冲（推荐 `0.024`–`0.035`）
- `audio`: `{"bgm": "synth"|"auto"|"none", "style": "auto"|"random"|"<8种情绪偏置>", "seed": "random"|<整数>, "bpm": 84-138, "bgm_volume": 0.38}`（默认自动根据剧情生成不重复专属卡点配乐）
- `shots`: 至少 4 个镜头对象数组，每镜有效时长建议 `2.2–5.0s`（超过 `5.5s` 警告，`>7.0s` 报错）。

### 单个镜头 (`shot`) 核心结构
- `duration`: 原始秒数（实际播放 `duration / pace`）
- `bg_style`: `"dark_night"` | `"spotlight"` | `"alert_red"` | `"underwater"` | `"abyss"` | `"grid_lab"`
- `transition_in`: `"hard_cut"` | `"flash_white"` | `"flash_red"` | `"whip_zoom"` | `"zoom_out_hit"`
- `camera`: `{"x": [[t, val], ...], "y": [[t, val], ...], "zoom": [[t, val], ...]}`
- `shakes`: `[[t_local, 振幅15-36, 持续秒数], ...]`
- `elements`: 空间元素列表，支持：
  - `"ground"`, `"streetlamps"`, `"cliff"` (`y`, `edge_x`, `abyss_side`)
  - `"chamber"` (`left_x`, `right_x`, `floor_y`, `ceil_y`, `hatch_keyframes`)
  - `"water_level"` (`left_x`, `right_x`, `bottom_y`, `y_keyframes`)
  - `"ankle_trap"` (`x`, `y`, `open_keyframes`)
  - `"big_button"` (`x`, `y`, `scale`, `label`, `press_times`)
  - `"crowd_grid"` (`cx`, `cy`, `cols`, `rows`, `alive_keyframes`, `hole_center`)
  - `"bar_chart"` (`x`, `y`, `w`, `h`, `bars: [{label, color, max, keyframes}]`)
  - `"cash_pile"` (`x`, `y`, `count_keyframes`)
  - `"goal_sign"` (`x`, `y`, `text`)
- `actors`: 角色数组，支持 `x_keyframes`/`y_keyframes`/`spin_keyframes`/`red_keyframes`/`alpha_keyframes`/`facing_spans`/`color_spans`/`accessory_spans`/`badge_spans`，常用：
  - `accessory`: `"crown"` | `"tie"` | `"key"` | `"bill"` | `"knife_back"` | `"halo"`
  - `badge`: 如 `"$0"`、`"$100K"`
- `bubbles`: 极简短句气泡 `[{"start": 0.4, "end": 2.4, "x": 540, "y": 1100, "text": "TOO LATE.", "color": "red"}]`（单条 ≤28 字符）
- `overlays`: 冲击大字 `[{"start": 0.0, "end": 3.0, "style": "hook_slam"|"alert_banner"|"flash_stamp"|"cold_ending", "text": "...", "color": "red"|"gold"|"white"|"cyan", "y": 280, "size": 76}]`
- `music_cue` *(可选)*：`"auto"`（默认自动读谱）| `"hook"` | `"build"` | `"climax"` | `"submerged"`（水下低通暗化）| `"calm"` | `"silence"` | `"outro"`
- `sfx`: `[{"time": 1.2, "kind": "<见下表32种音效>", "amp": 0.9, "pan": 0.0}]`（支持微随机音高防重复；还可用 `--remux-audio --new-music` 1 秒盲盒抽新卡点 BGM）

---

## 三、26 种内置骨骼动作原语（全部支持，严禁自造新名）

- **基础/移动**：`idle`, `stand_tall`, `walk`, `run`, `climb_stairs`, `turn_away`, `look_down`
- **对抗/暴力爽感**：`punch`, `kick`, `fly_back`, `push_heavy`, `push_down`（配合 `extra: {"push_dir": "up"}` 可变向上托举）, `brace_wall`
- **情感/互动**：`cheer`, `point_mock`, `hand_over`, `give_block`, `shield_stand`, `reach_up`
- **绝境/挣扎**：`kneel_pain`, `sit_quit`, `lie_down`, `crawl`, `struggle_water`, `pry_lock`, `press_button`

---

## 四、V3 无限动态卡点作曲 & 32 种电影级 SFX 速查（50,000+ 组合永不撞歌！）

> **V3 全自动动态作曲与毫秒卡点**：引擎内置 `composer.py`（12 调性 × 5 种音阶 × 8 套和弦进行 × 现场主题动机 × 8 套音色 × 6 套鼓组 + 侧链抽吸 + 水下低通），**每条新集默认按片名生成独一无二的专属卡点 BGM**，且自动扫描震屏/闪切/爆破点在爆发前 `0.26s` 抽空静音蓄势再同步炸 Drop！
> 想要完全随机或觉得某条片音乐不够炸，把 `audio.seed` 设为 `"random"`，或跑 `python code-studio/render.py <json> --remux-audio --new-music` **1 秒钟无损盲盒重谱一首全新卡点 BGM**（满意就把控制台打印的 `seed=xxx` 写进 JSON 锁定）。

### 情绪偏置风格标签 (`audio.style`，留 `"auto"` 或 `"random"` 则全自由组合)
| 风格 (`style`) | 核心听感与配器 | 推荐 BPM | 最适配题材 |
|---|---|---|---|
| `phonk` | 808 Cowbell 金属主旋律 + 饱和 808 滑音 + 三连音 Hi-Hat | 114 | 硬核自律对决、坚持爆发 |
| `satire` | 俏皮拨弦 Pizzicato + 反拍响指/木鱼 + Marimba 嘲讽点缀 | 124 | 社交打脸、黑色幽默、职场讽刺 |
| `tension` | 乒乓秒表滴答 + 双脉冲心跳 + 高音冷钢琴 + 半音张力 | 128 | 悬疑对抗、限时博弈、心理拉扯 |
| `sad_piano` | 大厅混响暗黑钢琴分解和弦 + 温暖大提琴长音 | 84 | 孤独压抑、边界觉醒、泪目反转 |
| `cyber_glitch` | 16 分锯齿电子琶音 + 工业电子底鼓 + Acid Bass | 132 | 百人淘汰实验、机械操控、规则博弈 |
| `epic_braam` | 好莱坞巨型低音铜管 Braaam + Taiko 战鼓 + 弦乐连弓 | 108 | 人生分叉抉择、高燃逆袭、破壁登顶 |
| `dark_trap` | 冰冷音乐盒/铃铛旋律 + 长滑音 808 + 高速 Hi-Hat Roll | 136 | 高冷都市人性、背刺算计、暗黑复仇 |
| `horror_drone` | 深渊水下共振 Drone + 金属滴水回声 + 微颤不协和弦 | 96 | 密室溺水、窒息倒计时、细思极恐反转 |

### 32 种电影级分层 SFX (`sfx[].kind` · 全自动同调锁音 + 4 大声色套件随 BGM 随机切换)
- 每次切换 `seed` 换 BGM 时，全部音效的音高自动锁定当前调性音阶，并随 `seed` 自动切换 `cinematic_heavy`（影院厚重）/ `cyber_digital`（赛博脉冲）/ `organic_foley`（拟真木石）/ `dark_metallic`（暗黑金属）4 套声色套件！
- **冲击重击**：`punch`（拳击闷响）、`kick`（飞踹甩腿）、`boom`（重低音坠落）、`slam`（巨块砸地）、`vine_boom`（短视频灵魂重低音）、`braaam`（好莱坞铜管齐奏爆破）、`impact_metal`（金属碰撞铁夹/铁壁）
- **转场蓄势**：`whoosh`（左→右扫频切镜风声）、`riser`（1.8s 升调紧张铺垫，放在高潮前极炸）、`reverse_swell`（0.75s 反向吸气骤停蓄势）、`glitch`（电流数字故障闪烁）、`record_scratch`（唱片急刹！适合反转打脸瞬间）
- **破坏危险**：`crack`（裂纹崩开）、`shatter`（碎裂）、`glass_break`（多片脆玻璃崩碎）、`alarm`（双音紧迫红警报）、`zap`（高压电击失真）、`tinnitus`（1.4s 晕眩高音耳鸣，适合被重创/沉水瞬间）
- **博弈金钱交互**：`button_click`（机械大按钮按下）、`cash`（清脆双音钞票声）、`coin_shower`（密集金币/钞票雨）、`countdown`（倒计时滴一声）、`msg_ping`（手机消息弹出叮咚）、`shutter`（相机快门抓拍定格）、`ding`（金句/悟道/登顶提示音）
- **剧情情绪环境**：`pop`（气泡弹出）、`heartbeat`（咚咚心跳）、`splash`（水花溅起）、`unlock`（清脆金属开锁）、`cage_lock`（铁笼锁死）、`blade_draw`（冷冽抽刀出鞘）、`church_bell`（2.4s 沉重审判大钟，适合残酷结局）、`footstep`（奔跑脚步）

---

## 五、前 3 秒强制 Hook 与泛垂直防雷同选题铁律

1. **前 3 秒必须同时满足**：至少 1 个冲击大字/气泡 **+** 至少 1 个视觉强事件（震屏/闪切/强动作/`crowd_grid`/`water_level`/`big_button`）。绝不允许前 3 秒静态站桩或慢节奏铺垫！
2. **泛垂直四大高爆款池（不要总写励志鸡汤，轮着发）**：
   - **社交黑色讽刺**（如借钱现形、真假朋友、职场背刺、势利眼打脸）
   - **暗黑心理博弈实验**（如百人红按钮、囚徒困境、最后一个人得奖金、投票淘汰赛）
   - **高能悬疑反转微剧**（如倒叙冷开场、密室涨水误导反转、以为谋杀其实救命）
   - **反套路现实洞察**（如 99% 人顺从的谎言、延迟代价、时间天平）

---

## 六、防串台 / 防站桩 / 防遮挡 5 条质量红线（轻量档与 High 档均必守）

1. **严禁照抄参考样例的特有场景道具（防串台）**：
   - 仅用参考 JSON 学「结构字段与节奏语法」，**严禁**把职场/社交/街头题材硬塞进 `cliff`（悬崖）或 `underwater` / `water_level` / `ankle_trap`（水下密室与铁夹）！道具必须严格服务于本集世界观。
2. **严禁整镜写死坐标纯 `idle` 站桩（防呆板）**：
   - 凡持续 `> 2.5s` 的镜头，**严禁**全场角色既无位移又只做单一 `idle`！必须至少使用一项动态变化：`x_keyframes` 走位进退、`facing_spans` 转身、`color_spans` / `badge_spans` 情绪身份反转、两段式 `actions` 切换，或 `bar_chart` / `cash_pile` / `crowd_grid` 数值动态推进。
3. **1080×1920 构图防撞车安全尺寸（防遮挡）**：
   - 双人对话/对峙 `x` 间距保持 **`≥ 260px`**（例如站 `320` 与 `760`）；
   - 同框含角色抢按 **`big_button`** 时，按钮 `scale` 严控在 **`0.75–0.82`**，角色站在 **`x ≤ 360`** 与 **`x ≥ 720`**，避免身体与按钮重叠；
   - **`crowd_grid.cy`** 放在 **`760–860`** 留出下方空间，`bubbles` 气泡放在 **`y = 1020–1150`**（头顶上方），顶部 **`overlays.y`** 放在 **`230–340`** 避开手机底部进度条和右上角图标。
4. **镜头衔接与信息密度（防空镜、防突兀）**：
   - 不要连续 2 镜以上顶部既无 `overlays` 字幕又无强道具变化，否则观众划走率飙升；
   - 倒叙/反转类剧本必须因果严密，禁止在无铺垫镜头突然凭空出现无关路人欢呼或莫名换装。
5. **高潮前蓄势音效联动**：
   - 反转打脸、按下按钮或破门大爆发前 `0.8–1.5s`，优先搭配 `riser` / `reverse_swell` / `record_scratch`，落点再配 `vine_boom` / `braaam` / `zap` / `unlock`，节奏张力拉满。
