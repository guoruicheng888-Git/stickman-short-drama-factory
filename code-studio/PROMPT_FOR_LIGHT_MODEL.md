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
3. **60fps 渲染输出 MP4**（0 AI 额度消耗）：
   ```powershell
   python code-studio/render.py code-studio/episodes/v2_epXX_<英文名>.json --fps 60 --preview
   ```

---

## 二、V2 主力舞台：`stage: "director"`（自由多镜 + 全程动态晃动）

### 顶层必填字段
- `stage`: `"director"`
- `title`: 全大写英文片名
- `pace`: 全局倍速开关（推荐 `1.10`–`1.30`，无需后期拉剪映变速！实际总时长 = `sum(shot.duration) / pace`，必须在 `28.0–62.0` 秒内）
- `handheld`: 手持呼吸微晃强度（推荐 `0.35`–`0.55`）
- `beat_zoom`: 踩鼓点微缩放脉冲（推荐 `0.024`–`0.035`）
- `audio`: `{"bgm": "synth"|"auto"|"none", "style": "phonk"|"satire"|"tension", "bpm": 120-132, "drop_time": 秒, "bgm_volume": 0.36}`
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
- `sfx`: `[{"time": 1.2, "kind": "vine_boom"|"whoosh"|"pop"|"button_click"|"alarm"|"cash"|"kick"|"splash"|"heartbeat"|"unlock"|"punch"|"boom"|"crack"|"cage_lock"|"footstep", "amp": 0.9}]`

---

## 三、26 种内置骨骼动作原语（全部支持，严禁自造新名）

- **基础/移动**：`idle`, `stand_tall`, `walk`, `run`, `climb_stairs`, `turn_away`, `look_down`
- **对抗/暴力爽感**：`punch`, `kick`, `fly_back`, `push_heavy`, `push_down`（配合 `extra: {"push_dir": "up"}` 可变向上托举）, `brace_wall`
- **情感/互动**：`cheer`, `point_mock`, `hand_over`, `give_block`, `shield_stand`, `reach_up`
- **绝境/挣扎**：`kneel_pain`, `sit_quit`, `lie_down`, `crawl`, `struggle_water`, `pry_lock`, `press_button`

---

## 四、前 3 秒强制 Hook 与泛垂直防雷同选题铁律

1. **前 3 秒必须同时满足**：至少 1 个冲击大字/气泡 **+** 至少 1 个视觉强事件（震屏/闪切/强动作/`crowd_grid`/`water_level`/`big_button`）。绝不允许前 3 秒静态站桩或慢节奏铺垫！
2. **泛垂直四大高爆款池（不要总写励志鸡汤，轮着发）**：
   - **社交黑色讽刺**（如借钱现形、真假朋友、职场背刺、势利眼打脸）
   - **暗黑心理博弈实验**（如百人红按钮、囚徒困境、最后一个人得奖金、投票淘汰赛）
   - **高能悬疑反转微剧**（如倒叙冷开场、密室涨水误导反转、以为谋杀其实救命）
   - **反套路现实洞察**（如 99% 人顺从的谎言、延迟代价、时间天平）
