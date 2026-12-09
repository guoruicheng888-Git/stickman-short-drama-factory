---
name: stickman-short-drama-factory
description: 对标 @mindframeanim 的纯血 2D 极简暗黑火柴人 YouTube Shorts 双引擎生产技能（v4.2）：主力引擎为 Skia 60fps 自由分镜代码工厂（code-studio，支持 30-60s 非鸡汤泛垂直剧情、手持晃动、V3 无限程序化动态卡点作曲 + 32 种电影级立体声 SFX + --remux-audio --new-music 1 秒盲盒抽新曲）；辅助引擎为豆包快速思考模式强制调用 Seedance 2.5 直出 30s 竖屏提示词（v3.2）。用户要求写剧本、批量生产、换配乐或分析参考视频时使用。
---

# 暗黑火柴人短剧工厂 · 双引擎总控技能（v4.2 · 2026-12-09）

本技能支持两条互补产线，面向 **YouTube Shorts 出海英文区 · 100% 原创极简暗黑 2D 实心白线火柴人短剧**：

---

## 一、两条产线怎么选？

| 产线 | 适用场景 | 交付产物 | 核心优势 |
|---|---|---|---|
| **路线 A · Skia 60fps 自由分镜代码工厂（`code-studio/`，主力）** | 批量生产 **30–60 秒** 非鸡汤多元剧情（社交讽刺/百人心理博弈/悬疑反转/数值对比）、需要精准数字、手持晃动与 PC 端一键即发成片 | 1 份 JSON 剧本（由本地 Python **0 额度**渲染出 1080×1920 60fps 立体声 MP4） | 省 5 倍+ AI 额度、**V3 无限动态卡点作曲（50,000+ 组合 + 自动剧情停拍/炸 Drop + 侧链抽吸）+ 32 种电影 SFX**、1 秒 `--new-music` 盲盒换新曲 |
| **路线 B · 豆包 Seedance 2.5 提示词直出（v3.2）** | 需要 AI 生成更具手绘光影的 **30 秒**横版闯关成片、无本地渲染环境时 | 9 段纯自然段 1400–2400 字提示词 + 四段交付与运营包 | 粘进豆包快速思考模式直接生成，配 `check_prompt.py` 零错门禁 |

---

## 二、路线 A · Skia 60fps 代码工厂标准工作流（推荐主力）

1. **低耗额读档原则**：日常写新集时，**只读取** `../../code-studio/PROMPT_FOR_LIGHT_MODEL.md` 与 1 份参考剧本（如 `../../code-studio/episodes/v2_ep01_100_dollar_test.json`），**严禁修改 `engine/` 或 `stages/` 源码**（除非用户明确要求扩充新道具或动作）。
2. **编写 V2 `director` JSON 剧本**：保存到工作区/插件的 `code-studio/episodes/v2_epXX_<english_slug>.json`，严守：
   - **前 3 秒强制 Hook**：必须同时有冲击大字/气泡 + 震屏/闪切/强动作或博弈水位强事件；
   - **快节奏免剪辑**：`pace` 设为 `1.10–1.30`，单镜有效时长 ≤5 秒，全片自然落在 `30–58s`；
   - **V3 无限动态卡点作曲 + 32 种电影级 SFX**：
     - `audio.style` 可填 `"auto"` / `"random"`（全自由乐理组合）或 8 种情绪偏置标签（`phonk`/`satire`/`tension`/`sad_piano`/`cyber_glitch`/`epic_braam`/`dark_trap`/`horror_drone`），引擎会自动扫描震屏、闪切、爆破与水下/结局镜头（支持镜头可选 `"music_cue"` 覆盖：`hook`/`build`/`climax`/`submerged`/`calm`/`silence`/`outro`），在主爆发点前 `0.26s` 自动抽空静音吸气再同步砸下重鼓+Sub-Drop，**每条片默认按片名生成独一无二的专属卡点配乐**；
     - 若 `assets/bgm/` 放入本地免版权 MP3 且 `bgm: "auto"`，引擎会自动按风格匹配并叠加 SFX 闪避压混；
     - 从 **32 种电影级立体声 SFX** 中每集搭配至少 **4–8 种**分层音效（例如 `riser`、`reverse_swell`、`record_scratch`、`braaam`、`glitch`、`tinnitus`、`coin_shower`、`msg_ping`、`church_bell`、`impact_metal` 等；全部自动跟随 BGM 调性锁音并随机切换 4 大声色套件）。
