# 暗黑火柴人短剧工厂 · 双引擎团队插件仓库（v4.2）

> 本仓库封装了 **对标 `@mindframeanim` 纯血 2D 极简暗黑实心白线火柴人 YouTube Shorts 双引擎生产系统**：
> - **主力引擎 · `code-studio/`（Skia 60fps 自由分镜导演工厂 V2 + V3 无限动态卡点作曲 & 同调联动音效引擎）**：引擎与剧本彻底分离，支持 30–60s 自由时长、前 3 秒强制 Hook、全程手持微晃 + 冲击震屏 + 踩鼓点缩放、26 种动作原语、6 大空间（聚光灯/悬崖/涨水密室/百人矩阵/红按钮/看板）、气泡与身份配件；内置 **`composer.py` 程序化动态卡点作曲（50,000+ 乐理基因永不撞歌，自动读谱停拍抽空、毫秒级 Drop 与水下低通 + 侧链抽吸）+ 32 种同调锁音且随 BGM 切换 4 大声色套件的电影级立体声 SFX**，支持 `remux_tool.py` / `--remux-audio --new-music` 1 秒盲盒抽新曲与全套新音效，**AI 只写 JSON 剧本，电脑本地 0 AI 额度出 60fps 高清 MP4**。
> - **辅助引擎 · `skills/stickman-short-drama-factory/`（豆包 Seedance 2.5 v3.2 提示词技能）**：支持 30 秒纯文直出提示词与 `check_prompt.py` 自动校验。

---

## 一、仓库目录说明

```text
stickman-short-drama-factory/
├── CLAUDE.md                                # Claude Code 自动读取的双引擎操作总控指南
├── plugin.json                              # Antigravity 标准插件清单 (v4.2.0)
├── .gitignore                               # 自动屏蔽 key.txt 密钥、output/*.mp4 与音频缓存
├── update.bat                               # Windows 使用者双击 1 秒同步最新版脚本
├── code-studio/                             # ★ V2 Skia 60fps 自由分镜代码渲染工厂
│   ├── requirements.txt                     # Python 依赖（自带 FFmpeg 无需另装）
│   ├── PROMPT_FOR_LIGHT_MODEL.md            # 轻量模型 / Claude JSON 出稿规范
│   ├── 低耗额批量生产操作手册.md               # 保姆级可复制粘贴 SOP
│   ├── validate_script.py                   # JSON 剧本自动校验器（含前3秒 Hook 门禁）
│   ├── render.py                            # 60fps 增量渲染（--only-new）与自动归档 CLI
│   ├── remux_tool.py                        # 单视频 1 秒无损盲盒换歌与锁定 CLI
│   ├── 一键渲染新剧本.bat                     # Windows 双击一键增量渲染新写剧本并自动入库
│   ├── engine/                              # 共享渲染核心（core/rig/props/weather/audio/scene_draw）
│   ├── stages/                              # 舞台驱动器（director V2 + versus/split/story V1）
│   ├── episodes/                            # 6 份即跑即用标杆 JSON 剧本（含 3 份 V2 非鸡汤样片）
│   └── assets/bgm/                          # 可放入免费无版权 MP3 自动混音
├── rules/
│   └── AGENTS.md                            # 插件激活后自动注入的工作区规则
├── skills/
│   └── stickman-short-drama-factory/        # v3.2 豆包提示词技能、骨架、黑名单与 check_prompt.py
├── docs/
│   └── 原创爆款剧本创作规范.md                 # 完整方法论、黑白红克制三色美学与 10 集选题库
└── examples/                                # v3.2 豆包深度互动标杆样片
```

---

## 二、Claude Code（Windows / macOS）朋友 3 分钟极速上手

1. **克隆仓库到本地并安装 Python 依赖**（只需运行 1 次，自带 FFmpeg 无需额外安装）：
   ```bash
   git clone https://github.com/guoruicheng888-Git/stickman-short-drama-factory.git
   cd stickman-short-drama-factory
   pip install -r code-studio/requirements.txt
   ```
   *(注：仓库设为 `Private` 时，需先由仓库主人在 GitHub `Settings → Collaborators` 添加对方账号。)*

2. **用现有样片先试跑 1 条 60fps 成片**（验证环境，约 1 分钟出片到 `code-studio/output/`）：
   ```bash
   python code-studio/render.py code-studio/episodes/v2_ep01_100_dollar_test.json --fps 60
   ```

3. **用 Claude Code 批量创作新剧本**（进入仓库目录运行 `claude`，`CLAUDE.md` 会自动生效）：
   直接发送给 Claude：
   > 请按 `code-studio/PROMPT_FOR_LIGHT_MODEL.md` 规范，参考 `v2_ep01_100_dollar_test.json`，为我原创 1 份非鸡汤、前 3 秒强钩子的剧本保存为 `code-studio/episodes/v2_ep04_test.json` 并通过校验。

   校验 `[PASS]` 后在终端本地 0 额度一键增量渲染所有新剧本（自动跳过老集，60fps 自动归档至 `成片库/` 并配上专属换歌开关）：
   ```bash
   python code-studio/render.py code-studio/episodes/ --fps 60 --only-new
   ```

---

## 三、管理员（仓库主人）权限与协同

- **私有白名单授权**：在 GitHub 仓库 `Settings` → `Collaborators` → `Add people` 邀请团队成员或朋友；
- **全员一键同步更新**：本地更新引擎或新样片后 `git push`，其他成员在仓库目录运行 `git pull --rebase`（Windows 双击 `update.bat`）即可秒级同步；
- **接收 PR 共创**：成员补充新动作/新剧本可提 Pull Request，审核合并即可全员共享。

---

## 四、豆包提示词线（可选）与 Antigravity 插件安装

- **Antigravity 插件安装（PowerShell）**：
  ```powershell
  git clone https://github.com/guoruicheng888-Git/stickman-short-drama-factory.git "$env:USERPROFILE\.gemini\config\plugins\stickman-short-drama-factory"
  ```
- 如需使用 `skills/stickman-short-drama-factory/scripts/gemini_video.py` 拆解 YouTube 参考链接，请自行在 `skills/stickman-short-drama-factory/key.txt` 填入你的 Gemini API Key（`.gitignore` 已自动屏蔽，绝不会被上传）。
