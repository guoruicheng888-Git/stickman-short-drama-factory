# 免版权 BGM 自动混音目录

将你收集的免版权暗黑 Phonk / Dark Synth 纯音乐（`.mp3` / `.wav` / `.m4a`）放入本目录：

1. 当 JSON 剧本里写 `"bgm": "auto"` 时，引擎会自动检测本目录中的第一首音乐文件并按 `bgm_volume` 压混进成品 MP4；
2. 若本目录为空，引擎会自动无缝切换为内置的 **D 小调 112 BPM 808 Phonk/Dark Synth 合成器铺底**（带 `drop_time` 前蓄势与爆发 Drop），直接输出即可在 PC 网页端 YouTube Studio 发布！
3. 如果你只想导出完全纯净无配乐的物理音效轨，可在 JSON 剧本中写 `"bgm": "none"`。