3. **自动门禁校验（必过 `ERR=0, WARN=0`）**：
   ```bash
   python code-studio/validate_script.py code-studio/episodes/
   ```
4. **本地 0 额度渲染与 1 秒盲盒抽新曲**：
   - 一键增量渲染所有新写的 60fps 剧本并自动归档至 `成片库/`（除非用户明确要求，日常 Agent 不要替用户挂机跑全片渲染，把固定命令给出即可）：
     ```bash
     python code-studio/render.py code-studio/episodes/ --fps 60 --only-new
     ```
     *(若只渲染单集，可传具体文件路径 `code-studio/episodes/<target>.json --fps 60`；加 `--dry-run` 可先预览待渲染与将跳过的集数。)*
   - 觉得配乐不够炸或想换一首全新随机卡点 BGM，加 `--remux-audio --new-music` **1 秒无损盲盒重谱新曲**（终端会输出 `seed=xxx` 方便锁定）：
     ```bash
     python code-studio/render.py code-studio/episodes/<target>.json --remux-audio --new-music
     ```

---

## 三、可选：YouTube 参考视频逐帧拆解

当用户给出参考 YouTube Shorts 链接并配置了 Gemini API Key（`<技能目录>/key.txt` 或环境变量 `GEMINI_API_KEY`）时，可运行：

```bash
python "<技能目录>/scripts/gemini_video.py" "<URL>" --model gemini-3.5-flash-lite --prompt "用简体中文极度精准拆解这条 YouTube Short 的总时长、逐拍剧情、2D画风线条配色、运镜切换和画面英文文字排版。"
```

---

## 四、路线 B · 豆包 Seedance 2.5 v3.2 提示词工作流（6 步）

1. **必读规范**：读 `../../docs/原创爆款剧本创作规范.md`、`references/rules-v32.md`、`references/incidents.md` 与 `references/example-ep02-v32.txt`。
2. **S 级四维立项与剧本定稿**：确定 4 个高代入感深度互动关卡（第 4–7 段均衡分布），每个关卡写全「挑衅红字 → 0.5 秒停顿挣扎 → 动作+纯白短句硬核回应」，写入 `scripts/EPxx_<中文名>_<English_Title>.md`。
3. **撰写 v3.2 纯自然段提示词**：严格按 `references/rules-v32.md` 9 段骨架撰写，首尾使用强覆盖指令压制豆包参数确认表，总长度硬控 **1400–2400 字符**（硬上限 3000）；全员纯圆无面绝无笑脸，顶部大字闪现 1.5 秒淡出，结尾白金双行定格禁黑屏，禁 `流血/鲜血/伤口/窒息/昏迷/挣扎` 与单字 `他/她`。
4. **归档入库**：以 **UTF-8 带 BOM** 保存至 `prompts/0人_xx_<中文名>_原创EPxx_v32纯血2D深度互动横版强直出版.txt`，同步更新 `prompts/00_目录.txt`。
5. **跑 v3.2 自动闸门脚本**（必须 `FAIL 0 项，WARN 0 项`）：
   ```bash
   python "<技能目录>/scripts/check_prompt.py" "<成品文件路径>"
   ```
6. **四段格式交付**：简版审核板 + 一键复制 `text` 代码块 + 三处验片建议 + YouTube 发布运营包。
