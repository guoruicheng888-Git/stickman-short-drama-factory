# CLAUDE.md — Stickman Short Drama Factory (v4.1 Dual-Engine)

This repository houses two complementary pipelines for creating **YouTube Shorts (9:16, 1080×1920) dark minimalist 2D stickman short dramas** inspired by `@mindframeanim`:

1. **`code-studio/` (Primary Engine — Skia 60fps Code Renderer + 44.1kHz Stereo Audio v2)**
   - **Architecture**: Engine & Script Separation. Do **NOT** read or modify `code-studio/engine/` or `code-studio/stages/` when producing daily episodes unless the user explicitly asks to add new visual props or skeletal actions.
   - **Audio Differentiation Rules (Mandatory)**:
     - Never reuse the same BGM style across consecutive episodes! Pick from **8 distinct built-in stereo BGM styles**: `phonk`, `satire`, `tension`, `sad_piano`, `cyber_glitch`, `epic_braam`, `dark_trap`, `horror_drone` (and vary `seed` or drop multiple `.mp3` files into `code-studio/assets/bgm/` for smart rotation with `bgm: "auto"`).
     - Enrich every episode with **4–8+ distinct cinematic stereo SFX** from the **32 built-in SFX kinds** (e.g., `riser`, `reverse_swell`, `record_scratch`, `braaam`, `impact_metal`, `glitch`, `tinnitus`, `glass_break`, `coin_shower`, `countdown`, `msg_ping`, `shutter`, `ding`, `church_bell`, `blade_draw`, `vine_boom`, `kick`, `button_click`, `alarm`, `unlock`, `splash`, `heartbeat`).
     - If an MP4 already exists and only audio (`audio.style` / `sfx`) changed, tell the user to run `--remux-audio` for a **1-second lossless remux** instead of re-rendering video frames.
   - **Episode Creation Workflow**:
     1. Read **only** `code-studio/PROMPT_FOR_LIGHT_MODEL.md` and one sample JSON such as `code-studio/episodes/v2_ep01_100_dollar_test.json`.
     2. Write new `stage: "director"` JSON scripts to `code-studio/episodes/v2_epXX_<english_slug>.json`.
     3. Strictly enforce **non-cliché diverse genres**, **first-3-second hard Hook**, fast `pace` (`1.10–1.30`), and natural 30–58s duration.
     4. Always run validation before finishing:
        ```bash
        python code-studio/validate_script.py code-studio/episodes/
        ```
        Fix any `[ERR]` or `[WARN]` until all scripts report `[PASS] (ERR=0, WARN=0)`.
     5. **Do NOT automatically run `code-studio/render.py` unless asked**—output the terminal command for the user to run locally at zero AI quota:
        ```bash
        python code-studio/render.py code-studio/episodes/<target>.json --fps 60
        ```

2. **`skills/stickman-short-drama-factory/` (Secondary Engine — Doubao Seedance 2.5 v3.2 Prompts)**
   - Follow `skills/stickman-short-drama-factory/SKILL.md` and validate with `python skills/stickman-short-drama-factory/scripts/check_prompt.py <file.txt>` (`FAIL 0, WARN 0`).
