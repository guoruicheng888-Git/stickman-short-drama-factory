# 暗黑火柴人短剧工厂 · 团队统一工作区规则（v4.1 双引擎）

> 本文件随 `stickman-short-drama-factory` 插件自动生效，涵盖 **主力 Skia 60fps 代码渲染工厂（`code-studio/`）** 与 **豆包 Seedance 2.5 直出提示词（v3.2）** 两条产线。

---

## 一、产线选择原则

- **默认优先用路线 A（`code-studio/` Skia 60fps 代码渲染）**：需要 30–60 秒自由多镜剧情、手持晃动、百人矩阵/密室水位/天平看板、精准英文大字与立体声差异化 BGM+音效、且要低耗额批量出片时，走 `code-studio/` 仅产 JSON，本地 0 额度出片。
- **使用路线 B（豆包 Seedance 2.5 v3.2 提示词）**：用户明确要求写豆包提示词、改版 30 秒直出文本、或优化 `prompts/` 文案时，严格走 v3.2 九段骨架 + `check_prompt.py` 门禁。

---

## 二、路线 A（代码工厂）核心纪律

1. **低耗额分离**：日常创作只读 `code-studio/PROMPT_FOR_LIGHT_MODEL.md` 与参考 JSON，不读/不改 `engine/` 与 `stages/`。
2. **前 3 秒强制 Hook + 快切节奏**：前 3 秒必须命中冲击大字/气泡 + 震屏/闪切/强动作或博弈水位强事件，`pace` 设 `1.10–1.30`，单镜 ≤5 秒。
3. **音频绝对差异化（v4.1 新增硬规）**：
   - 连续产片严禁撞歌：按剧情从 **8 大立体声 BGM**（`phonk` / `satire` / `tension` / `sad_piano` / `cyber_glitch` / `epic_braam` / `dark_trap` / `horror_drone`）轮换选用；
   - 每集至少搭配 **4–8 种**贴合节点的 **32 种电影级立体声 SFX**（如 `riser`、`reverse_swell`、`record_scratch`、`braaam`、`glitch`、`tinnitus`、`coin_shower`、`msg_ping`、`church_bell`）；
   - 修改已有成片的配乐或音效时优先用 `--remux-audio` 1 秒无损换音轨。
4. **全绿门禁**：写完 JSON 必跑 `python code-studio/validate_script.py code-studio/episodes/`，确认 `ERR=0, WARN=0`。

---

## 三、路线 B（豆包 v3.2 提示词）防翻车红线

1. **纯血 2D 造型与全员无面**：锁死 2.5 头身纯白实心单线条火柴人，全员（含冷灰人群）纯圆无面绝无笑脸；禁 `2.5D`、3D 肌肉、空心灯牌小人、悬浮光环与漫天烟花传送门特效。
2. **四段均衡互动与结尾禁黑屏**：第 4–7 段均匀承载 4 关「挑衅红字 → 停顿挣扎 → 动作+纯白回应」，结尾暖金定格绝不黑屏、不加收场音效，禁单字 `他/她` 与血腥敏感词，必过 `check_prompt.py`（`FAIL 0 / WARN 0`）并用四段格式交付（含全英文视频文件名与 YouTube 发布运营包）。
