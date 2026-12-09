# CLAUDE.md — Stickman Short Drama Factory (v4.2 Dual-Engine)

This repository houses two complementary pipelines for creating **YouTube Shorts (9:16, 1080×1920) dark minimalist 2D stickman short dramas** inspired by `@mindframeanim`:

1. **`code-studio/` (Primary Engine — Skia 60fps Code Renderer + V3 Procedural Beat-Synced Composer)**
   - **Architecture**: Engine & Script Separation. Do **NOT** read or modify `code-studio/engine/` or `code-studio/stages/` when producing daily episodes unless the user explicitly asks to add new visual props or skeletal actions.
   - **V3 Procedural Beat-Synced Music & Audio Rules**:
     - `composer.py` synthesizes unique 44.1kHz stereo scores per episode (`12 keys × 5 dark scales × 8 progressions × generative motifs × 8 timbres × 6 drum grooves` + sidechain pumping + underwater low-pass filtering). It automatically reads `shakes`, `bursts`, `transition_in`, and `bg_style` to insert pre-drop silence cuts (`-0.26s`) and millisecond-synced drops.
     - Use `"style": "auto"` / `"random"` or any of the 8 emotion bias tags (`phonk`, `satire`, `tension`, `sad_piano`, `cyber_glitch`, `epic_braam`, `dark_trap`, `horror_drone`), and optionally set per-shot `"music_cue"` (`hook`, `build`, `climax`, `submerged`, `calm`, `silence`, `outro`).
     - Enrich every episode with **4–8+ distinct cinematic stereo SFX** from the **32 built-in SFX kinds** (`riser`, `reverse_swell`, `record_scratch`, `braaam`, `impact_metal`, `glitch`, `tinnitus`, `glass_break`, `coin_shower`, `countdown`, `msg_ping`, `shutter`, `ding`, `church_bell`, `blade_draw`, `vine_boom`, `kick`, etc.).
     - To audition a brand-new random beat-synced track in **1 second** without re-rendering video frames, tell the user to run:
       ```bash
       python code-studio/render.py code-studio/episodes/<target>.json --remux-audio --new-music
       ```
   - **Episode Creation Workflow**:
     1. Read **only** `code-studio/PROMPT_FOR_LIGHT_MODEL.md` and one sample JSON such as `code-studio/episodes/v2_ep01_100_dollar_test.json`.
     2. Write new `stage: "director"` JSON scripts to `code-studio/episodes/v2_epXX_<english_slug>.json`.
     3. Strictly enforce **non-cliché diverse genres**, **first-3-second hard Hook**, fast `pace` (`1.10–1.30`), and natural 30–58s duration.
     4. Always run validation before finishing:
        ```bash
        python code-studio/validate_script.py code-studio/episodes/
        ```
        Fix any `[ERR]` or `[WARN]` until all scripts report `[PASS] (ERR=0, WARN=0)`.
     5. **Do NOT automatically run `code-studio/render.py` unless asked**—output the zero-AI-quota terminal command for the user to run locally (use `--only-new` for effortless incremental batch rendering & auto-archiving into `成片库/`):
        ```bash
        python code-studio/render.py code-studio/episodes/ --fps 60 --only-new
        ```
        Or for a single episode:
        ```bash
        python code-studio/render.py code-studio/episodes/<target>.json --fps 60
        ```

2. **`skills/stickman-short-drama-factory/` (Secondary Engine — Doubao Seedance 2.5 v3.2 Prompts)**
   - Follow `skills/stickman-short-drama-factory/SKILL.md` and validate with `python skills/stickman-short-drama-factory/scripts/check_prompt.py <file.txt>` (`FAIL 0, WARN 0`).
