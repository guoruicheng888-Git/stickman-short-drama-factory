# 暗黑火柴人短剧工厂 · 团队私有插件仓库（v3.2）

> 本仓库封装了 **对标 `@mindframeanim` 纯血 2D 极简暗黑实心白线火柴人 30 秒竖屏 YouTube Shorts 原创剧本创作规范** 与 **豆包 Seedance 2.5 强直出提示词技能（`stickman-short-drama-factory` v3.2）**，支持 **私有白名单授权使用** 与 **Git 协同进化更新**。

---

## 一、仓库目录说明

```text
stickman-short-drama-factory/
├── plugin.json                              # Antigravity 标准插件清单
├── .gitignore                               # 自动屏蔽 key.txt 密钥、日志与缓存
├── update.bat                               # Windows 使用者双击 1 秒同步最新版脚本
├── rules/
│   └── AGENTS.md                            # 插件激活后自动注入的 v3.2 工作区规则
├── skills/
│   └── stickman-short-drama-factory/        # v3.2 完整技能、骨架、黑名单与 check_prompt.py
├── docs/
│   └── 原创爆款剧本创作规范.md                 # 完整方法论、黑白红克制三色美学与 10 集选题库
└── examples/                                # v3.2 深度互动标杆样片（纯剧本 + 过检提示词）
```

---

## 二、管理员（仓库主人）如何管理授权与协同

1. **只允许指定用户使用（白名单控制）**：
   - 本仓库在 GitHub 创建时 **Visibility 务必选择 `Private（私有）`**。
   - 授权新成员：进入 GitHub 仓库页面 → `Settings` → `Collaborators` → `Add people`，输入对方的 GitHub 账号或邮箱发送邀请。
   - **更严格的只读授权（推荐）**：在 GitHub 免费建一个 Organization（组织），把普通使用者设为 **`Read（只读）`**（只能拉取更新，不能直接改主分支），只把核心共创者设为 `Write`。
   - **随时收回权限**：在 `Collaborators` 中点击移除某成员，对方立刻无法再拉取任何后续更新。
2. **你更新 Skill 后全员同步**：
   - 当你在本地升级了提示词规则或校验脚本，执行 `git add .` → `git commit -m "update: ..."` → `git push`，所有白名单成员双击 `update.bat` 即可 1 秒同步。
3. **接收其他成员的改进（双向协同）**：
   - 允许核心成员在 GitHub 上提 **Pull Request（PR）** 补充新的避坑规则或爆款样本；你在网页端审核通过点 `Merge` 后，全员拉取即可共享本次进化。

---

## 三、被授权成员如何使用与更新

### 1. 初次安装（仅需一次）

确保电脑已安装 Git 和 Python 3.10+，然后根据你使用的 AI 工具运行对应命令：

- **方式 A · Antigravity 用户（推荐完整插件模式，自动加载 Skill + Rules）**：
  - Windows（PowerShell）：
    ```powershell
    git clone https://github.com/guoruicheng888-Git/stickman-short-drama-factory.git "$env:USERPROFILE\.gemini\config\plugins\stickman-short-drama-factory"
    ```
  - macOS / Linux：
    ```bash
    git clone https://github.com/guoruicheng888-Git/stickman-short-drama-factory.git ~/.gemini/config/plugins/stickman-short-drama-factory
    ```
  - 安装后重启/刷新 Antigravity 对话，插件即自动生效！

- **方式 B · 其他 Agent（如 Claude Code / Cursor / Codex）**：
  - 将仓库克隆到本地后，把 `skills/stickman-short-drama-factory` 放进对应工具的 `skills/` 目录，并让 Agent 先读取 `rules/AGENTS.md` 与 `docs/原创爆款剧本创作规范.md`。

### 2. 日常一键更新

- **Windows 用户**：进入插件目录，**双击 `update.bat`** 即可自动拉取最新版。
- **命令行 / macOS 用户**：在插件目录运行 `git pull --rebase`。

### 3. （可选）配置读片 API Key

如需使用 `skills/stickman-short-drama-factory/scripts/gemini_video.py` 拆解 YouTube 参考链接，请自行在 `skills/stickman-short-drama-factory/key.txt` 填入你的 Gemini API Key（一行无引号），或设置环境变量 `GEMINI_API_KEY`。`.gitignore` 已屏蔽 `key.txt`，不会被误传到 GitHub。
