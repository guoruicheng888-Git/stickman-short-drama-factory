# CLAUDE.md — Stickman Short Drama Factory (v4.0 Dual-Engine)

This repository houses two complementary pipelines for creating **YouTube Shorts (9:16, 1080×1920) dark minimalist 2D stickman short dramas** inspired by `@mindframeanim`:

1. **`code-studio/` (Primary Engine — Skia 60fps Code Renderer)**
   - **Architecture**: Engine & Script Separation. Do **NOT** read or modify `code-studio/engine/` or `code-studio/stages/` when producing daily episodes unless the user explicitly asks to add new visual props or skeletal actions.
   - **Episode Creation Workflow**:
     1. Read **only** `code-studio/PROMPT_FOR_LIGHT_MODEL.md` and one sample JSON such as `code-studio/episodes/v2_ep01_100_dollar_test.json` (or `v2_ep03_only_one_key.json`).
     2. Write new `stage: "director"` JSON scripts to `code-studio/episodes/v2_epXX_<english_slug>.json`.
     3. Strictly enforce **non-cliché diverse genres** (social satire, psychological game-theory experiments, suspense twists, realistic paradoxes), **first-3-second hard Hook** (impact text/bubble + camera shake/flash cut/strong action or interactive element), fast `pace` (`1.10–1.25`), and natural 30–58s duration.
     4. Always run validation before finishing:
        ```bash
        python code-studio/validate_script.py code-studio/episodes/
        ```
        Fix any `[ERR]` or `[WARN]` until all scripts report `[PASS] (ERR=0, WARN=0)`.
     5. **Do NOT automatically run `code-studio/render.py` unless the user asks you to render**, to save tokens/turns—simply output the exact terminal command for the user to run locally at zero AI quota:
        ```bash
        python code-studio/render.py code-studio/episodes/<target>.json --fps 60
        ```

2. **`skills/stickman-short-drama-factory/` (Secondary Engine — Doubao Seedance 2.5 v3.2 Prompts)**
   - For generating 30s pure-text Doubao Seedance 2.5 prompts, follow `rules/AGENTS.md` and validate output with `python skills/stickman-short-drama-factory/scripts/check_prompt.py <file.txt>` (`FAIL 0, WARN 0`).
